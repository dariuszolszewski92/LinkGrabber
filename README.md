# LinkGrabber

Pobieranie muzyki i filmów oraz zbieranie linków z YouTube i ponad 1700 innych serwisów.
Program na Windows i aplikacja na Androida. Każda działa samodzielnie, a po sparowaniu kodem QR wymieniają się linkami,
historią i pobranymi plikami.

*Polski · [English](README.en.md)*

<p>
  <img src="docs/screenshots/pl/windows-download.png" width="560" alt="LinkGrabber na Windows – zakładka Pobieranie">
  <img src="docs/screenshots/pl/android-main.png" width="190" alt="LinkGrabber na Androida – ekran główny">
</p>

## Zrzuty ekranu

| Windows | |
|---|---|
| ![Pobieranie](docs/screenshots/pl/windows-download.png) | ![Linki](docs/screenshots/pl/windows-links.png) |
| ![Ustawienia](docs/screenshots/pl/windows-settings.png) | ![O programie](docs/screenshots/pl/windows-about.png) |

| Android | | | |
|---|---|---|---|
| ![Ekran główny](docs/screenshots/pl/android-main.png) | ![Udostępnij](docs/screenshots/pl/android-share.png) | ![Linki i historia](docs/screenshots/pl/android-links.png) | ![Ustawienia](docs/screenshots/pl/android-settings.png) |

Na zrzutach są wyłącznie dane pokazowe: otwarte filmy Blender Foundation (CC BY) i artykuły z Wikipedii.
Zrzuty w pełnym rozmiarze do Google Play: [docs/screenshots/google-play](docs/screenshots/google-play).

## Co jest w repozytorium

| Folder | Co to jest |
|---|---|
| `LinkGrabber.pyw` | program na Windows (Python + Tkinter) |
| `assets/` | ikony, grafiki, dźwięk i motyw okna programu |
| `instalator/` | instalator Windows (Inno Setup), instrukcja PDF, spis licencji składników |
| `android/` | aplikacja na Androida (Kotlin + Jetpack Compose), opis w [android/README.md](android/README.md) |
| `serwer/` | opcjonalny własny serwer pośredniczący (linki z telefonu poza domem), opis w [serwer/INSTRUKCJA.md](serwer/INSTRUKCJA.md) |
| `tests/` | testy |
| `docs/` | zrzuty ekranu i notatki do wydania |

## Instalacja

**Windows 10/11:** pobierz `LinkGrabber-1.0.0-Setup.exe` z zakładki [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases)
i uruchom. Jeśli na komputerze nie ma Pythona albo FFmpeg, instalator pobierze je z oficjalnych źródeł
(python.org, gyan.dev przez GitHub) i sprawdzi ich sumy kontrolne. Biblioteki Pythona pobiera z PyPI.

**Android 10 lub nowszy:** pobierz plik APK z zakładki [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases):
`…-arm64-v8a…` dla prawie wszystkich telefonów albo `…-armeabi-v7a…` dla starych telefonów 32-bitowych.
Szczegóły są w [android/README.md](android/README.md).

## Budowanie ze źródeł

**Windows:** Python 3.10+ z Tkinterem, FFmpeg w `PATH`, potem:

```powershell
pip install -r requirements.txt
```

```powershell
pythonw LinkGrabber.pyw
```

Instalator: [instalator/zbuduj_instalator.bat](instalator/zbuduj_instalator.bat) (wymaga Inno Setup 6.7).
Skrypt najpierw odświeża spis licencji (`instalator/zbierz_licencje.py`).

**Android:** opis w [android/README.md](android/README.md#budowanie-ze-źródeł). Po każdej zmianie bibliotek uruchom
`python android/zbierz_licencje.py`. Skrypt odświeży spis licencji pokazywany w aplikacji.

## Licencja

LinkGrabber © 2026 Dariusz Olszewski.

LinkGrabber jest wolnym oprogramowaniem: możesz go rozpowszechniać i zmieniać na warunkach
**GNU General Public License w wersji 3** lub (według uznania) dowolnej późniejszej, opublikowanej przez
Free Software Foundation. Pełny tekst licencji znajduje się w pliku [LICENSE](LICENSE).
Program jest rozpowszechniany BEZ JAKIEJKOLWIEK GWARANCJI, nawet domyślnej gwarancji przydatności handlowej
albo przydatności do określonego celu.

Licencja obejmuje kod, grafiki i dźwięki z tego repozytorium. Wszystkie są dziełem autora.

**Dodatkowe zezwolenie (GPL-3.0, sekcja 7).** Jako autor kodu LinkGrabbera zezwalam na łączenie go z bibliotekami
usług Google Play i ML Kit (`com.google.android.gms`, `com.google.mlkit`), używanymi przez skaner kodów QR
w aplikacji na Androida, oraz na rozpowszechnianie takiego połączenia. Zezwolenie dotyczy tylko kodu LinkGrabbera,
nie kodu innych autorów. Każdy, kto zmienia program, może je usunąć ze swojej wersji.

## Składniki innych autorów

LinkGrabber korzysta z programów i bibliotek innych autorów, każdego na jego własnej licencji, między innymi:
yt-dlp (Unlicense), FFmpeg (GPL), Python (PSF), Pillow, paramiko (LGPL-2.1), pystray (LGPL-3.0), sv-ttk, tkinterdnd2,
a w aplikacji na Androida youtubedl-android (GPL-3.0) z Pythonem i FFmpeg, AndroidX, Kotlin i Jetpack Compose (Apache-2.0).
Pełny spis z tekstami licencji: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Prywatność

Program i aplikacja nie mają kont, reklam ani statystyk i nie wysyłają autorowi żadnych danych.
Szczegóły: [PRIVACY.md](PRIVACY.md).

## Odpowiedzialne używanie

LinkGrabber jest narzędziem. Pobieraj tylko treści, do których masz prawo: własne, na wolnych licencjach
albo takie, na które pozwala prawo Twojego kraju i regulamin serwisu. Odpowiedzialność za sposób użycia ponosi
użytkownik.

---

## English

Full English version: [README.en.md](README.en.md).

LinkGrabber downloads music and videos and collects links from YouTube and 1700+ other sites. It ships as
a Windows program (`LinkGrabber.pyw`, installer in `instalator/`) and an Android app (`android/`). Each works on its
own; pairing them with a QR code lets them exchange links, history and downloaded files. An optional self-hosted relay
server lives in `serwer/`.

**License:** © 2026 Dariusz Olszewski. LinkGrabber is free software under the **GNU GPL version 3 or (at your option)
any later version**; see [LICENSE](LICENSE). It comes WITHOUT ANY WARRANTY. The license covers the code, graphics and
sounds in this repository, all of which are the author's own work.

**Additional permission (GPL-3.0 section 7):** as the author of the LinkGrabber code, I permit linking it with the
Google Play services and ML Kit libraries used by the Android QR code scanner, and distributing the combination.
This permission covers only the LinkGrabber code. Anyone who modifies the program may remove it from their version.

Third-party components and their licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Privacy policy: [PRIVACY.md](PRIVACY.md). Download only content you have the right to download.
