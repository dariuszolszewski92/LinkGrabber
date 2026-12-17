# LinkGrabber for Android

*[Polski](README.md) · English*

A small app that adds **LinkGrabber to the Share menu** of your phone (TikTok, YouTube, Facebook, the browser
and others). It works on its own: it downloads music and videos straight to the phone. If you also use
LinkGrabber on a computer, the app can send links and downloaded files there and show the computer's links and history.

<p>
  <img src="../docs/screenshots/en/android-main.png" width="200" alt="Main screen">
  <img src="../docs/screenshots/en/android-share.png" width="200" alt="Share sheet">
  <img src="../docs/screenshots/en/android-links.png" width="200" alt="Links and history">
</p>

Requirements: Android 10 or newer; Google Play services for scanning the QR code (only needed to pair with a computer).

---

## Installing

1. Download the APK from [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases):
   * `…-android-64bit.apk` (newer phones, about 58 MB) – fits almost every phone, take this one;
   * `…-android-32bit.apk` (older phones) – only if the first one won't install (the phone says the
     app isn't compatible). It is for old and very cheap phones with a 32-bit system.

   The app shows which one is installed in **Settings → Version**.
2. Open the file on the phone (for example *Files → Downloads*).
3. Android asks for permission to install from this source: **Settings → Allow from this source**, go back and tap
   **Install**.
4. If Google Play Protect warns about an unknown app, choose **More details → Install anyway**.

You can also install over USB (USB debugging enabled in developer options):

```powershell
& "$env:ANDROID_HOME\platform-tools\adb.exe" install -r LinkGrabber.apk
```

## Using

In any app choose **Share → LinkGrabber**. A sheet with the link appears at the bottom of the screen. Pick
**Music**, **Video** or **Link** and tap:

- **Download** – the phone downloads it itself (built-in yt-dlp with FFmpeg); progress is shown in a notification
  and can be cancelled,
- **Save link only** – the link is kept in the app,
- **Download on computer** – the link goes to LinkGrabber on the computer, which downloads it (needs pairing).

The app extracts the link from the shared text by itself (TikTok or Facebook add a description in front of it).
The main screen also has a field for pasting a link.

Finished files:

- music (M4A) – in **Music/LinkGrabber**,
- video (MP4, up to 1080p) – in **Movies/LinkGrabber**,

so they show up in the gallery and music player. On the first download the app prepares its engine (a few seconds)
and then updates yt-dlp once a day.

YouTube sometimes asks you to confirm you are not a bot – then choose **Download on computer**.

## Pairing with the computer (optional)

1. On the computer, start LinkGrabber and open the **From phone** window. It shows a QR code.
2. In the app open **Settings → Connect (QR code)** and point the camera at the code.
3. The app recognises the kind of code by itself:
   - `http://<computer-ip>:<port>/<key>/` – **At home (Wi-Fi)**, the program's built-in server,
   - `https://<your-server>/s/<key>/` – **Away from home**, your own relay server.

   The app remembers one code of each kind. With both, it tries Wi-Fi first and, when the computer does not answer,
   sends through your server, where the link waits until the computer is on. A link is never sent twice.
4. Tap **Check** to see whether the addresses work.

After changing keys in the program (or when LinkGrabber changes its Wi-Fi port), just scan the code again.

### Files to the computer

When the phone is on the home Wi-Fi, each downloaded **file is copied to the computer**: to the program's download
folder, its history and its list of downloaded items, so the program won't download it again. Copying starts after
the download, when the app opens and every half hour in the background. Turn it off with
**Copy downloads to the computer when I'm at home** in Settings.

Copying files needs the **home Wi-Fi code**. If your own server is set up in the program, press
**Home Wi-Fi code (Android app)** in the "From phone" window and scan it as well.

### Links and history (shared with the computer)

The **History** tab in the bottom bar shows the same data as the program: **Links**, **History** and
**Followed** channels, with search and filters (Video, Music, Pages). Tap an item to open the link; the ⋮ menu
downloads it to the phone. Swipe left to remove it (or stop following), with undo; removal also happens on the computer.

Both sides keep their data in a small SQLite database and exchange only the changes since last time – directly over
the home Wi-Fi, or through your server away from home. Sync runs by itself (when the app opens, after a download and
every half hour); pulling the list down does it right away.

---

## Building from source

Kotlin + Jetpack Compose, Android Gradle Plugin 9, Gradle 9 (wrapper included).

You need Android Studio (it includes a JDK) or JDK 17+ and the Android SDK. Point to the SDK with the `ANDROID_HOME`
variable or a `local.properties` file (`sdk.dir=...`), which Android Studio creates itself.

In Android Studio: **File → Open** → the `android` folder, then **Build → Generate App Bundles or APKs → Build APK(s)**.

From the command line (in the `android` folder):

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
```

```powershell
.\gradlew.bat assembleRelease
```

APKs (one per CPU type) in `app\build\outputs\apk\release\`: `LinkGrabber-X.Y.Z-android-64bit.apk`
(arm64-v8a, almost all phones), `LinkGrabber-X.Y.Z-android-32bit.apk` (armeabi-v7a, old 32-bit phones)
and `LinkGrabber-X.Y.Z-android-x86_64.apk` (emulator).

Tests (link and QR code parser):

```powershell
.\gradlew.bat testDebugUnitTest
```

Test against a real relay – run `serwer/lg_relay.py` locally and pass the page address:

```powershell
$env:LG_PAGE_URL = "http://127.0.0.1:8787/s/<key>/"; .\gradlew.bat testDebugUnitTest
```

In the Android emulator the computer running LinkGrabber is reachable at `10.0.2.2`.

### Signing

Without extra configuration the APK is signed with the local debug key (`%USERPROFILE%\.android\debug.keystore`).
That is enough for your own phone. Updating an installed app requires the same key – if you build on another
computer, uninstall the old version first.

Your own permanent key: create it with `keytool` (in Android Studio's `jbr\bin`), for example

```powershell
& "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v -keystore linkgrabber.jks -alias linkgrabber -keyalg RSA -keysize 2048 -validity 10000
```

and next to `settings.gradle.kts` save `keystore.properties`:

```
storeFile=linkgrabber.jks
storePassword=...
keyAlias=linkgrabber
keyPassword=...
```

Both files are in `.gitignore` – never share them.

## How it works (protocol)

The app does exactly what the phone web page does: it sends a form
`POST <page address>` (`application/x-www-form-urlencoded`) with fields
`u` – text containing links, `a` – `save` or `dl`. The server answers `303` with
`Location: …/?s=ok|saved|bad`. A `404` means the key is out of date (scan the code again).
The same protocol is served by `LinkGrabber.pyw` (class `PhoneLink`) and `serwer/lg_relay.py`.

Sending files (only the program's server on the home Wi-Fi):
`GET <page address>upload?name=&size=&kind=&url=` → `{"have": true|false}` (whether the file is already there) and
`POST <page address>upload` with headers `X-LG-Name`, `X-LG-Url`, `X-LG-Title`, `X-LG-Kind` (`audio`|`video`),
`X-LG-Key` (archive key, e.g. `youtube <id>`; values URL-encoded) and the file as the body → `{"ok": true}`.
Older programs answer `404` – files wait.

Database sync: `POST <page address>sync` with JSON `{"dev", "after", "changes": [...]}` →
`{"cursor", "changes", "more"}`. A change is `{"t": links|history|archive|watch, "id", "m": time in ms, "d": device,
"x": 0|1 (deleted), "v": {fields}}`; on conflict the newer one wins (`m`, then `d`). It works the same in the program
(`PhoneLink`, Wi-Fi) and on the relay (`serwer/lgdb.py`, send or receive key). Older versions answer `404`.

| File | What it does |
| --- | --- |
| `app/src/main/java/.../ShareActivity.kt` | the Share sheet |
| `app/src/main/java/.../MainActivity.kt` | main screen: bottom bar, Download tab (paste a link, saved items) |
| `app/src/main/java/.../Settings.kt` | Settings tab: QR codes, theme, language, permissions, about |
| `app/src/main/java/.../LicensesActivity.kt` | open-source licenses screen |
| `app/src/main/java/.../Sender.kt` | sending (Wi-Fi first, then the relay) |
| `app/src/main/java/.../Work.kt` | downloading on the phone (yt-dlp) and background jobs |
| `app/src/main/java/.../Uploader.kt` | sending a file to the computer |
| `app/src/main/java/.../Library.kt` | list of downloads on the phone |
| `app/src/main/java/.../Db.kt` | SQLite database and sync (like `serwer/lgdb.py`) |
| `app/src/main/java/.../History.kt` | History tab: Links / History / Followed |
| `app/src/main/java/.../Thumbs.kt` | thumbnails in the lists |
| `app/src/main/java/.../Links.kt` | link extraction and QR code recognition |
| `app/src/main/java/.../Store.kt` | saved addresses and choices |
| `app/src/main/java/.../Theme.kt` | colours (Material You / palette from the icon), light and dark mode |

---

## License

LinkGrabber © 2026 Dariusz Olszewski, licensed under the GNU GPL version 3 or later ([LICENSE](../LICENSE)),
with an additional permission for linking with the Google Play services and ML Kit libraries
(see [README.en.md](../README.en.md#license)).

The app contains youtubedl-android (GPL-3.0) with Python and FFmpeg, and the AndroidX and Kotlin libraries (Apache-2.0).
Full list: *Settings → About → Open-source licenses* in the app,
[app/src/main/assets/licencje.txt](app/src/main/assets/licencje.txt) and [THIRD_PARTY_NOTICES.en.md](../THIRD_PARTY_NOTICES.en.md).

Source code: https://github.com/dariuszolszewski92/LinkGrabber
