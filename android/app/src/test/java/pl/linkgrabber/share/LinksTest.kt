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
    fun playlistVsSingleTrack() {
        // playlista → wybór utworów
        assertTrue(Links.isPlaylist("https://www.youtube.com/playlist?list=PLabc"))
        assertTrue(Links.isPlaylist("https://music.youtube.com/playlist?list=OLAK5uy_abc"))
        assertTrue(Links.isPlaylist("https://www.youtube.com/@kanal"))
        assertTrue(Links.isPlaylist("https://soundcloud.com/artysta/sets/album"))
        assertTrue(Links.isPlaylist("https://artysta.bandcamp.com/album/plyta"))
        // utwór (także odtwarzany z playlisty) → jeden plik
        assertTrue(!Links.isPlaylist("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=RDdQw4w9WgXcQ&start_radio=1"))
        assertTrue(!Links.isPlaylist("https://youtu.be/dQw4w9WgXcQ?list=PLabc"))
        assertTrue(!Links.isPlaylist("https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=RDAMVM"))
        assertTrue(!Links.isPlaylist("https://soundcloud.com/artysta/utwor"))
        assertTrue(!Links.isPlaylist("https://www.tiktok.com/@a/video/1"))
        assertEquals("https://www.youtube.com/@kanal/videos", Links.playlistSource("https://www.youtube.com/@kanal/"))
        assertEquals("https://www.youtube.com/playlist?list=PLabc", Links.playlistSource("https://www.youtube.com/playlist?list=PLabc"))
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
