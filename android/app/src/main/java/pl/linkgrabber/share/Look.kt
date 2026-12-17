package pl.linkgrabber.share

import android.content.Context
import android.app.LocaleManager
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.mutableStateOf
import java.util.Locale

/** Wygląd i język wybrane w Ustawieniach (zapisane w preferencjach, czytane przy starcie każdego ekranu). */
object Look {
    /** system | light | dark */
    val theme = mutableStateOf("system")

    private fun prefs(ctx: Context) = ctx.getSharedPreferences("lg", Context.MODE_PRIVATE)

    fun load(ctx: Context) {
        theme.value = prefs(ctx).getString("theme", "system") ?: "system"
    }

    fun setTheme(ctx: Context, v: String) {
        theme.value = v
        prefs(ctx).edit().putString("theme", v).apply()
    }

    /** "" = jak w telefonie, "pl", "en" */
    fun lang(ctx: Context): String = prefs(ctx).getString("lang", "") ?: ""

    fun setLang(ctx: Context, v: String) {
        prefs(ctx).edit().putString("lang", v).commit()
        applySystem(ctx)
    }

    /** Android 13+: język aplikacji ustawia system (działa też po zmianach konfiguracji i w ustawieniach telefonu). */
    fun applySystem(ctx: Context) {
        if (Build.VERSION.SDK_INT < 33) return
        val lm = ctx.getSystemService(LocaleManager::class.java) ?: return
        val l = lang(ctx)
        val want = if (l.isEmpty()) LocaleList.getEmptyLocaleList() else LocaleList.forLanguageTags(l)
        if (lm.applicationLocales != want) lm.applicationLocales = want
    }

    /** Starsze Androidy: kontekst w wybranym języku. */
    fun wrap(base: Context): Context {
        if (Build.VERSION.SDK_INT >= 33) return base
        val l = lang(base)
        if (l.isEmpty()) return base
        val loc = Locale.forLanguageTag(l)
        Locale.setDefault(loc)
        val conf = Configuration(base.resources.configuration)
        conf.setLocale(loc)
        return base.createConfigurationContext(conf)
    }

    fun isDark(ctx: Context): Boolean = when (theme.value) {
        "light" -> false
        "dark" -> true
        else -> (ctx.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
    }
}

/** Wspólna baza ekranów: język, motyw i pasek systemowy dopasowany do motywu. */
open class LgActivity : ComponentActivity() {
    override fun attachBaseContext(base: Context) {
        super.attachBaseContext(Look.wrap(base))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        Look.load(this)
        Look.applySystem(this)
        val t = android.graphics.Color.TRANSPARENT
        val bars = if (Look.isDark(this)) SystemBarStyle.dark(t) else SystemBarStyle.light(t, t)
        enableEdgeToEdge(bars, bars)
        super.onCreate(savedInstanceState)
    }
}
