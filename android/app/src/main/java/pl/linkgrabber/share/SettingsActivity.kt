package pl.linkgrabber.share

import android.content.Intent
import android.os.Bundle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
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
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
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

/** Ustawienia: wygląd i język, połączenie z komputerem (opcjonalne), informacje o aplikacji. */
class SettingsActivity : LgActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val store = Store(this)
        setContent { LgTheme { Settings(store, ::scan, onBack = { finish() }, onLang = ::changeLang) } }
    }

    /** Nowy język: zapis i ponowne otwarcie aplikacji od ekranu głównego. */
    private fun changeLang(l: String) {
        if (l == Look.lang(this)) return
        Look.setLang(this, l)
        startActivity(
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
        )
        finish()
    }

    /** Skaner QR z usług Google Play (aparat). */
    private fun scan(done: (String?, String?) -> Unit) {
        val opts = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        GmsBarcodeScanning.getClient(this, opts).startScan()
            .addOnSuccessListener { done(it.rawValue, null) }
            .addOnCanceledListener { done(null, null) }
            .addOnFailureListener { done(null, it.localizedMessage ?: it.toString()) }
    }
}

private data class Note(val res: Int, val good: Boolean)

@Composable
private fun Settings(
    store: Store, scan: ((String?, String?) -> Unit) -> Unit, onBack: () -> Unit, onLang: (String) -> Unit,
) {
    val ctx = LocalContext.current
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


    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
        Column(Modifier.safeDrawingPadding(), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.widthIn(max = 600.dp).fillMaxWidth().padding(start = 4.dp, end = 16.dp, top = 8.dp, bottom = 4.dp),
            ) {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back), tint = MaterialTheme.colorScheme.onBackground)
                }
                Text(
                    stringResource(R.string.settings), fontSize = 21.sp, fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onBackground,
                )
            }
            Column(
                Modifier.widthIn(max = 600.dp).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(start = 16.dp, end = 16.dp, top = 6.dp, bottom = 28.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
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
                Section(stringResource(R.string.sec_pc)) {
                    Hint(stringResource(R.string.pc_help))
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
                            onClick = { startScan() }, shape = RoundedCornerShape(12.dp),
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
                            Column(Modifier.weight(1f)) {
                                Text(stringResource(R.string.clip_share), fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface)
                                Hint(stringResource(R.string.clip_share_help))
                            }
                            Switch(checked = clip, onCheckedChange = null)
                        }
                        OutlinedButton(
                            onClick = { ctx.startActivity(Intent(ctx, DbActivity::class.java)) },
                            modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp),
                        ) { Text(stringResource(R.string.db_open_screen), color = MaterialTheme.colorScheme.onSurface) }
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
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp),
                    ) { Text(stringResource(R.string.licenses), color = MaterialTheme.colorScheme.onSurface) }
                    Text(
                        stringResource(R.string.copyright) + "\n" + stringResource(R.string.license_line),
                        fontSize = 13.sp, textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

object BuildConfigInfo {
    fun version(ctx: android.content.Context): String = try {
        ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "1.0.0"
    } catch (e: Exception) { "1.0.0" }
}

@Composable
private fun Section(title: String, content: @Composable ColumnScope.() -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            title, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(start = 4.dp),
        )
        Column(
            Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface, RoundedCornerShape(18.dp)).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) { content() }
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
                Text(stringResource(R.string.perm_allow), fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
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

/** Kilka opcji obok siebie, jedna zaznaczona. */
@Composable
private fun Choice(options: List<Pair<String, Int>>, selected: String, onChange: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(12.dp)).padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        for ((v, label) in options) {
            val on = v == selected
            Box(
                Modifier.weight(1f).heightIn(min = 40.dp)
                    .background(if (on) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(9.dp))
                    .clickable { onChange(v) }.padding(horizontal = 4.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    stringResource(label), fontSize = 14.sp, textAlign = TextAlign.Center,
                    fontWeight = if (on) FontWeight.SemiBold else FontWeight.Normal,
                    color = if (on) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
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
