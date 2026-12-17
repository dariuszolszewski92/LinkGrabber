package pl.linkgrabber.share

/** Rodzaj adresu z kodu QR: serwer LinkGrabbera w domowym Wi-Fi albo serwer pośredniczący (lg_relay.py). */
enum class Kind { LOCAL, RELAY }

data class Target(val kind: Kind, val url: String) {
    /** Sam host (bez klucza) – do pokazania na ekranie. */
    val host: String get() = url.substringAfter("://").substringBefore('/')
}

sealed class ScanResult {
    data class Ok(val target: Target) : ScanResult()
    /** Kod połączenia dla programu (…/r/<klucz>) – nie ten, którego potrzebuje telefon. */
    data object ReceiveCode : ScanResult()
    data object NotOurs : ScanResult()
}

object Links {
    // jak URL_RE w serwer/lg_relay.py – serwer i tak wyłuska linki po swojej stronie
    private val URL_RE = Regex("""https?://[^\s<>"']+""")

    // https://host/s/<klucz>/  (serwer pośredniczący)  albo  http://<ip>:<port>/<token>/  (program w Wi-Fi)
    private val PAGE_RE = Regex("""^(https?)://([^/?#\s]+)/(s/[\w-]{8,64}|[\w-]{4,64})/?(?:\?\S*)?$""")
    private val RECV_RE = Regex("""^https?://[^/?#\s]+(?:/\S*)?/r/[\w-]{16,64}/?$""")

    /** Linki z tekstu udostępnienia: aplikacje często dokładają opis, a link wstawiają na końcu. */
    fun extract(vararg texts: String?): List<String> {
        val out = LinkedHashSet<String>()
        for (t in texts) {
            if (t.isNullOrBlank()) continue
            for (m in URL_RE.findAll(t)) out += tidy(m.value)
        }
        return out.take(20)
    }

    /** Bez znaków interpunkcji doklejonych do linku w zdaniu („…zobacz https://x.pl/a).”). */
    private fun tidy(u: String): String {
        var s = u
        while (s.isNotEmpty()) {
            val c = s.last()
            s = when {
                c in ".,;:!?…" -> s.dropLast(1)
                c == ')' && s.count { it == '(' } < s.count { it == ')' } -> s.dropLast(1)
                else -> return s
            }
        }
        return s
    }

    fun parseQr(raw: String): ScanResult {
        val s = raw.trim()
        if (RECV_RE.matches(s)) return ScanResult.ReceiveCode
        val m = PAGE_RE.matchEntire(s) ?: return ScanResult.NotOurs
        val (scheme, host, path) = m.destructured
        val kind = if (path.startsWith("s/")) Kind.RELAY else Kind.LOCAL
        return ScanResult.Ok(Target(kind, "$scheme://$host/$path/"))
    }

    /** Wynik z nagłówka Location po wysłaniu formularza: …/?s=ok|saved|bad. */
    fun statusFromLocation(location: String?): String? =
        location?.let { Regex("""[?&]s=(ok|saved|bad)\b""").find(it)?.groupValues?.get(1) }
}
