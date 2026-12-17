package pl.linkgrabber.share

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.compose.setContent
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
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Licencje: LinkGrabber (GPL-3.0) i wszystkie składniki innych autorów – plik assets/licencje.txt. */
class LicensesActivity : LgActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { LgTheme { LicensesScreen(onBack = { finish() }) } }
    }
}

@Composable
private fun LicensesScreen(onBack: () -> Unit) {
    val ctx = LocalContext.current
    var parts by remember { mutableStateOf(emptyList<String>()) }
    LaunchedEffect(Unit) {
        // ok. 200 KB tekstu – akapitami, żeby lista przewijała się płynnie
        parts = withContext(Dispatchers.IO) {
            ctx.assets.open("licencje.txt").bufferedReader().use { it.readText() }.split(Regex("\n\\s*\n"))
                .filter { it.isNotBlank() }
        }
    }
    val source = stringResource(R.string.source_url)
    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxSize().safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
            Column(Modifier.widthIn(max = 720.dp).fillMaxWidth()) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth().padding(start = 4.dp, end = 8.dp, top = 8.dp, bottom = 4.dp),
                ) {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back), tint = MaterialTheme.colorScheme.onBackground)
                    }
                    Text(
                        stringResource(R.string.licenses), fontSize = 21.sp, fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onBackground, modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = {
                        runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(source))) }
                    }) { Text(stringResource(R.string.source_code), color = MaterialTheme.colorScheme.onBackground) }
                }
                SelectionContainer {
                    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
                        items(parts) { p ->
                            // zwykły akapit – jedna płynnie zawijana linia; wcięte listy i tabele – bez zmian, stała szerokość znaków
                            val lines = p.trim('\n').lines()
                            val table = lines.any { it.startsWith(" ") || it.startsWith("=") || it.startsWith("---") }
                            Text(
                                if (table) p.trim('\n').trimEnd() else lines.joinToString(" ") { it.trim() },
                                fontFamily = if (table) FontFamily.Monospace else FontFamily.Default,
                                fontSize = if (table) 11.sp else 13.sp, lineHeight = if (table) 15.sp else 18.sp,
                                color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.padding(vertical = 6.dp),
                            )
                        }
                    }
                }
            }
        }
    }
}
