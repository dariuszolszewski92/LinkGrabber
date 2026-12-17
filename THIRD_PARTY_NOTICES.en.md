# Third-party components

*[Polski](THIRD_PARTY_NOTICES.md) · English*

LinkGrabber uses programs and libraries by other authors. Each is available under its own license.
The full lists with license texts:

| App | Full list | Where the user sees it |
|---|---|---|
| Windows | [instalator/licencje.txt](instalator/licencje.txt) | the license page of the installer, `LICENCJE.txt` in the program folder, the **Licenses** button on the *About* tab |
| Android | [android/app/src/main/assets/licencje.txt](android/app/src/main/assets/licencje.txt) | *Settings → About → Open-source licenses* |

## Windows

The installer contains only LinkGrabber's own files. Python, FFmpeg and libraries are not bundled: when needed, the
installer downloads them from their official sources (python.org, FFmpeg builds from gyan.dev via GitHub, PyPI).
The program runs FFmpeg as a separate process.

| Component | License |
|---|---|
| Python 3.15, Tcl/Tk 9.0 | PSF-2.0, TCL (BSD-style) |
| FFmpeg 9.1 (gyan.dev, essentials) | GPL-3.0 |
| yt-dlp, yt-dlp-ejs | Unlicense (yt-dlp-ejs: Unlicense AND MIT AND ISC) |
| mutagen | GPL-2.0-or-later |
| paramiko | LGPL-2.1 |
| pystray | LGPL-3.0 |
| certifi | MPL-2.0 |
| requests, bcrypt, PyNaCl | Apache-2.0 |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| Pillow | MIT-CMU |
| sv-ttk (also the theme copy in `assets/motyw`), tkinterdnd2, brotli, charset-normalizer, six, urllib3 | MIT |
| tkdnd (in tkinterdnd2) | TCL/BSD-style |
| darkdetect, idna, websockets, pycparser | BSD-3-Clause |
| invoke | BSD-2-Clause |
| pycryptodomex | BSD-2-Clause, Public Domain |
| cffi | MIT-0 |

The installer is built with Inno Setup (its license places no obligations on the installers it builds).

## Android

The APK contains all components. The main ones:

| Component | License |
|---|---|
| youtubedl-android 0.18.1 (library, common, ffmpeg) | **GPL-3.0** |
| inside it: Python 3.12 with OpenSSL, SQLite, zlib, ncurses, readline and others | PSF-2.0, Apache-2.0, … (readline, gdbm: GPL-3.0) |
| inside it: FFmpeg 7.1 (`--enable-gpl --enable-version3`) with x264, x265, libvpx, dav1d, Opus and others | **GPL-3.0-or-later** (x264, x265, Xvid: GPL-2.0-or-later) |
| inside it: yt-dlp, mutagen, pycryptodomex, QuickJS | Unlicense, GPL-2.0-or-later, BSD-2-Clause/Unlicense, MIT |
| AndroidX, Jetpack Compose, Kotlin, kotlinx-coroutines, Jackson, Apache Commons | Apache-2.0 |
| Google Play services, ML Kit (QR code scanner) | proprietary Google libraries: Android SDK License, ML Kit Terms of Service |

The full list has 153 Java/Kotlin libraries and 73 native components, each with its version, license and source address.

Because the APK contains GPL-3.0 components, the whole Android app is distributed under the terms of GPL-3.0.
The LinkGrabber code carries an additional permission for linking with the Google libraries, described in
[README.en.md](README.en.md#license).

## Source code of GPL and LGPL components

As required by GPL-3.0 (section 6), the source code corresponding to the distributed binaries is available here:

* **LinkGrabber**: this repository, tag `v1.0.0`.
* **youtubedl-android 0.18.1** (with Python, FFmpeg and the libraries inside): https://github.com/yausername/youtubedl-android
  (releases published as `io.github.junkfood02.youtubedl-android`).
* **Termux package build recipes** (Python, FFmpeg and their libraries): https://github.com/termux/termux-packages
* **FFmpeg**: https://ffmpeg.org/download.html (Android: 7.1, Windows: 9.1, https://www.gyan.dev/ffmpeg/builds/).

Each GitHub release also includes source archives of these components in the versions used, so the source stays
available from the same place as the binaries even if other projects move.
