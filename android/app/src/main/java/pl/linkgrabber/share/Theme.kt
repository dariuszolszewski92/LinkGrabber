package pl.linkgrabber.share

import android.os.Build
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

// Android 12+: kolory z tapety (Material You). Starsze: własna paleta z koloru ikony (pomarańcz → złoto).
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

private val Dark = darkColorScheme(
    primary = Color(0xFFFFB870), onPrimary = Color(0xFF4A2800),
    primaryContainer = Color(0xFF693C00), onPrimaryContainer = Color(0xFFFFDCBE),
    secondary = Color(0xFFE1C1A4), onSecondary = Color(0xFF402C18),
    secondaryContainer = Color(0xFF59422C), onSecondaryContainer = Color(0xFFFFDCBE),
    tertiary = Color(0xFFC0CC9A), onTertiary = Color(0xFF2B3410),
    tertiaryContainer = Color(0xFF414B24), onTertiaryContainer = Color(0xFFDCE8B4),
    error = Color(0xFFFFB4AB), onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A), onErrorContainer = Color(0xFFFFDAD6),
    background = Color(0xFF19120C), onBackground = Color(0xFFEFE0D6),
    surface = Color(0xFF19120C), onSurface = Color(0xFFEFE0D6),
    surfaceVariant = Color(0xFF51443A), onSurfaceVariant = Color(0xFFD5C3B5),
    outline = Color(0xFF9E8E81), outlineVariant = Color(0xFF51443A),
    inverseSurface = Color(0xFFEFE0D6), inverseOnSurface = Color(0xFF372F28), inversePrimary = Color(0xFF8B5000),
    surfaceDim = Color(0xFF19120C), surfaceBright = Color(0xFF403830),
    surfaceContainerLowest = Color(0xFF130D07), surfaceContainerLow = Color(0xFF211A14),
    surfaceContainer = Color(0xFF261E18), surfaceContainerHigh = Color(0xFF302822),
    surfaceContainerHighest = Color(0xFF3C332C),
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
        Build.VERSION.SDK_INT >= 31 -> if (dark) dynamicDarkColorScheme(ctx) else dynamicLightColorScheme(ctx)
        dark -> Dark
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
