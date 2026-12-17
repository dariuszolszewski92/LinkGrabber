package pl.linkgrabber.share

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

/** Pobieranie na telefonie: link, stan, plik w telefonie i to, czy plik i link są już na komputerze. */
data class Entry(
    val id: String = UUID.randomUUID().toString(),
    val url: String,
    val kind: String,                 // audio | video
    val title: String = "",
    val state: String = "queued",     // queued | running | done | failed
    val error: String = "",
    val pct: Int = 0,
    val uri: String = "",             // content:// w MediaStore (Muzyka/LinkGrabber albo Filmy/LinkGrabber)
    val name: String = "",            // nazwa pliku
    val size: Long = 0,
    val key: String = "",             // „youtube <id>” – jak w archiwum pobranych LinkGrabbera
    val time: Long = System.currentTimeMillis(),
    val linkSent: Boolean = false,    // link trafił do zakładki Linki na komputerze
    val synced: Boolean = false,      // plik jest już na komputerze
    val work: String = "",            // id zadania WorkManagera – do anulowania
) {
    fun json(): JSONObject = JSONObject()
        .put("id", id).put("url", url).put("kind", kind).put("title", title).put("state", state)
        .put("error", error).put("pct", pct).put("uri", uri).put("name", name).put("size", size).put("key", key)
        .put("time", time).put("linkSent", linkSent).put("synced", synced).put("work", work)

    companion object {
        fun of(o: JSONObject) = Entry(
            id = o.getString("id"), url = o.getString("url"), kind = o.optString("kind", "video"),
            title = o.optString("title"), state = o.optString("state", "failed"), error = o.optString("error"),
            pct = o.optInt("pct"), uri = o.optString("uri"), name = o.optString("name"), size = o.optLong("size"),
            key = o.optString("key"), time = o.optLong("time"), linkSent = o.optBoolean("linkSent"),
            synced = o.optBoolean("synced"), work = o.optString("work"),
        )
    }
}

/** Lista pobrań w pliku JSON w danych aplikacji; ekran ustawień obserwuje ją na żywo. */
object Library {
    private const val MAX = 200
    private val flow = MutableStateFlow<List<Entry>>(emptyList())
    private var loaded = false
    private lateinit var file: File

    fun entries(ctx: Context): StateFlow<List<Entry>> {
        load(ctx)
        return flow
    }

    fun all(ctx: Context): List<Entry> {
        load(ctx)
        return flow.value
    }

    fun get(ctx: Context, id: String): Entry? = all(ctx).firstOrNull { it.id == id }

    @Synchronized
    fun put(ctx: Context, e: Entry) {
        load(ctx)
        val list = flow.value.filter { it.id != e.id }.toMutableList()
        list.add(0, e)
        save(list.sortedByDescending { it.time }.take(MAX))
    }

    @Synchronized
    fun update(ctx: Context, id: String, f: (Entry) -> Entry) {
        load(ctx)
        save(flow.value.map { if (it.id == id) f(it) else it })
    }

    @Synchronized
    fun remove(ctx: Context, id: String) {
        load(ctx)
        save(flow.value.filter { it.id != id })
    }

    @Synchronized
    private fun load(ctx: Context) {
        if (loaded) return
        file = File(ctx.applicationContext.filesDir, "pobrane.json")
        flow.value = try {
            val a = JSONArray(file.readText())
            (0 until a.length()).map { Entry.of(a.getJSONObject(it)) }
                // przerwane przez zamknięcie aplikacji – do ponowienia
                .map { if (it.state == "running" || it.state == "queued") it.copy(state = "failed") else it }
        } catch (e: Exception) {
            emptyList()
        }
        loaded = true
    }

    private fun save(list: List<Entry>) {
        flow.value = list
        val a = JSONArray()
        list.forEach { a.put(it.json()) }
        val tmp = File(file.path + ".tmp")
        tmp.writeText(a.toString())
        tmp.renameTo(file)
    }
}
