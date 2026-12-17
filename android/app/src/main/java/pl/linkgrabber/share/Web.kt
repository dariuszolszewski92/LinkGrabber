package pl.linkgrabber.share

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.text.Html
import android.widget.Toast
import java.net.HttpURLConnection
import java.net.URL
import java.nio.charset.Charset

/** Zwykłe strony www: tytuł strony do listy i otwieranie w domyślnej przeglądarce. */
object Web {
    /** Tytuł strony (og:title albo <title>); null, gdy się nie uda. Czyta najwyżej 300 kB. */
    fun title(url: String): String? = try {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 8000; c.readTimeout = 8000; c.instanceFollowRedirects = true
        c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36")
        c.setRequestProperty("Accept-Language", "pl,en;q=0.8")
        try {
            if (c.responseCode !in 200..299 || c.contentType?.contains("html", true) == false) null
            else {
                val cs = Regex("charset=([\\w-]+)", RegexOption.IGNORE_CASE).find(c.contentType ?: "")?.groupValues?.get(1)
                val bytes = c.inputStream.use { s ->
                    val buf = java.io.ByteArrayOutputStream(); val b = ByteArray(16384); var n = 0
                    while (buf.size() < 300_000) { n = s.read(b); if (n < 0) break; buf.write(b, 0, n) }
                    buf.toByteArray()
                }
                val html = String(bytes, runCatching { Charset.forName(cs ?: "UTF-8") }.getOrDefault(Charsets.UTF_8))
                val raw = Regex("""<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)""", RegexOption.IGNORE_CASE).find(html)?.groupValues?.get(1)
                    ?: Regex("""<title[^>]*>([\s\S]*?)</title>""", RegexOption.IGNORE_CASE).find(html)?.groupValues?.get(1)
                raw?.let { Html.fromHtml(it, Html.FROM_HTML_MODE_LEGACY).toString().replace(Regex("\\s+"), " ").trim().take(200) }
                    ?.takeIf { it.isNotEmpty() }
            }
        } finally { c.disconnect() }
    } catch (e: Exception) { null }

    fun open(ctx: Context, url: String) {
        try {
            ctx.startActivity(
                Intent(Intent.ACTION_VIEW, Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(ctx, R.string.no_browser, Toast.LENGTH_LONG).show()
        }
    }

    fun shareLink(ctx: Context, url: String) {
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, url)
        ctx.startActivity(Intent.createChooser(send, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}
