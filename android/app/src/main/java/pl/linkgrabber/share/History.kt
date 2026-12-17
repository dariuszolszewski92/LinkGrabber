package pl.linkgrabber.share

import android.text.format.DateUtils
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.SearchBar
import androidx.compose.material3.SearchBarDefaults
import androidx.compose.material3.SwipeToDismissBox
import androidx.compose.material3.SwipeToDismissBoxValue
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberSwipeToDismissBoxState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Zapis do bazy po usunięciu / cofnięciu – niezależnie od tego, czy zakładka jest jeszcze otwarta. */
private val io = CoroutineScope(SupervisorJob() + Dispatchers.IO)

/** Rodzaj wpisu do filtrów: film, muzyka albo zwykła strona – tylko to, co baza faktycznie rozróżnia. */
private fun category(r: Db.Rec, url: String): String = when (r.table) {
    "links" -> if (r.v.optString("src") == "ytdlp" || Thumbs.youtube(url) != null) "video" else "page"
    else -> if (r.v.optString("kind") == "audio") "audio" else "video"
}

private fun urlOf(r: Db.Rec): String = when (r.table) {
    "links" -> r.v.optString("url", r.id)
    "watch" -> r.id
    else -> r.v.optString("url")
}

/**
 * Zakładka „Historia”: baza wspólna z programem na komputerze – linki, historia pobranych (także z telefonu)
 * i obserwowane kanały. Wyszukiwarka, filtry, przeciągnięcie w dół – synchronizacja, przesunięcie w bok – usunięcie.
 */
// SearchBar w wersji z „expanded”: tu tylko pole na liście (filtruje od razu), bez pełnoekranowych wyników,
// których wymaga nowsze API ze SearchBarState – stąd DEPRECATION.
@Suppress("DEPRECATION")
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryScreen(showUndo: (String, String, () -> Unit) -> Unit) {
    val ctx = LocalContext.current
    val db = remember { Db.get(ctx) }
    val store = remember { Store(ctx) }
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    val version by db.version.collectAsState()
    var tab by rememberSaveable { mutableStateOf(0) }
    var q by rememberSaveable { mutableStateOf("") }
    var cat by rememberSaveable { mutableStateOf("all") }
    var rows by remember { mutableStateOf(emptyList<Db.Rec>()) }
    var syncing by remember { mutableStateOf(false) }
    var syncNote by remember { mutableStateOf(store.lastDbSyncResult) }
    var lastSync by remember { mutableStateOf(store.lastDbSync) }
    val hasPc = remember { store.targets().isNotEmpty() }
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

    LaunchedEffect(Unit) { if (hasPc) sync() }
    LaunchedEffect(table, version) {
        rows = withContext(Dispatchers.IO) { db.rows(table, if (table == "watch") "m DESC" else "date DESC, m DESC") }
    }
    val shown = remember(rows, q, cat) {
        val s = q.trim().lowercase()
        rows.filter { r ->
            (cat == "all" || category(r, urlOf(r)) == cat) &&
                (s.isEmpty() || listOf("title", "url", "type", "date").any { r.v.optString(it).lowercase().contains(s) } ||
                    r.id.lowercase().contains(s))
        }
    }

    val sRemoved = stringResource(R.string.removed)
    val sUnwatched = stringResource(R.string.unwatched)
    val sUndo = stringResource(R.string.undo)
    val listState = rememberLazyListState()
    var restored by remember { mutableStateOf<String?>(null) }
    fun delete(r: Db.Rec) {
        io.launch { db.delete(r.table, listOf(r.id)); Jobs.sync(ctx) }
        showUndo(if (r.table == "watch") sUnwatched else sRemoved, sUndo) {
            restored = r.id
            io.launch { db.put(r.table, r.id, r.v); Jobs.sync(ctx) }
        }
    }
    // po „Cofnij” lista pokazuje przywrócony wiersz (bez tego mógłby wrócić nad widocznym fragmentem listy)
    LaunchedEffect(shown) {
        val id = restored ?: return@LaunchedEffect
        val i = shown.indexOfFirst { it.id == id }
        if (i < 0) return@LaunchedEffect
        restored = null
        if (i <= listState.firstVisibleItemIndex) listState.animateScrollToItem(i)
    }

    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        Column(Modifier.widthIn(max = 620.dp).fillMaxWidth()) {
            // tytuł i stan synchronizacji (odświeżanie: przeciągnięcie listy w dół)
            Column(Modifier.padding(start = 20.dp, end = 16.dp, top = 14.dp, bottom = 4.dp)) {
                Text(
                    stringResource(R.string.db_title), style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface,
                )
                val status = when {
                    syncing -> stringResource(R.string.db_syncing)
                    !hasPc || syncNote == "none" -> stringResource(R.string.db_no_target)
                    syncNote == "unsupported" -> stringResource(R.string.db_unsupported)
                    syncNote == "failed" && lastSync == 0L -> stringResource(R.string.db_failed)
                    lastSync > 0 && System.currentTimeMillis() - lastSync < 60_000 -> stringResource(R.string.db_synced_now)
                    lastSync > 0 -> stringResource(
                        R.string.db_synced,
                        DateUtils.getRelativeTimeSpanString(lastSync, System.currentTimeMillis(), DateUtils.MINUTE_IN_MILLIS).toString(),
                    )
                    else -> ""
                }
                val good = syncing || (hasPc && syncNote == "ok")
                if (status.isNotEmpty()) Text(
                    status, style = MaterialTheme.typography.bodyMedium,
                    color = if (good) MaterialTheme.colorScheme.onSurfaceVariant else LocalTones.current.badFg,
                )
                if (hasPc) Text(
                    stringResource(R.string.pull_hint), style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            PrimaryTabRow(selectedTabIndex = tab, containerColor = MaterialTheme.colorScheme.surface) {
                for ((i, res) in listOf(R.string.db_links, R.string.db_history, R.string.db_watch).withIndex()) {
                    Tab(
                        selected = tab == i, onClick = { tab = i }, text = { Text(stringResource(res), maxLines = 1) },
                        unselectedContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            SearchBar(
                inputField = {
                    SearchBarDefaults.InputField(
                        query = q, onQueryChange = { q = it }, onSearch = { focus.clearFocus() },
                        expanded = false, onExpandedChange = {},
                        placeholder = { Text(stringResource(R.string.db_search)) },
                        leadingIcon = { Icon(Icons.Filled.Search, null) },
                        trailingIcon = {
                            if (q.isNotEmpty()) IconButton(onClick = { q = "" }) {
                                Icon(Icons.Filled.Close, stringResource(R.string.clear))
                            }
                        },
                    )
                },
                expanded = false, onExpandedChange = {},
                windowInsets = WindowInsets(0),
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 6.dp),
            ) {}
            // filtry: wszystkie / film / muzyka / strony
            Row(
                Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                for ((k, res) in listOf(
                    "all" to R.string.filter_all, "video" to R.string.fmt_video,
                    "audio" to R.string.fmt_audio, "page" to R.string.filter_pages,
                )) {
                    FilterChip(
                        selected = cat == k, onClick = { cat = k },
                        label = { Text(stringResource(res)) },
                        leadingIcon = if (cat == k) {
                            { Icon(Icons.Filled.Check, null, Modifier.size(FilterChipDefaults.IconSize)) }
                        } else null,
                    )
                }
            }
            Text(
                if (q.isBlank() && cat == "all") "${rows.size}" else "${shown.size} / ${rows.size}",
                style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(start = 20.dp, bottom = 4.dp),
            )
            val list = @Composable {
                LazyColumn(
                    Modifier.fillMaxSize(), state = listState,
                    contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    if (shown.isEmpty()) item(key = "empty") {
                        Text(
                            stringResource(R.string.db_empty), style = MaterialTheme.typography.bodyLarge,
                            color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 24.dp, horizontal = 4.dp),
                        )
                    }
                    items(shown, key = { table + "\u0000" + it.id }) { r ->
                        // nowy stan przesunięcia po każdej zmianie wiersza: po „Cofnij” wiersz wraca z tym samym kluczem,
                        // a znikająca jeszcze (animateItem) kompozycja miałaby stan „usunięty” i usunęłaby go ponownie
                        key(r.m) { DbRow(r, onDelete = { delete(r) }, modifier = Modifier.animateItem()) }
                    }
                }
            }
            if (hasPc) PullToRefreshBox(isRefreshing = syncing, onRefresh = ::sync, modifier = Modifier.fillMaxSize()) { list() }
            else list()
        }
    }
}

/** Wiersz bazy: miniatura albo ikona rodzaju, tytuł, szczegóły. Dotknięcie otwiera link, przesunięcie w lewo usuwa. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DbRow(r: Db.Rec, onDelete: () -> Unit, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    var menu by remember { mutableStateOf(false) }
    val v = r.v
    val table = r.table
    val url = urlOf(r)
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
    val icon = if (table == "watch") LgIcons.Feed else kindIcon(category(r, url))
    val thumb = if (table == "watch") null
        else rememberThumb(v.optString("thumb").takeIf { it.isNotEmpty() }?.let { Thumbs.small(it) }, Thumbs.youtube(url))

    val state = rememberSwipeToDismissBoxState()
    val shape = RoundedCornerShape(16.dp)
    SwipeToDismissBox(
        state = state,
        enableDismissFromStartToEnd = false,
        onDismiss = { onDelete() },
        modifier = modifier.clip(shape),
        backgroundContent = {
            val active = state.dismissDirection == SwipeToDismissBoxValue.EndToStart
            Row(
                Modifier.fillMaxSize().background(if (active) MaterialTheme.colorScheme.errorContainer else Color.Transparent)
                    .padding(horizontal = 20.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.End,
            ) {
                if (active) {
                    Text(
                        stringResource(if (table == "watch") R.string.db_unwatch else R.string.remove),
                        style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onErrorContainer,
                    )
                    Spacer(Modifier.width(8.dp))
                    Icon(Icons.Filled.Delete, null, tint = MaterialTheme.colorScheme.onErrorContainer)
                }
            }
        },
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainer)
                .clickable { if (url.startsWith("http")) Web.open(ctx, url) else menu = true }
                .padding(start = 12.dp, top = 10.dp, bottom = 10.dp, end = 2.dp),
        ) {
            Leading(icon, thumb)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    title, style = MaterialTheme.typography.bodyLarge, maxLines = 2, overflow = TextOverflow.Ellipsis,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                if (sub.isNotEmpty()) Text(
                    sub, style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Box {
                IconButton(onClick = { menu = true }) {
                    Icon(Icons.Filled.MoreVert, stringResource(R.string.more), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    if (url.startsWith("http")) {
                        DropdownMenuItem(text = { Text(stringResource(R.string.db_open)) }, onClick = {
                            menu = false; Web.open(ctx, url)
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
    }
}
