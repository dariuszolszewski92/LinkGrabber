package pl.linkgrabber.share

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.text.format.DateUtils
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Baza wspólna z programem na komputerze: linki, historia pobranych i obserwowane kanały. */
class DbActivity : LgActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { LgTheme { DbScreen() } }
    }
}

@Composable
private fun DbScreen() {
    val ctx = LocalContext.current
    val db = remember { Db.get(ctx) }
    val store = remember { Store(ctx) }
    val scope = rememberCoroutineScope()
    val version by db.version.collectAsState()
    var tab by remember { mutableIntStateOf(0) }
    var q by remember { mutableStateOf("") }
    var rows by remember { mutableStateOf(emptyList<Db.Rec>()) }
    var syncing by remember { mutableStateOf(false) }
    var syncNote by remember { mutableStateOf(store.lastDbSyncResult) }
    var lastSync by remember { mutableStateOf(store.lastDbSync) }
    val table = listOf("links", "history", "watch")[tab]

    fun sync() {
        if (syncing) return
        syncing = true
        scope.launch {
            withContext(Dispatchers.IO) { DbSync.run(ctx) }
            syncNote = store.lastDbSyncResult
            lastSync = store.lastDbSync
            syncing = false
        }
    }

    LaunchedEffect(Unit) { sync() }
    LaunchedEffect(table, version) {
        rows = withContext(Dispatchers.IO) { db.rows(table, if (table == "watch") "m DESC" else "date DESC, m DESC") }
    }
    val shown = remember(rows, q) {
        val s = q.trim().lowercase()
        if (s.isEmpty()) rows else rows.filter { r ->
            listOf("title", "url", "type", "date").any { r.v.optString(it).lowercase().contains(s) } || r.id.lowercase().contains(s)
        }
    }

    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxSize().safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
            Column(Modifier.widthIn(max = 620.dp).fillMaxWidth().padding(horizontal = 12.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth().padding(top = 12.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(stringResource(R.string.db_title), fontSize = 20.sp, color = MaterialTheme.colorScheme.onSurface)
                        val status = when {
                            syncing -> stringResource(R.string.db_syncing)
                            syncNote == "unsupported" -> stringResource(R.string.db_unsupported)
                            syncNote == "none" -> stringResource(R.string.db_no_target)
                            syncNote == "failed" && lastSync == 0L -> stringResource(R.string.db_failed)
                            lastSync > 0 && System.currentTimeMillis() - lastSync < 60_000 -> stringResource(R.string.db_synced_now)
                            lastSync > 0 -> stringResource(
                                R.string.db_synced,
                                DateUtils.getRelativeTimeSpanString(lastSync, System.currentTimeMillis(), DateUtils.MINUTE_IN_MILLIS).toString(),
                            )
                            else -> ""
                        }
                        if (status.isNotEmpty()) Text(
                            status, fontSize = 13.sp,
                            color = if (syncNote == "ok" || syncing) MaterialTheme.colorScheme.onSurfaceVariant else LocalTones.current.badFg,
                        )
                    }
                    TextButton(onClick = ::sync, enabled = !syncing) {
                        Text(stringResource(R.string.db_sync), color = MaterialTheme.colorScheme.onSurface)
                    }
                }
                PrimaryTabRow(
                    selectedTabIndex = tab, containerColor = MaterialTheme.colorScheme.background,
                    contentColor = MaterialTheme.colorScheme.onSurface,
                    indicator = {
                        TabRowDefaults.PrimaryIndicator(
                            Modifier.tabIndicatorOffset(tab, matchContentSize = true), color = MaterialTheme.colorScheme.onSurface,
                        )
                    },
                ) {
                    for ((i, res) in listOf(R.string.db_links, R.string.db_history, R.string.db_watch).withIndex()) {
                        Tab(selected = tab == i, onClick = { tab = i }, text = { Text(stringResource(res), maxLines = 1) })
                    }
                }
                OutlinedTextField(
                    value = q, onValueChange = { q = it }, singleLine = true,
                    placeholder = { Text(stringResource(R.string.db_search)) },
                    shape = RoundedCornerShape(11.dp), modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = MaterialTheme.colorScheme.onSurface,
                        unfocusedBorderColor = MaterialTheme.colorScheme.outline,
                    ),
                )
                Text(
                    if (q.isBlank()) "${rows.size}" else "${shown.size} / ${rows.size}",
                    fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(bottom = 4.dp),
                )
                if (shown.isEmpty()) {
                    Text(
                        stringResource(R.string.db_empty), fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(vertical = 24.dp),
                    )
                }
                LazyColumn(
                    Modifier.fillMaxWidth().weight(1f)
                        .background(MaterialTheme.colorScheme.surface, RoundedCornerShape(16.dp)),
                ) {
                    items(shown, key = { it.id }) { r ->
                        DbRow(r, table, onDelete = {
                            scope.launch(Dispatchers.IO) { db.delete(table, listOf(r.id)); Jobs.sync(ctx) }
                        })
                        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.35f))
                    }
                }
            }
        }
    }
}

@Composable
private fun DbRow(r: Db.Rec, table: String, onDelete: () -> Unit) {
    val ctx = LocalContext.current
    var menu by remember { mutableStateOf(false) }
    val v = r.v
    val url = if (table == "links") v.optString("url", r.id) else if (table == "watch") r.id else v.optString("url")
    val title = v.optString("title").ifEmpty { url }
    val sub = when (table) {
        "links" -> listOf(v.optString("type"), v.optString("date")).filter { it.isNotEmpty() }.joinToString(" · ")
        "history" -> listOf(
            stringResource(if (v.optString("kind") == "audio") R.string.to_phone_audio else R.string.to_phone_video),
            v.optString("date"),
            if (v.optBoolean("phone") || v.optString("phone") == "True") stringResource(R.string.db_on_phone) else "",
        ).filter { it.isNotEmpty() }.joinToString(" · ")
        else -> stringResource(if (v.optString("kind") == "audio") R.string.db_watch_audio else R.string.db_watch_video)
    }
    Box {
        Column(Modifier.fillMaxWidth().clickable { menu = true }.padding(horizontal = 14.dp, vertical = 11.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis, color = MaterialTheme.colorScheme.onSurface)
            if (sub.isNotEmpty()) Text(sub, fontSize = 13.sp, maxLines = 1, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
            if (url.startsWith("http")) {
                DropdownMenuItem(text = { Text(stringResource(R.string.db_open)) }, onClick = {
                    menu = false
                    runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
                })
                if (table != "watch") {
                    DropdownMenuItem(text = { Text(stringResource(R.string.db_dl_audio)) }, onClick = {
                        menu = false; Jobs.download(ctx, url, "audio")
                    })
                    DropdownMenuItem(text = { Text(stringResource(R.string.db_dl_video)) }, onClick = {
                        menu = false; Jobs.download(ctx, url, "video")
                    })
                }
            }
            DropdownMenuItem(
                text = { Text(stringResource(if (table == "watch") R.string.db_unwatch else R.string.remove)) },
                onClick = { menu = false; onDelete() },
            )
        }
    }
}
