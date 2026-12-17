package pl.linkgrabber.share

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LinksTest {
    @Test
    fun extractFromShareText() {
        val t = "Zobacz ten film! https://vm.tiktok.com/ZMabc123/ #fyp"
        assertEquals(listOf("https://vm.tiktok.com/ZMabc123/"), Links.extract(t, "TikTok"))
    }

    @Test
    fun extractTrimsPunctuationAndDedupes() {
        val t = "a (https://example.com/x). i https://example.com/x, oraz https://pl.wikipedia.org/wiki/A_(B)"
        assertEquals(
            listOf("https://example.com/x", "https://pl.wikipedia.org/wiki/A_(B)"),
            Links.extract(t, "https://example.com/x"),
        )
    }

    @Test
    fun extractNone() {
        assertTrue(Links.extract("bez linku", null).isEmpty())
    }

    @Test
    fun qrRelay() {
        val r = Links.parseQr("https://lg.example.net/s/AbCdEfGh_123-xyz/") as ScanResult.Ok
        assertEquals(Kind.RELAY, r.target.kind)
        assertEquals("https://lg.example.net/s/AbCdEfGh_123-xyz/", r.target.url)
        assertEquals("lg.example.net", r.target.host)
    }

    @Test
    fun qrLocalWithoutSlash() {
        val r = Links.parseQr(" http://192.168.1.20:8765/Ab3_xY9z \n") as ScanResult.Ok
        assertEquals(Kind.LOCAL, r.target.kind)
        assertEquals("http://192.168.1.20:8765/Ab3_xY9z/", r.target.url)
    }

    @Test
    fun qrOthers() {
        assertEquals(ScanResult.ReceiveCode, Links.parseQr("https://lg.example.net/r/abcdefghijklmnopqrstuvwx"))
        assertEquals(ScanResult.NotOurs, Links.parseQr("https://example.com/a/b/c"))
        assertEquals(ScanResult.NotOurs, Links.parseQr("WIFI:S:dom;T:WPA;P:x;;"))
    }

    @Test
    fun status() {
        assertEquals("saved", Links.statusFromLocation("/s/key/?s=saved"))
        assertEquals("ok", Links.statusFromLocation("/tok/?s=ok"))
        assertNull(Links.statusFromLocation("/tok/"))
    }
}
