package pl.linkgrabber.share

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.LruCache
import android.util.Size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * Miniatury na listach: klatka z pobranego pliku (MediaStore) albo obrazek z serwisu, z którego pochodzi link
 * (jak w programie na komputerze, np. i.ytimg.com). Pamięć podręczna w RAM i w katalogu cache aplikacji.
 */
object Thumbs {
    private const val PX = 320
    private val mem = object : LruCache<String, Bitmap>(16 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.byteCount
    }
    private val failed = java.util.Collections.synchronizedSet(HashSet<String>())
    private val net = Semaphore(4)

    private val YT = Regex("""(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)|youtu\.be/)([\w-]{11})""")

    /** Miniatura filmu z YouTube po adresie albo kluczu archiwum („youtube <id>”); null dla innych stron. */
    fun youtube(url: String, key: String = ""): String? {
        val id = YT.find(url)?.groupValues?.get(1)
            ?: key.takeIf { it.startsWith("youtube ") }?.removePrefix("youtube ")?.takeIf { it.length == 11 }
        return id?.let { "https://i.ytimg.com/vi/$it/mqdefault.jpg" }
    }

    /** Duże miniatury YouTube (maxres, hq…) zamieniane na mniejszą wersję – lista nie potrzebuje więcej. */
    fun small(thumb: String): String =
        if (thumb.contains("i.ytimg.com/vi")) thumb.replace(Regex("""/[a-z0-9_]*default(_live)?\.(jpg|webp)(\?.*)?$"""), "/mqdefault.jpg")
        else thumb

    fun cached(src: String): Bitmap? = mem.get(src)

    suspend fun load(ctx: Context, src: String): Bitmap? {
        mem.get(src)?.let { return it }
        if (src in failed) return null
        val b = withContext(Dispatchers.IO) {
            runCatching { if (src.startsWith("content://")) local(ctx, src) else remote(ctx, src) }.getOrNull()
        }
        if (b != null) mem.put(src, b) else failed += src
        return b
    }

    private fun local(ctx: Context, uri: String): Bitmap? =
        ctx.contentResolver.loadThumbnail(Uri.parse(uri), Size(PX, PX), null)

    private suspend fun remote(ctx: Context, url: String): Bitmap? {
        if (!url.startsWith("https://") && !url.startsWith("http://")) return null
        val dir = File(ctx.cacheDir, "thumbs").apply { mkdirs() }
        val f = File(dir, md5(url) + ".img")
        if (f.isFile) decode(f.readBytes())?.let { return it }
        val bytes = net.withPermit {
            val c = URL(url).openConnection() as HttpURLConnection
            try {
                c.connectTimeout = 8000; c.readTimeout = 10000; c.instanceFollowRedirects = true
                if (c.responseCode !in 200..299) return null
                c.inputStream.use { s ->
                    val out = java.io.ByteArrayOutputStream(); val buf = ByteArray(16384)
                    while (true) {
                        val n = s.read(buf); if (n < 0) break
                        out.write(buf, 0, n)
                        if (out.size() > 3_000_000) return null
                    }
                    out.toByteArray()
                }
            } finally { c.disconnect() }
        }
        val b = decode(bytes) ?: return null
        runCatching {
            val tmp = File(dir, f.name + ".tmp")
            tmp.outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 85, it) }
            tmp.renameTo(f)
        }
        return b
    }

    private fun decode(bytes: ByteArray): Bitmap? {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, o)
        if (o.outWidth <= 0) return null
        var s = 1
        while (o.outWidth / (s * 2) >= PX) s *= 2
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = s })
    }

    private fun md5(s: String) = MessageDigest.getInstance("MD5").digest(s.toByteArray()).joinToString("") { "%02x".format(it) }
}

/** Miniatura z pierwszego źródła, które się uda; null – brak (pokaż ikonę). */
@Composable
fun rememberThumb(vararg sources: String?): ImageBitmap? {
    val ctx = LocalContext.current
    val list = sources.filterNotNull().filter { it.isNotBlank() }
    // pierwsze źródło z pamięci od razu (bez mignięcia ikony), pozostałe po kolei w tle
    val first = remember(list) { list.firstOrNull()?.let { Thumbs.cached(it) }?.asImageBitmap() }
    val img by produceState(first, list) {
        for (s in list) {
            val b = Thumbs.load(ctx.applicationContext, s)
            if (b != null) { value = b.asImageBitmap(); return@produceState }
        }
        value = null
    }
    return img
}
