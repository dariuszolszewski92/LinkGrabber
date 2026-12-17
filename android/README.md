# LinkGrabber na Androida

*Polski · [English](README.en.md)*

Mała aplikacja, która dodaje **LinkGrabbera do menu „Udostępnij”** na telefonie (TikTok, YouTube, Facebook,
przeglądarka i inne). Działa samodzielnie: pobiera muzykę i filmy prosto na telefon. Jeśli używasz też LinkGrabbera
na komputerze, aplikacja może wysyłać tam linki i pobrane pliki oraz pokazywać linki i historię z komputera.

<p>
  <img src="../docs/screenshots/pl/android-main.png" width="200" alt="Ekran główny">
  <img src="../docs/screenshots/pl/android-share.png" width="200" alt="Okienko Udostępnij">
  <img src="../docs/screenshots/pl/android-links.png" width="200" alt="Linki i historia">
</p>

Wymagania: Android 10 lub nowszy; usługi Google Play do skanowania kodu QR (tylko do połączenia z komputerem).

Pełna instrukcja ze zrzutami ekranu: `LinkGrabber-instrukcja.pdf` (instaluje się razem z programem na Windows,
jest też w folderze `instalator/`).

---

## Instalacja na telefonie

1. Pobierz plik APK z zakładki [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases):
   * `…-android-64bit.apk` (nowsze telefony, ok. 58 MB) – pasuje do prawie każdego telefonu, weź ten;
   * `…-android-32bit.apk` (starsze telefony) – tylko gdy tamten się nie instaluje (telefon pisze, że aplikacja jest
     niezgodna). To wersja dla starych i najtańszych telefonów z 32-bitowym systemem.

   Który plik jest zainstalowany, widać w aplikacji: **Ustawienia → Wersja**.
2. Otwórz plik na telefonie (np. *Pliki → Pobrane*).
3. Android zapyta o zgodę na instalację z tego źródła: **Ustawienia → Zezwalaj z tego źródła**, wróć i wybierz
   **Zainstaluj**.
4. Jeśli Google Play Protect ostrzeże o nieznanej aplikacji, wybierz **Więcej szczegółów → Zainstaluj mimo to**.

Można też zainstalować przez kabel USB (włączone debugowanie USB w opcjach programisty):

```powershell
& "$env:ANDROID_HOME\platform-tools\adb.exe" install -r LinkGrabber.apk
```

## Używanie

W dowolnej aplikacji wybierz **Udostępnij → LinkGrabber**. Na dole ekranu pojawi się okienko z linkiem. Wybierz
**Muzyka**, **Film** albo **Link** i dotknij:

- **Pobierz** – telefon pobiera sam (wbudowany yt-dlp z FFmpeg); postęp widać w powiadomieniu, można anulować,
- **Zapisz tylko link** – link zostaje w aplikacji,
- **Pobierz na komputerze** – link trafia do LinkGrabbera na komputerze, który go pobierze (wymaga połączenia).

Aplikacja sama wyłuskuje link z udostępnionego tekstu (TikTok czy Facebook dokładają przed nim opis).
Na ekranie głównym jest też pole do wklejenia linku.

Gotowe pliki:

- muzyka (M4A) – w folderze **Muzyka/LinkGrabber**,
- filmy (MP4, do 1080p) – w folderze **Filmy/LinkGrabber**,

więc widać je w galerii i odtwarzaczu muzyki. Przy pierwszym pobraniu aplikacja przygotowuje silnik (kilka sekund),
a potem raz na dobę aktualizuje yt-dlp.

YouTube czasem prosi o potwierdzenie „nie jesteś botem” – wtedy wybierz **Pobierz na komputerze**.

## Połączenie z komputerem (opcjonalne)

1. Na komputerze uruchom LinkGrabbera i otwórz okno **Z telefonu**. Pokaże się kod QR.
2. W aplikacji otwórz **Ustawienia → Połącz (kod QR)** i skieruj aparat na kod.
3. Aplikacja sama rozpozna rodzaj kodu:
   - `http://<ip-komputera>:<port>/<klucz>/` – **W domu (Wi-Fi)**, wbudowany serwer programu,
   - `https://<twój-serwer>/s/<klucz>/` – **Poza domem**, Twój serwer pośredniczący.

   Aplikacja pamięta po jednym kodzie każdego rodzaju. Jeśli ma oba, najpierw próbuje Wi-Fi, a gdy komputer nie
   odpowiada, wysyła przez Twój serwer, gdzie link poczeka, aż komputer się włączy. Link nigdy nie idzie dwa razy.
4. Dotknij **Sprawdź**, żeby zobaczyć, czy adresy działają.

Gdy zmienisz klucze w programie (albo LinkGrabber w Wi-Fi zmieni port), po prostu zeskanuj kod jeszcze raz.

### Pliki na komputer

Gdy telefon jest w domowym Wi-Fi, każdy pobrany **plik jest kopiowany na komputer**: do folderu pobierania programu,
do jego historii i listy pobranych, więc program nie pobierze go drugi raz. Kopiowanie rusza po pobraniu, przy
otwarciu aplikacji i co pół godziny w tle. Wyłączysz je w Ustawieniach opcją
**Kopiuj pobrane pliki na komputer, gdy jestem w domu**.

Do kopiowania plików potrzebny jest **kod domowego Wi-Fi**. Gdy w programie jest skonfigurowany Twój serwer,
w oknie „Z telefonu” naciśnij **Kod domowego Wi-Fi (aplikacja na Androida)** i zeskanuj także ten kod.

### Zrzuty ekranu

Opcja **Wspólny schowek zrzutów ekranu** (Ustawienia, domyślnie włączona): zrzut zrobiony na komputerze trafia do
schowka telefonu i do folderu **Obrazy/LinkGrabber**, a zrzut z telefonu – do schowka na komputerze i do folderu
„Zrzuty ekranu” w folderze pobierania programu. Działa w domowym Wi-Fi i przez Twój serwer.

### Linki i historia (wspólne z komputerem)

Zakładka **Historia** na dolnym pasku pokazuje to samo co program: **Linki**, **Historię** i **Obserwowane** kanały,
z wyszukiwaniem i filtrami (Film, Muzyka, Strony). Dotknij pozycji, żeby otworzyć link; menu ⋮ pobiera ją na
telefon. Przesunięcie w lewo usuwa (albo przestaje obserwować) – z możliwością cofnięcia; usunięcie znika też
na komputerze.

Obie strony trzymają dane w lekkiej bazie SQLite i wymieniają tylko zmiany od ostatniego razu – w domowym Wi-Fi
bezpośrednio z programem, poza domem przez Twój serwer. Synchronizacja działa sama (po otwarciu aplikacji, po
pobraniu i co pół godziny); przeciągnięcie listy w dół robi to od razu.

---

## Budowanie ze źródeł

Projekt: Kotlin + Jetpack Compose, Android Gradle Plugin 9, Gradle 9 (wrapper w projekcie).

Potrzebne: Android Studio (zawiera JDK) albo JDK 17+ i Android SDK. Ścieżkę do SDK podaje zmienna `ANDROID_HOME`
albo plik `local.properties` (`sdk.dir=...`), który Android Studio tworzy samo.

W Android Studio: **File → Open** → folder `android`, potem **Build → Generate App Bundles or APKs → Build APK(s)**.

Z wiersza poleceń (w folderze `android`):

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
```

```powershell
.\gradlew.bat assembleRelease
```

Pliki APK (osobny dla każdego rodzaju procesora) w `app\build\outputs\apk\release\`:
`LinkGrabber-X.Y.Z-android-64bit.apk` (arm64-v8a, prawie wszystkie telefony),
`LinkGrabber-X.Y.Z-android-32bit.apk` (armeabi-v7a, stare telefony 32-bitowe) i
`LinkGrabber-X.Y.Z-android-x86_64.apk` (emulator).

Testy (parser linków i kodów QR):

```powershell
.\gradlew.bat testDebugUnitTest
```

Test wysyłki do prawdziwego serwera – uruchom `serwer/lg_relay.py` lokalnie i podaj adres strony:

```powershell
$env:LG_PAGE_URL = "http://127.0.0.1:8787/s/<klucz>/"; .\gradlew.bat testDebugUnitTest
```

### Emulator

Na tym komputerze jest wirtualny telefon `LinkGrabber_Test` (Android 16 z Google Play). Uruchomisz go
w Android Studio (**Device Manager**) albo poleceniem:

```powershell
& "$env:ANDROID_HOME\emulator\emulator.exe" -avd LinkGrabber_Test
```

Program na komputerze jest widziany z emulatora pod adresem `10.0.2.2`.

### Podpis aplikacji

Bez dodatkowej konfiguracji APK jest podpisany kluczem debug z tego komputera (`%USERPROFILE%\.android\debug.keystore`).
To wystarcza do instalacji na własnym telefonie. Aktualizacja (instalacja nowszej wersji na starszą) wymaga tego
samego klucza – jeśli zbudujesz aplikację na innym komputerze, najpierw odinstaluj starą wersję.

Własny, stały klucz: utwórz go poleceniem `keytool` (jest w `jbr\bin` Android Studio), np.

```powershell
& "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v -keystore linkgrabber.jks -alias linkgrabber -keyalg RSA -keysize 2048 -validity 10000
```

i obok `settings.gradle.kts` zapisz plik `keystore.properties`:

```
storeFile=linkgrabber.jks
storePassword=...
keyAlias=linkgrabber
keyPassword=...
```

Oba pliki są w `.gitignore` – nie udostępniaj ich.

## Jak to działa (protokół)

Aplikacja robi dokładnie to, co strona na telefon: wysyła formularz
`POST <adres strony>` (`application/x-www-form-urlencoded`) z polami
`u` – tekst z linkami, `a` – `save` albo `dl`. Serwer odpowiada `303` z nagłówkiem
`Location: …/?s=ok|saved|bad`. Odpowiedź `404` oznacza nieaktualny klucz (trzeba zeskanować kod ponownie).
Ten sam protokół obsługują `LinkGrabber.pyw` (klasa `PhoneLink`) i `serwer/lg_relay.py`.

Wysyłanie plików (tylko serwer programu w domowym Wi-Fi, nowsze wersje):
`GET <adres strony>upload?name=&size=&kind=&url=` → `{"have": true|false}` (czy plik już jest) oraz
`POST <adres strony>upload` z nagłówkami `X-LG-Name`, `X-LG-Url`, `X-LG-Title`, `X-LG-Kind` (`audio`|`video`),
`X-LG-Key` (klucz archiwum, np. `youtube <id>`; wartości zakodowane jak w adresie) i plikiem w treści → `{"ok": true}`.
Starszy program odpowiada `404` – pliki czekają.

Synchronizacja bazy: `POST <adres strony>sync` z JSON `{"dev", "after", "changes": [...]}` →
`{"cursor", "changes", "more"}`. Zmiana to `{"t": links|history|archive|watch, "id", "m": czas w ms, "d": urządzenie,
"x": 0|1 (usunięta), "v": {pola}}`; przy konflikcie wygrywa nowsza (`m`, potem `d`). Tak samo działa w programie
(`PhoneLink`, Wi-Fi) i na serwerze (`serwer/lgdb.py`, klucz wysyłania lub odbioru). Starsze wersje odpowiadają `404`.

| Plik | Co robi |
| --- | --- |
| `app/src/main/java/.../ShareActivity.kt` | okienko z menu Udostępnij |
| `app/src/main/java/.../MainActivity.kt` | ekran główny: dolny pasek, zakładka Pobierz (wklej link, zapisane) |
| `app/src/main/java/.../Settings.kt` | zakładka Ustawienia: kody QR, motyw, język, uprawnienia, informacje |
| `app/src/main/java/.../Sender.kt` | wysyłka (najpierw Wi-Fi, potem serwer) |
| `app/src/main/java/.../Work.kt` | pobieranie na telefon (yt-dlp) i wysyłka w tle |
| `app/src/main/java/.../Uploader.kt` | wysyłanie pliku na komputer |
| `app/src/main/java/.../Library.kt` | lista pobrań na telefonie |
| `app/src/main/java/.../Db.kt` | baza SQLite i synchronizacja (jak `serwer/lgdb.py`) |
| `app/src/main/java/.../History.kt` | zakładka Historia: Linki / Historia / Obserwowane |
| `app/src/main/java/.../Thumbs.kt` | miniatury na listach |
| `app/src/main/java/.../Links.kt` | wyłuskiwanie linków i rozpoznawanie kodów QR |
| `app/src/main/java/.../Store.kt` | zapamiętane adresy i wybór |
| `app/src/main/java/.../Theme.kt` | kolory (Material You / paleta z ikony), jasny i ciemny tryb |

---

## Licencja

LinkGrabber © 2026 Dariusz Olszewski, na licencji GNU GPL w wersji 3 lub nowszej ([LICENSE](../LICENSE)),
z dodatkowym zezwoleniem na łączenie z bibliotekami usług Google Play i ML Kit (opis w [README.md](../README.md#licencja)).

Aplikacja zawiera youtubedl-android (GPL-3.0) z Pythonem i FFmpeg oraz biblioteki AndroidX i Kotlin (Apache-2.0).
Pełny spis: *Ustawienia → Informacje → Licencje open source* w aplikacji, plik
[app/src/main/assets/licencje.txt](app/src/main/assets/licencje.txt) i [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

Kod źródłowy: https://github.com/dariuszolszewski92/LinkGrabber
