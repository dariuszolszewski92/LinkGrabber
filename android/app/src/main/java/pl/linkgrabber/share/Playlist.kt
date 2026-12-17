package pl.linkgrabber.share

import android.content.Context
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

data class PlTrack(val url: String, val title: String, val duration: Int)
data class Pl(val title: String, val tracks: List<PlTrack>)

object Playlists {
    /**
     * Spis utworów playlisty (bez pobierania): yt-dlp --flat-playlist. Utwory przychodzą na bieżąco
     * (onTrack, z wątku w tle) – długa playlista albo kanał z tysiącami filmów wczytuje się minutami,
     * a użytkownik może wybierać od razu. Zwraca liczbę utworów.
     */
    suspend fun stream(ctx: Context, url: String, onTitle: (String) -> Unit, onTrack: (PlTrack) -> Unit): Int =
        withContext(Dispatchers.IO) {
            Ytdl.ensure(ctx.applicationContext)
            val req = YoutubeDLRequest(Links.playlistSource(url)).apply {
                addOption("--flat-playlist")
                addOption("--lazy-playlist")      // wypisuj utwory od razu, nie dopiero po wczytaniu całej playlisty
                addOption("--no-warnings")
                addOption("--print", "%(.{id,title,duration,url,webpage_url,ie_key,playlist_title})j")
            }
            var n = 0
            var titled = false
            YoutubeDL.getInstance().execute(req, "pl-" + url.hashCode()) { _, _, line ->
                val e = runCatching { JSONObject(line.trim()) }.getOrNull() ?: return@execute
                if (!titled) e.optString("playlist_title").takeIf { it.isNotEmpty() && it != "null" }
                    ?.let { titled = true; onTitle(it) }
                track(e)?.let { n++; onTrack(it) }
            }
            n
        }

    private fun track(e: JSONObject): PlTrack? {
        val id = e.optString("id")
        var u = e.optString("url").ifEmpty { e.optString("webpage_url") }
        if (!u.startsWith("http") && e.optString("ie_key") == "Youtube" && id.isNotEmpty())
            u = "https://www.youtube.com/watch?v=$id"
        if (!u.startsWith("http")) return null
        val title = e.optString("title").takeIf { it.isNotEmpty() && it != "null" } ?: u
        return PlTrack(u, title, e.optDouble("duration", 0.0).let { if (it.isNaN()) 0 else it.toInt() })
    }
}

/**
 * Pobieranie z wyborem: link do utworu → od razu jeden plik; link do playlisty → najpierw okno,
 * w którym użytkownik zaznacza, co pobrać (nic nie jest zaznaczone z góry – jak na komputerze).
 */
class PlaylistAsk {
    internal val queue = mutableStateListOf<Pair<String, String>>()   // (link playlisty, rodzaj)

    /** Zwraca liczbę pobrań zleconych od razu (linki do utworów); playlisty czekają na wybór w oknie. */
    fun start(ctx: Context, urls: List<String>, kind: String): Int {
        var n = 0
        for (u in urls) {
            if (kind != "link" && Links.isPlaylist(u)) queue += u to kind
            else { Jobs.download(ctx, u, kind); n++ }
        }
        return n
    }

    val waiting: Boolean get() = queue.isNotEmpty()
}

/** Okno wyboru dla kolejnej playlisty z kolejki; onPicked – ile utworów zlecono (0 = anulowano). */
@Composable
fun PlaylistAskHost(ask: PlaylistAsk, onPicked: (Int) -> Unit = {}) {
    val (url, kind) = ask.queue.firstOrNull() ?: return
    PlaylistPicker(url, kind) { n ->
        ask.queue.removeAt(0)
        onPicked(n)
    }
}

@Composable
private fun PlaylistPicker(url: String, kind: String, onDone: (Int) -> Unit) {
    val ctx = LocalContext.current
    var title by remember(url) { mutableStateOf("") }
    val tracks = remember(url) { mutableStateListOf<PlTrack>() }
    var loading by remember(url) { mutableStateOf(true) }
    var failed by remember(url) { mutableStateOf(false) }
    val picked = remember(url) { mutableStateListOf<Int>() }
    LaunchedEffect(url) {
        val main = android.os.Handler(android.os.Looper.getMainLooper())
        val r = runCatching {
            Playlists.stream(ctx, url, { t -> main.post { title = t } }, { t -> main.post { tracks += t } })
        }
        main.post {          // po wszystkich utworach z kolejki
            loading = false
            r.exceptionOrNull()?.let { android.util.Log.w("LinkGrabber", "playlist: $it") }
            failed = tracks.isEmpty()
        }
    }
    val p = if (tracks.isEmpty()) null else Pl(title, tracks)
    AlertDialog(
        onDismissRequest = { onDone(0) },
        title = {
            Text(
                p?.title?.ifEmpty { null } ?: stringResource(R.string.pl_default), maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        },
        text = {
            when {
                failed -> Message(stringResource(R.string.pl_failed), false)
                p == null -> Row(verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                    Text(stringResource(R.string.pl_loading), Modifier.padding(start = 12.dp))
                }
                else -> Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (loading) CircularProgressIndicator(Modifier.padding(end = 8.dp).size(16.dp), strokeWidth = 2.dp)
                        Text(
                            stringResource(if (loading) R.string.pl_selected_loading else R.string.pl_selected,
                                picked.size, p.tracks.size),
                            Modifier.weight(1f), fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        val all = picked.size == p.tracks.size
                        TextButton(onClick = {
                            picked.clear(); if (!all) picked.addAll(p.tracks.indices)
                        }) { Text(stringResource(if (all) R.string.pl_none else R.string.pl_all)) }
                    }
                    LazyColumn(Modifier.heightIn(max = 420.dp)) {
                        itemsIndexed(p.tracks) { i, t ->
                            val on = i in picked
                            Row(
                                Modifier.fillMaxWidth().clickable { if (on) picked.remove(i) else picked.add(i) }
                                    .padding(vertical = 2.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Checkbox(checked = on, onCheckedChange = { if (on) picked.remove(i) else picked.add(i) })
                                Text(
                                    "${i + 1}. ${t.title}", Modifier.weight(1f), maxLines = 2,
                                    overflow = TextOverflow.Ellipsis, fontSize = 14.sp,
                                )
                                if (t.duration > 0) Text(
                                    "%d:%02d".format(t.duration / 60, t.duration % 60), fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(start = 8.dp),
                                )
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            if (p != null && !failed) Button(
                onClick = {
                    val sel = picked.sorted().map { p.tracks[it] }
                    sel.forEach { Jobs.download(ctx, it.url, kind, it.title) }
                    onDone(sel.size)
                },
                enabled = picked.isNotEmpty(),
            ) { Text(stringResource(R.string.pl_download, picked.size)) }
        },
        dismissButton = {
            TextButton(onClick = { onDone(0) }) { Text(stringResource(if (failed) R.string.close else R.string.cancel)) }
        },
    )
}
