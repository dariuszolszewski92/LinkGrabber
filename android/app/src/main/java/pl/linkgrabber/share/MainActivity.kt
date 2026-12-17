package pl.linkgrabber.share

import android.content.ActivityNotFoundException
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.text.format.DateUtils
import android.text.format.Formatter
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.ImageShader
import androidx.compose.ui.graphics.ShaderBrush
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.imageResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Zakładki dolnego paska: Pobierz, Historia (linki i historia z komputera), Ustawienia. */
const val TAB_DOWNLOAD = 0
const val TAB_HISTORY = 1
const val TAB_SETTINGS = 2

/** Ekran główny: ekran startowy, potem zakładki z dolnym paskiem nawigacji. */
class MainActivity : LgActivity() {
    private val clip = mutableStateOf<String?>(null)
    private val resumed = mutableStateOf(0)       // powrót do aplikacji – odśwież połączenie z komputerem

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val store = Store(this)
        Notes.channels(this)
        Jobs.sync(this)           // jeśli połączono z komputerem – zaległe linki i pliki
        val cold = savedInstanceState == null
        val startTab = intent.getIntExtra(EXTRA_TAB, TAB_DOWNLOAD)
        setContent {
            LgTheme {
                var splash by rememberSaveable { mutableStateOf(cold && startTab == TAB_DOWNLOAD) }
                Crossfade(splash, label = "splash") { s ->
                    if (s) Splash { splash = false }
                    else AppShell(store, clip.value, resumed.value, startTab, onLang = ::changeLang)
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        resumed.value++
        ClipService.update(this)
    }

    /** Schowek można czytać dopiero, gdy okno ma fokus (Android 10+). */
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) clip.value = readClip(this)?.let { Links.extract(it).firstOrNull() }
    }

    /** Nowy język: zapis i ponowne otwarcie aplikacji (od razu na zakładce Ustawienia). */
    private fun changeLang(l: String) {
        if (l == Look.lang(this)) return
        Look.setLang(this, l)
        startActivity(
            Intent(this, MainActivity::class.java).putExtra(EXTRA_TAB, TAB_SETTINGS)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
        )
        finish()
    }

    companion object {
        const val EXTRA_TAB = "tab"
    }
}

/** Szkielet aplikacji: treść zakładki, dolny pasek nawigacji i komunikaty z „Cofnij”. */
@Composable
private fun AppShell(store: Store, clipUrl: String?, resumed: Int, startTab: Int, onLang: (String) -> Unit) {
    var tab by rememberSaveable { mutableIntStateOf(startTab) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    BackHandler(enabled = tab != TAB_DOWNLOAD) { tab = TAB_DOWNLOAD }

    // komunikat z przyciskiem „Cofnij” (np. po usunięciu przesunięciem); żyje dłużej niż zakładka
    val showUndo: (String, String, () -> Unit) -> Unit = { msg, action, undo ->
        scope.launch {
            snackbar.currentSnackbarData?.dismiss()
            val r = snackbar.showSnackbar(msg, actionLabel = action, duration = SnackbarDuration.Short)
            if (r == SnackbarResult.ActionPerformed) undo()
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.surface,
        snackbarHost = { SnackbarHost(snackbar) },
        bottomBar = {
            NavigationBar {
                val items = listOf(
                    Triple(TAB_DOWNLOAD, LgIcons.Download, R.string.download),
                    Triple(TAB_HISTORY, LgIcons.History, R.string.nav_history),
                    Triple(TAB_SETTINGS, Icons.Filled.Settings, R.string.settings),
                )
                for ((i, icon, label) in items) {
                    NavigationBarItem(
                        selected = tab == i,
                        onClick = { tab = i; snackbar.currentSnackbarData?.dismiss() },
                        icon = { Icon(icon, null) },
                        label = { Text(stringResource(label), maxLines = 1) },
                    )
                }
            }
        },
    ) { inner ->
        Box(Modifier.fillMaxSize().padding(inner).consumeWindowInsets(inner)) {
            when (tab) {
                TAB_DOWNLOAD -> Home(store, clipUrl, resumed)
                TAB_HISTORY -> HistoryScreen(showUndo)
                else -> SettingsScreen(store, onLang = onLang, openHistory = { tab = TAB_HISTORY })
            }
        }
    }
}

fun readClip(ctx: Context): String? = try {
    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    cm.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(ctx)?.toString()
} catch (e: Exception) { null }

/** Tło jak w programie na PC: witraż wtopiony w kolor tła (w ciemnym motywie przyciemniony). */
fun Modifier.witraz(img: ImageBitmap, base: Color, tileDp: Float = 300f): Modifier = drawBehind {
    val dark = base.luminance() < 0.4f
    drawRect(base)
    val shader = ImageShader(img, TileMode.Repeated, TileMode.Repeated)
    val k = tileDp * density / img.width
    shader.setLocalMatrix(android.graphics.Matrix().apply { setScale(k, k) })
    drawRect(
        ShaderBrush(shader), alpha = if (dark) 0.30f else 0.42f,
        colorFilter = if (dark) ColorFilter.tint(Color(120, 92, 70), BlendMode.Modulate) else null,
    )
}

/** Ekran startowy telefonu: witraż jak w programie na PC, logo, nazwa, podpis w języku aplikacji i pasek ładowania. */
@Composable
private fun Splash(done: () -> Unit) {
    val a = remember { Animatable(0f) }
    val p = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        launch { a.animateTo(1f, tween(500, easing = FastOutSlowInEasing)) }
        delay(150)
        p.animateTo(1f, tween(1300, easing = LinearEasing))
        delay(250)
        done()
    }
    val dark = MaterialTheme.colorScheme.background.luminance() < 0.4f
    val bg = ImageBitmap.imageResource(R.drawable.witraz)
    val cardBg = if (dark) Color(0xE6181818) else Color(0xEBFFF8EF)
    val ink = if (dark) Color(0xFFEDEDED) else Color(0xFF4A2C1A)
    val sub = if (dark) Color(0xFFB4B4B4) else Color(0xFF7A5A44)
    Box(Modifier.fillMaxSize().witraz(bg, if (dark) Color(0xFF0C0C0C) else Color(0xFFF4E6D4)), contentAlignment = Alignment.Center) {
        Column(
            Modifier.padding(horizontal = 28.dp).widthIn(max = 420.dp).fillMaxWidth()
                .scale(0.94f + 0.06f * a.value).alpha(a.value)
                .background(cardBg, RoundedCornerShape(32.dp))
                .padding(horizontal = 28.dp, vertical = 36.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Image(painterResource(R.drawable.logo), null, Modifier.size(132.dp))
            Spacer(Modifier.height(18.dp))
            Text(
                stringResource(R.string.app_name), fontSize = 36.sp, fontWeight = FontWeight.ExtraBold,
                style = androidx.compose.ui.text.TextStyle(
                    brush = androidx.compose.ui.graphics.Brush.verticalGradient(listOf(Color(0xFFF6B23C), Color(0xFFD9541E)))
                ),
            )
            Spacer(Modifier.height(6.dp))
            Text(stringResource(R.string.splash_tagline), fontSize = 16.sp, color = sub, textAlign = TextAlign.Center)
            Spacer(Modifier.height(30.dp))
            Canvas(Modifier.fillMaxWidth().height(22.dp)) { segments(this, p.value, dark) }
            Spacer(Modifier.height(14.dp))
            Text(
                stringResource(R.string.version) + " " + BuildConfigInfo.version(LocalContext.current),
                fontSize = 13.sp, color = sub,
            )
        }
        Text(
            stringResource(R.string.copyright), fontSize = 12.sp, color = ink,
            modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 18.dp).alpha(a.value),
        )
    }
}

/** Pasek z odcinków jak na PC (pomarańczowe → złote, z połyskiem) w zaokrąglonym rowku. */
private fun segments(d: androidx.compose.ui.graphics.drawscope.DrawScope, frac: Float, dark: Boolean) = with(d) {
    val h = size.height
    drawRoundRect(if (dark) Color(0x33FFFFFF) else Color(0x22804020), Offset.Zero, size, CornerRadius(h / 2))
    val pad = h * 0.22f
    val x0 = pad * 1.6f; val x1 = size.width - pad * 1.6f
    val y0 = pad; val segH = h - 2 * pad
    val seg = segH * 0.62f; val gap = segH * 0.2f
    val n = ((x1 - x0 + gap) / (seg + gap)).toInt()
    val filled = (n * frac + 1e-4f).toInt()
    for (i in 0 until filled) {
        val t = i / maxOf(1f, n - 1f)
        val c1 = lerp(Color(232, 92, 32), Color(250, 196, 64), t)
        val c2 = lerp(Color(255, 170, 110), Color(255, 236, 160), t)
        val x = x0 + i * (seg + gap)
        drawRoundRect(c1, Offset(x, y0), Size(seg, segH), CornerRadius(seg * 0.18f))
        drawRect(c2, Offset(x + seg * 0.15f, y0 + segH * 0.12f), Size(seg * 0.7f, segH * 0.32f))
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Home(store: Store, clipUrl: String?, resumed: Int) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val keyboard = LocalSoftwareKeyboardController.current
    val focus = LocalFocusManager.current
    var text by rememberSaveable { mutableStateOf("") }
    var kind by remember { mutableStateOf(store.kind) }
    var busy by remember { mutableStateOf(false) }
    var note by remember { mutableStateOf<Pair<String, Boolean>?>(null) }
    var pcMenu by remember { mutableStateOf(false) }
    // aplikacja działa sama; komputer (kod QR w Ustawieniach) to dodatek
    val hasPc = remember(resumed) { store.targets().isNotEmpty() }
    val hasLocal = remember(resumed) { store.target(Kind.LOCAL) != null }
    val entries by Library.entries(ctx).collectAsState()
    val askFiles = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { }
    LaunchedEffect(Unit) {
        if (!store.askedFiles && !Perms.has(ctx, *Perms.FILES)) { store.askedFiles = true; askFiles.launch(Perms.FILES) }
    }

    // link skopiowany w innej aplikacji – od razu w polu (raz; po pobraniu nie wraca)
    LaunchedEffect(clipUrl) {
        if (clipUrl != null && text.isBlank() && clipUrl != store.lastUrl) { text = clipUrl; note = null }
    }

    val sNoLink = stringResource(R.string.res_bad)
    val sSentDl = stringResource(R.string.res_ok)
    val sSentSave = stringResource(R.string.res_saved)
    val sFailed = stringResource(R.string.res_failed)
    val sGone = stringResource(R.string.res_gone)

    fun urls(): List<String>? {
        keyboard?.hide(); focus.clearFocus()
        return Links.extract(text).ifEmpty { note = sNoLink to false; null }
    }

    // synchronizacja z komputerem: przeciągnięcie listy w dół; wynik pod polem linku
    var syncId by remember { mutableStateOf<java.util.UUID?>(null) }
    val sOk = stringResource(R.string.sync_ok)
    val sFail = stringResource(R.string.sync_fail)
    val sOld = stringResource(R.string.sync_old)
    val info by remember(syncId) {
        syncId?.let { androidx.work.WorkManager.getInstance(ctx).getWorkInfoByIdFlow(it) } ?: kotlinx.coroutines.flow.flowOf(null)
    }.collectAsState(initial = null)
    val syncing = syncId != null && info?.state?.isFinished != true
    LaunchedEffect(info?.state) {
        val wi = info ?: return@LaunchedEffect
        if (wi.state.isFinished) {
            note = when (wi.outputData.getString("res")) {
                "ok" -> sOk to true
                "unsupported" -> sOld to false
                else -> sFail to false
            }
            syncId = null
        }
    }
    fun quickSync() { note = null; syncId = Jobs.syncNow(ctx, poke = true); ClipService.update(ctx) }

    fun done(u: List<String>) { store.lastUrl = u.first(); text = "" }

    // link do playlisty: najpierw okno z wyborem utworów; link do utworu – od razu jeden plik
    val ask = remember { PlaylistAsk() }
    PlaylistAskHost(ask)

    fun download() {
        val u = urls() ?: return
        ask.start(ctx, u, kind)
        done(u)
        note = null
    }

    fun toPc(a: Action) {
        val u = urls() ?: return
        busy = true; note = null
        scope.launch {
            val r = Sender.send(store.targets(), u, a, if (a == Action.DL && kind != "link") kind else null)
            busy = false
            note = when {
                r.isSuccess() -> (if (a == Action.DL) sSentDl else sSentSave) to true
                r == SendResult.Gone -> sGone to false
                else -> sFailed to false
            }
            if (r.isSuccess()) done(u)
        }
    }

    val wide = Modifier.widthIn(max = 600.dp).fillMaxWidth()
    val list = @Composable {
        LazyColumn(
            Modifier.fillMaxSize(),
            horizontalAlignment = Alignment.CenterHorizontally,
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            // logo i nazwa (bez przycisków – nawigacja jest na dole)
            item(key = "head") {
                Row(verticalAlignment = Alignment.CenterVertically, modifier = wide.padding(start = 4.dp, top = 14.dp, bottom = 4.dp)) {
                    Image(painterResource(R.drawable.logo), null, Modifier.size(34.dp))
                    Spacer(Modifier.width(10.dp))
                    Text(
                        stringResource(R.string.app_name), style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }

            // --- nowe pobieranie
            item(key = "new") {
                Surface(color = MaterialTheme.colorScheme.surfaceContainerHigh, shape = RoundedCornerShape(24.dp), modifier = wide) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(
                            stringResource(R.string.new_title), style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        OutlinedTextField(
                            value = text, onValueChange = { text = it; note = null },
                            placeholder = { Text(stringResource(R.string.home_hint)) },
                            leadingIcon = { Icon(LgIcons.Link, null) },
                            singleLine = true, shape = RoundedCornerShape(16.dp), modifier = Modifier.fillMaxWidth(),
                            trailingIcon = {
                                if (text.isEmpty()) {
                                    TextButton(
                                        onClick = { readClip(ctx)?.takeIf { it.isNotBlank() }?.let { text = it.trim(); note = null } },
                                        contentPadding = PaddingValues(horizontal = 12.dp),
                                    ) {
                                        Icon(LgIcons.Paste, null, Modifier.size(18.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text(stringResource(R.string.paste_short))
                                    }
                                } else {
                                    IconButton(onClick = { text = ""; note = null }) {
                                        Icon(Icons.Filled.Close, stringResource(R.string.clear))
                                    }
                                }
                            },
                        )
                        KindChoice(kind) { kind = it; store.kind = it }
                        Button(
                            onClick = ::download, enabled = !busy,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 54.dp),
                        ) {
                            Icon(if (kind == "link") LgIcons.Link else LgIcons.Download, null, Modifier.size(20.dp))
                            Spacer(Modifier.width(8.dp))
                            Text(
                                stringResource(if (kind == "link") R.string.save_link else R.string.download),
                                fontSize = 17.sp, fontWeight = FontWeight.SemiBold,
                            )
                        }

                        if (hasPc) {
                            Box(Modifier.fillMaxWidth()) {
                                TextButton(
                                    onClick = { pcMenu = true }, enabled = !busy,
                                    modifier = Modifier.align(Alignment.Center),
                                ) {
                                    Text(stringResource(if (busy) R.string.sending else R.string.to_pc), fontSize = 15.sp)
                                }
                                DropdownMenu(expanded = pcMenu, onDismissRequest = { pcMenu = false }) {
                                    DropdownMenuItem(
                                        text = { Text(stringResource(R.string.dl_pc)) },
                                        onClick = { pcMenu = false; toPc(Action.DL) },
                                    )
                                    DropdownMenuItem(
                                        text = { Text(stringResource(R.string.save_only)) },
                                        onClick = { pcMenu = false; toPc(Action.SAVE) },
                                    )
                                }
                            }
                        }
                        note?.let { (t, g) -> Message(t, g) }
                    }
                }
            }

            // --- zapisane
            item(key = "saved") {
                Column(wide.padding(start = 4.dp, top = 12.dp, bottom = 2.dp)) {
                    Text(
                        stringResource(R.string.downloads) + if (entries.isNotEmpty()) "  ·  ${entries.size}" else "",
                        style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface,
                    )
                    if (hasPc) Text(
                        stringResource(R.string.pull_sync), style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            if (entries.isEmpty()) item(key = "empty") { EmptyState(wide) }
            else items(entries.take(200), key = { it.id }) { e ->
                EntryCard(e, store.syncFiles && hasLocal, wide.animateItem())
            }
        }
    }

    if (hasPc) PullToRefreshBox(isRefreshing = syncing, onRefresh = ::quickSync, modifier = Modifier.fillMaxSize()) { list() }
    else list()
}

@Composable
private fun EmptyState(modifier: Modifier) {
    Column(
        modifier.background(MaterialTheme.colorScheme.surfaceContainer, RoundedCornerShape(20.dp))
            .padding(vertical = 28.dp, horizontal = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text(
            stringResource(R.string.empty_title), style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.onSurface, textAlign = TextAlign.Center,
        )
        Text(
            stringResource(R.string.empty_text), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

fun kindIcon(kind: String): ImageVector = when (kind) {
    "audio" -> LgIcons.MusicNote
    "link", "page" -> LgIcons.Article
    else -> LgIcons.Movie
}

/** Wybór: Muzyka | Film | Link (zapamiętany). */
@Composable
fun KindChoice(kind: String, onChange: (String) -> Unit) {
    val opts = listOf("audio" to R.string.fmt_audio, "video" to R.string.fmt_video, "link" to R.string.fmt_link)
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        opts.forEachIndexed { i, (k, label) ->
            SegmentedButton(
                selected = kind == k, onClick = { onChange(k) },
                shape = SegmentedButtonDefaults.itemShape(i, opts.size),
                icon = { Icon(if (k == "link") LgIcons.Link else kindIcon(k), null, Modifier.size(18.dp)) },
                label = {
                    Text(
                        stringResource(label), maxLines = 1,
                        autoSize = TextAutoSize.StepBased(minFontSize = 10.sp, maxFontSize = 14.sp),
                    )
                },
            )
        }
    }
}

/**
 * Po lewej na listach: miniatura (gdy jest) z małą ikoną rodzaju w rogu,
 * a bez miniatury – zaokrąglony kontener w kolorze przewodnim z ikoną rodzaju.
 */
@Composable
fun Leading(icon: ImageVector, thumb: ImageBitmap?, modifier: Modifier = Modifier) {
    Box(modifier.size(width = 64.dp, height = 48.dp).clip(RoundedCornerShape(12.dp))) {
        if (thumb != null) {
            Image(thumb, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            Box(
                Modifier.align(Alignment.BottomEnd).padding(3.dp).size(18.dp)
                    .background(Color.Black.copy(alpha = 0.6f), CircleShape),
                contentAlignment = Alignment.Center,
            ) { Icon(icon, null, Modifier.size(12.dp), tint = Color.White) }
        } else {
            Box(
                Modifier.fillMaxSize().background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center,
            ) { Icon(icon, null, Modifier.size(24.dp), tint = MaterialTheme.colorScheme.onPrimaryContainer) }
        }
    }
}

private fun openFile(ctx: Context, e: Entry) {
    val uri = Uri.parse(e.uri)
    val type = try { ctx.contentResolver.getType(uri) } catch (x: Exception) { null }
        ?: if (e.kind == "audio") "audio/*" else "video/*"
    try {
        ctx.startActivity(
            Intent(Intent.ACTION_VIEW).setDataAndType(uri, type)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        )
    } catch (x: ActivityNotFoundException) {
        Toast.makeText(ctx, R.string.no_player, Toast.LENGTH_LONG).show()
    } catch (x: SecurityException) {
        Toast.makeText(ctx, R.string.file_missing, Toast.LENGTH_LONG).show()
    }
}

private fun shareFile(ctx: Context, e: Entry) {
    val uri = Uri.parse(e.uri)
    val type = try { ctx.contentResolver.getType(uri) } catch (x: Exception) { null }
        ?: if (e.kind == "audio") "audio/*" else "video/*"
    val send = Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, uri)
        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    ctx.startActivity(Intent.createChooser(send, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

/** Pozycja pobrania: miniatura albo ikona, tytuł, postęp albo szczegóły; dotknięcie otwiera plik. */
@Composable
private fun EntryCard(e: Entry, sync: Boolean, modifier: Modifier) {
    val ctx = LocalContext.current
    val tones = LocalTones.current
    var menu by remember { mutableStateOf(false) }
    val isLink = e.kind == "link"
    val ready = e.state == "done" && e.uri.isNotEmpty()
    val thumb = if (isLink) null else rememberThumb(if (ready) e.uri else null, Thumbs.youtube(e.url, e.key))
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = modifier.clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surfaceContainer)
            .clickable(enabled = ready || isLink) { if (isLink) Web.open(ctx, e.url) else openFile(ctx, e) }
            .padding(start = 12.dp, top = 12.dp, bottom = 12.dp, end = 2.dp),
    ) {
        Leading(kindIcon(e.kind), thumb)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(
                e.title.ifEmpty { shortLink(e.url) }, style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium, maxLines = 2,
                overflow = TextOverflow.Ellipsis, color = MaterialTheme.colorScheme.onSurface,
            )
            val kindName = stringResource(when (e.kind) { "audio" -> R.string.fmt_audio; "link" -> R.string.fmt_link; else -> R.string.fmt_video })
            when (e.state) {
                "queued", "running" -> {
                    val label = when {
                        e.state == "queued" -> stringResource(R.string.st_queued)
                        e.pct <= 0 -> stringResource(R.string.st_preparing)
                        e.pct >= 100 -> stringResource(R.string.st_finishing)
                        else -> stringResource(R.string.st_running, e.pct)
                    }
                    Text(label, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    if (e.state == "running" && e.pct in 1..99) {
                        LinearProgressIndicator(progress = { e.pct / 100f }, modifier = Modifier.fillMaxWidth().padding(end = 10.dp))
                    } else {
                        LinearProgressIndicator(Modifier.fillMaxWidth().padding(end = 10.dp))
                    }
                }
                "failed" -> {
                    Text(
                        stringResource(R.string.st_failed) + if (e.error.isNotEmpty()) " – " + e.error else "",
                        fontSize = 13.sp, color = tones.badFg, maxLines = 3,
                    )
                    TextButton(onClick = { Jobs.retry(ctx, e) }, contentPadding = PaddingValues(0.dp)) {
                        Text(stringResource(R.string.retry), fontWeight = FontWeight.SemiBold)
                    }
                }
                else -> {
                    val parts = mutableListOf(kindName)
                    if (isLink) parts += Uri.parse(e.url).host?.removePrefix("www.") ?: ""
                    if (e.size > 0) parts += Formatter.formatShortFileSize(ctx, e.size)
                    val now = System.currentTimeMillis()
                    parts += if (now - e.time < 60_000) stringResource(R.string.just_now)
                             else DateUtils.getRelativeTimeSpanString(e.time, now, DateUtils.MINUTE_IN_MILLIS).toString()
                    if (isLink) { if (e.linkSent) parts += stringResource(R.string.st_synced) }
                    else if (e.synced) parts += stringResource(R.string.st_synced)
                    else if (sync) parts += stringResource(R.string.st_waiting)
                    Text(parts.joinToString(" · "), fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Box {
            IconButton(onClick = { menu = true }) {
                Icon(Icons.Filled.MoreVert, stringResource(R.string.more), tint = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                if (ready) {
                    DropdownMenuItem(text = { Text(stringResource(R.string.open)) }, onClick = { menu = false; openFile(ctx, e) })
                    DropdownMenuItem(text = { Text(stringResource(R.string.share)) }, onClick = { menu = false; shareFile(ctx, e) })
                }
                DropdownMenuItem(text = { Text(stringResource(R.string.open_page)) }, onClick = { menu = false; Web.open(ctx, e.url) })
                if (isLink) {
                    DropdownMenuItem(text = { Text(stringResource(R.string.share_link)) }, onClick = { menu = false; Web.shareLink(ctx, e.url) })
                    DropdownMenuItem(text = { Text(stringResource(R.string.dl_as_audio)) }, onClick = { menu = false; Jobs.download(ctx, e.url, "audio") })
                    DropdownMenuItem(text = { Text(stringResource(R.string.dl_as_video)) }, onClick = { menu = false; Jobs.download(ctx, e.url, "video") })
                }
                if (e.state == "queued" || e.state == "running") {
                    DropdownMenuItem(text = { Text(stringResource(R.string.cancel)) }, onClick = { menu = false; Jobs.cancel(ctx, e) })
                } else {
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.remove_item)) },
                        onClick = { menu = false; Library.remove(ctx, e.id) },
                    )
                }
            }
        }
    }
}

/** Zanim znany jest tytuł: sam adres strony, bez „https://www.” i parametrów. */
private fun shortLink(u: String): String =
    u.removePrefix("https://").removePrefix("http://").removePrefix("www.").removePrefix("m.").substringBefore('?').take(60)

@Composable
fun Hint(text: String) {
    Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
