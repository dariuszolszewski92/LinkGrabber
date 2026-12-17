package pl.linkgrabber.share

import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.compose.animation.AnimatedVisibility
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import kotlinx.coroutines.launch

/** Skaner QR z usług Google Play (aparat). */
private fun scanQr(ctx: android.content.Context, done: (String?, String?) -> Unit) {
    val opts = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
    GmsBarcodeScanning.getClient(ctx, opts).startScan()
        .addOnSuccessListener { done(it.rawValue, null) }
        .addOnCanceledListener { done(null, null) }
        .addOnFailureListener { done(null, it.localizedMessage ?: it.toString()) }
}

private data class Note(val res: Int, val good: Boolean)

/** Zakładka „Ustawienia”: wygląd i język, połączenie z komputerem (opcjonalne), informacje o aplikacji. */
@Composable
fun SettingsScreen(store: Store, onLang: (String) -> Unit, openHistory: () -> Unit) {
    val ctx = LocalContext.current
    val scan: ((String?, String?) -> Unit) -> Unit = { scanQr(ctx, it) }
    var pcInfo by rememberSaveable { mutableStateOf(false) }
    var clipInfo by rememberSaveable { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    var local by remember { mutableStateOf(store.target(Kind.LOCAL)) }
    var relay by remember { mutableStateOf(store.target(Kind.RELAY)) }
    var connNote by remember { mutableStateOf<Note?>(null) }
    val checks = remember { mutableStateMapOf<Kind, Boolean?>() }   // brak klucza = nie sprawdzano
    var checking by remember { mutableStateOf(false) }
    var sync by remember { mutableStateOf(store.syncFiles) }
    var clip by remember { mutableStateOf(store.clipShare) }
    val lang = remember { Look.lang(ctx) }

    fun onScanned(raw: String?, err: String?) {
        if (err != null) { connNote = Note(R.string.scan_failed, false); return }
        if (raw == null) return
        connNote = when (val r = Links.parseQr(raw)) {
            is ScanResult.Ok -> {
                store.save(r.target)
                if (r.target.kind == Kind.LOCAL) local = r.target else relay = r.target
                checks.remove(r.target.kind)
                ClipService.update(ctx)
                Note(R.string.scan_saved, true)
            }
            else -> Note(R.string.scan_bad, false)
        }
    }

    // aparat do kodu QR: najpierw zgoda (skaner ruszy także bez niej – ma własne okno aparatu)
    val askCamera = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { scan(::onScanned) }
    fun startScan() { if (Perms.has(ctx, Perms.CAMERA)) scan(::onScanned) else askCamera.launch(Perms.CAMERA) }

    // stan uprawnień – odświeżany po powrocie z ustawień systemu
    var permTick by remember { mutableStateOf(0) }
    val life = LocalLifecycleOwner.current
    androidx.compose.runtime.DisposableEffect(life) {
        val o = androidx.lifecycle.LifecycleEventObserver { _, ev -> if (ev == androidx.lifecycle.Lifecycle.Event.ON_RESUME) permTick++ }
        life.lifecycle.addObserver(o)
        onDispose { life.lifecycle.removeObserver(o) }
    }
    val camOk = remember(permTick) { Perms.has(ctx, Perms.CAMERA) }
    val filesOk = remember(permTick) { Perms.has(ctx, *Perms.FILES) }
    val askPerm = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { r ->
        permTick++
        if (r.values.any { !it }) Perms.openAppSettings(ctx)      // odmówiono wcześniej – zgoda w ustawieniach systemu
    }


    // przewijana kolumna; dolny pasek nawigacji i paski systemowe są już odjęte w szkielecie aplikacji
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.widthIn(max = 600.dp).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Text(
                    stringResource(R.string.settings), style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.padding(start = 4.dp),
                )
                // --- wygląd
                Section(stringResource(R.string.sec_look)) {
                    Label(stringResource(R.string.theme))
                    Choice(
                        listOf("system" to R.string.opt_system, "light" to R.string.theme_light, "dark" to R.string.theme_dark),
                        Look.theme.value,
                    ) { Look.setTheme(ctx, it) }
                    Label(stringResource(R.string.language))
                    Choice(
                        listOf("" to R.string.opt_system, "pl" to R.string.lang_pl, "en" to R.string.lang_en), lang,
                    ) { onLang(it) }
                }

                // --- komputer (opcjonalnie)
                Section(stringResource(R.string.sec_pc), info = pcInfo, onInfo = { pcInfo = !pcInfo }) {
                    AnimatedVisibility(pcInfo) { Hint(stringResource(R.string.pc_help)) }
                    TargetRow(stringResource(R.string.local), local, checks, Kind.LOCAL) {
                        store.remove(Kind.LOCAL); local = null; checks.remove(Kind.LOCAL); ClipService.update(ctx)
                    }
                    TargetRow(stringResource(R.string.relay), relay, checks, Kind.RELAY) {
                        store.remove(Kind.RELAY); relay = null; checks.remove(Kind.RELAY); ClipService.update(ctx)
                    }
                    if (local != null || relay != null) {
                        PairOfButtons(
                            stringResource(R.string.check), {
                                checking = true
                                scope.launch {
                                    for (t in listOfNotNull(local, relay)) checks[t.kind] = Sender.check(t)
                                    checking = false
                                }
                            },
                            stringResource(R.string.scan), { startScan() },
                            enabledSecondary = !checking,
                        )
                    } else {
                        androidx.compose.material3.Button(
                            onClick = { startScan() },
                            modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        ) { Text(stringResource(R.string.scan), fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
                    }
                    Hint(stringResource(R.string.conn_help))
                    connNote?.let { Message(stringResource(it.res), it.good) }
                    if (local != null || relay != null) {
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.fillMaxWidth().toggleable(sync, role = Role.Switch) {
                                sync = it; store.syncFiles = it; if (it) Jobs.sync(ctx)
                            },
                        ) {
                            Text(
                                stringResource(R.string.sync_files), fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.weight(1f).padding(end = 10.dp),
                            )
                            Switch(checked = sync, onCheckedChange = null)
                        }
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.fillMaxWidth().toggleable(value = clip, role = Role.Switch) {
                                clip = it; store.clipShare = it; ClipService.update(ctx)
                                if (it && !Perms.has(ctx, *Perms.SHOTS)) askPerm.launch(Perms.FILES)
                            },
                        ) {
                            Text(
                                stringResource(R.string.clip_share), style = MaterialTheme.typography.bodyLarge,
                                color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f),
                            )
                            InfoButton(clipInfo) { clipInfo = !clipInfo }
                            Switch(checked = clip, onCheckedChange = null)
                        }
                        AnimatedVisibility(clipInfo) { Hint(stringResource(R.string.clip_share_help)) }
                        OutlinedButton(onClick = openHistory, modifier = Modifier.fillMaxWidth()) {
                            Text(stringResource(R.string.db_open_screen))
                        }
                    }
                }

                // --- informacje
                Section(stringResource(R.string.sec_about)) {
                    InfoRow(stringResource(R.string.version), BuildConfigInfo.version(ctx))
                    InfoRow(stringResource(R.string.author), stringResource(R.string.author_name))
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    Label(stringResource(R.string.perms))
                    PermRow(R.string.perm_net, R.string.perm_net_why, null, null)
                    PermRow(R.string.perm_wifi, R.string.perm_wifi_why, null, null)
                    PermRow(R.string.perm_files, R.string.perm_files_why, filesOk) { askPerm.launch(Perms.FILES) }
                    PermRow(R.string.perm_camera, R.string.perm_camera_why, camOk) { askPerm.launch(arrayOf(Perms.CAMERA)) }
                    PermRow(R.string.perm_bg, R.string.perm_bg_why, null, null)
                    Hint(stringResource(R.string.perm_none))
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    Hint(stringResource(R.string.credits))
                    OutlinedButton(
                        onClick = { ctx.startActivity(Intent(ctx, LicensesActivity::class.java)) },
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text(stringResource(R.string.licenses)) }
                    Text(
                        stringResource(R.string.copyright) + "\n" + stringResource(R.string.license_line),
                        fontSize = 13.sp, textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
    }
}

object BuildConfigInfo {
    /** Numer wersji i rodzaj pliku („nowsze telefony” / „starsze telefony”), żeby było wiadomo, który APK jest
     *  zainstalowany. Rodzaj poznaje się po folderze bibliotek natywnych, które przyszły w APK. */
    fun version(ctx: android.content.Context): String {
        val v = try {
            ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "?"
        } catch (e: Exception) { "?" }
        val lib = ctx.applicationInfo.nativeLibraryDir.orEmpty().substringAfterLast('/')
        val variant = when (lib) {
            "arm64" -> ctx.getString(R.string.variant_new)
            "arm" -> ctx.getString(R.string.variant_old)
            "x86_64", "x86" -> "emulator"
            else -> return v
        }
        return "$v · $variant"
    }
}

@Composable
private fun Section(
    title: String, info: Boolean? = null, onInfo: () -> Unit = {}, content: @Composable ColumnScope.() -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth().heightIn(min = 40.dp)) {
            Text(
                title, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.padding(start = 4.dp).weight(1f),
            )
            if (info != null) InfoButton(info, onInfo)
        }
        Column(
            Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainer, RoundedCornerShape(20.dp)).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) { content() }
    }
}

/** Ikona (i): pokazuje albo chowa dłuższy opis. */
@Composable
private fun InfoButton(open: Boolean, onClick: () -> Unit) {
    IconButton(onClick = onClick) {
        Icon(
            Icons.Outlined.Info, stringResource(R.string.more_info),
            tint = if (open) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** Uprawnienie: nazwa, po co, stan („zawsze” / „przyznane” / przycisk „Zezwól”). */
@Composable
private fun PermRow(name: Int, why: Int, granted: Boolean?, ask: (() -> Unit)?) {
    val tones = LocalTones.current
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(stringResource(name), fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface)
            Text(stringResource(why), fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        when {
            granted == null -> Text(stringResource(R.string.perm_always), fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            granted -> Text(stringResource(R.string.perm_granted), fontSize = 13.sp, color = tones.okFg)
            else -> TextButton(onClick = { ask?.invoke() }) {
                Text(stringResource(R.string.perm_allow), fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@Composable
private fun Label(text: String) {
    Text(text, fontSize = 15.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface)
}

@Composable
private fun InfoRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
        Text(value, fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Kilka opcji obok siebie, jedna zaznaczona (przyciski segmentowe Material 3). */
@Composable
private fun Choice(options: List<Pair<String, Int>>, selected: String, onChange: (String) -> Unit) {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        options.forEachIndexed { i, (v, label) ->
            SegmentedButton(
                selected = v == selected, onClick = { onChange(v) },
                shape = SegmentedButtonDefaults.itemShape(i, options.size),
                icon = {},
                // jedna linia, przy dużej czcionce w systemie napis się zmniejsza – przyciski mają równą wysokość
                label = {
                    Text(
                        stringResource(label), textAlign = TextAlign.Center, maxLines = 1,
                        autoSize = TextAutoSize.StepBased(minFontSize = 10.sp, maxFontSize = 14.sp),
                    )
                },
            )
        }
    }
}

@Composable
private fun TargetRow(label: String, t: Target?, checks: Map<Kind, Boolean?>, kind: Kind, onRemove: () -> Unit) {
    val tones = LocalTones.current
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.weight(1f)) {
            Text(label, fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface)
            val sub = stringResource(if (t != null) R.string.connected else R.string.not_set)
            val status = if (t != null && checks.containsKey(kind)) when (checks[kind]) {
                true -> stringResource(R.string.check_ok)
                false -> stringResource(R.string.check_gone)
                null -> stringResource(R.string.check_fail)
            } else null
            Text(
                status ?: sub, fontSize = 13.sp,
                color = when {
                    status == null -> MaterialTheme.colorScheme.onSurfaceVariant
                    checks[kind] == true -> tones.okFg
                    else -> tones.badFg
                },
            )
        }
        if (t != null) {
            TextButton(onClick = onRemove) { Text(stringResource(R.string.disconnect), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
    }
}
