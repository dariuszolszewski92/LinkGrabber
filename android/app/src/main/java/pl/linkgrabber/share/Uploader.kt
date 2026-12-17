package pl.linkgrabber.share

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/**
 * Wysyłanie pliku pobranego na telefonie do LinkGrabbera w domowym Wi-Fi (klasa PhoneLink w LinkGrabber.pyw):
 *   GET  …/<klucz>/upload?name=&size=&kind=&url=  → {"have": true|false}  (czy plik już jest)
 *   POST …/<klucz>/upload  nagłówki X-LG-Name/Url/Title/Kind/Key, treść – plik → {"ok": true}
 * Starszy program odpowiada 404 – wtedy pliki czekają, aż zostanie zaktualizowany.
 */
object Uploader {
    sealed class Result {
        data object Sent : Result()
        data object Unsupported : Result()   // program bez odbierania plików
        data object Unreachable : Result()   // nie ma komputera w tej sieci
        data class Failed(val why: String) : Result()
    }

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8").replace("+", "%20")

    fun upload(ctx: Context, t: Target, e: Entry, progress: (Int) -> Unit): Result {
        val base = t.url + "upload"
        // 1. czy komputer już ma ten plik
        try {
            val q = "?name=${enc(e.name)}&size=${e.size}&kind=${e.kind}&url=${enc(e.url)}"
            val c = open(base + q, "GET", 3000, 8000)
            try {
                when (c.responseCode) {
                    200 -> if (JSONObject(c.inputStream.bufferedReader().readText()).optBoolean("have")) return Result.Sent
                    404 -> return Result.Unsupported
                    else -> return Result.Failed("HTTP ${c.responseCode}")
                }
            } finally {
                c.disconnect()
            }
        } catch (x: IOException) {
            return Result.Unreachable
        } catch (x: org.json.JSONException) {
            return Result.Failed("json")
        }
        // 2. sam plik
        return try {
            val c = open(base, "POST", 3000, 120000)
            try {
                c.doOutput = true
                c.setFixedLengthStreamingMode(e.size)
                c.setRequestProperty("Content-Type", "application/octet-stream")
                c.setRequestProperty("X-LG-Name", enc(e.name))
                c.setRequestProperty("X-LG-Url", enc(e.url))
                c.setRequestProperty("X-LG-Title", enc(e.title))
                c.setRequestProperty("X-LG-Kind", e.kind)
                c.setRequestProperty("X-LG-Key", enc(e.key))
                c.setRequestProperty("X-LG-Id", Jobs.historyId(e))    // ten sam wpis historii co na telefonie
                val input = ctx.contentResolver.openInputStream(Uri.parse(e.uri))
                    ?: return Result.Failed("file")
                input.use { inp ->
                    c.outputStream.use { out ->
                        val buf = ByteArray(1 shl 16)
                        var sent = 0L
                        var last = -1
                        while (true) {
                            val n = inp.read(buf)
                            if (n < 0) break
                            out.write(buf, 0, n)
                            sent += n
                            val p = (sent * 100 / e.size.coerceAtLeast(1)).toInt()
                            if (p != last) { last = p; progress(p) }
                        }
                    }
                }
                when (c.responseCode) {
                    200 -> Result.Sent
                    404 -> Result.Unsupported
                    else -> Result.Failed("HTTP ${c.responseCode}")
                }
            } finally {
                c.disconnect()
            }
        } catch (x: java.io.FileNotFoundException) {
            Result.Failed("file")            // plik usunięty z telefonu
        } catch (x: IOException) {
            Result.Unreachable
        }
    }

    private fun open(url: String, method: String, connect: Int, read: Int): HttpURLConnection {
        val c = URL(url).openConnection() as HttpURLConnection
        c.requestMethod = method
        c.instanceFollowRedirects = false
        c.useCaches = false
        c.connectTimeout = connect
        c.readTimeout = read
        c.setRequestProperty("User-Agent", "LinkGrabber-Android/1.1")
        return c
    }
}
