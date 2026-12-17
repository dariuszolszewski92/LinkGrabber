package pl.linkgrabber.share

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

// Neutralne kolory jak na stronie na telefon (serwer/lg_relay.py, CSS): szarości, czarny/biały przycisk.
private val Light = lightColorScheme(
    primary = Color(0xFF1C1C1E), onPrimary = Color.White,
    secondary = Color(0xFF3A3A3C), onSecondary = Color.White,
    background = Color(0xFFF2F2F5), onBackground = Color(0xFF1C1C1E),
    surface = Color.White, onSurface = Color(0xFF1C1C1E),
    surfaceVariant = Color(0xFFE5E5EA), onSurfaceVariant = Color(0xFF6E6E73),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White,
    surfaceContainer = Color.White, surfaceContainerHigh = Color.White, surfaceContainerHighest = Color.White,
    outline = Color(0xFFD1D1D6), outlineVariant = Color(0xFFE5E5EA),
    error = Color(0xFFA1261D),
)

private val Dark = darkColorScheme(
    primary = Color(0xFFF2F2F7), onPrimary = Color(0xFF1C1C1E),
    secondary = Color(0xFFD1D1D6), onSecondary = Color(0xFF1C1C1E),
    background = Color.Black, onBackground = Color(0xFFF2F2F7),
    surface = Color(0xFF1C1C1E), onSurface = Color(0xFFF2F2F7),
    surfaceVariant = Color(0xFF2C2C2E), onSurfaceVariant = Color(0xFF98989F),
    surfaceContainerLowest = Color(0xFF1C1C1E), surfaceContainerLow = Color(0xFF1C1C1E),
    surfaceContainer = Color(0xFF1C1C1E), surfaceContainerHigh = Color(0xFF1C1C1E),
    surfaceContainerHighest = Color(0xFF1C1C1E),
    outline = Color(0xFF3A3A3C), outlineVariant = Color(0xFF2C2C2E),
    error = Color(0xFFFF9D92),
)

@Immutable
data class Tones(val okBg: Color, val okFg: Color, val badBg: Color, val badFg: Color)

private val LightTones = Tones(Color(0xFFE7F4EA), Color(0xFF1D6B34), Color(0xFFFBEAEA), Color(0xFFA1261D))
private val DarkTones = Tones(Color(0xFF15301C), Color(0xFF86D69A), Color(0xFF3A1714), Color(0xFFFF9D92))

val LocalTones = staticCompositionLocalOf { LightTones }

@Composable
fun LgTheme(content: @Composable () -> Unit) {
    val dark = when (Look.theme.value) {     // wybór z Ustawień; „system” – jak w telefonie
        "light" -> false
        "dark" -> true
        else -> isSystemInDarkTheme()
    }
    // starsze Androidy: wybrany język także po zmianie konfiguracji (na 13+ robi to system)
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val lang = Look.lang(ctx)
    val localized = if (android.os.Build.VERSION.SDK_INT < 33 && lang.isNotEmpty()) {
        val conf = android.content.res.Configuration(androidx.compose.ui.platform.LocalConfiguration.current)
            .apply { setLocale(java.util.Locale.forLanguageTag(lang)) }
        val c = ctx.createConfigurationContext(conf)
        arrayOf(
            androidx.compose.ui.platform.LocalConfiguration provides conf,
            androidx.compose.ui.platform.LocalResources provides c.resources,
        )
    } else emptyArray()
    androidx.compose.runtime.CompositionLocalProvider(LocalTones provides if (dark) DarkTones else LightTones, *localized) {
        MaterialTheme(colorScheme = if (dark) Dark else Light, content = content)
    }
}
