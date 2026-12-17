package pl.linkgrabber.share

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Wynik wysłania – odpowiada ?s=ok|saved|bad strony, plus błędy po stronie telefonu. */
sealed class SendResult {
    data class Done(val status: String, val via: Kind) : SendResult()   // status: ok | saved | bad
    data object NoTarget : SendResult()
    data object Gone : SendResult()      // serwer odpowiada, ale nie zna klucza (np. nowy kod QR)
    data object Failed : SendResult()    // brak połączenia
}

/**
 * Wysyła linki tak samo jak strona na telefon: POST formularza na adres strony …/<klucz>/
 * z polami u (tekst z linkami), a (save|dl) i opcjonalnie k (audio|video – format). Serwer odpowiada 303 z Location …/?s=ok|saved|bad.
 * Protokół jest ten sam w LinkGrabberze (klasa PhoneLink) i w serwer/lg_relay.py – bez zmian po ich stronie.
 */
object Sender {
    private const val UA = "LinkGrabber-Android/1.0"

    suspend fun send(targets: List<Target>, urls: List<String>, action: Action, kind: String? = null): SendResult =
        withContext(Dispatchers.IO) {
            if (targets.isEmpty()) return@withContext SendResult.NoTarget
            var gone = false
            for (t in targets) {
                when (val r = post(t, urls, action, kind)) {
                    is Attempt.Status -> return@withContext SendResult.Done(r.status, t.kind)
                    Attempt.Gone -> gone = true
                    Attempt.Unreachable -> Unit      // np. poza domem adres z Wi-Fi nie odpowiada – następny
                    // formularz poszedł, ale odpowiedź nie dotarła: link mógł dojść, więc nie wysyłaj go drugi raz
                    Attempt.Unknown -> return@withContext SendResult.Failed
                }
            }
            if (gone) SendResult.Gone else SendResult.Failed
        }

    /** Sprawdzenie adresu bez wysyłania linku (GET strony). */
    suspend fun check(t: Target): Boolean? = withContext(Dispatchers.IO) {
        try {
            val c = open(t, "GET")
            try {
                when (c.responseCode) {
                    in 200..399 -> true
                    404 -> false
                    else -> null
                }
            } finally {
                c.disconnect()
            }
        } catch (e: IOException) {
            null
        }
    }

    private sealed class Attempt {
        data class Status(val status: String) : Attempt()
        data object Gone : Attempt()
        data object Unreachable : Attempt()
        data object Unknown : Attempt()
    }

    private fun post(t: Target, urls: List<String>, action: Action, kind: String?): Attempt {
        // k = format z aplikacji (audio|video); starsze programy i serwery go pomijają
        val body = "u=" + URLEncoder.encode(urls.joinToString("\n"), "UTF-8") + "&a=" + action.form +
            (if (kind != null) "&k=$kind" else "")
        val bytes = body.toByteArray(Charsets.UTF_8)
        var written = false
        return try {
            val c = open(t, "POST")
            try {
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=utf-8")
                c.setFixedLengthStreamingMode(bytes.size)
                c.outputStream.use { it.write(bytes) }
                written = true
                val code = c.responseCode
                when {
                    code in 300..399 -> {
                        // ?s=… mówi, co serwer zrobił; bez niego (bardzo stary serwer) – przyjęto
                        val s = Links.statusFromLocation(c.getHeaderField("Location"))
                        Attempt.Status(s ?: if (action == Action.DL) "ok" else "saved")
                    }
                    code in 200..299 -> Attempt.Status(if (action == Action.DL) "ok" else "saved")
                    code == 404 -> Attempt.Gone
                    else -> Attempt.Unreachable
                }
            } finally {
                c.disconnect()
            }
        } catch (e: IOException) {
            if (written) Attempt.Unknown else Attempt.Unreachable
        }
    }

    private fun open(t: Target, method: String): HttpURLConnection {
        val c = URL(t.url).openConnection() as HttpURLConnection
        c.requestMethod = method
        c.instanceFollowRedirects = false
        c.useCaches = false
        // w domu: krótko, żeby poza domem szybko przejść do serwera; serwer: z zapasem na słabą sieć komórkową
        c.connectTimeout = if (t.kind == Kind.LOCAL) 2500 else 12000
        c.readTimeout = if (t.kind == Kind.LOCAL) 6000 else 20000
        c.setRequestProperty("User-Agent", UA)
        c.setRequestProperty("Accept-Language", java.util.Locale.getDefault().toLanguageTag())
        return c
    }
}
