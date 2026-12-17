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

    private val YT_HOST = Regex("""^(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com)$""", RegexOption.IGNORE_CASE)
    private val YT_CHANNEL = Regex("""^/(?:@[^/]+|channel/[\w-]+|c/[^/]+|user/[^/]+)(/(?:videos|streams|shorts|playlists|featured)?)?/?$""")

    /**
     * Link do playlisty (albumu, kanału) – użytkownik wybiera z niej utwory. Link do utworu odtwarzanego
     * w ramach playlisty (watch?v=…&list=…, youtu.be/…?list=…) to jeden utwór, nie playlista.
     */
    fun isPlaylist(url: String): Boolean {
        val u = runCatching { java.net.URI(url) }.getOrNull() ?: return false
        val host = (u.host ?: return false).lowercase()
        val path = u.rawPath ?: ""
        val q = (u.rawQuery ?: "").split('&').mapNotNull {
            val i = it.indexOf('='); if (i > 0) it.substring(0, i) to it.substring(i + 1) else null
        }
        if (YT_HOST.matches(host)) {
            val hasVideo = q.any { (k, v) -> k == "v" && v.isNotEmpty() } ||
                Regex("""^/(?:shorts|live|embed)/[\w-]{11}""").containsMatchIn(path)
            if (hasVideo) return false
            return path.startsWith("/playlist") || q.any { (k, v) -> k == "list" && v.isNotEmpty() } ||
                path.startsWith("/browse/") || YT_CHANNEL.matches(path)
        }
        if (host == "youtu.be") return false
        val segs = path.split('/').filter { it.isNotEmpty() }
        return when {
            host.endsWith("soundcloud.com") -> segs.size >= 3 && segs[1] == "sets"
            host.endsWith("bandcamp.com") -> segs.firstOrNull() == "album"
            host.endsWith("vimeo.com") -> segs.firstOrNull() in setOf("showcase", "album", "channels") && segs.size == 2
            else -> false
        }
    }

    /** Kanał YouTube bez zakładki → zakładka „Filmy” (inaczej yt-dlp poda listę zakładek, nie filmów). */
    fun playlistSource(url: String): String {
        val u = runCatching { java.net.URI(url) }.getOrNull() ?: return url
        val host = u.host?.lowercase() ?: return url
        val m = YT_CHANNEL.matchEntire(u.rawPath ?: "") ?: return url
        if (!YT_HOST.matches(host) || m.groupValues[1].trim('/').isNotEmpty()) return url
        return "https://$host" + (u.rawPath ?: "").trimEnd('/') + "/videos"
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
