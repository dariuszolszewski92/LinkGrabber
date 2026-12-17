package pl.linkgrabber.share

import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

/**
 * Baza LinkGrabbera na telefonie (wbudowany SQLite) – ta sama budowa co serwer/lgdb.py w programie:
 * links (id = adres), history, archive („youtube <id>”), watch (id = adres kanału).
 * Każdy wiersz: m – czas zmiany (ms), d – urządzenie, x – usunięty, seq – numer zmiany w tej bazie,
 * o – którędy zmiana przyszła (null = zrobiona na telefonie). Przy konflikcie wygrywa nowsza (m, potem d).
 */
class Db private constructor(ctx: Context) : SQLiteOpenHelper(ctx, "linkgrabber.db", null, 1) {

    data class Rec(val table: String, val id: String, val v: JSONObject, val m: Long)

    companion object {
        val TABLES = linkedMapOf(
            "links" to listOf("url", "title", "type", "thumb", "src", "date"),
            "history" to listOf("title", "url", "path", "kind", "date"),
            "archive" to listOf("date"),
            "watch" to emptyList(),
        )
        private const val BATCH = 1000
        private const val MAX_VALUE = 1 shl 20

        @Volatile private var inst: Db? = null
        fun get(ctx: Context): Db = inst ?: synchronized(this) {
            inst ?: Db(ctx.applicationContext).also { inst = it }
        }
    }

    private val prefs = ctx.getSharedPreferences("lg", Context.MODE_PRIVATE)

    /** Id tego telefonu w synchronizacji (losowe, bez danych urządzenia). */
    val dev: String = prefs.getString("dev_id", null) ?: ("phone-" + UUID.randomUUID().toString().take(8)).also {
        prefs.edit().putString("dev_id", it).apply()
    }

    private val _version = MutableStateFlow(0)
    /** Zmienia się po każdej zmianie w bazie – ekrany wczytują wtedy listy od nowa. */
    val version: StateFlow<Int> = _version

    private var lastM = 0L

    override fun onConfigure(db: SQLiteDatabase) {
        db.enableWriteAheadLogging()
    }

    override fun onCreate(db: SQLiteDatabase) {
        for ((t, cols) in TABLES) {
            val extra = cols.joinToString("") { ", $it TEXT" }
            db.execSQL("CREATE TABLE $t (id TEXT PRIMARY KEY$extra, extra TEXT, m INTEGER NOT NULL, d TEXT NOT NULL, " +
                    "x INTEGER NOT NULL DEFAULT 0, seq INTEGER NOT NULL, o TEXT)")
            db.execSQL("CREATE INDEX ${t}_seq ON $t(seq)")
        }
        db.execSQL("CREATE INDEX links_date ON links(date)")
        db.execSQL("CREATE INDEX history_date ON history(date)")
        db.execSQL("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {}

    // ---------------------------------------------------------------- meta
    fun meta(k: String): String? = readableDatabase.rawQuery("SELECT v FROM meta WHERE k=?", arrayOf(k)).use {
        if (it.moveToFirst()) it.getString(0) else null
    }

    fun setMeta(k: String, v: String?) {
        writableDatabase.execSQL("INSERT INTO meta(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", arrayOf(k, v))
    }

    fun seq(): Long = meta("seq")?.toLongOrNull() ?: 0L

    private fun nextSeq(db: SQLiteDatabase): Long {
        val s = (db.rawQuery("SELECT v FROM meta WHERE k='seq'", null).use { if (it.moveToFirst()) it.getString(0) else null }
            ?.toLongOrNull() ?: 0L) + 1
        db.execSQL("INSERT INTO meta(k, v) VALUES('seq', ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", arrayOf(s.toString()))
        return s
    }

    @Synchronized
    private fun stamp(): Long {
        lastM = maxOf(System.currentTimeMillis(), lastM + 1)
        return lastM
    }

    // ---------------------------------------------------------------- rekordy
    private fun split(t: String, rec: JSONObject): Pair<List<String?>, String?> {
        val cols = TABLES.getValue(t)
        val vals = cols.map { c -> if (!rec.has(c) || rec.isNull(c)) null else rec.get(c).toString() }
        val rest = JSONObject()
        for (k in rec.keys().asSequence().sorted()) if (k !in cols && !k.startsWith("_")) rest.put(k, rec.get(k))
        return vals to (if (rest.length() > 0) rest.toString() else null)
    }

    private fun join(t: String, c: Cursor): JSONObject {
        val o = c.getString(c.getColumnIndexOrThrow("extra"))?.let { runCatching { JSONObject(it) }.getOrNull() } ?: JSONObject()
        for (col in TABLES.getValue(t)) {
            val i = c.getColumnIndexOrThrow(col)
            if (!c.isNull(i)) o.put(col, c.getString(i))
        }
        return o
    }

    private fun write(db: SQLiteDatabase, t: String, id: String, vals: List<String?>, extra: String?, m: Long, d: String, x: Int, via: String?) {
        val cv = ContentValues()
        cv.put("id", id)
        TABLES.getValue(t).forEachIndexed { i, c -> cv.put(c, vals[i]) }
        cv.put("extra", extra); cv.put("m", m); cv.put("d", d); cv.put("x", x); cv.put("seq", nextSeq(db)); cv.put("o", via)
        db.insertWithOnConflict(t, null, cv, SQLiteDatabase.CONFLICT_REPLACE)
    }

    /** Aktualne rekordy tabeli; najnowsze najpierw. */
    fun rows(t: String, order: String = "date DESC, m DESC"): List<Rec> {
        require(t in TABLES)
        return readableDatabase.rawQuery("SELECT * FROM $t WHERE x=0 ORDER BY $order", null).use { c ->
            val out = ArrayList<Rec>(c.count)
            while (c.moveToNext()) out += Rec(t, c.getString(c.getColumnIndexOrThrow("id")), join(t, c), c.getLong(c.getColumnIndexOrThrow("m")))
            out
        }
    }

    fun has(t: String, id: String): Boolean =
        readableDatabase.rawQuery("SELECT 1 FROM $t WHERE id=? AND x=0", arrayOf(id)).use { it.moveToFirst() }

    /** Zmiana zrobiona na telefonie. */
    fun put(t: String, id: String, rec: JSONObject) {
        val (vals, extra) = split(t, rec)
        val db = writableDatabase
        db.beginTransaction()
        try {
            write(db, t, id, vals, extra, stamp(), dev, 0, null)
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
        _version.value++
    }

    fun delete(t: String, ids: Collection<String>) {
        val db = writableDatabase
        db.beginTransaction()
        try {
            for (id in ids) write(db, t, id, TABLES.getValue(t).map { null }, null, stamp(), dev, 1, null)
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
        _version.value++
    }

    // ---------------------------------------------------------------- wymiana zmian
    /** Zmiany z numerem > seq, bez tych, które przyszły drogą skipVia: (zmiany, doczytano do, czy jest więcej). */
    fun changesSince(seq: Long, skipVia: String?, limit: Int = BATCH): Triple<JSONArray, Long, Boolean> {
        val all = ArrayList<Pair<Long, JSONObject>>()
        val db = readableDatabase
        val cur = seq()
        for (t in TABLES.keys) {
            val q = "SELECT * FROM $t WHERE seq>? AND (o IS NULL OR o<>?) ORDER BY seq LIMIT ?"
            db.rawQuery(q, arrayOf(seq.toString(), skipVia ?: "", (limit + 1).toString())).use { c ->
                while (c.moveToNext()) {
                    val x = c.getInt(c.getColumnIndexOrThrow("x"))
                    all += c.getLong(c.getColumnIndexOrThrow("seq")) to JSONObject()
                        .put("t", t).put("id", c.getString(c.getColumnIndexOrThrow("id")))
                        .put("m", c.getLong(c.getColumnIndexOrThrow("m"))).put("d", c.getString(c.getColumnIndexOrThrow("d")))
                        .put("x", x).put("v", if (x == 1) JSONObject() else join(t, c))
                }
            }
        }
        all.sortBy { it.first }
        val more = all.size > limit
        val part = all.take(limit)
        val last = if (more) part.last().first else maxOf(cur, seq)
        return Triple(JSONArray().apply { part.forEach { put(it.second) } }, last, more)
    }

    /** Zmiany z innych urządzeń; zostaje nowsza wersja. Zwraca liczbę przyjętych. */
    fun apply(changes: JSONArray, via: String): Int {
        var n = 0
        val db = writableDatabase
        db.beginTransaction()
        try {
            for (i in 0 until changes.length()) {
                val ch = changes.optJSONObject(i) ?: continue
                val t = ch.optString("t")
                val id = ch.optString("id")
                val d = ch.optString("d").take(64)
                if (t !in TABLES || id.isEmpty() || id.length > 4096 || d.isEmpty() || !ch.has("m")) continue
                val m = runCatching { ch.getLong("m") }.getOrNull() ?: continue
                val x = if (ch.optInt("x") == 1 || ch.optBoolean("x")) 1 else 0
                val v = ch.optJSONObject("v") ?: JSONObject()
                if (v.toString().length > MAX_VALUE) continue
                val newer = db.rawQuery("SELECT m, d FROM $t WHERE id=?", arrayOf(id)).use { c ->
                    if (!c.moveToFirst()) true else {
                        val om = c.getLong(0); val od = c.getString(1)
                        m > om || (m == om && d > od)
                    }
                }
                if (!newer) continue
                val (vals, extra) = split(t, if (x == 1) JSONObject() else v)
                write(db, t, id, vals, extra, m, d, x, via)
                synchronized(this) { lastM = maxOf(lastM, m) }
                n++
            }
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
        if (n > 0) _version.value++
        return n
    }

    /** Jedna pełna wymiana z programem (Wi-Fi) albo serwerem. post: zapytanie → odpowiedź. */
    fun syncRound(via: String, post: (JSONObject) -> JSONObject): Int {
        var got = 0
        var out = meta("$via:out")?.toLongOrNull() ?: 0L
        var inn = meta("$via:in")?.toLongOrNull() ?: 0L
        repeat(10000) {
            val (ch, last, moreOut) = changesSince(out, via)
            val r = post(JSONObject().put("dev", dev).put("after", inn).put("changes", ch))
            out = last
            setMeta("$via:out", out.toString())
            got += apply(r.optJSONArray("changes") ?: JSONArray(), via)
            inn = r.optLong("cursor", inn)
            setMeta("$via:in", inn.toString())
            if (!moreOut && !r.optBoolean("more")) return got
        }
        return got
    }
}

/** Synchronizacja bazy telefonu: najpierw program w domowym Wi-Fi, gdy go nie ma – własny serwer. */
object DbSync {
    sealed class Result {
        data class Ok(val via: Kind, val got: Int) : Result()
        data object NoTarget : Result()
        data object Unsupported : Result()       // program/serwer jeszcze bez synchronizacji
        data class Failed(val why: String) : Result()
    }

    @Synchronized
    fun run(ctx: Context): Result {
        val store = Store(ctx)
        val db = Db.get(ctx)
        val targets = store.targets()
        if (targets.isEmpty()) return Result.NoTarget
        var res: Result = Result.NoTarget
        for (t in targets) {
            val via = if (t.kind == Kind.LOCAL) "lan" else "relay"
            res = try {
                Result.Ok(t.kind, db.syncRound(via) { req -> post(t, req) })
            } catch (e: HttpStatus) {
                if (e.code == 404) Result.Unsupported else Result.Failed("HTTP ${e.code}")
            } catch (e: Exception) {
                Result.Failed(e.javaClass.simpleName)
            }
            if (res is Result.Ok) break
        }
        if (res is Result.Ok) store.lastDbSync = System.currentTimeMillis()
        store.lastDbSyncResult = when (res) {
            is Result.Ok -> "ok"
            Result.Unsupported -> "unsupported"
            Result.NoTarget -> "none"
            is Result.Failed -> "failed"
        }
        return res
    }

    class HttpStatus(val code: Int) : Exception("HTTP $code")

    private fun post(t: Target, req: JSONObject): JSONObject {
        val base = if (t.url.endsWith("/")) t.url else t.url + "/"
        val local = t.kind == Kind.LOCAL
        val c = URL(base + "sync").openConnection() as HttpURLConnection
        try {
            c.requestMethod = "POST"
            c.connectTimeout = if (local) 2500 else 12000
            c.readTimeout = if (local) 20000 else 40000
            c.instanceFollowRedirects = false
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.setRequestProperty("Accept", "application/json")
            val body = req.toString().toByteArray(Charsets.UTF_8)
            c.setFixedLengthStreamingMode(body.size)
            c.outputStream.use { it.write(body) }
            if (c.responseCode != 200) throw HttpStatus(c.responseCode)
            return JSONObject(c.inputStream.bufferedReader(Charsets.UTF_8).readText())
        } finally {
            c.disconnect()
        }
    }
}
