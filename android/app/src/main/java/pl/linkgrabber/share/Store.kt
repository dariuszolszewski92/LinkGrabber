package pl.linkgrabber.share

import android.content.Context

/** Co zrobić z linkiem: pole „a” formularza na stronie (save – tylko zakładka Linki, dl – też pobierz). */
enum class Action(val form: String) { SAVE("save"), DL("dl") }

/** Ustawienia aplikacji: dwa adresy z kodów QR i domyślny wybór po udostępnieniu. */
class Store(context: Context) {
    private val p = context.getSharedPreferences("lg", Context.MODE_PRIVATE)

    fun target(kind: Kind): Target? = p.getString(key(kind), null)?.let { Target(kind, it) }

    /** W kolejności prób: najpierw domowe Wi-Fi (szybko i bez pośrednika), potem serwer. */
    fun targets(): List<Target> = listOfNotNull(target(Kind.LOCAL), target(Kind.RELAY))

    fun save(t: Target) = p.edit().putString(key(t.kind), t.url).apply()

    fun remove(kind: Kind) = p.edit().remove(key(kind)).apply()

    /** null = pytaj za każdym razem. */
    var defaultAction: Action?
        get() = when (p.getString("default", null)) {
            "save" -> Action.SAVE
            "dl" -> Action.DL
            else -> null
        }
        set(v) = p.edit().putString("default", v?.form).apply()

    /** Wysyłać pliki pobrane na telefonie do LinkGrabbera na komputerze (w domowym Wi-Fi). */
    var syncFiles: Boolean
        get() = p.getBoolean("sync_files", true)
        set(v) = p.edit().putBoolean("sync_files", v).apply()

    /** Program na komputerze nie zna jeszcze odbierania plików (starsza wersja). */
    var syncUnsupported: Boolean
        get() = p.getBoolean("sync_unsupported", false)
        set(v) = p.edit().putBoolean("sync_unsupported", v).apply()

    var ytdlpChecked: Long
        get() = p.getLong("ytdlp_checked", 0)
        set(v) = p.edit().putLong("ytdlp_checked", v).apply()

    /** Ostatnia udana synchronizacja bazy (ms) i wynik ostatniej próby: ok | failed | unsupported | none. */
    var lastDbSync: Long
        get() = p.getLong("db_sync", 0)
        set(v) = p.edit().putLong("db_sync", v).apply()

    var lastDbSyncResult: String
        get() = p.getString("db_sync_res", "") ?: ""
        set(v) = p.edit().putString("db_sync_res", v).apply()

    /** Ostatnio wybrany rodzaj: audio | video | link. */
    var kind: String
        get() = p.getString("kind", null)?.takeIf { it == "audio" || it == "video" || it == "link" } ?: "video"
        set(v) = p.edit().putString("kind", v).apply()

    /** Ostatni pobrany/wysłany link – żeby nie wklejał się ze schowka drugi raz. */
    var lastUrl: String?
        get() = p.getString("last_url", null)
        set(v) = p.edit().putString("last_url", v).apply()

    /** Wspólny schowek zrzutów ekranu z komputerem (działa, gdy telefon jest połączony z programem). */
    var clipShare: Boolean
        get() = p.getBoolean("clip_share", true)
        set(v) = p.edit().putBoolean("clip_share", v).apply()

    /** Stan wymiany z komputerem: ostatni znany zrzut i znak synchronizacji – osobno dla Wi-Fi i serwera. */
    fun hubSeen(kind: Kind): Pair<String?, String> =
        p.getString("hub_clip_" + key(kind), null) to (p.getString("hub_sync_" + key(kind), "") ?: "")

    fun setHubSeen(kind: Kind, clip: String, sync: String) =
        p.edit().putString("hub_clip_" + key(kind), clip).putString("hub_sync_" + key(kind), sync).apply()

    /** Id (czas w ms) ostatniego zrzutu z komputera wstawionego do schowka i ostatniego wysłanego zrzutu telefonu. */
    var clipApplied: Long
        get() = p.getLong("clip_applied", 0)
        set(v) = p.edit().putLong("clip_applied", v).apply()

    var shotSent: Long
        get() = p.getLong("shot_sent", 0)
        set(v) = p.edit().putLong("shot_sent", v).apply()

    /** Czy już raz zapytano o dostęp do plików (drugi raz tylko z Ustawień). */
    var askedFiles: Boolean
        get() = p.getBoolean("asked_files", false)
        set(v) = p.edit().putBoolean("asked_files", v).apply()

    private fun key(kind: Kind) = if (kind == Kind.LOCAL) "local" else "relay"
}
