# LinkGrabber na Androida

*Polski · [English](README.en.md)*

<p>
  <img src="../docs/screenshots/pl/android-main.png" width="200" alt="Ekran główny">
  <img src="../docs/screenshots/pl/android-share.png" width="200" alt="Okienko Udostępnij">
  <img src="../docs/screenshots/pl/android-links.png" width="200" alt="Linki i historia">
</p>

Mała aplikacja, która dodaje **LinkGrabbera do menu „Udostępnij”** na telefonie (TikTok, YouTube, Facebook,
przeglądarka i inne). Udostępniony link trafia do programu LinkGrabber na komputerze:

- **Zapisz** – link trafia do zakładki Linki,
- **Zapisz i pobierz** – jeśli prowadzi do filmu albo muzyki, program od razu go pobierze.

Aplikacja rozmawia z tymi samymi serwerami co strona na telefon: z LinkGrabberem w domowym Wi-Fi
i z Twoim własnym serwerem pośredniczącym (`serwer/lg_relay.py`). Nie korzysta z żadnych innych usług,
a serwerów nie trzeba zmieniać. Działa także przez zwykłe HTTP w domowym Wi-Fi, gdzie strony nie da się zainstalować.

Telefon może też **sam pobrać** film albo muzykę („Pobierz na telefon”), a gotowy plik w domowym Wi-Fi
**sam trafi na komputer** – do folderu pobierania LinkGrabbera i do jego historii.

Wymagania: Android 10 lub nowszy, usługi Google Play (do skanowania kodu QR).

---

## Instalacja na telefonie

1. Pobierz plik APK z zakładki [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases) (`…-arm64-v8a…`,
   ok. 58 MB – dla telefonów z procesorem 64-bitowym, czyli prawie wszystkich; `…-armeabi-v7a…` dla bardzo starych
   telefonów 32-bitowych) i przenieś go na telefon albo pobierz od razu na telefonie.
   Przenieś go kablem USB, przez Dysk Google albo komunikator (na e-mail plik jest za duży).
2. Na telefonie otwórz plik (np. w aplikacji *Pliki* → *Pobrane*).
3. Android zapyta o zgodę na instalację z tego źródła: **Ustawienia → Zezwalaj z tego źródła**, wróć i wybierz
   **Zainstaluj**.
4. Jeśli Google Play Protect pokaże ostrzeżenie o nieznanej aplikacji, wybierz **Więcej szczegółów → Zainstaluj mimo to**
   (to normalne przy instalacji z pliku APK, który budujesz sam).

Z komputera można też zainstalować przez kabel (włączone debugowanie USB w opcjach programisty):

```powershell
& "$env:ANDROID_HOME\platform-tools\adb.exe" install -r LinkGrabber.apk
```

## Konfiguracja (jednorazowo)

1. Na komputerze uruchom LinkGrabbera i otwórz okno **Z telefonu**. Pokaże się kod QR.
2. Na telefonie otwórz aplikację **LinkGrabber** i dotknij **Zeskanuj kod QR**. Skieruj aparat na kod.
3. Aplikacja rozpozna rodzaj kodu sama:
   - `http://<ip-komputera>:<port>/<klucz>/` – **Domowe Wi-Fi** (wbudowany serwer programu),
   - `https://<twój-serwer>/s/<klucz>/` – **Twój serwer** (poza domem).

   Gdy w programie jest skonfigurowany Twój serwer, okno „Z telefonu” pokazuje jego kod – to wystarcza i w domu,
   i poza domem. Kod Wi-Fi okno pokazuje, gdy serwera nie ma (wtedy wysyłanie działa tylko w domowym Wi-Fi).
   Aplikacja pamięta po jednym kodzie każdego rodzaju. Jeśli ma oba, najpierw próbuje Wi-Fi, a gdy komputer
   nie odpowiada (np. jesteś poza domem) – wysyła przez Twój serwer, gdzie link poczeka, aż komputer się włączy.
   Link nigdy nie idzie dwa razy.
4. Dotknij **Sprawdź połączenie**, żeby zobaczyć, czy adresy działają.

Adresów nie trzeba wpisywać ręcznie. Gdy zmienisz klucze w programie (albo LinkGrabber w Wi-Fi zmieni port),
po prostu zeskanuj kod jeszcze raz.

## Używanie

W dowolnej aplikacji wybierz **Udostępnij → LinkGrabber**. Na dole ekranu pojawi się okienko z linkiem
i dwoma przyciskami. Po wysłaniu zobaczysz krótki komunikat, a okienko samo się zamknie.

Aplikacja sama wyłuskuje link z udostępnionego tekstu (np. TikTok czy Facebook dokładają opis przed linkiem).

**Zapamiętaj wybór** – zaznacz pod przyciskami, a następnym razem link pójdzie od razu, bez pytania.
Zmienisz to w aplikacji LinkGrabber w sekcji **Po udostępnieniu** (*Pytaj za każdym razem / Od razu zapisz /
Od razu zapisz i pobierz*).

### Pobieranie na telefon

Pod przyciskami jest **Pobierz na telefon: Muzyka / Film**. Telefon pobiera sam (wbudowany yt-dlp z ffmpeg),
postęp widać w powiadomieniu (można anulować). Gotowe pliki:

- muzyka (M4A) – w folderze **Muzyka/LinkGrabber**,
- filmy (MP4, do 1080p) – w folderze **Filmy/LinkGrabber**,

więc widać je w galerii i odtwarzaczu muzyki. Przy pierwszym pobraniu aplikacja przygotowuje silnik
(kilka sekund) i raz na dobę aktualizuje yt-dlp.

Link trafia też do zakładki Linki w programie (przez Wi-Fi albo Twój serwer), a sam **plik jest wysyłany na komputer**,
gdy telefon jest w domowym Wi-Fi: do folderu pobierania programu (krótkie filmy – do „Krótkie filmy”), do historii
i do listy pobranych, więc program nie pobierze go drugi raz. Wysyłka rusza sama po pobraniu, przy otwarciu aplikacji
i co pół godziny w tle. Wyłączysz ją w aplikacji w sekcji **Na telefonie**, tam też jest lista pobrań ze stanem
(„na komputerze”, „czeka na domowe Wi-Fi”) i przyciski *Ponów* / *Wyślij teraz*.

Do wysyłania plików aplikacja potrzebuje **kodu domowego Wi-Fi**. Gdy w programie jest skonfigurowany Twój serwer,
w oknie „Z telefonu” naciśnij **Kod domowego Wi-Fi (aplikacja na Androida)** i zeskanuj go (kod serwera zostaje
zapamiętany obok). Wymaga to nowej wersji LinkGrabbera na komputerze – starsza nie przyjmuje plików, aplikacja wtedy
o tym napisze, a pliki poczekają.

YouTube czasem prosi o potwierdzenie „nie jesteś botem” – wtedy wybierz „Zapisz i pobierz”, a pobierze komputer.

W aplikacji jest też pole **Wyślij link** – do wklejenia linku ze schowka.

### Linki i historia (baza wspólna z komputerem)

Zakładka **Historia** na dolnym pasku pokazuje to samo co program na komputerze: **Linki**, **Historię pobranych**
i **Obserwowane** kanały, z wyszukiwaniem i filtrami (Film, Muzyka, Strony). Dotknij pozycji, żeby otworzyć link;
menu ⋮ pobiera ją na telefon. Przesunięcie w lewo usuwa (albo przestaje obserwować) – z możliwością cofnięcia;
usunięcie znika też na komputerze. Pliki pobrane na telefonie trafiają do wspólnej historii i listy pobranych.

Obie strony trzymają dane w lekkiej bazie SQLite i wymieniają tylko zmiany od ostatniego razu – w domowym Wi-Fi
bezpośrednio z programem, poza domem przez Twój serwer. Synchronizacja działa sama (po otwarciu aplikacji, po
pobraniu i co pół godziny); przeciągnięcie listy w dół robi to od razu. Wymaga nowszego LinkGrabbera na komputerze,
a poza domem – zaktualizowanego serwera (program wgrywa nowe pliki przy ponownej instalacji serwera).

Wygląd to Material 3: na Androidzie 12+ kolory z tapety (Material You), na starszych pomarańczowo-złota paleta
z ikony aplikacji. Jasny i ciemny motyw – jak w telefonie albo do wyboru w Ustawieniach.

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

Pliki APK (osobny dla każdego rodzaju procesora): `app\build\outputs\apk\release\app-arm64-v8a-release.apk`
(telefony), `app-armeabi-v7a-release.apk` (stare telefony 32-bitowe), `app-x86_64-release.apk` (emulator).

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
