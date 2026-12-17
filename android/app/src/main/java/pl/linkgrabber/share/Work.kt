package pl.linkgrabber.share

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.webkit.MimeTypeMap
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.TimeUnit
import kotlin.coroutines.cancellation.CancellationException

private const val CH_DL = "dl"
private const val CH_DONE = "done"

object Notes {
    fun channels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CH_DL, ctx.getString(R.string.ch_progress), NotificationManager.IMPORTANCE_LOW)
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_DONE, ctx.getString(R.string.ch_done), NotificationManager.IMPORTANCE_DEFAULT)
        )
    }

    fun openApp(ctx: Context): PendingIntent = PendingIntent.getActivity(
        ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )

    fun progress(ctx: Context, title: String, text: String, pct: Int, cancel: PendingIntent?) =
        NotificationCompat.Builder(ctx, CH_DL)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(title).setContentText(text)
            .setProgress(100, pct.coerceIn(0, 100), pct < 0)
            .setOngoing(true).setOnlyAlertOnce(true).setSilent(true)
            .setContentIntent(openApp(ctx))
            .apply { if (cancel != null) addAction(0, ctx.getString(R.string.cancel), cancel) }
            .build()

    fun done(ctx: Context, id: Int, title: String, text: String) {
        val n = NotificationCompat.Builder(ctx, CH_DONE)
            .setSmallIcon(android.R.drawable.stat_sys_download_done)
            .setContentTitle(title).setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setAutoCancel(true).setContentIntent(openApp(ctx))
            .build()
        try {
            NotificationManagerCompat.from(ctx).notify(id, n)
        } catch (e: SecurityException) {
            // brak zgody na powiadomienia – wynik i tak widać w aplikacji
        }
    }

    fun fg(id: Int, n: android.app.Notification) =
        if (Build.VERSION.SDK_INT >= 29) ForegroundInfo(id, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        else ForegroundInfo(id, n)
}

/** yt-dlp na telefonie: przygotowanie (rozpakowanie Pythona) i aktualizacja raz na dobę. */
object Ytdl {
    @Volatile private var ready = false

    @Synchronized
    fun ensure(ctx: Context) {
        if (!ready) {
            YoutubeDL.getInstance().init(ctx)
            FFmpeg.getInstance().init(ctx)
            ready = true
        }
        val store = Store(ctx)
        if (System.currentTimeMillis() - store.ytdlpChecked > TimeUnit.HOURS.toMillis(20)) {
            try {
                YoutubeDL.getInstance().updateYoutubeDL(ctx, YoutubeDL.UpdateChannel._STABLE)
                store.ytdlpChecked = System.currentTimeMillis()
            } catch (e: Exception) {
                // bez internetu do GitHuba – spróbuj z obecną wersją
            }
        }
    }

    fun version(ctx: Context): String? = try { YoutubeDL.getInstance().versionName(ctx) } catch (e: Exception) { null }
}

object Jobs {
    /** Wpis historii pobranych dla pliku z telefonu – program na komputerze uzupełni w nim ścieżkę po odebraniu pliku. */
    fun historyId(e: Entry) = "ph-" + e.id

    /** Pobrane na telefonie → wspólna historia i lista pobranych (archiwum) – trafią na komputer przy synchronizacji. */
    fun recordDone(ctx: Context, e: Entry) {
        val db = Db.get(ctx)
        val date = java.text.SimpleDateFormat("yyyy-MM-dd HH:mm", java.util.Locale.ROOT).format(java.util.Date())
        db.put("history", historyId(e), org.json.JSONObject()
            .put("title", e.title).put("url", e.url).put("path", "").put("kind", e.kind).put("date", date)
            .put("phone", true).put("dev", db.dev).put("file", e.name))
        if (e.key.matches(Regex("""[\w.-]+ [\w.@-]+"""))) db.put("archive", e.key, org.json.JSONObject().put("date", date))
    }

    /** Sam link (np. zwykła strona www): od razu na liście, tytuł strony dociąga się w tle, link trafia na komputer. */
    fun saveLink(ctx: Context, url: String): String {
        val app = ctx.applicationContext
        val e = Entry(url = url, kind = "link", state = "done", pct = 100)
        Library.put(app, e)
        Thread { fillTitle(app, e.id, url); sync(app) }.start()
        return e.id
    }

    fun fillTitle(ctx: Context, id: String, url: String) {
        val t = Web.title(url) ?: return
        Library.update(ctx, id) { if (it.title.isEmpty()) it.copy(title = t) else it }
    }

    fun download(ctx: Context, url: String, kind: String, title: String = ""): String {
        if (kind == "link") return saveLink(ctx, url)
        val e = Entry(url = url, kind = kind, title = title)     // tytuł z playlisty – widać go od razu
        Library.put(ctx, e)
        val req = OneTimeWorkRequestBuilder<DownloadWorker>()
            .setInputData(workDataOf("id" to e.id))
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .addTag("dl")
            .build()
        WorkManager.getInstance(ctx).enqueue(req)
        Library.update(ctx, e.id) { it.copy(work = req.id.toString()) }
        return e.id
    }

    fun retry(ctx: Context, e: Entry) {
        Library.remove(ctx, e.id)
        download(ctx, e.url, e.kind)
    }

    fun cancel(ctx: Context, e: Entry) {
        runCatching { WorkManager.getInstance(ctx).cancelWorkById(java.util.UUID.fromString(e.work)) }
        Library.update(ctx, e.id) { it.copy(state = "failed", error = "") }
    }

    /** Przycisk „Synchronizuj” (albo znak z komputera): wymiana teraz; poke – komputer też zsynchronizuje się od razu. */
    fun syncNow(ctx: Context, poke: Boolean): java.util.UUID {
        val c = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val req = OneTimeWorkRequestBuilder<SyncWorker>().setConstraints(c).setInputData(workDataOf("poke" to poke)).build()
        WorkManager.getInstance(ctx).enqueueUniqueWork("sync", ExistingWorkPolicy.REPLACE, req)
        return req.id
    }

    /** Wysyłka na komputer teraz (po pobraniu, przycisk „Wyślij teraz”) i co pół godziny w tle. */
    fun sync(ctx: Context) {
        val c = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val wm = WorkManager.getInstance(ctx)
        wm.enqueueUniqueWork("sync", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<SyncWorker>().setConstraints(c).build())
        wm.enqueueUniquePeriodicWork("sync-periodic", ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<SyncWorker>(30, TimeUnit.MINUTES).setConstraints(c).build())
    }
}

/** Pobiera link na telefon (yt-dlp), zapisuje do Muzyki/Filmów i zleca wysyłkę na komputer. */
class DownloadWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    private val app = ctx.applicationContext
    private val nid = params.id.hashCode()

    override suspend fun getForegroundInfo() =
        Notes.fg(nid, Notes.progress(app, app.getString(R.string.dl_preparing), "", -1, null))

    override suspend fun doWork(): Result {
        val id = inputData.getString("id") ?: return Result.failure()
        val e = Library.get(app, id) ?: return Result.failure()
        Notes.channels(app)
        val cancel = WorkManager.getInstance(app).createCancelPendingIntent(this.id)
        setForeground(Notes.fg(nid, Notes.progress(app, app.getString(R.string.dl_preparing), e.url, -1, cancel)))
        Library.update(app, id) { it.copy(state = "running", pct = 0) }
        val pid = "lg-$id"
        val dir = File(app.cacheDir, "dl/$id").apply { deleteRecursively(); mkdirs() }
        try {
            withContext(Dispatchers.IO) { Ytdl.ensure(app) }
            val req = YoutubeDLRequest(e.url).apply {
                addOption("--no-playlist")
                addOption("--playlist-items", "1")    // nierozpoznana playlista: jeden plik, nie cała w tle
                addOption("--newline")
                addOption("--progress")
                addOption("--no-mtime")
                addOption("--embed-metadata")
                addOption("-o", dir.absolutePath + "/%(title).150B.%(ext)s")
                addOption("--print", "after_move:LGDONE\t%(extractor_key)s\t%(id)s\t%(title)s\t%(filepath)s")
                if (e.kind == "audio") {
                    addOption("-f", "bestaudio[ext=m4a]/bestaudio/best")
                    addOption("-x")
                    addOption("--audio-format", "m4a")
                } else {
                    addOption("-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b")
                    addOption("-S", "vcodec:h264,acodec:aac")
                    addOption("--merge-output-format", "mp4")
                }
            }
            var lastPct = -2
            var lastAt = 0L
            val title0 = app.getString(if (e.kind == "audio") R.string.dl_audio else R.string.dl_video)
            val resp = try {
                runInterruptible(Dispatchers.IO) {
                    YoutubeDL.getInstance().execute(req, pid) { p, _, _ ->
                        val pct = p.toInt()
                        val now = System.currentTimeMillis()
                        if (pct != lastPct && now - lastAt > 700) {
                            lastPct = pct; lastAt = now
                            Library.update(app, id) { it.copy(pct = pct) }
                            NotificationManagerCompat.from(app).let { nm ->
                                try { nm.notify(nid, Notes.progress(app, title0, e.url, pct, cancel)) } catch (x: SecurityException) {}
                            }
                        }
                    }
                }
            } catch (x: CancellationException) {
                YoutubeDL.getInstance().destroyProcessById(pid)
                throw x
            }
            val line = resp.out.lineSequence().lastOrNull { it.startsWith("LGDONE\t") }
                ?: throw IllegalStateException(lastError(resp.err))
            val parts = line.split('\t')
            val (ext, vid, title, path) = listOf(parts[1], parts[2], parts[3], parts.drop(4).joinToString("\t"))
            val f = File(path)
            if (!f.exists()) throw IllegalStateException("brak pliku")
            val uri = publish(f, e.kind)
            Library.update(app, id) {
                it.copy(state = "done", pct = 100, title = title, uri = uri.toString(), name = f.name, size = f.length(),
                        key = "${ext.lowercase()} $vid", error = "")
            }
            Notes.done(app, nid, app.getString(R.string.dl_done), title)
            Jobs.recordDone(app, Library.all(app).first { it.id == id })
            Jobs.sync(app)
            return Result.success()
        } catch (x: CancellationException) {
            Library.update(app, id) { it.copy(state = "failed", error = "") }
            throw x
        } catch (x: Exception) {
            val raw = (x.message ?: x.toString()).let { lastError(it) }
            val msg = when {
                Regex("not a bot|Sign in to confirm|login required|cookies", RegexOption.IGNORE_CASE).containsMatchIn(raw) ->
                    app.getString(R.string.err_login)
                Regex("Unsupported URL", RegexOption.IGNORE_CASE).containsMatchIn(raw) -> app.getString(R.string.err_unsupported)
                Regex("HTTP Error 4\\d\\d|Incomplete YouTube ID|Invalid URL", RegexOption.IGNORE_CASE).containsMatchIn(raw) ->
                    app.getString(R.string.err_broken)
                Regex("Unable to download|timed out|resolve host|Network", RegexOption.IGNORE_CASE).containsMatchIn(raw) ->
                    app.getString(R.string.err_network)
                Regex("Private video|Video unavailable|removed|not available", RegexOption.IGNORE_CASE).containsMatchIn(raw) ->
                    app.getString(R.string.err_gone)
                else -> app.getString(R.string.err_other)      // bez komunikatów technicznych
            }
            android.util.Log.w("LinkGrabber", "download failed: $raw")
            if (Regex("Unsupported URL", RegexOption.IGNORE_CASE).containsMatchIn(raw)) {
                // zwykła strona bez filmu ani muzyki – zostaje jako zapisany link (otwiera się w przeglądarce)
                Library.update(app, id) { it.copy(kind = "link", state = "done", pct = 100, error = "") }
                Jobs.fillTitle(app, id, e.url)
                Jobs.sync(app)
                return Result.success()
            }
            Library.update(app, id) { it.copy(state = "failed", error = msg) }
            Notes.done(app, nid, app.getString(R.string.dl_failed), msg)
            Jobs.sync(app)        // link i tak trafi do zakładki Linki na komputerze
            return Result.failure()
        } finally {
            dir.deleteRecursively()
        }
    }

    /** Ostatnia linia „ERROR: …” z yt-dlp – krótko, bez śladu stosu. */
    private fun lastError(err: String): String =
        err.lineSequence().map { it.trim() }.lastOrNull { it.startsWith("ERROR") }?.removePrefix("ERROR:")?.trim()?.take(200)
            ?: err.lineSequence().map { it.trim() }.lastOrNull { it.isNotEmpty() }?.take(200) ?: "?"

    /** Plik do MediaStore: muzyka do Music/LinkGrabber, filmy do Movies/LinkGrabber (widać je w galerii i odtwarzaczu).
     *  Link prosto do obrazka albo innego pliku daje taki plik – wtedy Pictures albo Download, bo Android nie wpuści
     *  obrazka między filmy. */
    private fun publish(f: File, kind: String): android.net.Uri {
        val audio = kind == "audio"
        val mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(f.extension.lowercase())
            ?: if (audio) "audio/mp4" else "video/mp4"
        val vol = MediaStore.VOLUME_EXTERNAL_PRIMARY
        val (coll, folder) = when {
            mime.startsWith("audio/") -> MediaStore.Audio.Media.getContentUri(vol) to Environment.DIRECTORY_MUSIC
            mime.startsWith("video/") -> MediaStore.Video.Media.getContentUri(vol) to Environment.DIRECTORY_MOVIES
            mime.startsWith("image/") -> MediaStore.Images.Media.getContentUri(vol) to Environment.DIRECTORY_PICTURES
            else -> MediaStore.Downloads.getContentUri(vol) to Environment.DIRECTORY_DOWNLOADS
        }
        val cv = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, f.name)
            put(MediaStore.MediaColumns.MIME_TYPE, mime)
            put(MediaStore.MediaColumns.RELATIVE_PATH, "$folder/LinkGrabber")
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val r = app.contentResolver
        val uri = r.insert(coll, cv) ?: throw IllegalStateException("MediaStore")
        try {
            r.openOutputStream(uri)!!.use { out -> f.inputStream().use { it.copyTo(out, 1 shl 16) } }
            r.update(uri, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }, null, null)
        } catch (x: Exception) {
            r.delete(uri, null, null)
            throw x
        }
        return uri
    }
}

/** Link do zakładki Linki (przez Wi-Fi albo serwer) i pliki na komputer (tylko w domowym Wi-Fi). */
class SyncWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    private val app = ctx.applicationContext
    private val nid = 7311

    override suspend fun getForegroundInfo() =
        Notes.fg(nid, Notes.progress(app, app.getString(R.string.sync_title), "", -1, null))

    companion object {
        // wysyłka po pobraniu i okresowa mogą ruszyć naraz – jedna po drugiej, żeby link nie poszedł dwa razy
        private val lock = Mutex()
    }

    override suspend fun doWork(): Result = lock.withLock { withContext(Dispatchers.IO) { work() } }

    private suspend fun work(): Result {
        val store = Store(app)
        Notes.channels(app)
        // 0. baza (linki, historia, pobrane, obserwowane) – Wi-Fi albo serwer
        val db = DbSync.run(app)
        val res = when (db) {
            is DbSync.Result.Ok -> "ok"
            DbSync.Result.Unsupported -> "unsupported"
            DbSync.Result.NoTarget -> "none"
            is DbSync.Result.Failed -> "failed"
        }
        // znak dla komputera: niech od razu pobierze zmiany telefonu (przez serwer); starszy program – 404, bez szkody
        if (inputData.getBoolean("poke", false) && db is DbSync.Result.Ok) {
            store.targets().firstOrNull { it.kind == db.via }?.let { t -> runCatching { Hub.poke(t) } }
        }
        // 1. linki – tak jak „Zapisz” na stronie
        for (e in Library.all(app).filter { !it.linkSent }) {
            val r = Sender.send(store.targets(), listOf(e.url), Action.SAVE)
            if (r is SendResult.Done) Library.update(app, e.id) { it.copy(linkSent = true) }
        }
        // 2. pliki – tylko w sieci bez limitu (domowe Wi-Fi) i gdy jest kod Wi-Fi z programu
        val local = store.target(Kind.LOCAL)
        val pending = Library.all(app).filter { it.state == "done" && !it.synced && it.uri.isNotEmpty() }
        if (!store.syncFiles || local == null || pending.isEmpty() || metered()) return Result.success(workDataOf("res" to res))
        var foreground = false
        for (e in pending.reversed()) {
            if (!foreground) {
                runCatching { setForeground(Notes.fg(nid, Notes.progress(app, app.getString(R.string.sync_title), e.title, 0, null))) }
                foreground = true
            }
            when (val r = Uploader.upload(app, local, e) { p ->
                try {
                    NotificationManagerCompat.from(app).notify(nid, Notes.progress(app, app.getString(R.string.sync_title), e.title, p, null))
                } catch (x: SecurityException) {}
            }) {
                Uploader.Result.Sent -> {
                    store.syncUnsupported = false
                    Library.update(app, e.id) { it.copy(synced = true) }
                }
                Uploader.Result.Unsupported -> { store.syncUnsupported = true; break }
                Uploader.Result.Unreachable -> break          // nie jesteśmy w domu – następnym razem
                is Uploader.Result.Failed -> if (r.why == "file") Library.update(app, e.id) { it.copy(synced = true, uri = "") }
            }
        }
        return Result.success(workDataOf("res" to res))
    }

    private fun metered(): Boolean {
        val cm = app.getSystemService(ConnectivityManager::class.java)
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return true
        val wifiOn = runCatching { app.getSystemService(android.net.wifi.WifiManager::class.java).isWifiEnabled }.getOrDefault(true)
        return !wifiOn || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }
}
