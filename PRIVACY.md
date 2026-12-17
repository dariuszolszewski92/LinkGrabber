# Polityka prywatności LinkGrabber

Obowiązuje od 17 grudnia 2026 r. Dotyczy programu LinkGrabber na Windows i aplikacji LinkGrabber na Androida
(wersja 1.0.0 i nowsze). *English version below.*

## W skrócie

* LinkGrabber nie ma kont, reklam ani statystyk użycia.
* **Autor nie otrzymuje żadnych Twoich danych.** Nie ma serwera autora, do którego cokolwiek trafia.
* Linki, historia i pliki zostają na Twoim telefonie i komputerze. Trafiają też na Twój własny serwer pośredniczący,
  jeśli go skonfigurujesz.

## Jakie dane przetwarza aplikacja i gdzie trafiają

| Dane | Gdzie są przechowywane | Dokąd są wysyłane |
|---|---|---|
| Linki, które udostępniasz lub wklejasz | na urządzeniu | na Twój komputer z LinkGrabberem (domowe Wi-Fi) albo na Twój własny serwer pośredniczący, jeśli go skonfigurujesz |
| Historia pobranych, lista linków, obserwowane kanały | na urządzeniu (baza SQLite) | synchronizowane z Twoim komputerem, bezpośrednio albo przez Twój serwer |
| Pobrane pliki muzyki i filmów | Android: foldery *Muzyka/LinkGrabber* i *Filmy/LinkGrabber*; Windows: wybrany folder | na Twój komputer, tylko w domowym Wi-Fi i tylko jeśli ta opcja jest włączona |
| Zrzuty ekranu telefonu | folder *Obrazy* na telefonie | do schowka Twojego komputera, tylko jeśli włączysz wspólny schowek |
| Adresy i klucze połączenia z komputerem (z kodu QR) | na urządzeniu | nigdzie; służą tylko do łączenia z Twoim komputerem i serwerem |
| Dane logowania SSH do Twojego serwera (Windows, konfiguracja serwera) | nie są zapisywane | tylko na Twój serwer, w czasie instalacji serwera |

## Połączenia z innymi serwisami

* **Serwisy, z których pobierasz** (np. YouTube): przy pobieraniu aplikacja łączy się bezpośrednio z serwisem,
  z którego pochodzi link. Ten serwis widzi Twój adres IP i pobierane materiały zgodnie ze swoją polityką prywatności.
* **Aktualizacje yt-dlp:** aplikacja na Androida raz na dobę sprawdza nową wersję yt-dlp na GitHubie. Program na Windows
  robi to w PyPI, jeśli ta opcja jest włączona.
* **Miniatury filmów:** program pobiera je z serwerów serwisu, z którego pochodzi link (np. `i.ytimg.com`).
* **Skaner kodów QR (Android):** korzysta z usług Google Play (ML Kit). Obraz z aparatu jest analizowany na telefonie.
  Google może zbierać dane diagnostyczne o działaniu tej usługi, zgodnie z
  [warunkami ML Kit](https://developers.google.com/ml-kit/terms) i [Polityką prywatności Google](https://policies.google.com/privacy).
* **Kopia zapasowa Androida:** jeśli masz włączoną kopię zapasową w telefonie, system może zapisać w niej ustawienia
  aplikacji, łącznie z adresami i kluczami połączenia. Taka kopia podlega zasadom Google.

## Uprawnienia na Androidzie

| Uprawnienie | Po co |
|---|---|
| Internet, stan sieci, stan i zmiana Wi-Fi | wysyłanie linków i plików, pobieranie, rozpoznanie domowego Wi-Fi |
| Aparat | skanowanie kodu QR z programu na komputerze |
| Muzyka, filmy, obrazy (pliki multimedialne) | zapis i odczyt pobranych plików, zrzuty ekranu do wspólnego schowka |
| Praca w tle, uruchamianie po starcie telefonu | pobieranie i wysyłka w tle, stałe połączenie z komputerem |

Aplikacja nie ma dostępu do kontaktów, lokalizacji, mikrofonu ani SMS-ów.

## Twoje dane i ich usuwanie

Wszystkie dane są u Ciebie, więc to Ty nimi zarządzasz:
* Android: *Ustawienia systemu → Aplikacje → LinkGrabber → Pamięć → Wyczyść dane* albo odinstalowanie aplikacji.
  Pobrane pliki zostają w folderach Muzyka i Filmy, dopóki ich nie usuniesz.
* Windows: deinstalator pyta, czy usunąć dane programu. Pobrane pliki nie są usuwane.
* Twój serwer pośredniczący: dane usuwasz na swoim serwerze. Linki czekają na nim najwyżej 30 dni.

## Dzieci

Aplikacja nie jest skierowana do dzieci poniżej 13 lat i nie zbiera świadomie ich danych.

## Zmiany i kontakt

Zmiany tej polityki będą publikowane w tym pliku w repozytorium https://github.com/dariuszolszewski92/LinkGrabber.
Pytania: zgłoszenie w zakładce [Issues](https://github.com/dariuszolszewski92/LinkGrabber/issues).
Administrator: Dariusz Olszewski, autor aplikacji.

---

# LinkGrabber Privacy Policy

Effective 17 December 2026. Applies to the LinkGrabber Windows program and the LinkGrabber Android app
(version 1.0.0 and later).

## Summary

* No accounts, no ads, no usage analytics.
* **The author receives none of your data.** There is no author-operated server.
* Links, history and files stay on your phone and your computer. They also go to your own relay server
  if you set one up.

## Data the app handles

* **Links you share or paste:** stored on the device. Sent only to your own computer running LinkGrabber (home Wi-Fi)
  or to your own self-hosted relay server, if configured.
* **Download history, link list, followed channels:** stored on the device (SQLite). Synced with your computer,
  directly or through your own server.
* **Downloaded music and videos:** saved to *Music/LinkGrabber* and *Movies/LinkGrabber* (Android) or the chosen folder
  (Windows). Copied to your computer only on your home Wi-Fi, and only if that option is on.
* **Phone screenshots:** sent to your computer's clipboard only if you turn on the shared clipboard.
* **Connection addresses and keys (from the QR code):** stored on the device and used only to reach your own
  computer and server.
* **SSH credentials for your server (Windows, relay setup):** not stored. Sent only to your server during setup.

## Connections to other services

* **Sites you download from** (e.g. YouTube): the app connects directly to them. They see your IP address under
  their own privacy policies.
* **yt-dlp updates:** the Android app checks GitHub once a day. The Windows program checks PyPI, if enabled.
* **Video thumbnails:** fetched from the source site's servers.
* **QR scanner (Android):** uses Google Play services (ML Kit). Camera images are processed on the device.
  Google may collect diagnostic data about the service under the [ML Kit terms](https://developers.google.com/ml-kit/terms)
  and the [Google Privacy Policy](https://policies.google.com/privacy).
* **Android backup:** if device backup is on, Android may back up the app settings, including connection addresses
  and keys, under Google's terms.

## Android permissions

Internet, network and Wi-Fi state are used to send links and files, to download, and to detect your home Wi-Fi.
Camera is used to scan the pairing QR code. Media access (music, video, images) is used to save and read downloads
and to share screenshots to your computer. Background work and start at boot are used for background downloads and
the computer connection. The app has no access to contacts, location, microphone or SMS.

## Deleting your data

All data is under your control. On Android, clear the app's storage or uninstall it. On Windows, the uninstaller
offers to remove program data. On your relay server, delete it there; links are kept there for at most 30 days.
Downloaded files are never deleted automatically.

## Children

The app is not directed at children under 13 and does not knowingly collect their data.

## Changes and contact

Changes are published in this file at https://github.com/dariuszolszewski92/LinkGrabber.
Questions: open an [issue](https://github.com/dariuszolszewski92/LinkGrabber/issues). Controller: Dariusz Olszewski, the app's author.
