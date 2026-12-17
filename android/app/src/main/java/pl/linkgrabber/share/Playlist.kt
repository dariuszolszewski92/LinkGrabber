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
    /** Spis utworów playlisty (bez pobierania): yt-dlp --flat-playlist. */
    suspend fun load(ctx: Context, url: String): Pl = withContext(Dispatchers.IO) {
        Ytdl.ensure(ctx.applicationContext)
        val req = YoutubeDLRequest(Links.playlistSource(url)).apply {
            addOption("--flat-playlist")
            addOption("-J")
            addOption("--no-warnings")
        }
        val o = JSONObject(YoutubeDL.getInstance().execute(req).out)
        val arr = o.optJSONArray("entries")
        val tracks = ArrayList<PlTrack>()
        if (arr != null) for (i in 0 until arr.length()) {
            val e = arr.optJSONObject(i) ?: continue
            val id = e.optString("id")
            var u = e.optString("url").ifEmpty { e.optString("webpage_url") }
            if (!u.startsWith("http") && e.optString("ie_key") == "Youtube" && id.isNotEmpty())
                u = "https://www.youtube.com/watch?v=$id"
            if (!u.startsWith("http")) continue
            tracks += PlTrack(u, e.optString("title").ifEmpty { u }, e.optDouble("duration", 0.0).toInt())
        }
        Pl(o.optString("title"), tracks)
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
    var pl by remember(url) { mutableStateOf<Pl?>(null) }
    var failed by remember(url) { mutableStateOf(false) }
    val picked = remember(url) { mutableStateListOf<Int>() }
    LaunchedEffect(url) {
        runCatching { Playlists.load(ctx, url) }
            .onSuccess { pl = it; failed = it.tracks.isEmpty() }
            .onFailure { android.util.Log.w("LinkGrabber", "playlist: $it"); failed = true }
    }
    val p = pl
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
                        Text(
                            stringResource(R.string.pl_selected, picked.size, p.tracks.size),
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
                    sel.forEach { Jobs.download(ctx, it.url, kind) }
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
