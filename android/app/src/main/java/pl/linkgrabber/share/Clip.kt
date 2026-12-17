package pl.linkgrabber.share

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.BroadcastReceiver
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.database.ContentObserver
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.MediaStore
import android.widget.Toast
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Wymiana z programem na komputerze poza linkami: wspólny schowek zrzutów ekranu i „synchronizuj teraz”.
 * Ten sam protokół w domowym Wi-Fi (PhoneLink w programie) i przez własny serwer (serwer/lg_relay.py, wersja 2):
 *   GET  …/events?clip=<znany zrzut|->&sync=<znany znak>&wait=<s>  → {"clip": id|null, "sync": "…"}
 *   GET  …/clip?id=<id>   → obraz z komputera
 *   POST …/clip?id=<id>   → zrzut ekranu z telefonu (treść: obraz)
 *   POST …/poke           → komputer zsynchronizuje się teraz
 * Starsze programy i serwery odpowiadają 404 – wtedy po prostu nic się nie dzieje.
 */
object Hub {
    class Unsupported : IOException("404")
    data class State(val clip: String?, val sync: String)

    private fun base(t: Target) = if (t.url.endsWith("/")) t.url else t.url + "/"

    private fun open(t: Target, path: String, method: String, readMs: Int): HttpURLConnection =
        (URL(base(t) + path).openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = if (t.kind == Kind.LOCAL) 2500 else 12000
            readTimeout = readMs
            instanceFollowRedirects = false
            useCaches = false
            setRequestProperty("User-Agent", "LinkGrabber-Android/1.0")
        }

    private fun check(c: HttpURLConnection) {
        val code = c.responseCode
        if (code == 404) throw Unsupported()
        if (code !in 200..299) throw IOException("HTTP $code")
    }

    /** clip == null – sam stan, bez czekania. */
    fun events(t: Target, clip: String?, sync: String, wait: Int): State {
        val q = if (clip == null) "" else
            "?clip=" + URLEncoder.encode(clip, "UTF-8") + "&sync=" + URLEncoder.encode(sync, "UTF-8") + "&wait=$wait"
        val c = open(t, "events$q", "GET", (wait + 15) * 1000)
        try {
            check(c)
            val o = JSONObject(c.inputStream.bufferedReader().readText())
            return State(o.optString("clip").takeIf { !o.isNull("clip") && it.isNotEmpty() }, o.optString("sync", "0"))
        } finally { c.disconnect() }
    }

    fun getClip(t: Target, id: String): Pair<String, ByteArray> {
        val c = open(t, "clip?id=" + URLEncoder.encode(id, "UTF-8"), "GET", 60000)
        try {
            check(c)
            return (c.contentType ?: "image/png") to c.inputStream.use { it.readBytes() }
        } finally { c.disconnect() }
    }

    fun putClip(t: Target, id: String, type: String, data: ByteArray) {
        val c = open(t, "clip?id=$id", "POST", 60000)
        try {
            c.doOutput = true
            c.setRequestProperty("Content-Type", type)
            c.setFixedLengthStreamingMode(data.size)
            c.outputStream.use { it.write(data) }
            check(c)
        } finally { c.disconnect() }
    }

    fun poke(t: Target) {
        val c = open(t, "poke", "POST", 15000)
        try {
            c.doOutput = true
            c.setFixedLengthStreamingMode(0)
            c.outputStream.close()
            check(c)
        } finally { c.disconnect() }
    }
}

/** Usługa w tle, gdy telefon jest połączony z komputerem i schowek jest włączony. */
class ClipService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var started = false
    private var observer: ContentObserver? = null
    private val shots = Mutex()
    private val startedAt = System.currentTimeMillis() / 1000

    companion object {
        private const val CH = "link"
        private const val NID = 7312

        fun wanted(ctx: Context): Boolean {
            val s = Store(ctx)
            return s.clipShare && s.targets().isNotEmpty()
        }

        /** Włącza albo wyłącza usługę zgodnie z ustawieniami (wołane z ekranów i po starcie telefonu). */
        fun update(ctx: Context) {
            val i = Intent(ctx, ClipService::class.java)
            if (wanted(ctx)) {
                try { ContextCompat.startForegroundService(ctx, i) } catch (e: Exception) { }
            } else ctx.stopService(i)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH, getString(R.string.ch_link), NotificationManager.IMPORTANCE_MIN))
        val n: Notification = NotificationCompat.Builder(this, CH)
            .setSmallIcon(android.R.drawable.stat_notify_sync_noanim)
            .setContentTitle(getString(R.string.clip_running))
            .setContentIntent(Notes.openApp(this))
            .setOngoing(true).setSilent(true).build()
        if (Build.VERSION.SDK_INT >= 29) startForeground(NID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        else startForeground(NID, n)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!wanted(this)) { stopSelf(); return START_NOT_STICKY }
        if (!started) {
            started = true
            scope.launch { receiveLoop() }
            watchScreenshots()
        }
        return START_STICKY
    }

    override fun onDestroy() {
        observer?.let { contentResolver.unregisterContentObserver(it) }
        scope.cancel()
        super.onDestroy()
    }

    // ---------- komputer → telefon (i znak „synchronizuj teraz”)
    private suspend fun receiveLoop() {
        val store = Store(this)
        val off = HashMap<Kind, Long>()          // tu nic nie ma (starszy program/serwer) albo poza zasięgiem – do kiedy
        var delayMs = 3000L
        while (scope.isActive) {
            if (!wanted(this)) { stopSelf(); return }
            val now = System.currentTimeMillis()
            // najpierw domowe Wi-Fi (szybko, bez internetu), potem własny serwer
            val t = store.targets().sortedBy { if (it.kind == Kind.LOCAL) 0 else 1 }.firstOrNull { (off[it.kind] ?: 0) < now }
            if (t == null) { delay(30_000); continue }
            val (seenClip, seenSync) = store.hubSeen(t.kind)
            try {
                if (seenClip == null) {          // pierwszy raz z tym połączeniem: tylko zapamiętaj stan
                    val st = Hub.events(t, null, "", 0)
                    store.setHubSeen(t.kind, st.clip ?: "-", st.sync)
                    continue
                }
                val st = Hub.events(t, seenClip, seenSync, 20)
                delayMs = 3000
                val id = st.clip
                if (id != null && id != seenClip && (id.toLongOrNull() ?: 0) > store.clipApplied) {
                    val (type, data) = Hub.getClip(t, id)
                    store.clipApplied = id.toLongOrNull() ?: store.clipApplied
                    if (store.clipShare) deliver(type, data)
                }
                if (st.sync != seenSync) Jobs.syncNow(this, poke = true)    // komputer: „Synchronizuj”
                store.setHubSeen(t.kind, id ?: seenClip, st.sync)
            } catch (e: Hub.Unsupported) {
                off[t.kind] = now + 30 * 60_000
            } catch (e: Exception) {
                // Wi-Fi poza domem nie odpowiada – na minutę przejdź na serwer; serwer – ponów z przerwą
                off[t.kind] = now + if (t.kind == Kind.LOCAL) 60_000 else delayMs
                if (t.kind == Kind.RELAY) delayMs = minOf(delayMs * 2, 120_000)
                delay(1000)
            }
        }
    }

    /** Obraz z komputera: do Obrazów/LinkGrabber i do schowka telefonu. */
    private fun deliver(type: String, data: ByteArray) {
        val ext = if (type.contains("jpeg")) "jpg" else if (type.contains("webp")) "webp" else "png"
        val name = "Komputer " + SimpleDateFormat("yyyy-MM-dd HHmmss", Locale.ROOT).format(Date()) + "." + ext
        val cv = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(MediaStore.MediaColumns.MIME_TYPE, type.substringBefore(';'))
            put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/LinkGrabber")
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val r = contentResolver
        val uri = r.insert(MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), cv) ?: return
        try {
            r.openOutputStream(uri)!!.use { it.write(data) }
            r.update(uri, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }, null, null)
        } catch (e: Exception) {
            r.delete(uri, null, null); return
        }
        Handler(Looper.getMainLooper()).post {
            try {
                val cm = getSystemService(ClipboardManager::class.java)
                cm.setPrimaryClip(ClipData.newUri(r, getString(R.string.app_name), uri))
                Toast.makeText(this, R.string.clip_in, Toast.LENGTH_SHORT).show()
            } catch (e: Exception) { }
        }
    }

    // ---------- telefon → komputer: nowy zrzut ekranu
    private fun watchScreenshots() {
        val o = object : ContentObserver(Handler(Looper.getMainLooper())) {
            override fun onChange(selfChange: Boolean) { scope.launch { sendNewShots() } }
        }
        observer = o
        contentResolver.registerContentObserver(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, true, o)
    }

    private suspend fun sendNewShots() = shots.withLock {
        if (!Perms.has(this, *Perms.SHOTS)) return
        val store = Store(this)
        val since = maxOf(startedAt - 5, store.shotSent / 1000)
        val coll = MediaStore.Images.Media.EXTERNAL_CONTENT_URI
        val proj = arrayOf(MediaStore.Images.Media._ID, MediaStore.Images.Media.MIME_TYPE, MediaStore.Images.Media.SIZE,
            MediaStore.Images.Media.DATE_ADDED)
        val sel = "${MediaStore.Images.Media.DATE_ADDED} >= ? AND ${MediaStore.MediaColumns.IS_PENDING} = 0 AND " +
            "${MediaStore.MediaColumns.RELATIVE_PATH} LIKE ?"
        val found = ArrayList<Triple<Long, String, Long>>()
        contentResolver.query(coll, proj, sel, arrayOf(since.toString(), "%Screenshot%"),
            "${MediaStore.Images.Media.DATE_ADDED} ASC")?.use { c ->
            while (c.moveToNext()) found += Triple(c.getLong(0), c.getString(1) ?: "image/png", c.getLong(3))
        }
        for ((id, type, added) in found) {
            if (added * 1000 <= store.shotSent && store.shotSent != 0L) continue
            val uri = android.content.ContentUris.withAppendedId(coll, id)
            val data = try { contentResolver.openInputStream(uri)?.use { it.readBytes() } } catch (e: Exception) { null } ?: continue
            if (data.size > 15 shl 20) continue
            val cid = System.currentTimeMillis().toString()
            val ok = store.targets().sortedBy { if (it.kind == Kind.LOCAL) 0 else 1 }.any { t ->
                try { Hub.putClip(t, cid, type, data); true } catch (e: Exception) { false }
            }
            store.shotSent = added * 1000 + 999
            if (ok) Handler(Looper.getMainLooper()).post { Toast.makeText(this, R.string.clip_out, Toast.LENGTH_SHORT).show() }
        }
    }
}

/** Po włączeniu telefonu – schowek wraca sam. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) ClipService.update(ctx)
    }
}
