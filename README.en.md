# LinkGrabber

*[Polski](README.md) · English*

Download music and videos and collect links from YouTube and 1700+ other sites.
A Windows program and an Android app. Each works on its own; once paired with a QR code they share links,
history and downloaded files.

<p>
  <img src="docs/screenshots/en/windows-download.png" width="560" alt="LinkGrabber for Windows – Download tab">
  <img src="docs/screenshots/en/android-main.png" width="190" alt="LinkGrabber for Android – main screen">
</p>

## Features

**Windows**

- downloads music (MP3, M4A, Opus, FLAC, WAV, OGG) and video (up to 4K) from a pasted link, the clipboard or drag and drop,
- the **Links** tab collects any links (articles, recipes, products) with titles and thumbnails,
- download history, followed channels with automatic downloads of new videos,
- links from the phone: in the home Wi-Fi or, optionally, through your own relay server from anywhere,
- Polish and English interface, light and dark theme.

**Android**

- **Share → LinkGrabber** in any app (YouTube, TikTok, Facebook, browser),
- downloads music and video straight to the phone (built-in yt-dlp and FFmpeg),
- optionally sends the link or the downloaded file to the computer and shows the computer's links and history.

## Screenshots

| Windows | |
|---|---|
| ![Download](docs/screenshots/en/windows-download.png) | ![Links](docs/screenshots/en/windows-links.png) |
| ![Settings](docs/screenshots/en/windows-settings.png) | ![About](docs/screenshots/en/windows-about.png) |

| Android | | | |
|---|---|---|---|
| ![Main screen](docs/screenshots/en/android-main.png) | ![Share](docs/screenshots/en/android-share.png) | ![Links and history](docs/screenshots/en/android-links.png) | ![Settings](docs/screenshots/en/android-settings.png) |

The screenshots show demo data only: open movies by the Blender Foundation (CC BY) and Wikipedia articles.
Full-size Google Play screenshots are in [docs/screenshots/google-play](docs/screenshots/google-play).

## What's in the repository

| Folder | What it is |
|---|---|
| `LinkGrabber.pyw` | the Windows program (Python + Tkinter) |
| `assets/` | icons, graphics, sound and window theme |
| `instalator/` | Windows installer (Inno Setup), PDF manual, third-party license list |
| `android/` | Android app (Kotlin + Jetpack Compose), see [android/README.en.md](android/README.en.md) |
| `serwer/` | optional self-hosted relay (phone links away from home), see [serwer/INSTRUCTIONS.en.md](serwer/INSTRUCTIONS.en.md) |
| `tests/` | tests |
| `docs/` | screenshots and release notes |

## Installation

**Windows 10/11:** download `LinkGrabber-1.0.0-Setup.exe` from [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases)
and run it. If Python or FFmpeg is missing, the installer downloads them from the official sources
(python.org, gyan.dev via GitHub) and verifies their checksums. Python libraries come from PyPI.

**Android 10 or newer:** download the APK from [Releases](https://github.com/dariuszolszewski92/LinkGrabber/releases):
`…-arm64-v8a…` for almost all phones, `…-armeabi-v7a…` for old 32-bit phones.
Details in [android/README.en.md](android/README.en.md).

## Building from source

**Windows:** Python 3.10+ with Tkinter, FFmpeg on `PATH`, then:

```powershell
pip install -r requirements.txt
```

```powershell
pythonw LinkGrabber.pyw
```

Installer: [instalator/zbuduj_instalator.bat](instalator/zbuduj_instalator.bat) (requires Inno Setup 6.7).
The script first refreshes the license list (`instalator/zbierz_licencje.py`).

**Android:** see [android/README.en.md](android/README.en.md#building-from-source). After changing libraries, run
`python android/zbierz_licencje.py` to refresh the license list shown in the app.

## License

LinkGrabber © 2026 Dariusz Olszewski.

LinkGrabber is free software: you can redistribute it and/or modify it under the terms of the
**GNU General Public License version 3** or (at your option) any later version, as published by the
Free Software Foundation. The full text is in [LICENSE](LICENSE).
This program is distributed WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
or FITNESS FOR A PARTICULAR PURPOSE.

The license covers the code, graphics and sounds in this repository, all of which are the author's own work.

**Additional permission (GPL-3.0 section 7).** As the author of the LinkGrabber code, I permit linking it with the
Google Play services and ML Kit libraries (`com.google.android.gms`, `com.google.mlkit`) used by the QR code scanner
in the Android app, and distributing the combination. This permission covers only the LinkGrabber code, not code
by other authors. Anyone who modifies the program may remove it from their version.

## Third-party components

LinkGrabber uses programs and libraries by other authors, each under its own license, including:
yt-dlp (Unlicense), FFmpeg (GPL), Python (PSF), Pillow, paramiko (LGPL-2.1), pystray (LGPL-3.0), sv-ttk, tkinterdnd2,
and in the Android app youtubedl-android (GPL-3.0) with Python and FFmpeg, AndroidX, Kotlin and Jetpack Compose (Apache-2.0).
Full list with license texts: [THIRD_PARTY_NOTICES.en.md](THIRD_PARTY_NOTICES.en.md).

## Privacy

The program and the app have no accounts, ads or analytics and send no data to the author.
Details: [PRIVACY.md](PRIVACY.md#linkgrabber-privacy-policy).

## Responsible use

LinkGrabber is a tool. Download only content you have the right to download: your own, freely licensed,
or content that the law of your country and the site's terms allow. You are responsible for how you use it.
