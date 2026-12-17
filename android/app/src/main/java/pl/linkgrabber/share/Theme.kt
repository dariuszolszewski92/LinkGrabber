package pl.linkgrabber.share

import android.os.Build
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

// Jasny: na Androidzie 12+ kolory z tapety (Material You), na starszych własna paleta z koloru ikony.
private val Light = lightColorScheme(
    primary = Color(0xFF8B5000), onPrimary = Color.White,
    primaryContainer = Color(0xFFFFDCBE), onPrimaryContainer = Color(0xFF2C1600),
    secondary = Color(0xFF725A42), onSecondary = Color.White,
    secondaryContainer = Color(0xFFFFDCBE), onSecondaryContainer = Color(0xFF291806),
    tertiary = Color(0xFF58633A), onTertiary = Color.White,
    tertiaryContainer = Color(0xFFDCE8B4), onTertiaryContainer = Color(0xFF161E01),
    error = Color(0xFFBA1A1A), onError = Color.White,
    errorContainer = Color(0xFFFFDAD6), onErrorContainer = Color(0xFF410002),
    background = Color(0xFFFFF8F5), onBackground = Color(0xFF211A14),
    surface = Color(0xFFFFF8F5), onSurface = Color(0xFF211A14),
    surfaceVariant = Color(0xFFF2DFD1), onSurfaceVariant = Color(0xFF51443A),
    outline = Color(0xFF837468), outlineVariant = Color(0xFFD5C3B5),
    inverseSurface = Color(0xFF372F28), inverseOnSurface = Color(0xFFFCEEE5), inversePrimary = Color(0xFFFFB870),
    surfaceDim = Color(0xFFE6D7CD), surfaceBright = Color(0xFFFFF8F5),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color(0xFFFFF1E8),
    surfaceContainer = Color(0xFFFAEBE1), surfaceContainerHigh = Color(0xFFF4E5DB),
    surfaceContainerHighest = Color(0xFFEFE0D6),
)

// Ciemny: prawdziwie ciemny i neutralny (grafit, bez brązowych/fioletowych odcieni z tapety),
// a kolor marki – bursztyn z ikony – tylko jako akcent. Kontenery zostają ciemne, nie pastelowe.
private val Dark = darkColorScheme(
    primary = Color(0xFFF2A54A), onPrimary = Color(0xFF1C1206),
    primaryContainer = Color(0xFF33281B), onPrimaryContainer = Color(0xFFF6CF9E),
    secondary = Color(0xFFC2C2C2), onSecondary = Color(0xFF1A1A1A),
    secondaryContainer = Color(0xFF2E2E2E), onSecondaryContainer = Color(0xFFE6E6E6),
    tertiary = Color(0xFFAEB8C0), onTertiary = Color(0xFF181C20),
    tertiaryContainer = Color(0xFF262B30), onTertiaryContainer = Color(0xFFDCE2E7),
    error = Color(0xFFF2B8B5), onError = Color(0xFF601410),
    errorContainer = Color(0xFF4A1C1A), onErrorContainer = Color(0xFFF9DEDC),
    background = Color(0xFF101010), onBackground = Color(0xFFE6E6E6),
    surface = Color(0xFF101010), onSurface = Color(0xFFE6E6E6),
    surfaceVariant = Color(0xFF2A2A2A), onSurfaceVariant = Color(0xFFB4B4B4),
    outline = Color(0xFF707070), outlineVariant = Color(0xFF383838),
    inverseSurface = Color(0xFFE6E6E6), inverseOnSurface = Color(0xFF1E1E1E), inversePrimary = Color(0xFF8B5000),
    surfaceTint = Color(0xFF101010),
    surfaceDim = Color(0xFF101010), surfaceBright = Color(0xFF363636),
    surfaceContainerLowest = Color(0xFF0A0A0A), surfaceContainerLow = Color(0xFF161616),
    surfaceContainer = Color(0xFF1B1B1B), surfaceContainerHigh = Color(0xFF232323),
    surfaceContainerHighest = Color(0xFF2C2C2C),
)

@Immutable
data class Tones(val okBg: Color, val okFg: Color, val badBg: Color, val badFg: Color)

private val LightTones = Tones(Color(0xFFE7F4EA), Color(0xFF1D6B34), Color(0xFFFBEAEA), Color(0xFFA1261D))
private val DarkTones = Tones(Color(0xFF17261B), Color(0xFF8FD3A0), Color(0xFF2E1817), Color(0xFFF2A099))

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
    val localized = if (Build.VERSION.SDK_INT < 33 && lang.isNotEmpty()) {
        val conf = android.content.res.Configuration(androidx.compose.ui.platform.LocalConfiguration.current)
            .apply { setLocale(java.util.Locale.forLanguageTag(lang)) }
        val c = ctx.createConfigurationContext(conf)
        arrayOf(
            androidx.compose.ui.platform.LocalConfiguration provides conf,
            androidx.compose.ui.platform.LocalResources provides c.resources,
        )
    } else emptyArray()
    val colors = when {
        dark -> Dark        // ciemny zawsze własny – kolory z tapety dawały ciemny „niby-ciemny”, z kolorowym nalotem
        Build.VERSION.SDK_INT >= 31 -> dynamicLightColorScheme(ctx)
        else -> Light
    }
    // ikony paska stanu i nawigacji dopasowane do motywu także po zmianie motywu w Ustawieniach
    (ctx as? androidx.activity.ComponentActivity)?.let { a ->
        androidx.compose.runtime.LaunchedEffect(dark) {
            val t = android.graphics.Color.TRANSPARENT
            val bars = if (dark) androidx.activity.SystemBarStyle.dark(t) else androidx.activity.SystemBarStyle.light(t, t)
            a.enableEdgeToEdge(bars, bars)
        }
    }
    androidx.compose.runtime.CompositionLocalProvider(LocalTones provides if (dark) DarkTones else LightTones, *localized) {
        MaterialTheme(colorScheme = colors, content = content)
    }
}
