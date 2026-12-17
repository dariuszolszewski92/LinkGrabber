package pl.linkgrabber.share

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test

/**
 * Wysyłka do prawdziwego serwera (np. serwer/lg_relay.py uruchomiony lokalnie).
 * Pomijany, gdy nie podano adresu: LG_PAGE_URL=http://127.0.0.1:8787/s/<klucz>/ gradlew testDebugUnitTest
 */
class SenderIntegrationTest {
    private val page: String? = System.getenv("LG_PAGE_URL")

    @Test
    fun sendToServer() = runBlocking {
        assumeTrue(page != null)
        val t = (Links.parseQr(page!!) as ScanResult.Ok).target
        val urls = Links.extract("Film: https://www.youtube.com/watch?v=test123 – zobacz")
        assertEquals(SendResult.Done("ok", t.kind), Sender.send(listOf(t), urls, Action.DL))
        assertEquals(SendResult.Done("saved", t.kind), Sender.send(listOf(t), listOf("https://example.com/a"), Action.SAVE))
        assertEquals(SendResult.Done("bad", t.kind), Sender.send(listOf(t), listOf("nie link"), Action.SAVE))
        // zły klucz → Gone; martwy adres w Wi-Fi przed serwerem → przejście do serwera
        val wrong = Target(t.kind, t.url.replace(Regex("/[^/]+/$"), "/zlyKlucz123/"))
        assertEquals(SendResult.Gone, Sender.send(listOf(wrong), urls, Action.SAVE))
        val dead = Target(Kind.LOCAL, "http://127.0.0.1:9/abcdefgh/")
        assertEquals(SendResult.Done("saved", t.kind), Sender.send(listOf(dead, t), listOf("https://example.com/b"), Action.SAVE))
        assertEquals(true, Sender.check(t))
    }
}
