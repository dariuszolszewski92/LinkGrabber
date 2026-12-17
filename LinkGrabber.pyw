import colorsys
import glob
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import types
import time
import tkinter as tk
import urllib.request
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageChops, ImageDraw, ImageTk

yt_dlp = None  # wczytywany za ekranem powitalnym (import trwa ok. sekundy)

APP_NAME = "LinkGrabber"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Dariusz Olszewski"
FROZEN = getattr(sys, "frozen", False)          # uruchomiony jako LinkGrabber.exe
APP_FILE = sys.executable if FROZEN else os.path.abspath(__file__)
APP_DIR = os.path.dirname(APP_FILE)
ASSETS = os.path.join(getattr(sys, "_MEIPASS", APP_DIR), "assets")
SERVER_DIR = os.path.join(getattr(sys, "_MEIPASS", APP_DIR), "serwer")    # LinkGrabber Relay na VPS


DATA_FILES = ("ustawienia.json", "lista.json", "pobrane.txt", "linki.json", "historia.json", "obserwowane.json",
              "miniatury", "kopie", "lib", "linkgrabber.db")


def _data_dir():
    """Ustawienia i baza zawsze w %APPDATA%\\LinkGrabber – folder programu nie należy do użytkownika
    (w Program Files jest tylko do odczytu). Program niczego nie zapisuje obok siebie."""
    d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
    os.makedirs(d, exist_ok=True)
    old = APP_DIR
    # dane z wcześniejszych wersji, które trzymały je obok programu – skopiuj raz, oryginałów nie ruszaj
    if (os.path.normcase(old) != os.path.normcase(d) and os.path.exists(os.path.join(old, "ustawienia.json"))
            and not os.path.exists(os.path.join(d, "ustawienia.json"))):
        for name in DATA_FILES:
            src, dst = os.path.join(old, name), os.path.join(d, name)
            try:
                if os.path.isdir(src):
                    shutil.copytree(src, dst, dirs_exist_ok=True)
                elif os.path.isfile(src):
                    shutil.copy2(src, dst)
            except OSError:
                pass
    return d


DATA_DIR = _data_dir()
LIB_DIR = os.path.join(DATA_DIR, "lib")         # nowsze yt-dlp pobrane przyciskiem „Aktualizuj yt-dlp”
ICON_ICO = os.path.join(ASSETS, "icon.ico")
ICON_PNG = os.path.join(ASSETS, "icon.png")
SPLASH_PNG = os.path.join(ASSETS, "splash.png")
WITRAZ_JPG = os.path.join(ASSETS, "witraz.jpg")    # witraż w tle (motyw)
DONE_WAV = os.path.join(ASSETS, "gotowe.wav")
THEME_TCL = os.path.join(ASSETS, "motyw", "sv.tcl")
CFG_PATH = os.path.join(DATA_DIR, "ustawienia.json")
LIST_PATH = os.path.join(DATA_DIR, "lista.json")
ARCHIVE_PATH = os.path.join(DATA_DIR, "pobrane.txt")
LINKS_PATH = os.path.join(DATA_DIR, "linki.json")
THUMB_DIR = os.path.join(DATA_DIR, "miniatury")
HIST_PATH = os.path.join(DATA_DIR, "historia.json")
WATCH_PATH = os.path.join(DATA_DIR, "obserwowane.json")
DB_PATH = os.path.join(DATA_DIR, "linkgrabber.db")     # linki, historia, pobrane, obserwowane (SQLite)
BACKUP_DIR = os.path.join(DATA_DIR, "kopie")
BACKUP_KEEP = 40
SINGLE_PORT = 47653
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "LinkGrabber"
OLD_RUN_NAMES = ("YTPobieracz",)
CFG_VER = 2
MAX_PARALLEL = 16


def ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def installed_ytdlp_version():
    try:
        from importlib.metadata import version
        return version("yt-dlp")
    except Exception:
        pass
    try:
        import importlib.util
        spec = importlib.util.find_spec("yt_dlp")
        with open(os.path.join(spec.submodule_search_locations[0], "version.py"), encoding="utf-8") as f:
            return re.search(r"__version__ = '([^']+)'", f.read()).group(1)
    except Exception:
        return ""


def lib_wheel():
    """Najnowsze yt-dlp z folderu lib/ – jeśli jest nowsze od wbudowanego."""
    best = None
    for w in glob.glob(os.path.join(LIB_DIR, "yt_dlp-*.whl")):
        v = ver_tuple(os.path.basename(w).split("-")[1])
        if not best or v > best[0]:
            best = (v, w)
    if best and best[0] > ver_tuple(installed_ytdlp_version()):
        return best[1]
    return None


class _WheelFirst:
    """Importuje yt_dlp z pobranego pliku .whl (działa też w LinkGrabber.exe)."""
    def __init__(self, wheel):
        self.wheel = wheel

    def find_spec(self, name, path=None, target=None):
        if name == "yt_dlp":
            from importlib.machinery import PathFinder
            return PathFinder.find_spec(name, [self.wheel])
        if name.startswith("yt_dlp."):
            from importlib.machinery import PathFinder
            return PathFinder.find_spec(name, path)
        return None


def ensure_ytdlp():
    global yt_dlp
    if yt_dlp is None:
        w = lib_wheel()
        finder = None
        if w:
            finder = _WheelFirst(w)
            sys.meta_path.insert(0, finder)
        try:
            import yt_dlp as m
        except Exception:
            if not finder:
                raise
            sys.meta_path.remove(finder)
            for k in [k for k in sys.modules if k == "yt_dlp" or k.startswith("yt_dlp.")]:
                del sys.modules[k]
            import yt_dlp as m
        yt_dlp = m
    return yt_dlp


def set_db_dir(d):
    """Folder bazy: linki.json, miniatury, historia pobranych i kopie. Pobrane pliki NIE trafiają tutaj."""
    global ARCHIVE_PATH, LINKS_PATH, THUMB_DIR, BACKUP_DIR, HIST_PATH, WATCH_PATH
    d = d or DATA_DIR
    ARCHIVE_PATH = os.path.join(d, "pobrane.txt")
    HIST_PATH = os.path.join(d, "historia.json")
    WATCH_PATH = os.path.join(d, "obserwowane.json")
    LINKS_PATH = os.path.join(d, "linki.json")
    THUMB_DIR = os.path.join(d, "miniatury")
    BACKUP_DIR = os.path.join(d, "kopie")


# ====================================================================== język
LANG = "pl"

EN = {
    "⟳ Synchronizuj": "⟳ Sync",
    "Synchronizuję z telefonem…": "Syncing with the phone…",
    "Zsynchronizowano – telefon pobierze zmiany za chwilę": "Synced – the phone will get the changes in a moment",
    "Zsynchronizowano – telefon pobierze zmiany, gdy połączy się z Wi-Fi": "Synced – the phone will get the changes when it connects to Wi-Fi",
    "Nie udało się połączyć z serwerem – telefon dostanie zmiany, gdy wróci połączenie": "Could not reach the server – the phone will get the changes when the connection is back",
    "Zrzut ekranu z telefonu jest w schowku – wklej go (Ctrl+V)": "Screenshot from the phone is on the clipboard – paste it (Ctrl+V)",
    "Zrzut ekranu wysłany na telefon": "Screenshot sent to the phone",
    "Wspólny schowek zrzutów ekranu z telefonem": "Shared screenshot clipboard with the phone",
    "Wybierz folder, w którym program ma zapisywać pobrane pliki.\nMożesz go później zmienić w Ustawieniach.":
        "Choose the folder where the program should save downloaded files.\nYou can change it later in Settings.",
    "Folder na pobrane pliki": "Folder for downloaded files",
    "Nie wybrano folderu na pobrane pliki – wybierz go w Ustawieniach":
        "No folder chosen for downloaded files – choose it in Settings",
    "Zrzut ekranu z telefonu jest w schowku (Ctrl+V) i w folderze „Zrzuty ekranu”":
        "Screenshot from the phone is on the clipboard (Ctrl+V) and in the “Zrzuty ekranu” folder",
    "Zrzuty ekranu": "Screenshots",
    "Z telefonu: schowek (Ctrl+V) i folder „Zrzuty ekranu” w folderze pobierania. Z komputera (Win+Shift+S): telefon, Obrazy/LinkGrabber.":
        "From the phone: clipboard (Ctrl+V) and the “Zrzuty ekranu” folder in the download folder. "
        "From the computer (Win+Shift+S): the phone, Pictures/LinkGrabber.",
    # zakładki
    "Pobieranie": "Download",
    "Linki": "Links",
    "Ustawienia": "Settings",
    "O programie": "About",
    # ekran powitalny
    "Ładowanie modułów…": "Loading modules…",
    "Wczytywanie obsługiwanych serwisów…": "Loading supported sites…",
    "Przygotowanie interfejsu…": "Preparing the interface…",
    "Przywracanie listy…": "Restoring the list…",
    "Gotowe": "Ready",
    # pobieranie
    "Wklej link do utworu, filmu lub playlisty…": "Paste a link to a song, video or playlist…",
    "Wklej": "Paste",
    "Wszystko": "All",
    "Tytuł": "Title",
    "Czas": "Length",
    "Status": "Status",
    "⬇  Pobierz jako audio": "⬇  Download as audio",
    "⬇  Pobierz jako wideo": "⬇  Download as video",
    "⏸  Wstrzymaj": "⏸  Pause",
    "▶  Wznów": "▶  Resume",
    "⏸  Wstrzymaj wszystko": "⏸  Pause all",
    "▶  Wznów wszystko": "▶  Resume all",
    "Zaznacz": "Check",
    "Odznacz": "Uncheck",
    "Otwórz w przeglądarce": "Open in browser",
    "Otwórz folder": "Open folder",
    "Usuń z listy": "Remove from list",
    "Wyczyść pobrane": "Clear downloaded",
    "Folder": "Folder",
    "⬇   Pobierz": "⬇   Download",
    "Zaznaczone: {n}": "Selected: {n}",
    "Pobrano {a} z {b}": "Downloaded {a} of {b}",
    "Zaznacz coś na liście": "Select something on the list",
    "Wczytuję…": "Loading…",
    "Już jest na liście": "Already on the list",
    "Dodano sam utwór – link pochodzi z playlisty. Całą playlistę wczytasz prawym przyciskiem → „Wczytaj całą playlistę”.":
        "Added just this item – the link came from a playlist. To load the whole playlist, right-click → “Load the whole playlist”.",
    "☰  Wczytaj całą playlistę": "☰  Load the whole playlist",
    "Zaznacz pozycję dodaną z linku do playlisty": "Select an item that was added from a playlist link",
    "Brak materiału do pobrania – link zapisany w zakładce Linki":
        "Nothing to download – link saved in the Links tab",
    "Błąd: {e}": "Error: {e}",
    "nieznany": "unknown",
    "Playlista": "Playlist",
    "Playlista ({n})": "Playlist ({n})",
    "Film": "Video",
    "✓ Pobrano wcześniej": "✓ Downloaded before",
    "✓ Pobrano (audio)": "✓ Downloaded (audio)",
    "✓ Pobrano (wideo)": "✓ Downloaded (video)",
    "Oczekuje…": "Waiting…",
    "Wstrzymano · {p}% · kliknij, aby wznowić": "Paused · {p}% · click to resume",
    "Przetwarzanie…": "Processing…",
    "Konwersja…": "Converting…",
    "zostało {t}": "{t} left",
    "część {n}": "part {n}",
    "Pobieranie nie powiodło się": "Download failed",
    "Trwa pobieranie ({n}). Zamknąć program?\nPobieranie wznowisz po ponownym uruchomieniu.":
        "Downloads in progress ({n}). Close the program?\nYou can resume them after restarting.",
    # okno pobierania
    "Pobierz": "Download",
    "Pobierz {n} pozycji": "Download {n} items",
    "Pobierz zaznaczone": "Download selected",
    "♪   Audio": "♪   Audio",
    "▶   Wideo": "▶   Video",
    "Format": "Format",
    "Jakość": "Quality",
    "Najlepsza": "Best",
    "Najlepsza ({h}p)": "Best ({h}p)",
    "Zapamiętaj i nie pytaj ponownie": "Remember and don't ask again",
    "Anuluj": "Cancel",
    # linki
    "Wklej link, aby go zapisać, lub wpisz tekst, aby szukać…": "Paste a link to save it, or type to search…",
    "Usuń": "Delete",
    "Przeglądarka": "Browser",
    "Wczytaj do pobierania": "Load for download",
    "Rodzaj": "Type",
    "Dodano": "Added",
    "Plik bazy był uszkodzony – przywrócono kopię {f}.": "The database file was damaged – backup {f} restored.",
    "Eksportuj bazę linków": "Export link database",
    "Importuj bazę linków": "Import link database",
    "Baza linków": "Link database",
    "Wszystkie pliki": "All files",
    "Eksport": "Export",
    "Import": "Import",
    "Zapisano {n} linków do:\n{p}": "Saved {n} links to:\n{p}",
    "Nie udało się wczytać pliku:\n{e}": "Could not read the file:\n{e}",
    "to nie jest baza linków": "this is not a link database",
    "Dodano {a} nowych linków.\nPominięto {b} (już były w bazie).":
        "Added {a} new links.\nSkipped {b} (already in the database).",
    # ustawienia
    "Ogólne": "General",
    "Język": "Language",
    "Automatycznie": "Automatic",
    "Motyw": "Theme",
    "systemowy": "system",
    "jasny": "light",
    "ciemny": "dark",
    "Uruchamiaj z systemem Windows (w tle)": "Start with Windows (in background)",
    "Dźwięk po zakończeniu pobierania": "Play a sound when downloads finish",
    "Zamknięcie okna chowa program do zasobnika": "Closing the window hides to the tray",
    "Pokaż zakładkę Linki": "Show the Links tab",
    "Pytaj o format przed pobraniem": "Ask for format before downloading",
    "Zapisuj każdy skopiowany link w Linkach": "Save every copied link in Links",
    "Folder pobierania": "Download folder",
    "Równolegle": "Parallel",
    "Cookies z": "Cookies from",
    "brak": "none",
    "Okładka w pliku": "Embed cover art",
    "Metadane i rozdziały": "Metadata and chapters",
    "Napisy (wideo)": "Subtitles (video)",
    "Wytnij niemuzyczne fragmenty (SponsorBlock)": "Cut non-music parts (SponsorBlock)",
    "Playlisty do osobnych folderów": "Playlists into separate folders",
    "Folder bazy": "Database folder",
    "Eksportuj…": "Export…",
    "Importuj…": "Import…",
    "Przywróć z kopii…": "Restore from backup…",
    "Folder kopii": "Backups folder",
    "Folder bazy linków (np. OneDrive)": "Link database folder (e.g. OneDrive)",
    "Wybierz inny folder niż folder pobranych plików.": "Choose a folder other than the download folder.",
    "W tym folderze jest już baza linków.\nPołączyć ją z obecną? (nic nie zostanie usunięte)":
        "This folder already contains a link database.\nMerge it with the current one? (nothing will be deleted)",
    "Baza jest teraz w:\n{d}\n\nLinków w bazie: {n}": "The database is now in:\n{d}\n\nLinks in database: {n}",
    "Nie udało się zmienić autostartu:\n{e}": "Could not change autostart:\n{e}",
    # o programie
    "Pobieranie muzyki i filmów oraz zbieranie linków – YouTube i ponad 1700 innych serwisów.":
        "Download music and videos and collect links – YouTube and 1700+ other sites.",
    "Wersja {v}": "Version {v}",
    "nie znaleziono": "not found",
    "Folder programu": "Program folder",
    "Aktualizuj yt-dlp": "Update yt-dlp",
    "Przewodnik (F1)": "Guide (F1)",
    "Instrukcja (PDF)": "Manual (PDF, Polish)",
    "Aktualizuję…": "Updating…",
    "Błąd aktualizacji": "Update failed",
    "Działa dzięki yt-dlp i FFmpeg.": "Powered by yt-dlp and FFmpeg.",
    "Nie znaleziono FFmpeg – konwersja do MP3 i łączenie wideo nie zadziała.\nZainstaluj: winget install Gyan.FFmpeg":
        "FFmpeg not found – MP3 conversion and video merging will not work.\nInstall: winget install Gyan.FFmpeg",
    # zasobnik
    "Pokaż": "Show",
    "Zakończ": "Quit",
    "Link dodany do listy pobierania": "Link added to the download list",
    "Pobrano: {t}": "Downloaded: {t}",
    # przewodnik
    "Witaj w LinkGrabber": "Welcome to LinkGrabber",
    "Krótki przewodnik pokaże, co i gdzie jest. Zajmie pół minuty.\nStrzałki ← → lub przyciski poniżej, Esc – zakończ.":
        "A short guide will show you where everything is. It takes half a minute.\n"
        "Arrow keys ← → or the buttons below, Esc – close.",
    "1. Wklej link": "1. Paste a link",
    "2. Lista i zaznaczanie": "2. List and selection",
    "Tu pojawiają się utwory, filmy i całe playlisty – z tytułem, czasem i miniaturą. Lista zostaje po zamknięciu programu.\nKliknij wiersz, aby go zaznaczyć. Kliknięcie nagłówka playlisty zaznacza całą.":
        "Songs, videos and whole playlists appear here – with title, length and thumbnail. "
        "The list stays after you close the program.\n"
        "Click a row to check it. Clicking a playlist header checks the whole playlist.",
    "3. Prawy przycisk myszy": "3. Right mouse button",
    "4. Pobierz": "4. Download",
    "Pobiera zaznaczone pozycje. Przed pobraniem zapyta: audio czy wideo, format i jakość – i zapamięta wybór.":
        "Downloads the checked items. It asks first: audio or video, format and quality – and remembers your choice.",
    "5. Postęp": "5. Progress",
    "6. Folder": "6. Folder",
    "Otwiera folder z pobraną muzyką i filmami.": "Opens the folder with your downloaded music and videos.",
    "7. Linki": "7. Links",
    "Wersja programu, aktualizacja yt-dlp i ten przewodnik.": "Program version, yt-dlp update and this guide.",
    "Gotowe!": "All set!",
    "Przewodnik możesz otworzyć ponownie klawiszem F1 lub w zakładce O programie.":
        "You can open the guide again with F1 or in the About tab.",
    "Dalej": "Next",
    "Wstecz": "Back",
    "Pomiń": "Skip",
    # nowości 1.3
    "Autor: {a}": "Author: {a}",
    "Licencje": "Licenses",
    "Wolne oprogramowanie na licencji GNU GPL v3 lub nowszej. Bez gwarancji.":
        "Free software under the GNU GPL v3 or later. No warranty.",
    "Błąd sieci – ponowienie za {sec} s ({n}/{m})": "Network error – retrying in {sec} s ({n}/{m})",
    "Ctrl+Alt+D dodaje link ze schowka (w każdym programie)": "Ctrl+Alt+D adds the copied link (in any program)",
    "Wykonawca – tytuł": "Artist – title",
    "Kanał – tytuł": "Channel – title",
    "Data – tytuł": "Date – title",
    "Numer – tytuł (playlisty)": "Number – title (playlists)",
    "Nazwa pliku": "File name",
    "Harmonogram": "Schedule",
    "Limit prędkości": "Speed limit",
    "MB/s (0 = bez limitu)": "MB/s (0 = no limit)",
    "Limit tylko w godzinach": "Limit only between",
    "Pobieraj tylko w godzinach": "Download only between",
    "Sprawdzaj obserwowane co": "Check followed every",
    "godz.": "h",
    "Zaplanowano · start o {h}": "Scheduled · starts at {h}",
    "Historia pobrań": "Download history",
    "Historia pobrań…": "Download history…",
    "Szukaj w historii…": "Search history…",
    "Pobrano": "Downloaded",
    "Usuń z historii": "Remove from history",
    "Plik został przeniesiony lub usunięty.": "The file has been moved or deleted.",
    "Odtwórz": "Play",
    "Pokaż w folderze": "Show in folder",
    "Ten plik nie został jeszcze pobrany": "This file hasn't been downloaded yet",
    "audio": "audio",
    "wideo": "video",
    "✂  Pobierz fragment…": "✂  Download a clip…",
    "☰  Podziel na rozdziały": "☰  Split into chapters",
    "Pobierz fragment": "Download a clip",
    "Od": "From",
    "Do": "To",
    "np. 1:20 lub 1:02:03 · puste „Do” = do końca": "e.g. 1:20 or 1:02:03 · empty “To” = until the end",
    "Nieprawidłowy czas – wpisz np. 1:20": "Invalid time – enter e.g. 1:20",
    "Wczytaj linki z pliku…": "Load links from a file…",
    "Pliki tekstowe": "Text files",
    "Nie znaleziono linków": "No links found",
    "Wczytuję {n} linków…": "Loading {n} links…",
    "W schowku nie ma linku": "There is no link on the clipboard",
    "⟳  Obserwuj – nowe pobieraj jako audio": "⟳  Follow – download new ones as audio",
    "⟳  Obserwuj – nowe pobieraj jako wideo": "⟳  Follow – download new ones as video",
    "Przestań obserwować": "Stop following",
    "Sprawdź obserwowane teraz": "Check followed now",
    "Sprawdzam…": "Checking…",
    "Obserwuję „{t}” – zapamiętano {n} pozycji": "Following “{t}” – {n} existing items remembered",
    "Nowe w obserwowanych „{t}”: {n}": "New in followed “{t}”: {n}",
    "Zaktualizowano do {v}": "Updated to {v}",
    "Zaktualizowano yt-dlp do wersji {v}.\nUruchomić program ponownie teraz?":
        "yt-dlp has been updated to {v}.\nRestart the program now?",
    "{v} (dostępna {n})": "{v} ({n} available)",
    "{v} – najnowsza": "{v} – up to date",
    "Wklej tu link z YouTube, CDA, TVP, SoundCloud i ponad 1700 innych serwisów.\nWystarczy też skopiować link w przeglądarce (Ctrl+C) – program sam go złapie. Możesz też przeciągnąć link lub plik .txt z linkami na okno albo nacisnąć Ctrl+Alt+D w dowolnym programie.":
        "Paste a link from YouTube, SoundCloud, Vimeo and 1700+ other sites here.\n"
        "You can also just copy a link in your browser (Ctrl+C) – the program will catch it. "
        "You can also drag a link or a .txt file with links onto the window, or press Ctrl+Alt+D in any program.",
    "Menu pod prawym przyciskiem: pobierz jako audio lub wideo, tylko fragment albo z podziałem na rozdziały, wstrzymaj, wznów, odtwórz, pokaż w folderze, historia pobrań (Ctrl+H).":
        "Right-click menu: download as audio or video, just a clip or split into chapters, pause, resume, "
        "play, show in folder, download history (Ctrl+H).",
    "Przy każdym pobieranym pliku pojawi się pasek postępu z prędkością i pozostałym czasem.\nKliknij pasek, aby wstrzymać lub wznowić pobieranie. Gotowe pliki są wyróżnione kolorem.":
        "Each download gets a progress bar with speed and time left.\n"
        "Click the bar to pause or resume. Finished files are highlighted.",
    "Każdy wklejony lub skopiowany link trafia do zakładki Linki – z miniaturą. Możesz do niego wrócić i pobrać go później. Prawy przycisk na kanale lub playliście – Obserwuj: nowe filmy pobiorą się same.":
        "Every pasted or copied link goes to the Links tab – with a thumbnail. You can come back and download it "
        "later. Right-click a channel or playlist – Follow: new videos will download by themselves.",
    "Folder pobierania, język, motyw, start z Windows, liczba równoczesnych pobrań, nazwy plików, limit prędkości, godziny pobierania, folder bazy (np. OneDrive), eksport, import i kopie zapasowe.":
        "Download folder, language, theme, start with Windows, parallel downloads, file names, speed limit, "
        "download hours, database folder (e.g. OneDrive), export, import and backups.",
    # nośniki USB
    "Urządzenia USB…": "USB devices…",
    "Urządzenia USB": "USB devices",
    "Urządzenie USB": "USB device",
    "Nie ma urządzenia USB – pobieranie do folderu {f}": "The USB device is not connected – downloading to {f}",
    "Odtwarzacz MP3": "MP3 player",
    "Karta pamięci": "Memory card",
    "Dysk zewnętrzny": "External drive",
    "Pamięć USB": "USB flash drive",
    "Pobieranie wraca do folderu {f}": "Downloads go back to {f}",
    "Wykryto: {k}": "Detected: {k}",
    "Inne:": "Other:",
    "Pojemność": "Capacity",
    "Wolne miejsce": "Free space",
    "{a} ({p}%)": "{a} ({p}%)",
    "System plików": "File system",
    "{fs} – pliki do 4 GB": "{fs} – files up to 4 GB",
    "{n} ({size})": "{n} ({size})",
    "co najmniej {x}": "at least {x}",
    "nie sprawdzono w całości": "not fully checked",
    "brak": "none",
    "Utwory na urządzeniu": "Songs on the device",
    "Zmieści się jeszcze": "Still fits",
    "ok. {n} utworów {f} (po 4 min)": "about {n} {f} songs (4 min each)",
    "ok. {n} utworów {f}": "about {n} {f} songs",
    "Linki z telefonu": "Links from phone",
    "Linki z telefonu…": "Links from phone…",
    "Z telefonu": "From phone",
    "Nie udało się uruchomić odbierania linków z telefonu.": "Could not start receiving links from the phone.",
    "Strona działa na tym komputerze, więc telefon musi być w domowym Wi-Fi.": "The page runs on this computer, so the phone must be on your home Wi-Fi.",
    "Wyrównywanie głośności…": "Levelling volume…",
    "Wysyłaj linki z telefonu": "Send links from your phone",
    "Wyłącz odbieranie": "Stop receiving",
    "Zeskanuj kod aparatem telefonu i wklej link na stronie, która się otworzy. Link trafi do zakładki Linki, a film lub muzyka od razu się pobierze.": "Scan the code with your phone camera and paste a link on the page that opens. The link goes to the Links tab, and a video or music is downloaded right away.",
    "yt-dlp zaktualizowano do {v} – zadziała po ponownym uruchomieniu programu": "yt-dlp updated to {v} – takes effect after restarting the program",
    "{site} wymaga zalogowania, żeby pobrać ten materiał.\n\nProgram może korzystać z logowania w Firefoksie: zainstaluj Firefoksa, zaloguj się w nim na {site}, a potem w Ustawieniach wybierz „Cookies z: firefox”. (Chrome i Edge nie udostępniają logowania innym programom.)": "{site} requires signing in to download this.\n\nThe program can use your Firefox sign-in: install Firefox, sign in to {site} there, then choose “Cookies from: firefox” in Settings. (Chrome and Edge don't share sign-ins with other programs.)",
    "{site} wymaga zalogowania, żeby pobrać ten materiał.\n\nProgram może skorzystać z Twojego logowania w Firefoksie (musisz być tam zalogowany na {site}). Hasło nie jest odczytywane.\n\nUżyć logowania z Firefoksa?": "{site} requires signing in to download this.\n\nThe program can use your Firefox sign-in (you must be signed in to {site} there). Your password is not read.\n\nUse the Firefox sign-in?",
    "{site} wymaga zalogowania, żeby pobrać ten materiał.\n\nZaloguj się na {site} w przeglądarce {b} i spróbuj ponownie.": "{site} requires signing in to download this.\n\nSign in to {site} in {b} and try again.",
    "Odbieraj linki z telefonu przez Wi-Fi": "Receive links from the phone over Wi-Fi",
    "Codziennie sprawdzaj nową wersję yt-dlp": "Check for a new yt-dlp version daily",
    "TikTok, rolki i Shorts jako wideo (folder „Krótkie filmy”)": "TikTok, reels and Shorts as video (“Short videos” folder)",
    "Wyrównaj głośność pobranego audio": "Level the volume of downloaded audio",
    "przy ~{k} kb/s i ok. {t} na utwór": "at ~{k} kbps and about {t} per song",
    "Zajęte": "Used",
    "Wklej link albo wpisz tytuł, aby wyszukać na liście…": "Paste a link or type a title to search the list…",
    "Znaleziono: {n}": "Found: {n}",
    "Nic na liście nie pasuje do „{q}”": "Nothing on the list matches “{q}”",
    "Folder na urządzeniu": "Folder on the device",
    "Zmień…": "Change…",
    "Nie pytaj ponownie o to urządzenie": "Don't ask again about this device",
    "Zapisz tutaj": "Save here",
    "Pobieraj na komputer": "Download to computer",
    "Otwórz": "Open",
    "Pobieraj na to urządzenie": "Download to this device",
    "Nie teraz": "Not now",
    "Wybierz folder na urządzeniu {l}:": "Choose a folder on drive {l}:",
    "Nie można zapisywać na urządzeniu:\n{e}": "Cannot write to the device:\n{e}",
    # telefony
    "Pobieranie na urządzenie {n}": "Downloading to {n}",
    "Wykryto {k}: {n}. Otwórz program, by na nim zapisywać.": "Detected {k}: {n}. Open the program to save downloads to it.",
    "Odłączono {n} – pliki zostają na komputerze w {f}": "{n} was disconnected – files stay on the computer in {f}",
    "Odłączono {n} – pobieranie wraca do folderu {f}": "{n} was disconnected – downloads go back to {f}",
    "Telefon": "Phone",
    "Pobrane pliki będą kopiowane na telefon {n}": "Downloads will be copied to the phone {n}",
    "Pobrane pliki będą zapisywane na: {n}": "Downloads will be saved to: {n}",
    "Nie wykryto telefonu, pamięci USB ani odtwarzacza MP3.\nPodłącz urządzenie – program sam je zauważy.\n\nTelefon z Androidem: po podłączeniu wybierz na nim „Przesyłanie plików”.": "No phone, USB flash drive or MP3 player found.\nConnect a device – the program will notice it by itself.\n\nAndroid phone: after connecting, choose “File transfer” on the phone.",
    "telefon": "phone",
    "Skopiowano na {n}: {t}": "Copied to {n}: {t}",
    "Nie udało się skopiować na telefon: {t} – plik jest na komputerze": "Could not copy to the phone: {t} – the file is on the computer",
    "⇄ Kopiowanie na telefon…": "⇄ Copying to phone…",
    "✓ Na telefonie": "✓ On the phone",
    "✓ Pobrano – nie skopiowano na telefon": "✓ Downloaded – not copied to phone",
    "Plik jest na telefonie": "The file is on the phone",
    "Zamknij": "Close",
    "iPhone i iPad nie pozwalają kopiować muzyki przez kabel jak na dysk – Apple dopuszcza do tego tylko aplikację Apple Devices / iTunes. Pobieraj na komputer i synchronizuj muzykę w tej aplikacji.": "iPhone and iPad don't allow copying music over the cable like to a drive – Apple only allows the Apple Devices / iTunes app for that. Download to the computer and sync the music in that app.",
    "Odblokuj telefon i na powiadomieniu USB wybierz „Przesyłanie plików” (MTP). Program sam to zauważy.": "Unlock the phone and in the USB notification choose “File transfer” (MTP). The program will notice it by itself.",
    "Sprawdź ponownie": "Check again",
    "Pamięć": "Storage",
    "nieznana": "unknown",
    "nieznane": "unknown",
    "Utwory w folderze Music": "Songs in the Music folder",
    "Pliki pobierają się najpierw na komputer, potem program kopiuje je na telefon.": "Files are downloaded to the computer first, then the program copies them to the phone.",
    "Usuwaj z komputera po skopiowaniu na telefon": "Delete from the computer after copying to the phone",
    # własny serwer (VPS)
    "To nie jest kod połączenia – powinien wyglądać tak: https://twoja-domena/r/…": "That is not a connection code – it should look like this: https://your-domain/r/…",
    "Serwer nie zna tego klucza (błąd {c}) – skopiuj kod jeszcze raz.": "The server doesn't know this key (error {c}) – copy the code again.",
    "Nie można połączyć się z serwerem: {e}": "Cannot connect to the server: {e}",
    "Pod tym adresem nie działa LinkGrabber Relay.": "LinkGrabber Relay is not running at this address.",
    "serwer nie zna klucza – połącz ponownie": "the server doesn't know the key – connect again",
    "Połącz": "Connect",
    "Łączenie z serwerem…": "Connecting to the server…",
    "Sprawdzam serwer…": "Checking the server…",
    "Serwer": "Server",
    "Port SSH": "SSH port",
    "Użytkownik": "User",
    "Hasło": "Password",
    "Domena": "Domain",
    "Uzupełnij serwer, port, użytkownika i hasło.": "Fill in the server, port, user and password.",
    "Sprawdzam połączenie…": "Checking the connection…",
    "Brakuje biblioteki paramiko. Zainstaluj ją poleceniem:  pip install paramiko": "The paramiko library is missing. Install it with:  pip install paramiko",
    "Nieprawidłowy adres strony: {a}": "Invalid page address: {a}",
    "Brak plików serwera w {d}: {f}": "Server files missing in {d}: {f}",
    "Odebrano link z telefonu": "Link received from the phone",
    "Zapisano link z telefonu w zakładce Linki": "Link from the phone saved in the Links tab",
    "Odebrano plik z telefonu: {t}": "File received from the phone: {t}",
    "na telefonie": "on the phone",
    "Kod domowego Wi-Fi (aplikacja na Androida)": "Home Wi-Fi code (Android app)",
    "Kod serwera (poza domem)": "Server code (away from home)",
    "Witraż w tle": "Stained glass background",
    "Odłącz serwer": "Disconnect server",
    "Poza domem": "Away from home",
    "Skonfiguruj ▾": "Set up ▾",
    "Zwiń ▴": "Collapse ▴",
    "Strona dla telefonu: https://{a}": "Phone page: https://{a}",
    "Strona dla telefonu: https://{a}\nDomena musi prowadzić z internetu do tego serwera (porty 80 i 443).": "Phone page: https://{a}\nThe domain must lead from the internet to this server (ports 80 and 443).",
    "Strona dostanie darmowy adres utworzony z adresu IP serwera. Porty 80 i 443 serwera muszą być dostępne z internetu.": "The page gets a free address based on the server's IP address. Ports 80 and 443 of the server must be reachable from the internet.",
    "Strona działa przez Twój serwer – także poza domem, na danych mobilnych.": "The page runs through your server – also away from home, on mobile data.",
    "Ten serwer jest w sieci domowej – wpisz domenę, pod którą jest dostępny z internetu.": "This server is on your home network – enter a domain under which it is reachable from the internet.",
    "To adres w sieci domowej – telefon poza domem go nie zobaczy. Wpisz domenę, pod którą ten serwer jest dostępny z internetu (np. przez przekierowanie portów 80 i 443 w routerze).": "This is a home network address – a phone away from home cannot reach it. Enter a domain under which this server is reachable from the internet (e.g. by forwarding ports 80 and 443 on your router).",
    "Zainstaluj i połącz": "Install and connect",
    "adres IP lub nazwa, pod którą logujesz się na serwer przez SSH – albo gotowy kod połączenia": "IP address or name you use to log in to the server over SSH – or a ready connection code",
    "opcjonalnie – adres, pod którym serwer jest widoczny z internetu": "optional – the address under which the server is visible from the internet",
    "potrzebne tylko do instalacji – nie jest zapisywane": "only needed for installation – not stored",
    "Żeby linki dało się wysyłać także spoza domu (na danych mobilnych), program może zainstalować pośrednika na Twoim serwerze z Linuksem (VPS albo serwer domowy widoczny z internetu). Gdy komputer jest wyłączony, linki na nim poczekają.": "To send links from away from home too (on mobile data), the program can install a relay on your Linux server (a VPS or a home server reachable from the internet). When the computer is off, links wait there.",
    "✓ Połączono z Twoim serwerem": "✓ Connected to your server",
    "✗ Brak połączenia z serwerem: {e}": "✗ No connection to the server: {e}",
    "Łączę się z {h}…": "Connecting to {h}…",
    "Serwer nie przyjął hasła – sprawdź użytkownika i hasło.": "The server did not accept the password – check the user and password.",
    "Wgrywam pliki…": "Uploading files…",
    "Nie udało się wgrać pliku {f}.": "Could not upload the file {f}.",
    "Instaluję – to może potrwać kilka minut…": "Installing – this may take a few minutes…",
    "Instalacja się nie powiodła – szczegóły powyżej.": "Installation failed – details above.",
}


def T(s, **kw):
    if LANG == "en":
        s = EN.get(s, s)
    return s.format(**kw) if kw else s


def plural_links(n):
    if LANG == "en":
        return f"Delete {n} link{'s' if n != 1 else ''}?"
    w = "link" if n == 1 else "linki" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "linków"
    return f"Usunąć {n} {w}?"


def system_lang():
    try:
        from ctypes import windll
        return "pl" if windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x15 else "en"
    except Exception:
        return "pl"


def set_lang(code):
    global LANG
    LANG = system_lang() if code == "auto" else code


# ====================================================================== wygląd
THUMB_W, THUMB_H = 96, 54
# Najwyżej tyle miniatur naraz w pamięci jako obrazy Tk. Każdy obraz to uchwyty GDI, a Windows daje programowi
# ok. 10 000 – przy liście z tysiącami pozycji Tk się wywracał. Wiersze bez miniatury dzielą jeden obrazek.
THUMB_CAP = 800
CB_W = 34
DARK = False
GREEN = "#a64e00"   # kolor „pobrano” – ciepły, bez zieleni
RED = "#b3261e"
MUTED = "#7d6f64"
WARM_HUE = 0.068    # pomarańcz z ikony


def warm(c):
    """Przekłada kolor na ciepłą paletę programu: akcenty na pomarańcz, szarości na ciepłe brązy/kremy
    (to samo przekształcenie, którym zrobiono motyw w assets/motyw)."""
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if (max(r, g, b) - min(r, g, b)) / 255 > 0.12:
        h = WARM_HUE
    else:
        h, s = 0.075, min(0.5, 0.07 / max(0.01, 1 - abs(2 * l - 1)))
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))


def pal(light, dark):
    """Kolor dla bieżącego trybu, przełożony na ciepłą paletę."""
    return warm(dark if DARK else light)


def load_icon():
    """Ikona programu z assets/icon.png; awaryjnie rysowana."""
    try:
        return Image.open(ICON_PNG).convert("RGBA")
    except Exception:
        s = 256
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((8, 8, 248, 248), 56, fill="#f39a1e")
        d.rounded_rectangle((112, 52, 144, 140), 10, fill="white")
        d.polygon([(76, 118), (180, 118), (128, 176)], fill="white")
        return im


def setup_theme(root, mode):
    """Motyw Windows 11 (Sun Valley); mode: system / light / dark."""
    global DARK, GREEN, RED, MUTED
    if mode == "system":
        try:
            import darkdetect
            DARK = (darkdetect.theme() or "Light") == "Dark"
        except Exception:
            DARK = False
    else:
        DARK = mode == "dark"
    GREEN, RED, MUTED = ("#ffb066", "#ff8a75", "#a8998c") if DARK else ("#a64e00", "#b3261e", "#7d6f64")
    theme = "sun-valley-dark" if DARK else "sun-valley-light"
    try:
        if os.path.exists(THEME_TCL):
            # ciepła wersja motywu Sun Valley (assets/motyw)
            if not getattr(root, "_warm_theme", False):
                root.tk.call("source", THEME_TCL)
                root._warm_theme = True
            ttk.Style(root).theme_use(theme)
        else:
            import sv_ttk
            sv_ttk.set_theme("dark" if DARK else "light", root)
    except Exception:
        pass
    dark_titlebar(root)


def witraz_tile(w, h, scale=1.0):
    """Wzór witraża powtórzony na obszar w×h (obraz jest bezszwowy)."""
    src = getattr(witraz_tile, "_src", None)
    t = max(64, int(420 * scale))
    if src is None or src.width != t:
        src = witraz_tile._src = Image.open(WITRAZ_JPG).convert("RGB").resize((t, t), Image.LANCZOS)
    out = Image.new("RGB", (w, h))
    for y in range(0, h, t):
        for x in range(0, w, t):
            out.paste(src, (x, y))
    return out


def witraz_mix(base, tex, light, dark):
    """Wtapia witraż w tło z przezroczystością; w ciemnym motywie szkło jest przyciemnione."""
    if DARK:                            # szkło „pod światło” w ciemnym pokoju – głębokie brązy
        tex = ImageChops.multiply(tex, Image.new("RGB", tex.size, (120, 92, 70)))
    rgb = Image.blend(base.convert("RGB"), tex, dark if DARK else light)
    if base.mode == "RGBA":
        rgb.putalpha(base.getchannel("A"))
    return rgb


class Witraz:
    """Witraż w tle okna. Tk nie potrafi rysować półprzezroczystych warstw nad kontrolkami, więc obraz
    jest wtapiany w to, co ma własne tło: obramowanie okna i pasek kart (element motywu Notebook.border).
    Lista, pola i przyciski zostają gładkie – dla czytelności."""
    NB = "witraz_nb"

    def __init__(self, root, nb):
        self.root, self.nb, self.job, self.key, self.on = root, nb, None, None, False
        self.scale = root.winfo_fpixels("1i") / 96
        self.bg = tk.Label(root, bd=0, highlightthickness=0)
        # pusty (0×0) obraz w elemencie motywu zawiesza Tk – od początku ma rozmiar i kolor tła
        root.tk.call("image", "create", "photo", self.NB, "-width", 12, "-height", 12)
        root.tk.call(self.NB, "put", "#f0e6de", "-to", 0, 0, 12, 12)
        self.ph_bg = self.ph_nb = None
        nb.bind("<Configure>", self.later, add="+")
        self.bg.bind("<Configure>", self.later, add="+")

    def set(self, on):
        self.on = bool(on) and os.path.exists(WITRAZ_JPG)
        st = ttk.Style(self.root)
        if not self.on:
            self.bg.place_forget()
            if DARK in getattr(self, "tab_layout", {}):
                st.layout("TNotebook.Tab", self.tab_layout[DARK])
            st.layout("TNotebook", [("Notebook.border", {"sticky": "nswe", "children": [
                ("TNotebook.Tab", {"expand": "1", "sticky": "nswe"})]})])
            return
        if "Witraz.border" not in st.element_names():     # element tworzy się osobno w każdym motywie
            st.element_create("Witraz.border", "image", self.NB, border=5, padding=5, width=12, height=12)
            # karty: niezaznaczone półprzezroczyste, żeby pod nimi było widać witraż
            sheet = Image.open(os.path.join(ASSETS, "motyw", "theme",
                                            "spritesheet_dark.png" if DARK else "spritesheet_light.png")).convert("RGBA")
            tabs = {}
            for name, box, alpha in (("rest", (130, 32, 162, 64), 0.25), ("hover", (130, 0, 162, 32), 0.7),
                                     ("sel", (120, 64, 152, 96), 1.0)):
                im = sheet.crop(box)
                im.putalpha(im.getchannel("A").point(lambda v, a=alpha: int(v * a)))
                tabs[name] = ImageTk.PhotoImage(im)
            self.tab_imgs = getattr(self, "tab_imgs", []) + [tabs]       # Tk nie trzyma referencji
            st.element_create("Witraz.tab", "image", tabs["rest"], ("selected", tabs["sel"]),
                              ("active", tabs["hover"]), border=13, padding=(16, 14, 16, 6), height=32)
        st.layout("TNotebook", [("Witraz.border", {"sticky": "nswe", "children": [
            ("TNotebook.Tab", {"expand": "1", "sticky": "nswe"})]})])
        if not hasattr(self, "tab_layout"):
            self.tab_layout = {}
        if DARK not in self.tab_layout:
            self.tab_layout[DARK] = st.layout("TNotebook.Tab")
        st.layout("TNotebook.Tab", self.swap(self.tab_layout[DARK], "Notebook.tab", "Witraz.tab"))
        self.bg.place(x=0, y=0, relwidth=1, relheight=1)
        self.bg.lower()
        self.key = None
        self.later()

    @classmethod
    def swap(cls, layout, old, new):
        """Kopia układu motywu z podmienionym elementem."""
        out = []
        for name, opts in layout:
            opts = dict(opts)
            if "children" in opts:
                opts["children"] = cls.swap(opts["children"], old, new)
            out.append((new if name == old else name, opts))
        return out

    def later(self, *_):
        if self.on:
            if self.job:
                self.root.after_cancel(self.job)
            self.job = self.root.after(120, self.render)

    def render(self):
        self.job = None
        r, nb = self.root, self.nb
        w, h = r.winfo_width(), r.winfo_height()
        nw, nh = nb.winfo_width(), nb.winfo_height()
        key = (w, h, nw, nh, DARK)
        if not self.on or w < 20 or nw < 20 or key == self.key:
            return
        self.key = key
        try:
            tex = witraz_tile(w, h, self.scale)
            # obramowanie okna
            rgb = r.winfo_rgb(r.cget("background"))
            base = Image.new("RGB", (w, h), tuple(v >> 8 for v in rgb))
            self.ph_bg = ImageTk.PhotoImage(witraz_mix(base, tex, 0.42, 0.30))
            self.bg.configure(image=self.ph_bg)
            # pasek kart: ramka motywu rozciągnięta na cały Notebook, z wtopionym witrażem
            sheet = os.path.join(ASSETS, "motyw", "theme", "spritesheet_dark.png" if DARK else "spritesheet_light.png")
            spr = Image.open(sheet).convert("RGBA").crop((50, 0, 90, 40))
            frame = nine_slice(spr, nw, nh, 5)
            x0, y0 = nb.winfo_rootx() - r.winfo_rootx(), nb.winfo_rooty() - r.winfo_rooty()
            part = tex.crop((x0, y0, x0 + nw, y0 + nh))
            self.ph_nb = ImageTk.PhotoImage(witraz_mix(frame, part, 0.30, 0.26))
            r.tk.call(self.NB, "configure", "-width", nw, "-height", nh)
            r.tk.call(self.NB, "copy", str(self.ph_nb))
        except Exception:
            pass


def nine_slice(im, w, h, b):
    """Rozciąga obraz ramki na w×h, zachowując rogi o boku b."""
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sw, sh = im.size
    xs = [(0, b, 0, b), (b, sw - b, b, w - b), (sw - b, sw, w - b, w)]
    ys = [(0, b, 0, b), (b, sh - b, b, h - b), (sh - b, sh, h - b, h)]
    for sx0, sx1, dx0, dx1 in xs:
        for sy0, sy1, dy0, dy1 in ys:
            if dx1 > dx0 and dy1 > dy0:
                out.paste(im.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0)), (dx0, dy0))
    return out


def apply_styles():
    st = ttk.Style()
    st.configure("List.Treeview", rowheight=THUMB_H + 10, indent=0)
    st.layout("List.Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [
        ("Treeitem.image", {"side": "left", "sticky": ""}), ("Treeitem.text", {"sticky": "nswe"})]})])
    st.configure("Accent.TButton", padding=(26, 8))
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure("Ph.TLabel", foreground=MUTED, background=pal("#fdfdfd", "#292929"))
    st.configure("H1.TLabel", font=("Segoe UI Semibold", 22))
    st.configure("Card.TLabelframe.Label", font=("Segoe UI Semibold", 11))
    st.configure("TNotebook.Tab", padding=(16, 6))


def dark_titlebar(win):
    try:
        from ctypes import windll, byref, c_int, sizeof
        win.update_idletasks()
        hwnd = windll.user32.GetParent(win.winfo_id())
        v = c_int(1 if DARK else 0)
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(v), sizeof(v))

        def cref(c):
            return c_int(int(c[5:7] + c[3:5] + c[1:3], 16))
        # Windows 11: ciepły kolor paska tytułu, napisu i ramki
        for attr, col in ((35, pal("#fafafa", "#1c1c1c")), (36, pal("#1c1c1c", "#fafafa")),
                          (34, pal("#d9d0c7", "#3a2e25"))):
            c = cref(col)
            windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, byref(c), sizeof(c))
    except Exception:
        pass


def compose(thumb, checked):
    im = Image.new("RGBA", (CB_W + THUMB_W, THUMB_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    b, x0 = 20, 4
    y0 = (THUMB_H - b) // 2
    accent, mark = pal("#005fb8", "#57c8ff"), pal("#ffffff", "#1c1c1c")
    if checked:
        d.rounded_rectangle((x0, y0, x0 + b, y0 + b), 5, fill=accent)
        d.line([(x0 + 5, y0 + 10), (x0 + 9, y0 + 14), (x0 + 15, y0 + 6)], fill=mark, width=3)
    else:
        d.rounded_rectangle((x0, y0, x0 + b, y0 + b), 5, fill=pal("#ffffff", "#2b2b2b"),
                            outline=pal("#8a8a8a", "#9a9a9a"), width=2)
    if thumb is not None:
        mask = Image.new("L", thumb.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, thumb.size[0] - 1, thumb.size[1] - 1), 6, fill=255)
        im.paste(thumb, (CB_W, 0), mask)
    else:
        d.rounded_rectangle((CB_W, 0, CB_W + THUMB_W - 1, THUMB_H - 1), 6, fill=pal("#e4e4e4", "#333333"))
    return im


# ====================================================================== konfiguracja i pliki
DEFAULTS = {
    "clip_share": True,         # wspólny schowek zrzutów ekranu z telefonem
    "phone_seen": 0,            # kiedy aplikacja na telefonie ostatnio się odezwała (przycisk „Synchronizuj”)
    "folder": "",               # wybiera użytkownik przy pierwszym uruchomieniu (i w Ustawieniach)
    "audio_fmt": "mp3",
    "audio_q": "0",
    "video_q": "1080",
    "video_ext": "mp4",
    "subs": False,
    "embed_thumb": True,
    "metadata": True,
    "sponsorblock": False,
    "cookies": "",
    "parallel": 5,
    "playlist_folder": True,
    "show_links": True,
    "save_clip": True,
    "tab_order": ["dl", "links", "set", "about"],
    "ask": True,
    "dl_kind": "audio",
    "theme": "system",
    "witraz": True,             # witraż w tle: pasek kart, obramowanie okna, ekran powitalny
    "lang": "auto",
    "close_to_tray": False,
    "sound": True,
    "hotkey": True,
    "name_tpl": "title",
    "limit": 0.0,
    "limit_hours": False,
    "limit_from": 8,
    "limit_to": 16,
    "sched": False,
    "sched_from": 23,
    "sched_to": 7,
    "watch_hours": 6,
    "db_dir": "",
    "usb_ask": True,
    "usb_ignore": [],
    "usb_serial": "",
    "usb_prev": "",
    "phone": {},
    "shorts": True,             # TikTok, rolki, Shorts – od razu wideo, do folderu „Krótkie filmy”
    "loudnorm": False,          # wyrównanie głośności pobranego audio
    "auto_update": True,        # codzienne sprawdzanie nowej wersji yt-dlp
    "upd_last": 0,
    "phone_link": False,        # odbieranie linków z telefonu przez Wi-Fi
    "phone_token": "",
    "phone_port": 8765,
    "relay": "",                # kod połączenia z własnym serwerem (VPS): https://domena/r/<klucz odbioru>
    "relay_send": "",           # strona na telefon na tym serwerze (kod QR)
    "relay_last": 0,            # numer ostatniego odebranego linku
    "relay_ssh": {},            # ostatnie dane instalacji serwera (adres, port, użytkownik, domena) – bez hasła
    "tour_done": False,
    "cfg_ver": CFG_VER,
}

URL_RE = re.compile(r"https?://\S+")


def load_cfg():
    cfg = dict(DEFAULTS)
    stored = {}
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            stored = json.load(f)
    except Exception:
        pass
    cfg.update(stored)
    # zgodność ze starszymi wersjami
    cfg["theme"] = {"jasny": "light", "ciemny": "dark"}.get(cfg["theme"], cfg["theme"])
    old = {"Pobieranie": "dl", "Linki": "links", "Ustawienia": "set"}
    cfg["tab_order"] = [old.get(t, t) for t in cfg.get("tab_order", [])]
    if stored and stored.get("cfg_ver", 1) < 2:
        if cfg.get("lang") == system_lang():
            cfg["lang"] = "auto"
        if cfg.get("parallel") == 3:
            cfg["parallel"] = DEFAULTS["parallel"]
    cfg["cfg_ver"] = CFG_VER
    if cfg["lang"] not in ("auto", "pl", "en"):
        cfg["lang"] = "auto"
    try:
        cfg["parallel"] = max(1, min(MAX_PARALLEL, int(cfg["parallel"])))
    except (TypeError, ValueError):
        cfg["parallel"] = DEFAULTS["parallel"]
    return cfg


def write_json(path, data, indent=1):
    """Zapis atomowy: najpierw plik tymczasowy, potem podmiana – przerwa w zasilaniu nie uszkodzi pliku."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def save_cfg(cfg):
    write_json(CFG_PATH, cfg, indent=2)


def backup_links(data, tag=None):
    """Kopia linków (JSON – czytelny i do importu) w folderze kopie/: jedna dzienna + przed ryzykowną operacją."""
    import datetime
    if not data:
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    now = datetime.datetime.now()
    name = f"linki-{now:%Y-%m-%d}.json" if not tag else f"linki-{now:%Y-%m-%d_%H%M%S}-{tag}.json"
    dst = os.path.join(BACKUP_DIR, name)
    try:
        write_json(dst, [{k: v for k, v in d.items() if not k.startswith("_")} for d in data])
    except OSError:
        return None
    files = sorted(glob.glob(os.path.join(BACKUP_DIR, "linki-*.json")), key=os.path.getmtime, reverse=True)
    for old in files[BACKUP_KEEP:]:
        try:
            os.remove(old)
        except OSError:
            pass
    return dst


def rec_sig(d):
    """Treść rekordu do porównania „czy się zmienił” (bez pól pomocniczych z „_”)."""
    return json.dumps({k: v for k, v in d.items() if not k.startswith("_")}, sort_keys=True,
                      ensure_ascii=False, default=str)


def lgdb_mod():
    """Moduł bazy serwer/lgdb.py (ten sam używa serwer pośredniczący) – bez __pycache__ w folderze programu."""
    m = sys.modules.get("lgdb")
    if m is None:
        path = os.path.join(SERVER_DIR, "lgdb.py")
        m = types.ModuleType("lgdb")
        m.__file__ = path
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), m.__dict__)
        sys.modules["lgdb"] = m
    return m


def open_db(cfg):
    """Baza zawsze lokalnie (plik SQLite we wspólnym folderze typu OneDrive psułby się przy dwóch komputerach).
    Przy pierwszym uruchomieniu przenosi stare pliki JSON/TXT; z folderu danych zostają jako *.bak."""
    import secrets
    m = lgdb_mod()
    if not cfg.get("dev_id"):
        cfg["dev_id"] = "pc-" + secrets.token_hex(4)
        save_cfg(cfg)
    db = m.Db(DB_PATH, cfg["dev_id"])
    for folder in dict.fromkeys((DATA_DIR, os.path.dirname(LINKS_PATH))):
        import_old_files(db, folder)
    return db


def import_old_files(db, folder):
    """Jednorazowo dla każdego folderu: linki.json, historia.json, pobrane.txt, obserwowane.json → baza.
    W folderze danych stare pliki zostają jako *.bak; we wspólnym folderze (np. OneDrive) zostają bez zmian,
    bo mogą ich jeszcze używać starsze wersje programu na innych komputerach."""
    key = "legacy:" + os.path.normcase(os.path.abspath(folder))
    if db.meta(key):
        return {}
    own = os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(DATA_DIR))
    done = lgdb_mod().import_legacy(db, folder, rename=own)
    db.set_meta(key, 1)
    return done


def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return os.path.dirname(p)
    local = os.environ.get("LOCALAPPDATA", "")
    for pattern in (
        os.path.join(APP_DIR, "ffmpeg", "**", "ffmpeg.exe"),
        os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "ffmpeg.exe"),
        r"C:\ffmpeg\**\ffmpeg.exe",
    ):
        hits = glob.glob(pattern, recursive=True)
        if hits:
            return os.path.dirname(hits[0])
    return None


def js_runtimes():
    rt = {}
    for name in ("deno", "node", "bun"):
        if shutil.which(name):
            rt[name] = {}
    return rt or {"deno": {}}


def pythonw():
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        cand = exe[:-10] + "pythonw.exe"
        if os.path.exists(cand):
            return cand
    return exe


def play_done_sound():
    try:
        import winsound
        if os.path.exists(DONE_WAV):
            winsound.PlaySound(DONE_WAV, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            winsound.MessageBeep(winsound.MB_OK)
    except Exception:
        pass


# ---------- autostart (rejestr: HKCU\...\Run) ----------
def autostart_cmd():
    if FROZEN:
        return f'"{APP_FILE}" --tray'
    return f'"{pythonw()}" "{APP_FILE}" --tray'


def relaunch_cmd():
    return [APP_FILE] if FROZEN else [pythonw(), APP_FILE]


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
        return True
    except OSError:
        return False


def set_autostart(on):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_cmd())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def refresh_autostart():
    """Po zmianie nazwy lub przeniesieniu folderu wpis autostartu wskazuje znowu na ten plik."""
    try:
        import winreg
        was_on = get_autostart()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
            for old in OLD_RUN_NAMES:
                try:
                    winreg.QueryValueEx(k, old)
                    winreg.DeleteValue(k, old)
                    was_on = True
                except OSError:
                    pass
            if was_on:
                try:
                    cur = winreg.QueryValueEx(k, RUN_NAME)[0]
                except OSError:
                    cur = None
                if cur != autostart_cmd():
                    winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_cmd())
    except Exception:
        pass


def fmt_dur(s):
    if not s:
        return ""
    s = int(s)
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def human_speed(b):
    if b >= 1048576:
        return f"{b / 1048576:.1f} MB/s"
    return f"{b / 1024:.0f} KB/s"


def channel_videos(entries):
    """Kanał YouTube: nowy yt-dlp zwraca zakładki kanału („Videos”, „Shorts”, „Live”) jako zagnieżdżone playlisty,
    a filmy są dopiero w nich. Zwraca filmy z zakładki „Videos” (albo ze wszystkich, gdy jej nie ma);
    zwykłą playlistę zostawia bez zmian."""
    tabs = [e for e in entries if e.get("_type") == "playlist" and e.get("entries") is not None]
    if not tabs or len(tabs) != len(entries):
        return entries
    vids = [t for t in tabs if (t.get("webpage_url") or "").rstrip("/").endswith("/videos")]
    out = []
    for tab in vids or tabs:
        out.extend(e for e in (tab.get("entries") or []) if e)
    return out


def pick_thumb(e):
    vid = e.get("id")
    if vid and "youtube" in (e.get("ie_key") or e.get("extractor_key") or e.get("extractor") or "").lower():
        return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
    thumbs = e.get("thumbnails") or []
    best = None
    for t in thumbs:
        w = t.get("width") or 0
        if t.get("url") and (best is None or (200 <= w <= 480)):
            best = t["url"]
            if 200 <= w <= 480:
                break
    return best or e.get("thumbnail")


def parse_time(s):
    """„1:20”, „80”, „1:02:03” → sekundy; puste → None."""
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    sec = 0.0
    for part in s.split(":"):
        sec = sec * 60 + float(part)
    return sec


def in_hours(a, b, now=None):
    """Czy bieżąca godzina mieści się w przedziale a–b (np. 23–7 przez północ)."""
    import datetime
    now = now or datetime.datetime.now()
    h = now.hour + now.minute / 60
    a, b = int(a) % 24, int(b) % 24
    if a == b:
        return True
    return a <= h < b if a < b else (h >= a or h < b)


def safe_name(s):
    return re.sub(r'[\\/:*?"<>|]', ".", s)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def show_in_folder(path):
    if path and os.path.exists(path):
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        return True
    return False


# ====================================================================== nośniki USB
AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".wma", ".ogg", ".opus", ".flac", ".wav", ".mp2", ".ape", ".amr"}
PLAYER_WORDS = ("mp3", "mp4", "player", "walkman", "music", "audio", "odtwarzacz", "ipod", "sansa")
PLAYER_DIRS = ("record", "voice", "music", "muzyka", "playlists", "recorder", "fm")
MUSIC_DIRS = ("music", "muzyka", "utwory", "mp3")


def _usb_props(letter):
    """Magistrala, producent i model dysku (bez uprawnień administratora)."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    k.CreateFileW.restype = wintypes.HANDLE
    h = k.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)
    if h in (None, wintypes.HANDLE(-1).value):
        return None
    try:
        q = (ctypes.c_uint32 * 3)(0, 0, 0)
        buf = ctypes.create_string_buffer(1024)
        n = wintypes.DWORD()
        if not k.DeviceIoControl(wintypes.HANDLE(h), 0x2D1400, q, 12, buf, 1024, ctypes.byref(n), None):
            return None
        raw = buf.raw
        u32 = lambda o: int.from_bytes(raw[o:o + 4], "little")

        def txt(o):
            if not o or o >= len(raw):
                return ""
            return raw[o:raw.index(b"\0", o)].decode("ascii", "replace").strip()
        return {"bus": u32(28), "removable": bool(raw[10]), "vendor": txt(u32(12)), "product": txt(u32(16))}
    finally:
        k.CloseHandle(wintypes.HANDLE(h))


def usb_drives():
    """Podłączone pamięci USB, karty pamięci i odtwarzacze MP3 widoczne jako dysk."""
    if os.name != "nt":
        return {}
    import ctypes
    k = ctypes.windll.kernel32
    sysdrive = os.environ.get("SystemDrive", "C:")[:1].upper()
    mask = k.GetLogicalDrives()
    out = {}
    old = k.SetErrorMode(1)          # bez okienek „włóż dysk” dla pustych czytników kart
    try:
        for i in range(26):
            if not mask & (1 << i):
                continue
            L = chr(65 + i)
            if L == sysdrive:
                continue
            root = L + ":\\"
            dtype = k.GetDriveTypeW(root)
            if dtype not in (2, 3):        # 2 = wymienny, 3 = stały (dysk USB)
                continue
            props = _usb_props(L) or {}
            usb = props.get("bus") == 7
            if dtype == 3 and not usb:
                continue
            name = ctypes.create_unicode_buffer(261)
            fs = ctypes.create_unicode_buffer(261)
            serial = ctypes.c_uint32()
            if not k.GetVolumeInformationW(root, name, 261, ctypes.byref(serial), None, None, fs, 261):
                continue                   # czytnik bez karty
            model = " ".join(x for x in (props.get("vendor"), props.get("product")) if x)
            out[L] = {"key": L, "phone": False, "letter": L, "root": root, "label": name.value, "fs": fs.value,
                      "usb": usb,
                      "fixed": dtype == 3 and not props.get("removable"),
                      "serial": "%08X" % serial.value, "model": model}
    finally:
        k.SetErrorMode(old)
    return out


def usb_scan(dev, limit_s=6.0):
    """Uzupełnia: pojemność, wolne miejsce, liczba utworów, rodzaj i proponowany folder."""
    try:
        du = shutil.disk_usage(dev["root"])
        dev["total"], dev["free"] = du.total, du.free
    except OSError:
        dev["total"] = dev["free"] = 0
    songs, size, t0, partial = 0, 0, time.monotonic(), False
    for d, dirs, files in os.walk(dev["root"]):
        dirs[:] = [x for x in dirs if not x.startswith(("$", ".")) and x != "System Volume Information"
                   and x.lower() not in ("record", "voice", "recorder", "nagrania")]   # nagrania z mikrofonu
        for f in files:
            if os.path.splitext(f)[1].lower() in AUDIO_EXTS:
                songs += 1
                try:
                    size += os.path.getsize(os.path.join(d, f))
                except OSError:
                    pass
        if time.monotonic() - t0 > limit_s:
            partial = True
            break
    dev["songs"], dev["songs_size"], dev["partial"] = songs, size, partial
    try:
        top = os.listdir(dev["root"])
    except OSError:
        top = []
    low = {x.lower() for x in top}
    text = (dev["label"] + " " + dev["model"]).lower()
    if any(w in text for w in PLAYER_WORDS) or len(low & set(PLAYER_DIRS)) >= 1 and songs:
        dev["kind"] = "player"
    elif not dev["usb"]:
        dev["kind"] = "card"
    elif dev["fixed"]:
        dev["kind"] = "disk"           # zewnętrzny dysk twardy/SSD – tylko z menu, bez pytania
    else:
        dev["kind"] = "flash"
    music = next((x for x in top if x.lower() in MUSIC_DIRS
                  and os.path.isdir(os.path.join(dev["root"], x))), None)
    dev["target"] = os.path.join(dev["root"], music) if music else dev["root"]
    return dev


def human_size(b):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or unit == "TB":
            return (f"{b:.0f} {unit}" if unit in ("B", "KB") or b >= 100 else f"{b:.1f} {unit}").replace(
                ".", "," if LANG == "pl" else ".")
        b /= 1024


def pie_colors():
    """Kolory wykresu w barwach programu: zajęte – pomarańcz jak paski postępu, wolne – ciepły beż/brąz."""
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    return rgb("#f07f32"), rgb(pal("#e3d6c6", "#5b4a3c"))


def pie_image(frac, w, h, bg):
    """Wykres kołowy 3D jak we Właściwościach dysku w Windows XP, w kolorach programu."""
    S = 4                                   # rysowane 4× większe i zmniejszane – gładkie krawędzie
    W, H = w * S, h * S
    depth = max(5, h // 7) * S
    im = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(im)
    eh = H - depth - 2 * S
    deg = 360 * max(0.0, min(1.0, frac))

    def disc(y, cu, cf):
        bb = (S, y, W - S, y + eh)
        if deg >= 359.5:
            dr.ellipse(bb, fill=cu)
        elif deg <= 0.5:
            dr.ellipse(bb, fill=cf)
        else:                               # zajęte od „godziny 3” w lewo, jak w XP
            dr.pieslice(bb, 360 - deg, 360, fill=cu)
            dr.pieslice(bb, 0, 360 - deg, fill=cf)

    cu, cf = pie_colors()
    dark = lambda c: tuple(int(v * 0.68) for v in c)
    for y in range(S + depth, S, -2):       # boczna ścianka
        disc(y, dark(cu), dark(cf))
    disc(S, cu, cf)
    return im.resize((w, h), Image.LANCZOS)


def fold(s):
    """Tekst do wyszukiwania: małe litery, bez polskich znaków („Święta” = „swieta”)."""
    import unicodedata
    s = (s or "").casefold().replace("ł", "l")
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))


def qr_matrix(text, ecc="M"):
    """Kod QR (tryb bajtowy, korekcja M lub H, wersje 1–10) jako lista wierszy True/False – bez bibliotek.
    H odtwarza do 30% kodu – dzięki temu środek może zasłonić logo."""
    data = text.encode("utf-8")
    # wersja: (wszystkie słowa kodowe, słowa korekcji na blok, [(liczba bloków, słowa danych w bloku), ...])
    VER = {1: (26, 10, [(1, 16)]), 2: (44, 16, [(1, 28)]), 3: (70, 26, [(1, 44)]), 4: (100, 18, [(2, 32)]),
           5: (134, 24, [(2, 43)]), 6: (172, 16, [(4, 27)]), 7: (196, 18, [(4, 31)]),
           8: (242, 22, [(2, 38), (2, 39)]), 9: (292, 22, [(3, 36), (2, 37)]), 10: (346, 26, [(4, 43), (1, 44)])}
    if ecc == "H":
        VER = {1: (26, 17, [(1, 9)]), 2: (44, 28, [(1, 16)]), 3: (70, 22, [(2, 13)]), 4: (100, 16, [(4, 9)]),
               5: (134, 22, [(2, 11), (2, 12)]), 6: (172, 28, [(4, 15)]), 7: (196, 26, [(4, 13), (1, 14)]),
               8: (242, 26, [(4, 14), (2, 15)]), 9: (292, 24, [(4, 12), (4, 13)]),
               10: (346, 28, [(6, 15), (2, 16)])}
    ALIGN = {2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
             9: [6, 26, 46], 10: [6, 28, 50]}
    for v in range(1, 11):
        cap = sum(n * k for n, k in VER[v][2])
        cbits = 8 if v < 10 else 16
        if 4 + cbits + 8 * len(data) <= cap * 8:
            break
    else:
        raise ValueError("za długi tekst")
    total, ecn, groups = VER[v]
    bits = [0, 1, 0, 0] + [int(b) for b in format(len(data), f"0{cbits}b")]
    for byte in data:
        bits += [int(b) for b in format(byte, "08b")]
    bits += [0] * min(4, cap * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(words) < cap:
        words.append((0xEC, 0x11)[pad % 2])
        pad += 1
    # Reed–Solomon w GF(256)
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i], log[x] = x, i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    gen = [1]
    for i in range(ecn):
        gen = [a ^ (exp[log[b] + i] if b else 0) for a, b in zip(gen + [0], [0] + gen)]

    def ec(block):
        rem = list(block) + [0] * ecn
        for i in range(len(block)):
            c = rem[i]
            if c:
                for j in range(1, ecn + 1):
                    if gen[j]:
                        rem[i + j] ^= exp[log[gen[j]] + log[c]]
        return rem[len(block):]
    blocks, pos = [], 0
    for n, k in groups:
        for _ in range(n):
            blocks.append(words[pos:pos + k])
            pos += k
    ecs = [ec(b) for b in blocks]
    final = []
    for i in range(max(len(b) for b in blocks)):
        final += [b[i] for b in blocks if i < len(b)]
    for i in range(ecn):
        final += [e[i] for e in ecs]
    stream = [int(b) for w in final for b in format(w, "08b")] + [0] * (7 if 2 <= v <= 6 else 0)
    assert len(final) == total

    size = 17 + 4 * v
    M = [[None] * size for _ in range(size)]

    def finder(r, c):
        for i in range(-1, 8):
            for j in range(-1, 8):
                if 0 <= r + i < size and 0 <= c + j < size:
                    M[r + i][c + j] = (0 <= i <= 6 and j in (0, 6)) or (0 <= j <= 6 and i in (0, 6)) or \
                                      (2 <= i <= 4 and 2 <= j <= 4)
    finder(0, 0)
    finder(0, size - 7)
    finder(size - 7, 0)
    for i in range(8, size - 8):
        M[6][i] = M[i][6] = i % 2 == 0
    al = ALIGN.get(v, [])
    for r in al:
        for c in al:
            if not ((r == 6 and c == 6) or (r == 6 and c == al[-1]) or (r == al[-1] and c == 6)):
                for i in range(-2, 3):
                    for j in range(-2, 3):
                        M[r + i][c + j] = max(abs(i), abs(j)) != 1
    M[size - 8][8] = True
    reserved = [[M[r][c] is not None for c in range(size)] for r in range(size)]
    for i in range(9):                          # miejsce na informację o formacie
        reserved[8][i] = reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = reserved[size - 1 - i][8] = True
    if v >= 7:
        for i in range(6):
            for j in range(3):
                reserved[i][size - 11 + j] = reserved[size - 11 + j][i] = True
    # dane – zygzakiem od prawego dolnego rogu
    k = 0
    c = size - 1
    up = True
    while c > 0:
        if c == 6:
            c -= 1
        for t in range(size):
            r = size - 1 - t if up else t
            for cc in (c, c - 1):
                if not reserved[r][cc]:
                    M[r][cc] = bool(stream[k]) if k < len(stream) else False
                    k += 1
        up = not up
        c -= 2

    MASKS = [lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0,
             lambda r, c: (r + c) % 3 == 0, lambda r, c: (r // 2 + c // 3) % 2 == 0,
             lambda r, c: (r * c) % 2 + (r * c) % 3 == 0, lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
             lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0]

    def bch(value, poly, plen):
        v_ = value << (plen - 1)
        while v_.bit_length() >= plen:
            v_ ^= poly << (v_.bit_length() - plen)
        return v_

    def place_format(G, mask):
        f = ((0b10 if ecc == "H" else 0b00) << 3) | mask      # poziom korekcji: M = 00, H = 10
        f = ((f << 10) | bch(f, 0x537, 11)) ^ 0x5412
        fb = [(f >> i) & 1 for i in range(15)]  # bit 0 = najmłodszy
        for i in range(6):
            G[i][8] = fb[i]
        G[7][8], G[8][8], G[8][7] = fb[6], fb[7], fb[8]
        for i in range(9, 15):
            G[8][14 - i] = fb[i]
        for i in range(8):
            G[8][size - 1 - i] = fb[i]
        for i in range(8, 15):
            G[size - 15 + i][8] = fb[i]
        G[size - 8][8] = 1
        if v >= 7:
            vi = (v << 12) | bch(v, 0x1F25, 13)
            for i in range(18):
                b = (vi >> i) & 1
                G[i // 3][size - 11 + i % 3] = b
                G[size - 11 + i % 3][i // 3] = b

    def penalty(G):
        p = 0
        for lines in (G, list(zip(*G))):
            for row in lines:
                run, prev = 0, None
                for x in row:
                    if x == prev:
                        run += 1
                    else:
                        if run >= 5:
                            p += run - 2
                        run, prev = 1, x
                if run >= 5:
                    p += run - 2
                s = "".join("1" if x else "0" for x in row)
                p += 40 * (s.count("10111010000") + s.count("00001011101"))
        for r in range(size - 1):
            for c in range(size - 1):
                if G[r][c] == G[r][c + 1] == G[r + 1][c] == G[r + 1][c + 1]:
                    p += 3
        dark = sum(map(sum, G)) * 100 // (size * size)
        return p + abs(dark - 50) // 5 * 10

    best = None
    for m in range(8):
        G = [[int(bool(M[r][c]) ^ (not reserved[r][c] and MASKS[m](r, c))) for c in range(size)]
             for r in range(size)]
        place_format(G, m)
        sc = penalty(G)
        if best is None or sc < best[0]:
            best = (sc, G)
    return [[bool(x) for x in row] for row in best[1]]


def qr_image(text, box=6, border=4, dark=(0, 0, 0), light=(255, 255, 255)):
    m = qr_matrix(text)
    n = len(m) + 2 * border
    im = Image.new("RGB", (n, n), light)
    px = im.load()
    for r, row in enumerate(m):
        for c, v in enumerate(row):
            if v:
                px[c + border, r + border] = dark
    return im.resize((n * box, n * box), Image.NEAREST)


def qr_styled(text, size=232):
    """Kod QR w barwach programu: okrągłe punkty w kolorze ciemnego brązu na ciepłym jasnym tle,
    zaokrąglone narożniki z pomarańczowym środkiem i logo programu pośrodku."""
    m = qr_matrix(text, "H")
    n = len(m)
    border = 3
    S = 4                                       # rysowane 4× większe – gładkie krawędzie
    cell = size * S / (n + 2 * border)
    ink, paper, accent = (42, 29, 20), (250, 244, 236), (210, 86, 26)
    im = Image.new("RGB", (size * S, size * S), paper)
    d = ImageDraw.Draw(im)
    xy = lambda c: border * cell + c * cell
    eyes = [(0, 0), (0, n - 7), (n - 7, 0)]
    in_eye = lambda r, c: any(er <= r < er + 7 and ec <= c < ec + 7 for er, ec in eyes)
    logo_cells = int(n * 0.26) | 1              # środek zasłonięty logo (korekcja H to wytrzyma)
    lo = (n - logo_cells) // 2
    in_logo = lambda r, c: lo - 1 <= r <= lo + logo_cells and lo - 1 <= c <= lo + logo_cells
    rad = cell * 0.5                        # stykające się kropki – czytelne także dla słabszych czytników
    for r in range(n):
        for c in range(n):
            if m[r][c] and not in_eye(r, c) and not in_logo(r, c):
                cx, cy = xy(c) + cell / 2, xy(r) + cell / 2
                d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=ink)
    for er, ec in eyes:     # narożniki: obwódka + pomarańczowy środek; mocniejsze zaokrąglenie psuje odczyt
        x0, y0 = xy(ec), xy(er)
        d.rounded_rectangle((x0, y0, x0 + 7 * cell - 1, y0 + 7 * cell - 1), radius=cell * 0.4, fill=ink)
        d.rounded_rectangle((x0 + cell, y0 + cell, x0 + 6 * cell - 1, y0 + 6 * cell - 1), radius=cell * 0.25,
                            fill=paper)
        d.rounded_rectangle((x0 + 2 * cell, y0 + 2 * cell, x0 + 5 * cell - 1, y0 + 5 * cell - 1),
                            radius=cell * 0.15, fill=accent)
    try:
        icon = load_icon()
        side = int(logo_cells * cell)
        x0 = int(xy(lo))
        d.rounded_rectangle((x0 - cell * 0.4, x0 - cell * 0.4, x0 + side + cell * 0.4, x0 + side + cell * 0.4),
                            radius=cell * 1.6, fill=paper)
        ic = icon.resize((side, side), Image.LANCZOS)
        im.paste(ic, (x0, x0), ic)
    except Exception:
        pass
    return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- krótkie filmy, linki udostępniania
# „Udostępnij → Kopiuj link” na Facebooku daje adresy, których yt-dlp nie rozpoznaje – najpierw trzeba
# sprawdzić, dokąd prowadzą (zwykle facebook.com/reel/… albo /watch/?v=…)
SHARE_RE = re.compile(r"https?://(?:(?:www|m|web|mbasic)\.)?(?:facebook\.com/share/|fb\.watch/)", re.I)
SHORT_RE = re.compile(r"https?://(?:[\w-]+\.)*(?:tiktok\.com/|fb\.watch/)"
                      r"|/reels?/|/shorts/|facebook\.com/share/[rv]/", re.I)
LOGIN_RE = re.compile(r"log ?in|sign in|--cookies|authenticat|zaloguj", re.I)
SHORTS_DIR = "Krótkie filmy"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


def is_short(url):
    """TikTok, rolki (Facebook, Instagram) i YouTube Shorts."""
    return bool(url and SHORT_RE.search(url))


def resolve_share(url):
    """Adres docelowy linku udostępniania z Facebooka; przy błędzie – adres bez zmian."""
    import urllib.parse
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pl,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=15) as r:
            final = r.geturl()
    except Exception:
        return url
    m = re.search(r"[?&]next=([^&#]+)", final)
    if "login" in final and m:          # przekierowanie na logowanie – właściwy adres jest w „next”
        final = urllib.parse.unquote(m.group(1))
    return final if final.startswith("http") and not SHARE_RE.match(final) else url


# Link do filmu „z playlisty” (watch?v=…&list=…, youtu.be/…?list=…, YouTube Music, miksy RD…) – to jeden
# utwór, który ktoś akurat odtwarzał w ramach playlisty. yt-dlp domyślnie wczytuje wtedy CAŁĄ playlistę
# (miks potrafi mieć setki pozycji), co zapycha listę pobierania. Bierzemy sam utwór; całą playlistę
# można dociągnąć z menu pod prawym przyciskiem.
YT_HOST_RE = re.compile(r"^(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com|youtu\.be)$", re.I)
PL_PARAMS = ("list", "index", "start_radio", "pp", "playnext", "rv")


def split_playlist(url):
    """(adres samego utworu, adres z playlistą) – albo (url, None), gdy link nie jest „utworem z playlisty”."""
    import urllib.parse
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return url, None
    if not YT_HOST_RE.match(u.hostname or ""):
        return url, None
    q = urllib.parse.parse_qsl(u.query, keep_blank_values=True)
    if not any(k == "list" and v for k, v in q):
        return url, None
    host = (u.hostname or "").lower()
    if host == "youtu.be":
        has_video = re.fullmatch(r"/[\w-]{11}/?", u.path) is not None
    else:
        has_video = any(k == "v" and re.fullmatch(r"[\w-]{11}", v) for k, v in q) \
            or re.match(r"/(?:shorts|live|embed)/[\w-]{11}", u.path) is not None
    if not has_video:               # sam link do playlisty (…/playlist?list=…) – to jest playlista
        return url, None
    rest = [(k, v) for k, v in q if k not in PL_PARAMS]
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(rest))), url


# Facebook bez logowania podaje tytuł „1.4M views · 7K reactions | <cały opis> | <autor>”,
# a po zalogowaniu (cookies) – samo „Facebook”. Pierwszy daje za długą nazwę pliku (Windows odrzuca zapis),
# drugi – tę samą nazwę dla wszystkich rolek autora (pliki się nadpisują, zostaje obraz bez dźwięku).
STATS_RE = re.compile(r"^[^|]{0,80}?\b(?:views?|wyświetle\w*|reactions?|reakcj\w*)\b[^|]*\|\s*", re.I)
GENERIC_TITLES = {"facebook", "instagram", "video", "wideo", "film", "reel", "rolka", "watch"}


def clean_title(info):
    """Czytelny tytuł filmu z Facebooka/Instagrama (bez statystyk i autora; zamiast „Facebook” – opis)."""
    t = re.sub(r"\s+", " ", info.get("title") or "").strip()
    up = re.sub(r"\s+", " ", info.get("uploader") or "").strip()
    t = STATS_RE.sub("", t)
    if up and t.endswith("| " + up):
        t = t[:-len(up)].rstrip(" |")
    if not t or t.lower() in GENERIC_TITLES or t == up:
        t = re.sub(r"\s+", " ", info.get("description") or "").strip()
    return t or info.get("title") or ""


def firefox_installed():
    return os.path.isdir(os.path.join(os.environ.get("APPDATA", ""), "Mozilla", "Firefox", "Profiles"))


def site_name(url):
    m = re.match(r"https?://(?:www\.|m\.|vm\.|web\.)?([^/:]+)", url or "")
    return m.group(1) if m else url


def ffmpeg_exe(folder):
    exe = os.path.join(folder, "ffmpeg.exe") if folder else ""
    return exe if exe and os.path.exists(exe) else shutil.which("ffmpeg")


def normalize_audio(path, quality, ffmpeg):
    """Wyrównanie głośności (EBU R128, -14 LUFS jak w serwisach muzycznych); okładka i tagi zostają."""
    ext = os.path.splitext(path)[1].lower()
    codec = {".mp3": ["libmp3lame"], ".m4a": ["aac", "-b:a", "256k"], ".aac": ["aac", "-b:a", "256k"],
             ".opus": ["libopus", "-b:a", "160k"], ".ogg": ["libvorbis", "-q:a", "6"], ".flac": ["flac"],
             ".wav": ["pcm_s16le"]}.get(ext)
    if not codec or not ffmpeg:
        return False
    if ext == ".mp3":
        q = str(quality or "0")
        codec += ["-q:a", "0"] if q == "0" else ["-b:a", re.sub(r"\D", "", q) + "k"]
    tmp = path + ".glosnosc" + ext
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", path, "-map", "0", "-c", "copy",
           "-c:a", *codec, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
           "-ar", "48000" if ext == ".opus" else "44100", "-map_metadata", "0"]
    if ext == ".mp3":
        cmd += ["-id3v2_version", "3"]
    cmd.append(tmp)
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=900, creationflags=0x08000000)
        if r.returncode == 0 and os.path.getsize(tmp) > 0:
            os.replace(tmp, path)
            return True
    except Exception:
        pass
    try:
        os.remove(tmp)
    except OSError:
        pass
    return False


# ---------------------------------------------------------------- linki z telefonu (Wi-Fi)
def lan_ip():
    """Adres komputera w sieci domowej (nic nie jest wysyłane – to tylko wybór trasy)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def phone_page_mod():
    """Strona na telefon z serwer/lg_relay.py – jedna i ta sama w domowym Wi-Fi i przez serwer poza domem."""
    m = getattr(phone_page_mod, "_m", None)
    if m is None:
        path = os.path.join(SERVER_DIR, "lg_relay.py")
        m = types.ModuleType("lg_relay_strona")
        m.__file__ = path
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), m.__dict__)     # bez __pycache__ w folderze programu
        phone_page_mod._m = m
    return m


PHONE_UPLOAD_MAX = 16 << 30        # plik z telefonu – do 16 GB
PHONE_UPLOAD_EXT = {".mp4", ".m4a", ".mp3", ".webm", ".mkv", ".opus", ".ogg", ".flac", ".wav", ".aac", ".mov"}


def phone_file_name(name):
    """Bezpieczna nazwa pliku przysłanego z telefonu (bez folderów, tylko pliki audio/wideo) albo ""."""
    name = safe_name(os.path.basename((name or "").replace("\\", "/")).strip().strip(".")).strip()
    base, ext = os.path.splitext(name)
    if not base or ext.lower() not in PHONE_UPLOAD_EXT:
        return ""
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", base):   # urządzenia w Windows, nie pliki
        base = "_" + base
    return base[:150].rstrip(" .") + ext.lower()


class PhoneLink:
    """Mały serwer w sieci domowej: strona, przez którą telefon wysyła linki do programu.
    Adres zawiera losowy klucz, więc inne urządzenia w sieci nie wyślą niczego bez zeskanowania kodu."""
    def __init__(self, cfg, put):
        self.cfg, self.put, self.srv, self.port = cfg, put, None, None
        self.last_seen = 0             # ostatni kontakt aplikacji na telefonie (Wi-Fi)
        try:
            self.hub = phone_page_mod().Hub()      # schowek zrzutów ekranu i „synchronizuj teraz” w Wi-Fi
        except Exception:
            self.hub = None

    def seen(self):
        now = time.time()
        first = now - self.last_seen > 60
        self.last_seen = now
        if now - float(self.cfg.get("phone_seen") or 0) > 3600 or first:
            self.cfg["phone_seen"] = int(now)
            self.put(("phone_seen", None))

    def url(self):
        return f"http://{lan_ip()}:{self.port}/{self.cfg['phone_token']}/"

    db = None                          # baza programu – ustawia App (wymiana zmian z aplikacją na telefonie)

    def start(self):
        if self.srv:
            return True
        import secrets
        import urllib.parse
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        if not self.cfg.get("phone_token"):
            self.cfg["phone_token"] = secrets.token_urlsafe(6)
        token = "/" + self.cfg["phone_token"]
        put, cfg, link = self.put, self.cfg, self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, body, code=200, ctype="text/html; charset=utf-8", extra=None):
                b = body.encode("utf-8") if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b)

            def sub(self):
                """Część adresu po kluczu ("" = strona) albo None, gdy klucz się nie zgadza."""
                path = self.path.partition("?")[0]
                if path == token:
                    return ""
                return path[len(token) + 1:] if path.startswith(token + "/") else None

            def do_GET(self):
                path, _, query = self.path.partition("?")
                sub = self.sub()
                if sub is None:
                    return self.send("Not found", 404, "text/plain; charset=utf-8")
                if path == token:              # stare kody QR i zakładki: …/<klucz> → …/<klucz>/
                    return self.send("", 301, extra={"Location": token + "/" + ("?" + query if query else "")})
                if sub == "upload":            # aplikacja na Androida: czy plik już jest na komputerze
                    return self.upload_check(urllib.parse.parse_qs(query))
                if sub in ("events", "clip") and link.hub:
                    return self.hub_get(sub, urllib.parse.parse_qs(query))
                try:
                    m = phone_page_mod()
                except Exception:
                    return self.send("serwer/lg_relay.py?", 500, "text/plain; charset=utf-8")
                lang = m.lang_of(self.headers.get("Accept-Language"))
                q = urllib.parse.parse_qs(query)
                if sub == "":
                    return self.send(m.page(lang, q.get("s", [""])[0]))
                if sub == "share":
                    urls = m.shared_urls(q)
                    return self.send(m.page(lang, "shared" if urls else "bad", "\n".join(urls)))
                a = m.asset(sub, lang)
                if a:
                    return self.send(a[1], 200, a[0])
                self.send("Not found", 404, "text/plain; charset=utf-8")

            def send_json(self, d, code=200):
                return self.send(json.dumps(d), code, "application/json")

            def upload_target(self, name, url, kind):
                """Ścieżka pliku z telefonu w folderze pobierania (krótkie filmy – jak przy pobieraniu w programie)."""
                folder = cfg["folder"]
                if not folder:
                    return ""
                if kind == "video" and cfg.get("shorts", True) and is_short(url):
                    folder = os.path.join(folder, SHORTS_DIR)
                return os.path.join(folder, name)

            def upload_check(self, q):
                """GET …/upload?name=&size=&kind=&url= – czy taki plik już jest (aplikacja nie wyśle go drugi raz)."""
                name = phone_file_name(q.get("name", [""])[0])
                if not name:
                    return self.send_json({"ok": False, "err": "name"}, 400)
                path = self.upload_target(name, q.get("url", [""])[0], q.get("kind", [""])[0])
                if not path:
                    return self.send_json({"ok": False, "err": "folder"}, 409)
                try:
                    have = os.path.getsize(path) == int(q.get("size", ["-1"])[0])
                except (OSError, ValueError):
                    have = False
                return self.send_json({"ok": True, "have": have, "v": 1})

            def hub_get(self, sub, q):
                """Aplikacja na telefonie: …/events (nowy zrzut z komputera, prośba o synchronizację) i …/clip?id=."""
                link.seen()
                if sub == "events":
                    try:
                        wait = max(0.0, min(float(q.get("wait", ["0"])[0]), 30))
                    except ValueError:
                        return self.send("Bad request", 400, "text/plain; charset=utf-8")
                    st = link.hub.wait("s", q.get("clip", [None])[0], q.get("sync", [""])[0], wait)
                    return self.send_json(st)
                c = link.hub.get_clip("s", q.get("id", [""])[0])
                if not c:
                    return self.send("Not found", 404, "text/plain; charset=utf-8")
                return self.send(c[2], 200, c[1], {"X-LG-Clip": c[0]})

            def hub_post(self, sub, q):
                link.seen()
                if sub == "poke":
                    link.hub.bump("s")
                    return self.send_json({"ok": True})
                m = phone_page_mod()
                cid = q.get("id", [""])[0]
                ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    n = 0
                if not m.CLIP_ID.fullmatch(cid) or ctype not in m.CLIP_TYPES or n <= 0:
                    return self.send("Bad request", 400, "text/plain; charset=utf-8")
                if n > m.MAX_CLIP:
                    return self.send("Too large", 413, "text/plain; charset=utf-8")
                data = self.rfile.read(n)
                if len(data) != n:
                    return self.send("Bad request", 400, "text/plain; charset=utf-8")
                link.hub.put_clip("s", cid, ctype, data)
                return self.send_json({"ok": True})

            def sync(self):
                """Aplikacja na telefonie: wymiana zmian baz (linki, historia, pobrane, obserwowane)."""
                if not link.db:
                    return self.send("Not found", 404, "text/plain; charset=utf-8")
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    if n < 0:               # read(-n) czekałby na koniec połączenia
                        raise ValueError
                    if n > 8 << 20:
                        return self.send("Too large", 413, "text/plain; charset=utf-8")
                    req = json.loads(self.rfile.read(n).decode("utf-8"))
                    if not isinstance(req, dict):
                        raise ValueError
                except ValueError:
                    return self.send("Bad request", 400, "text/plain; charset=utf-8")
                link.seen()
                out, got = lgdb_mod().serve_sync(link.db, req, "lan")
                if got:
                    put(("db_changed", got))
                return self.send_json(out)

            def upload(self):
                """POST …/upload – plik pobrany na telefonie trafia do folderu pobierania i do historii.
                Nagłówki X-LG-Name/Url/Title/Kind/Key (zakodowane jak w adresie), treść – sam plik."""
                h = self.headers
                hv = lambda k: urllib.parse.unquote(h.get(k, ""))  # noqa: E731
                try:
                    n = int(h.get("Content-Length") or -1)
                except ValueError:
                    n = -1
                if n <= 0 or n > PHONE_UPLOAD_MAX:
                    return self.send_json({"ok": False, "err": "size"}, 413)
                name, url = phone_file_name(hv("X-LG-Name")), hv("X-LG-Url")[:4000]
                kind = "audio" if hv("X-LG-Kind") == "audio" else "video"
                if not name:
                    return self.send_json({"ok": False, "err": "name"}, 400)
                path = self.upload_target(name, url, kind)
                if not path:
                    return self.send_json({"ok": False, "err": "folder"}, 409)
                try:
                    if os.path.exists(path) and os.path.getsize(path) == n:
                        same = True                     # ten sam plik już jest – odbierz i nic nie zmieniaj
                    else:
                        same = False
                        base, ext = os.path.splitext(path)
                        i = 2
                        while os.path.exists(path):
                            path, i = f"{base} ({i}){ext}", i + 1
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                    tmp = path + ".lgpart"
                    left = n
                    with (open(os.devnull, "wb") if same else open(tmp, "wb")) as f:
                        while left > 0:
                            b = self.rfile.read(min(left, 1 << 20))
                            if not b:
                                break
                            f.write(b)
                            left -= len(b)
                    if left:
                        if not same:
                            os.remove(tmp)
                        return self.send_json({"ok": False, "err": "short"}, 400)
                    if not same:
                        os.replace(tmp, path)
                except OSError as e:
                    try:
                        os.remove(path + ".lgpart")
                    except OSError:
                        pass
                    return self.send_json({"ok": False, "err": str(e)[:200]}, 500)
                if not same:
                    put(("phone_file", {"path": path, "url": url, "kind": kind, "key": hv("X-LG-Key")[:200],
                                        "hid": re.sub(r"[^\w-]", "", hv("X-LG-Id"))[:64],
                                        "title": hv("X-LG-Title")[:300] or os.path.splitext(name)[0]}))
                return self.send_json({"ok": True, "name": os.path.basename(path)})

            def do_POST(self):
                sub = self.sub()
                if sub == "upload":
                    return self.upload()
                if sub == "sync":
                    return self.sync()
                if sub in ("clip", "poke") and link.hub:
                    return self.hub_post(sub, urllib.parse.parse_qs(self.path.partition("?")[2]))
                if sub not in ("", "share"):
                    return self.send("Not found", 404, "text/plain; charset=utf-8")
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 16384)
                except ValueError:
                    n = -1
                if n < 0:
                    return self.send("Bad request", 400, "text/plain; charset=utf-8")
                raw = self.rfile.read(n).decode("utf-8", "replace")
                form = urllib.parse.parse_qs(raw)
                urls = URL_RE.findall(form.get("u", [""])[0])
                dl = form.get("a", ["dl"])[0] != "save"
                kind = form.get("k", [""])[0]   # format wybrany w aplikacji (starsze telefony go nie wysyłają)
                if urls:
                    put(("phone_link", (urls[:20], dl, kind if kind in ("audio", "video") else None)))
                self.send_response(303)        # po wysłaniu – zwykła strona (odświeżenie nie wyśle drugi raz)
                self.send_header("Location", token + "/" + ("?s=bad" if not urls else "?s=ok" if dl else "?s=saved"))
                self.end_headers()

        class Srv(ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                # telefon zgubił zasięg albo przerwał wysyłanie – nic złego
                if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
                    return
                super().handle_error(request, client_address)

        ports = [int(self.cfg.get("phone_port") or 8765)] + list(range(8765, 8785))
        for p in ports:
            try:
                self.srv = Srv(("0.0.0.0", p), H)
                break
            except OSError:
                continue
        else:
            return False
        self.srv.daemon_threads = True
        self.port = self.cfg["phone_port"] = p
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return True

    def stop(self):
        if self.srv:
            srv, self.srv = self.srv, None
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


# ---------------------------------------------------------------- linki z telefonu przez własny serwer (VPS)
# Program sam pyta serwer o nowe linki (serwer/lg_relay.py), więc telefon może wysyłać je
# z każdego miejsca, także z danych mobilnych, a komputer nie musi być widoczny z internetu.
RELAY_RE = re.compile(r"^\s*(https?://[^\s#?]+?)/r/([\w-]{16,64})/?\s*$")


def parse_relay(code):
    m = RELAY_RE.match(code or "")
    return (m.group(1), m.group(2)) if m else None


def relay_get(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": APP_NAME, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(1_000_000).decode("utf-8"))


def relay_check(code):
    """Adres strony na telefon dla podanego kodu połączenia; przy błędzie – wyjątek z opisem dla użytkownika."""
    p = parse_relay(code)
    if not p:
        raise ValueError(T("To nie jest kod połączenia – powinien wyglądać tak: https://twoja-domena/r/…"))
    try:
        d = relay_get(f"{p[0]}/r/{p[1]}", 15)
    except urllib.error.HTTPError as e:
        raise ValueError(T("Serwer nie zna tego klucza (błąd {c}) – skopiuj kod jeszcze raz.", c=e.code))
    except Exception as e:
        raise ValueError(T("Nie można połączyć się z serwerem: {e}", e=str(getattr(e, "reason", e))[:120]))
    if not isinstance(d, dict) or d.get("app") != "lg-relay" or not d.get("send_key"):
        raise ValueError(T("Pod tym adresem nie działa LinkGrabber Relay."))
    return f"{p[0]}/s/{d['send_key']}"


RELAY_FILES = ("lg_relay.py", "lgdb.py", "instaluj.sh", "lg-relay.service", "INSTRUKCJA.md", "ikona.png")


def is_private_host(host):
    """Adres z sieci domowej (192.168.x.x, 10.x.x.x, nazwa bez kropki, *.local…) – niewidoczny z internetu."""
    import ipaddress
    host = (host or "").strip().lower().strip("[]")
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return "." not in host or host.endswith((".local", ".lan", ".home", ".internal", ".localdomain"))


def relay_target(host, ssh_port, domain=""):
    """Publiczny adres serwera i port usługi (None = HTTPS przez Caddy na 80/443).
    Mikrus (srvNN.mikr.us, SSH na 10000+ID): adres srvNN-<30000+ID>.wykr.es z gotowym HTTPS.
    Inny VPS: podana domena albo darmowy adres <ip>.sslip.io."""
    host = (host or "").strip().lower()
    domain = re.sub(r"^https?://", "", (domain or "").strip().lower()).strip("/")
    m = re.fullmatch(r"([a-z0-9-]+)\.mikr\.us", host)
    if m and 10000 < int(ssh_port) < 20000:
        p = 20000 + int(ssh_port)
        return f"{m.group(1)}-{p}.wykr.es", p
    if domain:
        return domain, None
    import socket
    if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host):
        ip = host
    else:
        ip = socket.gethostbyname(host)
    if is_private_host(ip):
        raise RuntimeError(T("Ten serwer jest w sieci domowej – wpisz domenę, pod którą jest dostępny z internetu."))
    return ip.replace(".", "-") + ".sslip.io", None


def relay_install(host, port, user, pw, public, svc_port, log):
    """Wgrywa LinkGrabber Relay przez SSH, instaluje go i zwraca kod połączenia. `log` dostaje kolejne linie."""
    try:
        import paramiko
    except ImportError:
        raise RuntimeError(T("Brakuje biblioteki paramiko. Zainstaluj ją poleceniem:  pip install paramiko"))
    import socket
    if not re.fullmatch(r"[a-z0-9.-]+", public or ""):
        raise RuntimeError(T("Nieprawidłowy adres strony: {a}", a=public))
    missing = [f for f in RELAY_FILES if not os.path.isfile(os.path.join(SERVER_DIR, f))]
    if missing:
        raise RuntimeError(T("Brak plików serwera w {d}: {f}", d=SERVER_DIR, f=", ".join(missing)))
    cl = paramiko.SSHClient()
    cl.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    log(T("Łączę się z {h}…", h=f"{host}:{port}"))
    try:
        cl.connect(host, port=int(port), username=user, password=pw, timeout=20, banner_timeout=20,
                   auth_timeout=30, allow_agent=False, look_for_keys=False)
    except paramiko.AuthenticationException:
        raise RuntimeError(T("Serwer nie przyjął hasła – sprawdź użytkownika i hasło."))
    except (OSError, paramiko.SSHException) as e:
        raise RuntimeError(T("Nie można połączyć się z serwerem: {e}", e=str(e)[:120]))
    try:
        sudo = "" if user == "root" else "sudo -S -p '' "

        def run(cmd, data=None):
            i, o, _ = cl.exec_command(cmd, timeout=1800)
            if data is not None:
                i.write(data)
                i.channel.shutdown_write()
            out = [line.rstrip("\r\n") for line in o]
            return o.channel.recv_exit_status(), out

        log(T("Wgrywam pliki…"))
        run("mkdir -p lg-relay")
        for f in RELAY_FILES:
            with open(os.path.join(SERVER_DIR, f), "rb") as fh:
                data = fh.read()
                rc, _ = run(f"cat > lg-relay/{f}", data if f.endswith(".png") else data.replace(b"\r\n", b"\n"))
            if rc:
                raise RuntimeError(T("Nie udało się wgrać pliku {f}.", f=f))
        log(T("Instaluję – to może potrwać kilka minut…"))
        args = f"--port {svc_port} {public}" if svc_port else public
        i, o, _ = cl.exec_command(f"cd lg-relay && {sudo}sh instaluj.sh {args} 2>&1", timeout=1800)
        if sudo:
            i.write(pw + "\n")
            i.flush()
        lines = []
        for line in o:
            line = line.rstrip("\r\n")
            lines.append(line)
            if line.strip():
                log("  " + line)
        rc = o.channel.recv_exit_status()
    finally:
        cl.close()
    codes = re.findall(r"https?://\S+/r/[\w-]{16,64}", "\n".join(lines))
    if rc or not codes:
        raise RuntimeError(T("Instalacja się nie powiodła – szczegóły powyżej."))
    return codes[-1]


class DbSync:
    """Synchronizacja bazy w tle: wspólny folder (np. OneDrive) i własny serwer. Co 30 s, a po zmianie
    zrobionej w programie – po chwili. Telefon w domowym Wi-Fi synchronizuje się sam (PhoneLink)."""
    def __init__(self, db, cfg, put):
        self.db, self.cfg, self.put = db, cfg, put
        self.ev = threading.Event()
        self.lock = threading.Lock()
        self.relay_off_until = 0
        self.err = ""
        db.on_local = self.ev.set
        self.ev.set()                  # pierwsza wymiana zaraz po starcie
        threading.Thread(target=self.loop, daemon=True).start()

    def poke(self):
        self.ev.set()

    def loop(self):
        while True:
            if self.ev.wait(30):
                time.sleep(2)          # kilka zmian naraz – jedna wymiana
            self.ev.clear()
            got = self.run()
            if got:
                self.put(("db_changed", got))

    def run(self):
        got = set()
        with self.lock:
            d = self.cfg.get("db_dir")
            if d and os.path.isdir(d):
                try:
                    got |= lgdb_mod().FolderSync(self.db, d).run()
                except Exception as e:
                    self.err = str(e)[:120]
            p = parse_relay(self.cfg.get("relay") or "")
            if p and time.time() > self.relay_off_until:
                try:
                    got |= lgdb_mod().sync_round(self.db, lambda req: relay_post(f"{p[0]}/r/{p[1]}/sync", req, 30),
                                                 "relay")
                    self.err = ""
                except Exception as e:
                    # starszy serwer (bez synchronizacji) – zapytaj znowu za godzinę; brak sieci – za 5 minut
                    self.relay_off_until = time.time() + (3600 if getattr(e, "code", 0) == 404 else 300)
                    self.err = str(getattr(e, "reason", e))[:120]
        return got


def relay_post(url, data, timeout):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, body, {"User-Agent": APP_NAME, "Accept": "application/json",
                                             "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(64 << 20).decode("utf-8"))


class RelayClient:
    """Wątek odbierający linki z własnego serwera (długie odpytywanie – link przychodzi od razu)."""
    def __init__(self, cfg, put):
        self.cfg, self.put = cfg, put
        self.gen, self.code, self.ok, self.err = 0, "", False, ""

    def start(self):
        code = self.cfg.get("relay") or ""
        p = parse_relay(code)
        if not p:
            self.stop()
            return False
        if self.code == code:           # już działa z tym samym serwerem
            return True
        self.gen += 1
        self.code, self.ok, self.err = code, False, ""
        threading.Thread(target=self.loop, args=(self.gen,) + p, daemon=True).start()
        return True

    def stop(self):
        self.gen += 1
        self.code, self.ok, self.err = "", False, ""

    def loop(self, g, base, key):
        delay = 5
        while g == self.gen:
            after = int(self.cfg.get("relay_last") or 0)
            try:
                wait = 25 if self.ok else 0     # pierwsze pytanie od razu – żeby okno szybko pokazało stan
                d = relay_get(f"{base}/r/{key}/links?after={after}&wait={wait}", 45)
                if g != self.gen:       # wyłączono w trakcie – nie przyjmuj (zostaną na serwerze)
                    return
                self.ok, self.err, delay = True, "", 5
                items = [i for i in (d.get("items") or []) if isinstance(i, dict) and isinstance(i.get("id"), int)]
                if items:
                    ok = [i for i in items if isinstance(i.get("url"), str) and URL_RE.fullmatch(i["url"])]
                    self.cfg["relay_last"] = max(i["id"] for i in items)    # serwer usunie je przy następnym pytaniu
                    # starszy serwer nie zna „tylko zapisz” ani formatu – wtedy jak dotąd: pobierz w formacie programu
                    groups = {}
                    for i in ok:
                        k = i.get("k") if i.get("k") in ("audio", "video") else None
                        groups.setdefault((i.get("dl") is not False, k), []).append(i["url"])
                    for (dl, k), urls in groups.items():
                        self.put(("phone_link", (urls[:20], dl, k)))
                    self.put(("relay_saved", None))
            except Exception as e:
                if g != self.gen:
                    return
                self.ok = False
                self.err = (T("serwer nie zna klucza – połącz ponownie") if getattr(e, "code", 0) == 404
                            else str(getattr(e, "reason", e))[:80])
                time.sleep(delay)
                delay = min(delay * 2, 120)


# ---------------------------------------------------------------- wspólny schowek zrzutów ekranu z telefonem
# Obraz skopiowany na komputerze (Win+Shift+S, PrtScn) od razu trafia na telefon, a zrzut ekranu zrobiony
# na telefonie – do schowka Windows (Ctrl+V). W domowym Wi-Fi przez PhoneLink, poza domem przez własny serwer.
SCREENS_DIR = "Zrzuty ekranu"     # zrzuty z telefonu – podfolder folderu pobierania (jak „Krótkie filmy”)


def screens_dir(cfg):
    """Folder na zrzuty ekranu z telefonu: w folderze pobierania wybranym w Ustawieniach (pliki użytkownika)."""
    return os.path.join(cfg["folder"], SCREENS_DIR) if cfg.get("folder") else ""


def win_clip_seq():
    try:
        import ctypes
        return ctypes.windll.user32.GetClipboardSequenceNumber()
    except Exception:
        return 0


def clip_image_bytes(limit=15 << 20):
    """Obraz ze schowka Windows jako (typ, dane) albo None (tekst, pliki, pusty schowek)."""
    try:
        from PIL import ImageGrab
        im = ImageGrab.grabclipboard()
    except Exception:
        return None
    if not isinstance(im, Image.Image):
        return None
    buf = io.BytesIO()
    im.convert("RGBA" if "A" in im.getbands() else "RGB").save(buf, "PNG")
    if buf.tell() <= limit:
        return "image/png", buf.getvalue()
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=88)
    return "image/jpeg", buf.getvalue()


def set_clip_image(data):
    """Obraz (PNG/JPEG) do schowka Windows (format CF_DIB – wkleja się wszędzie)."""
    import ctypes
    im = Image.open(io.BytesIO(data))
    im.load()
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "BMP")
    dib = buf.getvalue()[14:]                      # bez nagłówka pliku BMP
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    h = k32.GlobalAlloc(0x0002, len(dib))          # GMEM_MOVEABLE
    if not h:
        raise OSError("GlobalAlloc")
    p = k32.GlobalLock(h)
    ctypes.memmove(p, dib, len(dib))
    k32.GlobalUnlock(h)
    for _ in range(20):
        if u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        k32.GlobalFree(h)
        raise OSError("schowek zajęty")
    try:
        u32.EmptyClipboard()
        if not u32.SetClipboardData(8, h):         # CF_DIB; po sukcesie pamięć należy do systemu
            k32.GlobalFree(h)
            raise OSError("SetClipboardData")
    finally:
        u32.CloseClipboard()


def phone_paired(cfg):
    """Telefon był już połączony: własny serwer albo aplikacja odezwała się w domowym Wi-Fi."""
    return bool(parse_relay(cfg.get("relay") or "")) or bool(cfg.get("phone_seen"))


class ClipShare:
    def __init__(self, cfg, hub, put, dbsync):
        self.cfg, self.hub, self.put, self.dbsync = cfg, hub, put, dbsync
        self.lock = threading.Lock()
        self.own_seq = None             # zmiana schowka zrobiona przez nas (zrzut z telefonu) – nie odsyłaj
        self.applied = set()            # id zrzutów z telefonu już wstawionych (Wi-Fi i serwer – raz)
        self.gen, self.relay_ok = 0, False
        if hub:
            hub.on_clip = lambda side, cid, ctype, data: side == "s" and self.apply(cid, data)
            hub.on_poke = lambda side: side == "s" and self.on_phone_poke()
        threading.Thread(target=self.watch, daemon=True).start()
        self.restart()

    def enabled(self):
        return bool(self.cfg.get("clip_share", True) and self.cfg.get("phone_link") and phone_paired(self.cfg))

    # --- komputer → telefon
    def watch(self):
        last = win_clip_seq()
        while True:
            time.sleep(0.6)
            seq = win_clip_seq()
            if seq == last:
                continue
            last = seq
            with self.lock:
                if seq == self.own_seq or not self.enabled():
                    continue
            got = clip_image_bytes()
            if not got:
                continue
            cid = str(int(time.time() * 1000))
            if self.hub:
                self.hub.put_clip("r", cid, *got)       # telefon w domowym Wi-Fi odbiera od razu
            p = parse_relay(self.cfg.get("relay") or "")
            if p:
                try:
                    req = urllib.request.Request(f"{p[0]}/r/{p[1]}/clip?id={cid}", got[1],
                                                 {"User-Agent": APP_NAME, "Content-Type": got[0]})
                    urllib.request.urlopen(req, timeout=60).close()
                except Exception:
                    pass                                # starszy serwer albo brak sieci – zostaje Wi-Fi
            self.put(("clip_out", None))

    # --- telefon → komputer
    def apply(self, cid, data):
        if cid in self.applied or not self.cfg.get("clip_share", True):
            return
        self.applied.add(cid)
        try:
            with self.lock:
                set_clip_image(data)
                self.own_seq = win_clip_seq()
        except Exception:
            return
        path = None
        try:                              # i jako plik – zostaje, aż użytkownik sam go usunie
            d = screens_dir(self.cfg)
            if not d:                     # folder pobierania jeszcze niewybrany – zrzut jest tylko w schowku
                raise OSError("brak folderu")
            os.makedirs(d, exist_ok=True)
            ext = ".jpg" if data[:2] == b"\xff\xd8" else ".png"
            base = os.path.join(d, time.strftime("Telefon %Y-%m-%d %H%M%S"))
            path, n = base + ext, 2
            while os.path.exists(path):
                path, n = f"{base} ({n}){ext}", n + 1
            with open(path, "wb") as f:
                f.write(data)
        except OSError:
            path = None
        self.put(("clip_in", path))

    def on_phone_poke(self):
        self.dbsync.poke()
        self.put(("phone_seen", None))

    # --- własny serwer: długie odpytywanie /r/<klucz>/events
    def restart(self):
        self.gen += 1
        self.relay_ok = False
        p = parse_relay(self.cfg.get("relay") or "")
        if p and self.cfg.get("phone_link"):
            threading.Thread(target=self.relay_loop, args=(self.gen,) + p, daemon=True).start()

    def relay_loop(self, g, base, key):
        clip, sync, delay = None, "", 5
        while g == self.gen:
            # clip=- – jeszcze żadnego zrzutu (pusty parametr ginie w adresie); bez parametrów – sam stan
            q = "" if clip is None else f"clip={urllib.parse.quote(clip)}&sync={sync}&wait=25"
            try:
                d = relay_get(f"{base}/r/{key}/events?{q}", 45)
                if g != self.gen:
                    return
                self.relay_ok, delay = True, 5
                first = clip is None and not sync
                nc, ns = d.get("clip"), str(d.get("sync") or "0")
                if not first and nc and nc != clip and self.enabled():
                    try:
                        with urllib.request.urlopen(urllib.request.Request(
                                f"{base}/r/{key}/clip?id={urllib.parse.quote(nc)}", headers={"User-Agent": APP_NAME}),
                                timeout=60) as r:
                            self.apply(nc, r.read(16 << 20))
                    except Exception:
                        pass
                if not first and ns != sync:
                    self.on_phone_poke()
                clip, sync = nc or "-", ns
            except Exception as e:
                if g != self.gen:
                    return
                self.relay_ok = False
                # starszy serwer bez schowka – zapytaj znowu za godzinę
                time.sleep(3600 if getattr(e, "code", 0) == 404 else delay)
                delay = min(delay * 2, 120)

    # --- przycisk „Synchronizuj”
    def sync_now(self):
        """Wymiana bazy teraz i znak dla telefonu (Wi-Fi i serwer). Zwraca (ok_serwer|None, telefon_w_wifi, błąd)."""
        self.dbsync.run()
        if self.hub:
            self.hub.bump("r")
        rel = None
        p = parse_relay(self.cfg.get("relay") or "")
        if p:
            try:
                relay_post(f"{p[0]}/r/{p[1]}/poke", {}, 15)
                rel = True
            except Exception:
                rel = False
        return rel, self.dbsync.err


def drive_of(path):
    return os.path.splitdrive(os.path.abspath(path))[0][:1].upper() if path else ""


# ---------- telefony (MTP – bez litery dysku); obsługa przez powłokę Windows w PowerShell
PS_PHONE = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$a = $env:LG_ARGS | ConvertFrom-Json
$sh = New-Object -ComObject Shell.Application
$exts = @('.mp3','.m4a','.aac','.wma','.ogg','.opus','.flac','.wav','.mp2','.ape','.amr')
function FName($i) { $n = $null; try { $n = $i.ExtendedProperty('System.FileName') } catch {}; if (-not $n) { $n = $i.Name }; return $n }
function FSize($i) { $z = $null; try { $z = $i.ExtendedProperty('System.Size') } catch {}; if (-not $z) { try { $z = $i.Size } catch {} }; if ($z) { return [int64]$z }; return [int64]0 }
function DevItem($id) {
  if (-not $id.StartsWith('\\?\')) { try { if (Test-Path -LiteralPath $id -PathType Container) { return $sh.NameSpace($id).Self } } catch {} }
  foreach ($i in $sh.NameSpace(17).Items()) { if ($i.Path.ToLower().Contains($id.ToLower())) { return $i } }
  return $null
}
function Child($folder, $name) {
  foreach ($i in $folder.Items()) { if ($i.IsFolder -and ($i.Name -eq $name -or (FName $i) -eq $name)) { return $i } }
  return $null
}
function Sub($folder, $path, $make) {
  foreach ($part in ($path -split '[\\/]' | Where-Object { $_ })) {
    $c = Child $folder $part
    if (-not $c -and $make) {
      $folder.NewFolder($part)
      for ($k = 0; $k -lt 20 -and -not $c; $k++) { Start-Sleep -Milliseconds 250; $c = Child $folder $part }
    }
    if (-not $c) { return $null }
    $folder = $c.GetFolder
  }
  return $folder
}
function Count($folder, $until) {
  $n = 0; $size = [int64]0; $partial = $false
  $st = New-Object System.Collections.Stack
  $st.Push($folder)
  while ($st.Count) {
    if ([DateTime]::Now -gt $until) { $partial = $true; break }
    $f = $st.Pop()
    foreach ($i in $f.Items()) {
      if ($i.IsFolder) { if (@('record','voice','recorder','nagrania') -notcontains $i.Name.ToLower()) { $st.Push($i.GetFolder) } }
      elseif ($exts -contains [IO.Path]::GetExtension((FName $i)).ToLower()) { $n++; $size += (FSize $i) }
    }
  }
  return @{ n = $n; size = $size; partial = $partial }
}
$dev = DevItem $a.id
if (-not $dev) { @{ found = $false } | ConvertTo-Json -Compress; exit }
$root = $dev.GetFolder
if ($a.op -eq 'info') {
  $list = @()
  foreach ($s in $root.Items()) {
    if (-not $s.IsFolder) { continue }
    $cap = $null; $free = $null
    try { $cap = $s.ExtendedProperty('System.Capacity'); $free = $s.ExtendedProperty('System.FreeSpace') } catch {}
    $m = Child $s.GetFolder 'Music'
    if ($m) { $c = Count $m.GetFolder ([DateTime]::Now.AddSeconds(10)) } else { $c = @{ n = 0; size = 0; partial = $false } }
    $list += @{ name = $s.Name; capacity = $cap; free = $free; music = [bool]$m; songs = $c.n; songs_size = $c.size; partial = $c.partial }
  }
  @{ found = $true; name = $dev.Name; type = $dev.Type; shell = $dev.Path; storages = @($list) } | ConvertTo-Json -Depth 4 -Compress
  exit
}
if ($a.op -eq 'copy') {
  $s = Child $root $a.storage
  if (-not $s) { @{ found = $true; error = 'storage' } | ConvertTo-Json -Compress; exit }
  $base = Sub $s.GetFolder $a.folder $true
  if (-not $base) { @{ found = $true; error = 'folder' } | ConvertTo-Json -Compress; exit }
  $res = @()
  foreach ($f in $a.files) {
    $t = Sub $base $f.sub $true
    $name = [IO.Path]::GetFileName($f.path)
    $len = (Get-Item -LiteralPath $f.path).Length
    $ok = $false
    if ($t) {
      $t.CopyHere($f.path, 0x614)
      $until = [DateTime]::Now.AddSeconds(30 + $len / 400KB)
      while ([DateTime]::Now -lt $until) {
        Start-Sleep -Milliseconds 500
        $x = $null
        foreach ($i in $t.Items()) { if ((FName $i) -eq $name) { $x = $i } }
        if ($x -and (FSize $x) -ge $len) { $ok = $true; break }
      }
    }
    $res += @{ path = $f.path; ok = $ok }
  }
  @{ found = $true; files = @($res) } | ConvertTo-Json -Depth 4 -Compress
}
"""


def run_phone(op, timeout=60, **args):
    """Uruchamia skrypt PS_PHONE (bez okna konsoli); zwraca słownik z JSON."""
    import base64
    env = dict(os.environ, LG_ARGS=json.dumps(dict(args, op=op), ensure_ascii=False))
    enc = base64.b64encode(PS_PHONE.encode("utf-16-le")).decode()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-EncodedCommand", enc], capture_output=True, env=env, timeout=timeout,
                           creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        return {"error": "timeout"}
    out = r.stdout.decode("utf-8", "replace").strip().splitlines()
    try:
        return json.loads(out[-1])
    except (IndexError, ValueError):
        return {"error": (r.stderr.decode("utf-8", "replace").strip() or "?")[-300:]}


def mtp_devices():
    """Ścieżki telefonów i odtwarzaczy podłączonych przez MTP (Android, iPhone…)."""
    if os.name != "nt":
        return []
    import ctypes
    import uuid
    from ctypes import wintypes
    g = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("6AC27878-A6FA-4155-BA85-F98F491D4F33").bytes_le)
    cm = ctypes.windll.cfgmgr32
    n = wintypes.ULONG()
    if cm.CM_Get_Device_Interface_List_SizeW(ctypes.byref(n), g, None, 0) or n.value < 2:
        return []
    buf = ctypes.create_unicode_buffer(n.value)
    if cm.CM_Get_Device_Interface_ListW(g, None, buf, n.value, 0):
        return []
    return [p.lower() for p in ctypes.wstring_at(buf, n.value).split("\0") if p.lower().startswith("\\\\?\\usb#")]


def phone_info(pid):
    """Nazwa telefonu, jego pamięci (pojemność, wolne miejsce) i utwory w folderze Music."""
    r = run_phone("info", timeout=40, id=pid)
    if not r.get("found"):
        return None
    apple = "vid_05ac" in pid or "iphone" in (r.get("name") or "").lower() or "ipad" in (r.get("name") or "").lower()
    st = [x for x in (r.get("storages") or []) if isinstance(x, dict)]
    for x in st:
        for k in ("capacity", "free", "songs", "songs_size"):
            try:
                x[k] = int(x.get(k) or 0)
            except (TypeError, ValueError):
                x[k] = 0
    return {"key": pid, "phone": True, "letter": "", "id": pid, "serial": pid, "usb": True, "fixed": False,
            "label": r.get("name") or "", "model": r.get("type") or "", "shell": r.get("shell") or "",
            "storages": st, "kind": "iphone" if apple else "phone"}


class UsbWatch:
    """Co 2 s sprawdza nośniki i telefony; nowe, zmienione i odłączone zgłasza do kolejki UI."""
    def __init__(self, put):
        self.put = put
        self.known = {}
        self.stopped = False
        threading.Thread(target=self.loop, daemon=True).start()

    def scan(self, first):
        now = {}
        try:
            now.update({d["key"]: d for d in usb_drives().values()})
        except Exception:
            now.update({k: v for k, v in self.known.items() if not v.get("phone")})
        try:
            phones = mtp_devices()
        except Exception:
            phones = [k for k, v in self.known.items() if v.get("phone")]
        for pid in phones:
            now[pid] = None
        for k, dev in self.known.items():          # najpierw odłączone, potem nowe
            if k not in now or (now[k] is not None and now[k]["serial"] != dev["serial"]):
                self.put(("usb_gone", dev))
        for k in list(now):
            old = self.known.get(k)
            dev = now[k]
            if dev is None:                    # telefon – szczegóły tylko dla nowego albo zablokowanego
                retry = old and not old["storages"] and time.monotonic() - old.get("_t", 0) > 5
                if old and not retry:
                    now[k] = old
                    continue
                try:
                    dev = phone_info(k)
                except Exception:
                    dev = None
                if not dev:
                    if old:
                        now[k] = old
                    else:
                        del now[k]
                    continue
                dev["_t"] = time.monotonic()
                now[k] = dev
                if old and not dev["storages"]:
                    continue
                self.put(("usb_new", (dev, first)))
            elif not old or old["serial"] != dev["serial"]:
                try:
                    usb_scan(dev)
                except Exception:
                    del now[k]
                    continue
                self.put(("usb_new", (dev, first)))
            else:
                now[k] = old
        self.known = now

    def loop(self):
        first = True
        while not self.stopped:
            self.scan(first)
            if first:
                self.put(("usb_ready", None))
            first = False
            time.sleep(2)


class Taskbar:
    """Postęp na przycisku programu na pasku zadań (ITaskbarList3)."""
    NOPROGRESS, INDETERMINATE, NORMAL, ERROR, PAUSED = 0, 1, 2, 4, 8

    def __init__(self, root):
        self.root = root
        self.ptr = None
        self.last = None
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort),
                            ("d", ctypes.c_ubyte * 8)]
            ole = ctypes.windll.ole32
            ole.CoInitialize(None)
            clsid, iid = GUID(), GUID()
            ole.CLSIDFromString("{56FDF344-FD6D-11d0-958A-006097C9A090}", ctypes.byref(clsid))
            ole.CLSIDFromString("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}", ctypes.byref(iid))
            ptr = ctypes.c_void_p()
            if ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(ptr)) != 0:
                return
            self.ctypes, self.wintypes, self.ptr = ctypes, wintypes, ptr
            self.vt = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
            self.call(3)  # HrInit
        except Exception:
            self.ptr = None

    def call(self, idx, *args, types=()):
        c = self.ctypes
        f = c.WINFUNCTYPE(c.c_long, c.c_void_p, *types)(self.vt[idx])
        return f(self.ptr, *args)

    def set(self, state, pct=0):
        if not self.ptr:
            return
        key = (state, int(pct))
        if key == self.last:
            return
        self.last = key
        try:
            hwnd = self.ctypes.windll.user32.GetParent(self.root.winfo_id())
            w = self.wintypes
            self.call(10, hwnd, state, types=(w.HWND, self.ctypes.c_int))
            if state in (self.NORMAL, self.PAUSED, self.ERROR):
                self.call(9, hwnd, int(pct * 10), 1000,
                          types=(w.HWND, self.ctypes.c_ulonglong, self.ctypes.c_ulonglong))
        except Exception:
            pass


class Hotkey:
    """Globalny skrót klawiszowy (działa także, gdy program jest w zasobniku)."""
    def __init__(self, callback, mods=0x0002 | 0x0001 | 0x4000, vk=0x44):   # Ctrl+Alt+D
        self.callback, self.mods, self.vk = callback, mods, vk
        self.tid = None
        self.ok = None
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.windll.user32
            self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
            self.ok = bool(u.RegisterHotKey(None, 1, self.mods, self.vk))
            if not self.ok:
                return
            msg = wintypes.MSG()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:
                    self.callback()
            u.UnregisterHotKey(None, 1)
        except Exception:
            self.ok = False

    def stop(self):
        try:
            import ctypes
            if self.tid:
                ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)
        except Exception:
            pass


class QuietLogger:
    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


class Item:
    """Pozycja listy pobierania. state: '' | queued | running | paused | done | error."""
    FIELDS = ("url", "title", "vid", "extractor", "duration", "thumb", "playlist",
              "checked", "state", "kind", "choice", "pct", "err", "index", "section", "split", "path",
              "pl_url")

    def __init__(self, url, title, vid, extractor, duration, thumb, formats=None, playlist=None):
        self.url = url
        self.title = title or url
        self.vid = vid
        self.extractor = (extractor or "").lower()
        self.duration = duration
        self.thumb = thumb
        self.formats = formats
        self.playlist = playlist
        self.checked = False
        self.iid = None
        self.state = ""
        self.kind = None
        self.choice = None
        self.pct = 0
        self.err = ""
        self.stop = False
        self.token = 0
        self.index = None       # numer na playliście
        self.section = None     # [od, do] w sekundach – pobieranie fragmentu
        self.split = False      # podział na rozdziały
        self.auto = False       # wysłany z telefonu – pobierz od razu po wczytaniu
        self.path = None        # gotowy plik
        self.files = []         # wszystkie pliki z pobrania (np. rozdziały) – do skopiowania na telefon
        self.phone = ""         # "" / copy / ok / fail – kopiowanie na telefon
        self.retries = 0
        self.pl_url = None      # link „utwór z playlisty”, z którego dodano samą pozycję – do „Wczytaj całą playlistę”

    @property
    def key(self):
        return f"{self.extractor} {self.vid}" if self.vid else None

    @property
    def done(self):
        return self.state == "done"

    def to_dict(self):
        d = {k: getattr(self, k) for k in self.FIELDS}
        if d["state"] in ("queued", "running"):
            d["state"] = "paused"
        return d

    @classmethod
    def from_dict(cls, d):
        it = cls(d.get("url"), d.get("title"), d.get("vid"), d.get("extractor"), d.get("duration"),
                 d.get("thumb"), playlist=d.get("playlist"))
        for k in ("checked", "state", "kind", "choice", "pct", "err", "index", "section", "split", "path", "pl_url"):
            if d.get(k) is not None:
                setattr(it, k, d[k])
        if it.state in ("queued", "running"):
            it.state = "paused"
        if it.state == "paused" and not it.kind:
            it.state = ""
        it.pct = it.pct or 0
        return it


# ====================================================================== ekran powitalny
class Splash:
    """Ekran powitalny z prawdziwym postępem uruchamiania."""
    W = 1008                      # szerokość splash.png
    BAR = (44, 535, 964, 560)     # wnętrze paska w splash.png
    STATUS = (940, 472)           # prawy brzeg tekstu statusu
    KEY = "#ff00fe"

    def __init__(self, root, witraz=True):
        self.root = root
        self.t0 = time.monotonic()
        scale = root.winfo_fpixels("1i") / 96
        src = Image.open(SPLASH_PNG).convert("RGBA")
        w = int(620 * scale)
        k = self.k = w / src.width
        h = int(src.height * k)
        im = src.resize((w, h), Image.LANCZOS)
        if witraz and os.path.exists(WITRAZ_JPG):
            # witraż prześwituje przez jasne partie (kremowe tło, niebo); logo i napisy zostają wyraźne
            tex = witraz_tile(w, h, scale * 0.8)
            lum = im.convert("L").point(lambda v: int(max(0, v - 150) / 105 * 0.5 * 255))
            alpha = im.getchannel("A")
            im = Image.composite(tex.convert("RGBA"), im, lum)
            im.putalpha(alpha)
        a = im.getchannel("A").point(lambda v: 255 if v > 110 else 0)
        base = Image.new("RGB", (w, h), self.KEY)
        base.paste(im.convert("RGB"), (0, 0), a)
        self.ph = ImageTk.PhotoImage(base)
        top = self.top = tk.Toplevel(root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        try:
            top.attributes("-transparentcolor", self.KEY)
        except tk.TclError:
            pass
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        top.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2 - int(30 * scale)}")
        cv = self.cv = tk.Canvas(top, width=w, height=h, highlightthickness=0, bd=0, bg=self.KEY)
        cv.pack()
        cv.create_image(0, 0, image=self.ph, anchor="nw")
        self.txt = cv.create_text(self.STATUS[0] * k, self.STATUS[1] * k, anchor="e", text="",
                                  fill="#5a3a26", font=("Segoe UI", max(9, int(10 * scale))))
        cv.create_text(30 * k, 588 * k, anchor="w", text=f"© 2026 {APP_AUTHOR}  ·  {APP_NAME} v{APP_VERSION}",
                       fill="#7a5a44", font=("Segoe UI", max(8, int(9 * scale))))
        self.val = 0.0
        self.shown = 0.0
        top.update()

    def draw(self):
        k = self.k
        x0, y0, x1, y1 = (v * k for v in self.BAR)
        self.cv.delete("seg")
        seg, gap = 14 * k, 4 * k
        n = int((x1 - x0 + gap) // (seg + gap))
        filled = int(n * self.shown / 100 + 1e-6)
        for i in range(filled):
            t = i / max(1, n - 1)
            c1 = self.mix((232, 92, 32), (250, 196, 64), t)
            c2 = self.mix((255, 170, 110), (255, 236, 160), t)
            x = x0 + i * (seg + gap)
            self.cv.create_rectangle(x, y0, x + seg, y1, fill=c1, outline="", tags="seg")
            self.cv.create_rectangle(x + 2 * k, y0 + 3 * k, x + seg - 2 * k, y0 + (y1 - y0) * 0.45, fill=c2,
                                     outline="", tags="seg")

    @staticmethod
    def mix(a, b, t):
        return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

    def step(self, pct, key):
        self.val = pct
        self.cv.itemconfigure(self.txt, text=T(key))
        self.animate()

    def animate(self, until=None):
        while self.shown < self.val:
            self.shown = min(self.val, self.shown + 4)
            self.draw()
            self.top.update()
            time.sleep(0.012)

    def finish(self, then):
        self.step(100, "Gotowe")
        rest = 1.4 - (time.monotonic() - self.t0)

        def fade(a=1.0):
            if a <= 0:
                self.top.destroy()
                then()
                return
            try:
                self.top.attributes("-alpha", a)
            except tk.TclError:
                pass
            self.root.after(16, fade, a - 0.12)
        self.root.after(max(150, int(rest * 1000)), fade)


# ====================================================================== aplikacja
class App:
    def __init__(self, root, hidden=False, step=None):
        step = step or (lambda p, k: None)
        step(10, "Ładowanie modułów…")
        ensure_ytdlp()
        self.root = root
        self.cfg = load_cfg()
        set_lang(self.cfg["lang"])
        set_db_dir(self.cfg["db_dir"])
        self.db = open_db(self.cfg)
        self.archive = self.db.ids("archive")
        self.ffmpeg = find_ffmpeg()
        if self.ffmpeg and self.ffmpeg.lower() not in os.environ.get("PATH", "").lower():
            # yt-dlp szuka FFmpeg w PATH przy pobieraniu fragmentów
            os.environ["PATH"] = self.ffmpeg + os.pathsep + os.environ.get("PATH", "")
        self.ui_q = queue.Queue()
        self.items = {}
        self.imgs = {}
        self.raw = {}
        self.ph_shared = {}           # wspólne obrazki „bez miniatury” (zaznaczone / nie, motyw)
        self.thumb_lru = OrderedDict()   # wiersze z własną miniaturą – najstarsze wracają do wspólnego obrazka
        self.thumb_req = set()        # miniatury w trakcie pobierania
        self.thumb_vis = set()        # widoczne teraz wiersze
        self._thumb_job = None
        self._parents = set()         # playlisty do przeliczenia (raz, po serii zmian)
        self._parents_job = None
        self.pl_titles = {}
        self.pl_thumbs = {}
        self.pl_src = {}
        self.last_clip = None
        step(40, "Wczytywanie obsługiwanych serwisów…")
        self.ies = [ie for ie in yt_dlp.extractor.gen_extractor_classes() if ie.ie_key() != "Generic"]
        step(65, "Przygotowanie interfejsu…")
        self.analyzed = set()
        self.thumb_pool = ThreadPoolExecutor(max_workers=8)
        self.dl_pool = ThreadPoolExecutor(max_workers=self.cfg["parallel"])
        self.archive_lock = threading.Lock()
        self.pending_url = None
        self.batch = set()
        self.batch_done = set()
        self.tour = None
        self.tray = None
        self.hidden = hidden
        self.on_quit = None
        self.tr = []
        self._save_job = None
        self.restoring = False
        self.waiting = set()          # czekają na godziny pobierania
        self.an_sem = threading.Semaphore(4)
        self.hotkey = None
        self.taskbar = None
        self.history = None
        self.hist_ids = set()
        self.hist_win = None
        self.latest_ytdlp = None

        refresh_autostart()
        root.title(APP_NAME)
        root.geometry("1060x720")
        root.minsize(760, 500)
        self.icon_img = load_icon()
        try:
            root.iconbitmap(default=ICON_ICO)
        except tk.TclError:
            pass
        self._icon_ph = ImageTk.PhotoImage(self.icon_img.resize((64, 64), Image.LANCZOS))
        root.iconphoto(True, self._icon_ph)
        setup_theme(root, self.cfg["theme"])
        apply_styles()

        nb = self.nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=10, pady=10)
        self.witraz = Witraz(root, nb)
        self.witraz.set(self.cfg.get("witraz", True))
        self.tab_dl = ttk.Frame(nb, padding=12)
        self.tab_links = ttk.Frame(nb, padding=12)
        self.tab_set = ttk.Frame(nb, padding=14)
        self.tab_about = ttk.Frame(nb, padding=24)
        self.tabs = {"dl": (self.tab_dl, "Pobieranie"), "links": (self.tab_links, "Linki"),
                     "set": (self.tab_set, "Ustawienia"), "about": (self.tab_about, "O programie")}
        order = [n for n in self.cfg.get("tab_order", []) if n in self.tabs]
        order += [n for n in self.tabs if n not in order]
        for n in order:
            nb.add(self.tabs[n][0], text=T(self.tabs[n][1]))
        nb.bind("<ButtonPress-1>", self.tab_press, add="+")
        nb.bind("<B1-Motion>", self.tab_drag, add="+")
        nb.bind("<ButtonRelease-1>", self.tab_release, add="+")
        self.drag_tab = None
        self.build_download_tab()
        self.links = LinksTab(self, self.tab_links)
        self.build_settings_tab()
        self.build_about_tab()
        self.show_links_tab(self.cfg["show_links"])

        step(85, "Przywracanie listy…")
        self.load_list()

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self.pump)
        root.after(300, self.watch_clipboard)
        root.bind("<F1>", lambda e: self.start_tour())
        root.bind("<Control-h>", lambda e: self.show_history())
        root.bind("<Control-o>", lambda e: self.import_txt())
        self.start_tray()
        self.setup_dnd()
        self.set_hotkey(self.cfg.get("hotkey", True))
        self.taskbar = Taskbar(root)
        self.usb_devs, self.usb_pending, self.usb_dialog = {}, [], None
        self.usb = UsbWatch(self.ui_q.put)
        self.auto_urls, self.login_asked, self.phone_dialog = {}, set(), None   # auto_urls: adres → format albo None
        self.phone_link = PhoneLink(self.cfg, self.ui_q.put)
        self.relay = RelayClient(self.cfg, self.ui_q.put)
        self.phone_link.db = self.db
        self.dbsync = DbSync(self.db, self.cfg, self.ui_q.put)
        self.clips = ClipShare(self.cfg, self.phone_link.hub, self.ui_q.put, self.dbsync)
        self.update_sync_btn()
        if self.cfg.get("phone_link"):
            lan, rel = self.phone_link.start(), self.relay.start()
            if not lan and not rel:
                self.cfg["phone_link"] = False
        root.after(90000, self.auto_update_tick)
        root.after(20000, self.tick)
        root.after(60000, self.links.watch_tick)
        root.after(8000, self.check_ytdlp_version)

    def L(self, w, key, opt="text", **kw):
        """Ustawia przetłumaczony tekst i zapamiętuje go do zmiany języka w locie."""
        def f():
            w.configure(**{opt: T(key, **kw)})
        f()
        self.tr.append(f)
        return w

    def reveal(self):
        """Pokazuje okno po ekranie powitalnym."""
        if self.hidden:
            return
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        dark_titlebar(self.root)
        if not self.cfg.get("tour_done"):
            self.root.after(600, self.start_tour)
        elif not self.cfg.get("folder"):
            self.root.after(500, self.need_folder)
        if not self.ffmpeg:
            self.root.after(300, lambda: messagebox.showwarning("FFmpeg", T(
                "Nie znaleziono FFmpeg – konwersja do MP3 i łączenie wideo nie zadziała.\n"
                "Zainstaluj: winget install Gyan.FFmpeg")))

    # ---------- okno / zasobnik ----------
    def start_tray(self):
        try:
            import pystray
        except Exception:
            return
        menu = pystray.Menu(
            pystray.MenuItem(lambda i: T("Pokaż"), lambda: self.ui_q.put(("show", None)), default=True),
            pystray.MenuItem(lambda i: T("Historia pobrań"), lambda: self.ui_q.put(("history", None))),
            pystray.MenuItem(lambda i: T("Urządzenia USB"), lambda: self.ui_q.put(("usb_menu", None))),
            pystray.MenuItem(lambda i: T("Linki z telefonu"), lambda: self.ui_q.put(("phone_menu", None))),
            pystray.MenuItem(lambda i: T("Zakończ"), lambda: self.ui_q.put(("quit", None))))
        self.tray = pystray.Icon(RUN_NAME, self.icon_img.resize((64, 64), Image.LANCZOS), APP_NAME, menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

    def notify(self, text, always=False):
        if not self.hidden and always:
            self.info_var.set(text)
            return
        if self.tray and self.hidden:
            try:
                self.tray.notify(text, APP_NAME)
            except Exception:
                pass

    def show_window(self):
        first = self.hidden
        self.hidden = False
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(200, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()
        dark_titlebar(self.root)
        if first and not self.cfg.get("tour_done"):
            self.root.after(500, self.start_tour)
        if self.usb_pending:
            dev = self.usb_pending.pop()
            self.usb_pending.clear()
            if dev["key"] in self.usb_devs:
                self.root.after(700, lambda: self.open_usb(dev, ask=True))

    def on_close(self):
        if self.cfg.get("close_to_tray") and self.tray:
            self.hidden = True
            self.root.withdraw()
        else:
            self.quit()

    def active_items(self):
        return [i for i in self.items.values() if i.state in ("queued", "running")]

    def quit(self, ask=True, restart=False):
        n = len(self.active_items())
        if ask and n and not messagebox.askyesno(APP_NAME, T(
                "Trwa pobieranie ({n}). Zamknąć program?\nPobieranie wznowisz po ponownym uruchomieniu.", n=n)):
            return
        self.save_list()
        try:
            self.links.flush()
        except Exception:
            pass
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        if self.hotkey:
            self.hotkey.stop()
        if self.on_quit:
            self.on_quit()
        if restart:
            subprocess.Popen(relaunch_cmd(), cwd=APP_DIR)
        self.root.destroy()
        os._exit(0)

    # ---------- zakładka Pobieranie ----------
    def build_download_tab(self):
        t = self.tab_dl
        top = ttk.Frame(t)
        top.pack(fill="x")
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(top, textvariable=self.url_var, font=("Segoe UI", 11))
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.url_entry.bind("<Return>", lambda e: self.analyze(self.url_var.get()))
        self.url_var.trace_add("write", self.on_url_change)
        self.L(placeholder(self.url_entry, self.url_var), "Wklej link albo wpisz tytuł, aby wyszukać na liście…")
        self.paste_btn = self.L(ttk.Button(top, command=self.paste), "Wklej")
        self.paste_btn.pack(side="left", padx=(8, 0), ipady=3)
        self.L(ttk.Button(top, command=self.show_phone_link), "Z telefonu").pack(side="left", padx=(8, 0), ipady=3)
        # szybka synchronizacja z telefonem – widoczna, gdy telefon był już połączony
        self.sync_btn = self.L(ttk.Button(top, command=self.quick_sync), "⟳ Synchronizuj")
        self.url_entry.focus_set()

        self.info_var = tk.StringVar()
        ttk.Label(t, textvariable=self.info_var, style="Muted.TLabel").pack(fill="x", pady=(6, 6))

        bot = ttk.Frame(t)
        bot.pack(side="bottom", fill="x", pady=(10, 0))
        mid = ttk.Frame(t)
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, style="List.Treeview", columns=("title", "dur", "status"),
                                 show="tree headings", selectmode="extended")
        self.tree.heading("#0", anchor="w", command=self.toggle_all)
        self.sort_by = None         # (kolumna, malejąco) – klik w nagłówek
        self.flt_snap = {}          # wyszukiwanie: pełna kolejność wierszy sprzed ukrycia
        for col, key in self.SORT_COLS:
            self.tree.heading(col, command=lambda c=col: self.sort_list(c))
        self.set_headings()
        self.tr.append(self.set_headings)
        self.tree.column("#0", width=CB_W + THUMB_W + 30, stretch=False)
        self.tree.column("title", width=420)
        self.tree.column("dur", width=70, anchor="center", stretch=False)
        self.tree.column("status", width=300, anchor="center", stretch=False)
        self.tree.tag_configure("done", foreground=GREEN)
        self.tree.tag_configure("err", foreground=RED)
        self.tree.tag_configure("pl", font=("Segoe UI Semibold", 10))
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)

        def on_scroll(*a):
            sb.set(*a)
            self.place_bars()
            self.want_thumbs()
        self.tree.configure(yscrollcommand=on_scroll)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.bars = {}
        self.tree.bind("<Configure>", lambda e: (self.tree.after_idle(self.place_bars), self.want_thumbs()), add="+")
        self.tree.bind("<Map>", lambda e: self.want_thumbs(), add="+")
        self.tree.bind("<Button-1>", self.on_click)
        self.tree.bind("<space>", self.on_space)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())
        self.tree.bind("<Button-3>", self.on_right)
        self.tree.bind("<<TreeviewOpen>>", lambda e: self.dirty(), add="+")
        self.tree.bind("<<TreeviewClose>>", lambda e: self.dirty(), add="+")
        self.menu = None
        self.build_menu()

        self.L(ttk.Button(bot, command=self.clear_done), "Wyczyść pobrane").pack(side="left", ipady=2)
        self.folder_btn = self.L(ttk.Button(bot, command=self.open_folder), "Folder")
        self.folder_btn.pack(side="left", padx=8, ipady=2)
        self.count_var = tk.StringVar(value="")
        ttk.Label(bot, textvariable=self.count_var, style="Muted.TLabel").pack(side="left", padx=8)
        self.dl_btn = self.L(ttk.Button(bot, style="Accent.TButton", command=self.download), "⬇   Pobierz")
        self.dl_btn.pack(side="right")
        self.pause_btn = ttk.Button(bot, command=self.pause_resume_all)
        self.prog_var = tk.StringVar()
        ttk.Label(bot, textvariable=self.prog_var, style="Muted.TLabel").pack(side="right", padx=16)
        self.update_count()

    def build_menu(self):
        if self.menu:
            self.menu.destroy()
        m = self.menu = tk.Menu(self.root, tearoff=0)
        m.add_command(label=T("⬇  Pobierz jako audio"), command=lambda: self.download_selected("audio"))
        m.add_command(label=T("⬇  Pobierz jako wideo"), command=lambda: self.download_selected("video"))
        m.add_command(label=T("✂  Pobierz fragment…"), command=self.download_fragment)
        m.add_command(label=T("☰  Podziel na rozdziały"), command=self.download_chapters)
        m.add_command(label=T("☰  Wczytaj całą playlistę"), command=self.load_whole_playlist)
        m.add_separator()
        m.add_command(label=T("⏸  Wstrzymaj"), command=lambda: self.pause(self.selected_items()))
        m.add_command(label=T("▶  Wznów"), command=lambda: self.resume(self.selected_items()))
        m.add_separator()
        m.add_command(label=T("Zaznacz"), command=lambda: self.set_checked_selected(True))
        m.add_command(label=T("Odznacz"), command=lambda: self.set_checked_selected(False))
        m.add_separator()
        m.add_command(label=T("Odtwórz"), command=self.play_selected)
        m.add_command(label=T("Pokaż w folderze"), command=self.reveal_selected)
        m.add_command(label=T("Otwórz w przeglądarce"), command=self.open_in_browser)
        m.add_command(label=T("Otwórz folder"), command=self.open_folder)
        m.add_separator()
        m.add_command(label=T("Wczytaj linki z pliku…"), command=self.import_txt, accelerator="Ctrl+O")
        m.add_command(label=T("Historia pobrań…"), command=self.show_history, accelerator="Ctrl+H")
        m.add_command(label=T("Urządzenia USB…"), command=self.show_usb)
        m.add_command(label=T("Linki z telefonu…"), command=self.show_phone_link)
        m.add_separator()
        m.add_command(label=T("Usuń z listy"), command=self.remove_selected)

    # ---------- zakładka Ustawienia ----------
    THEMES = [("system", "systemowy"), ("light", "jasny"), ("dark", "ciemny")]
    LANGS = [("auto", "Automatycznie"), ("pl", "Polski"), ("en", "English")]
    BROWSERS = ["", "chrome", "edge", "firefox", "brave", "opera", "vivaldi"]
    NAME_TPLS = [("title", "Tytuł"), ("artist", "Wykonawca – tytuł"), ("channel", "Kanał – tytuł"),
                 ("date", "Data – tytuł"), ("num", "Numer – tytuł (playlisty)")]
    HOURS = [f"{h:02}:00" for h in range(24)]

    def lang_names(self):
        return [T(n) for _, n in self.LANGS]

    def build_settings_tab(self):
        t = self.tab_set
        c = self.cfg
        self.v_folder = tk.StringVar(value=c["folder"])
        self.v_subs = tk.BooleanVar(value=c["subs"])
        self.v_thumb = tk.BooleanVar(value=c["embed_thumb"])
        self.v_meta = tk.BooleanVar(value=c["metadata"])
        self.v_sb = tk.BooleanVar(value=c["sponsorblock"])
        self.v_cookies = tk.StringVar()
        self.v_par = tk.IntVar(value=c["parallel"])
        self.v_plf = tk.BooleanVar(value=c["playlist_folder"])
        self.v_links = tk.BooleanVar(value=c["show_links"])
        self.v_clip = tk.BooleanVar(value=c["save_clip"])
        self.v_ask = tk.BooleanVar(value=c["ask"])
        self.v_witraz = tk.BooleanVar(value=c.get("witraz", True))
        self.v_theme = tk.StringVar()
        self.v_lang = tk.StringVar()
        self.v_auto = tk.BooleanVar(value=get_autostart())
        self.v_tray = tk.BooleanVar(value=c["close_to_tray"])
        self.v_sound = tk.BooleanVar(value=c["sound"])
        self.v_hotkey = tk.BooleanVar(value=c["hotkey"])
        self.v_tpl = tk.StringVar()
        self.v_limit = tk.StringVar(value=f"{float(c['limit']):g}")
        self.v_lim_h = tk.BooleanVar(value=c["limit_hours"])
        self.v_lim_a = tk.StringVar(value=self.HOURS[int(c["limit_from"]) % 24])
        self.v_lim_b = tk.StringVar(value=self.HOURS[int(c["limit_to"]) % 24])
        self.v_sched = tk.BooleanVar(value=c["sched"])
        self.v_sch_a = tk.StringVar(value=self.HOURS[int(c["sched_from"]) % 24])
        self.v_sch_b = tk.StringVar(value=self.HOURS[int(c["sched_to"]) % 24])
        self.v_watch = tk.IntVar(value=int(c["watch_hours"]))
        self.v_db = tk.StringVar(value=c["db_dir"] or DATA_DIR)
        self.v_upd = tk.BooleanVar(value=c.get("auto_update", True))
        self.v_plink = tk.BooleanVar(value=c.get("phone_link", False))
        self.v_clipshare = tk.BooleanVar(value=c.get("clip_share", True))
        self.v_shorts = tk.BooleanVar(value=c.get("shorts", True))
        self.v_loud = tk.BooleanVar(value=c.get("loudnorm", False))

        t.columnconfigure(0, weight=1, uniform="col")
        t.columnconfigure(1, weight=1, uniform="col")
        left = ttk.Frame(t)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right = ttk.Frame(t)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        # --- Ogólne
        g = self.L(ttk.LabelFrame(left, padding=(14, 8), style="Card.TLabelframe"), "Ogólne")
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        self.L(ttk.Label(g), "Język").grid(row=0, column=0, sticky="w", pady=4)
        self.cb_lang = ttk.Combobox(g, textvariable=self.v_lang, state="readonly", width=16)
        self.cb_lang.grid(row=0, column=1, sticky="w", padx=8)
        self.cb_lang.bind("<<ComboboxSelected>>", lambda e: self.change_lang())
        self.L(ttk.Label(g), "Motyw").grid(row=1, column=0, sticky="w", pady=4)
        self.cb_theme = ttk.Combobox(g, textvariable=self.v_theme, state="readonly", width=16)
        self.cb_theme.grid(row=1, column=1, sticky="w", padx=8)
        self.cb_theme.bind("<<ComboboxSelected>>", lambda e: self.change_theme())
        r = 2
        for text, var, cmd in (
                ("Uruchamiaj z systemem Windows (w tle)", self.v_auto, self.toggle_autostart),
                ("Zamknięcie okna chowa program do zasobnika", self.v_tray, self.save_settings),
                ("Pokaż zakładkę Linki", self.v_links, self.toggle_links_tab),
                ("Pytaj o format przed pobraniem", self.v_ask, self.save_settings),
                ("Dźwięk po zakończeniu pobierania", self.v_sound, self.sound_toggled),
                ("Ctrl+Alt+D dodaje link ze schowka (w każdym programie)", self.v_hotkey, self.hotkey_toggled),
                ("Odbieraj linki z telefonu przez Wi-Fi", self.v_plink, self.toggle_phone_link),
                ("Wspólny schowek zrzutów ekranu z telefonem", self.v_clipshare, self.save_settings),
                ("Witraż w tle", self.v_witraz, self.toggle_witraz)):
            self.L(ttk.Checkbutton(g, variable=var, command=cmd), text).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=3)
            r += 1
            if var is self.v_clipshare:       # gdzie trafiają zrzuty – i przycisk do folderu
                shots = ttk.Frame(g)
                shots.grid(row=r, column=0, columnspan=2, sticky="we", padx=(28, 0), pady=(0, 6))
                self.L(ttk.Button(shots, command=self.open_screens), "Zrzuty ekranu").pack(side="right", padx=(8, 0))
                self.L(ttk.Label(shots, style="Muted.TLabel", wraplength=330, justify="left"),
                       "Z telefonu: schowek (Ctrl+V) i folder „Zrzuty ekranu” w folderze pobierania. "
                       "Z komputera (Win+Shift+S): telefon, Obrazy/LinkGrabber.").pack(side="left", fill="x")
                r += 1

        # --- Baza linków
        db = self.L(ttk.LabelFrame(left, padding=(14, 8), style="Card.TLabelframe"), "Baza linków")
        db.pack(fill="x", pady=(14, 0))
        db.columnconfigure(0, weight=1)
        self.L(ttk.Label(db, style="Muted.TLabel"), "Folder bazy").grid(row=0, column=0, sticky="w")
        ttk.Entry(db, textvariable=self.v_db, state="readonly").grid(row=1, column=0, sticky="we", pady=(4, 8))
        ttk.Button(db, text="…", width=3, command=self.choose_db_dir).grid(row=1, column=1, padx=(6, 0), pady=(4, 8))
        self.L(ttk.Checkbutton(db, variable=self.v_clip, command=self.save_settings),
               "Zapisuj każdy skopiowany link w Linkach").grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))
        bf = ttk.Frame(db)
        bf.grid(row=3, column=0, columnspan=2, sticky="w")
        self.L(ttk.Button(bf, command=lambda: self.links.export()), "Eksportuj…").grid(row=0, column=0, sticky="we")
        self.L(ttk.Button(bf, command=lambda: self.links.import_()), "Importuj…").grid(
            row=0, column=1, padx=6, sticky="we")
        self.L(ttk.Button(bf, command=lambda: self.links.import_(BACKUP_DIR)), "Przywróć z kopii…").grid(
            row=1, column=0, pady=6, sticky="we")
        self.L(ttk.Button(bf, command=self.open_backups), "Folder kopii").grid(
            row=1, column=1, padx=6, pady=6, sticky="we")

        # --- Pobieranie
        d = self.L(ttk.LabelFrame(right, padding=(14, 8), style="Card.TLabelframe"), "Pobieranie")
        d.pack(fill="x")
        d.columnconfigure(0, weight=1)
        self.L(ttk.Label(d, style="Muted.TLabel"), "Folder pobierania").grid(row=0, column=0, sticky="w")
        ttk.Entry(d, textvariable=self.v_folder, state="readonly").grid(row=1, column=0, sticky="we", pady=(4, 8))
        ttk.Button(d, text="…", width=3, command=self.choose_folder).grid(row=1, column=1, padx=(6, 0), pady=(4, 8))
        row = ttk.Frame(d)
        row.grid(row=2, column=0, columnspan=2, sticky="we", pady=(0, 6))
        self.L(ttk.Label(row), "Równolegle").pack(side="left")
        sp = ttk.Spinbox(row, from_=1, to=MAX_PARALLEL, textvariable=self.v_par, width=4, command=self.save_settings)
        sp.pack(side="left", padx=(8, 20))
        sp.bind("<FocusOut>", lambda e: self.save_settings())
        sp.bind("<Return>", lambda e: self.save_settings())
        self.L(ttk.Label(row), "Cookies z").pack(side="left")
        self.cb_cookies = ttk.Combobox(row, textvariable=self.v_cookies, width=10, state="readonly")
        self.cb_cookies.pack(side="left", padx=8)
        self.cb_cookies.bind("<<ComboboxSelected>>", lambda e: self.save_settings())
        r = 3
        for text, var in (("Okładka w pliku", self.v_thumb), ("Metadane i rozdziały", self.v_meta),
                          ("Napisy (wideo)", self.v_subs),
                          ("Wytnij niemuzyczne fragmenty (SponsorBlock)", self.v_sb),
                          ("Playlisty do osobnych folderów", self.v_plf),
                          ("TikTok, rolki i Shorts jako wideo (folder „Krótkie filmy”)", self.v_shorts),
                          ("Wyrównaj głośność pobranego audio", self.v_loud)):
            self.L(ttk.Checkbutton(d, variable=var, command=self.save_settings), text).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=3)
            r += 1
        row = ttk.Frame(d)
        row.grid(row=r, column=0, columnspan=2, sticky="we", pady=(6, 2))
        self.L(ttk.Label(row), "Nazwa pliku").pack(side="left")
        self.cb_tpl = ttk.Combobox(row, textvariable=self.v_tpl, state="readonly", width=26)
        self.cb_tpl.pack(side="left", padx=8)
        self.cb_tpl.bind("<<ComboboxSelected>>", lambda e: self.save_settings())

        # --- Harmonogram
        h = self.L(ttk.LabelFrame(right, padding=(14, 8), style="Card.TLabelframe"), "Harmonogram")
        h.pack(fill="x", pady=(14, 0))

        def spin(parent, var, **kw):
            sp = ttk.Spinbox(parent, textvariable=var, command=self.save_settings, **kw)
            sp.bind("<FocusOut>", lambda e: self.save_settings())
            sp.bind("<Return>", lambda e: self.save_settings())
            return sp

        h.columnconfigure(0, weight=0)
        rows = [("lbl", "Limit prędkości", None), ("chk", "Limit tylko w godzinach", self.v_lim_h),
                ("chk", "Pobieraj tylko w godzinach", self.v_sched), ("lbl", "Sprawdzaj obserwowane co", None)]
        for r, (typ, text, var) in enumerate(rows):
            w = ttk.Label(h) if typ == "lbl" else ttk.Checkbutton(h, variable=var, command=self.save_settings)
            self.L(w, text).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        spin(h, self.v_limit, from_=0, to=1000, increment=0.5, width=5).grid(row=0, column=1, sticky="we")
        self.L(ttk.Label(h, style="Muted.TLabel"), "MB/s (0 = bez limitu)").grid(
            row=0, column=2, columnspan=2, sticky="w", padx=(8, 0))
        for r, a, b in ((1, self.v_lim_a, self.v_lim_b), (2, self.v_sch_a, self.v_sch_b)):
            spin(h, a, values=self.HOURS, width=5, wrap=True, state="readonly").grid(row=r, column=1, sticky="we")
            ttk.Label(h, text="–").grid(row=r, column=2, padx=6)
            spin(h, b, values=self.HOURS, width=5, wrap=True, state="readonly").grid(row=r, column=3, sticky="we")
        spin(h, self.v_watch, from_=1, to=72, width=5).grid(row=3, column=1, sticky="we")
        self.L(ttk.Label(h, style="Muted.TLabel"), "godz.").grid(row=3, column=2, columnspan=2, sticky="w",
                                                                 padx=(8, 0))
        self.tr.append(self.refresh_combos)
        self.refresh_combos()

    def refresh_combos(self):
        c = self.cfg
        self.cb_lang.configure(values=self.lang_names())
        self.v_lang.set(T(dict(self.LANGS)[c["lang"]]))
        self.cb_theme.configure(values=[T(n) for _, n in self.THEMES])
        self.v_theme.set(T(dict(self.THEMES).get(c["theme"], "systemowy")))
        self.cb_cookies.configure(values=[T("brak")] + self.BROWSERS[1:])
        self.v_cookies.set(c["cookies"] or T("brak"))
        self.cb_tpl.configure(values=[T(n) for _, n in self.NAME_TPLS])
        self.v_tpl.set(T(dict(self.NAME_TPLS).get(c["name_tpl"], "Tytuł")))

    def save_settings(self):
        c = self.cfg
        c["folder"] = self.v_folder.get()
        if c.get("usb_serial") and not any(d["serial"] == c["usb_serial"] and drive_of(c["folder"]) == L
                                           for L, d in self.usb_devs.items()):
            c["usb_serial"] = ""
        c["subs"] = self.v_subs.get()
        c["embed_thumb"] = self.v_thumb.get()
        c["metadata"] = self.v_meta.get()
        c["sponsorblock"] = self.v_sb.get()
        cookie = self.v_cookies.get()
        c["cookies"] = cookie if cookie in self.BROWSERS[1:] else ""
        c["playlist_folder"] = self.v_plf.get()
        c["save_clip"] = self.v_clip.get()
        c["ask"] = self.v_ask.get()
        c["auto_update"] = self.v_upd.get()
        c["shorts"] = self.v_shorts.get()
        c["loudnorm"] = self.v_loud.get()
        c["sound"] = self.v_sound.get()
        c["clip_share"] = self.v_clipshare.get()
        c["hotkey"] = self.v_hotkey.get()
        c["close_to_tray"] = self.v_tray.get()
        c["name_tpl"] = {T(n): k for k, n in self.NAME_TPLS}.get(self.v_tpl.get(), c["name_tpl"])
        try:
            c["limit"] = max(0.0, float(self.v_limit.get().replace(",", ".")))
        except ValueError:
            pass
        self.v_limit.set(f"{c['limit']:g}")
        c["limit_hours"] = self.v_lim_h.get()
        c["sched"] = self.v_sched.get()
        for key, var in (("limit_from", self.v_lim_a), ("limit_to", self.v_lim_b),
                         ("sched_from", self.v_sch_a), ("sched_to", self.v_sch_b)):
            try:
                c[key] = int(var.get()[:2])
            except ValueError:
                pass
        try:
            c["watch_hours"] = max(1, min(72, int(self.v_watch.get())))
        except (ValueError, tk.TclError):
            pass
        self.v_watch.set(c["watch_hours"])
        try:
            par = max(1, min(MAX_PARALLEL, int(self.v_par.get())))
        except (ValueError, tk.TclError):
            par = c["parallel"]
        self.v_par.set(par)
        if par != c["parallel"]:
            c["parallel"] = par
            self.dl_pool.shutdown(wait=False)
            self.dl_pool = ThreadPoolExecutor(max_workers=par)
            # oczekujące w starej puli – przenieś do nowej
            for it in self.items.values():
                if it.state == "queued":
                    self.start_item(it)
        save_cfg(c)

    def hotkey_toggled(self):
        self.save_settings()
        self.set_hotkey(self.v_hotkey.get())

    def set_hotkey(self, on):
        if self.hotkey:
            self.hotkey.stop()
            self.hotkey = None
        if on:
            self.hotkey = Hotkey(lambda: self.ui_q.put(("hotkey", None)))

    def on_hotkey(self):
        try:
            txt = self.root.clipboard_get()
        except tk.TclError:
            txt = ""
        urls = URL_RE.findall(txt or "")
        if not urls:
            self.notify(T("W schowku nie ma linku"), always=True)
            return
        self.last_clip = txt
        self.analyze(" ".join(urls))
        self.notify(T("Link dodany do listy pobierania"), always=True)

    def sound_toggled(self):
        self.save_settings()
        if self.v_sound.get():
            play_done_sound()

    def toggle_autostart(self):
        on = self.v_auto.get()
        try:
            set_autostart(on)
        except Exception as e:
            self.v_auto.set(not on)
            messagebox.showerror(APP_NAME, T("Nie udało się zmienić autostartu:\n{e}", e=e))
            return
        if on and not self.v_tray.get():
            self.v_tray.set(True)
            self.save_settings()

    def change_lang(self):
        names = self.lang_names()
        try:
            code = self.LANGS[names.index(self.v_lang.get())][0]
        except ValueError:
            return
        self.cfg["lang"] = code
        save_cfg(self.cfg)
        before = LANG
        set_lang(code)
        if LANG != before:
            self.retranslate()
        else:
            self.refresh_combos()

    def retranslate(self):
        """Zmiana języka w locie – bez ponownego uruchamiania."""
        for f in self.tr:
            try:
                f()
            except tk.TclError:
                pass
        for w, name in self.tabs.values():
            try:
                self.nb.tab(w, text=T(name))
            except tk.TclError:
                pass
        self.build_menu()
        for it in self.items.values():
            self.refresh_row(it)
            self.sync_bar(it)
        for pid in list(self.pl_titles):
            self.update_parent(pid)
        self.info_var.set("")
        self.update_count()
        self.update_progress()
        self.update_pause_btn()
        self.links.render()
        if self.tray:
            try:
                self.tray.update_menu()
            except Exception:
                pass

    def toggle_witraz(self):
        self.cfg["witraz"] = self.v_witraz.get()
        save_cfg(self.cfg)
        self.witraz.set(self.cfg["witraz"])

    def change_theme(self):
        code = {T(n): k for k, n in self.THEMES}.get(self.v_theme.get(), "system")
        self.cfg["theme"] = code
        save_cfg(self.cfg)
        setup_theme(self.root, code)
        apply_styles()
        self.witraz.set(self.cfg.get("witraz", True))
        self.tree.tag_configure("done", foreground=GREEN)
        self.tree.tag_configure("err", foreground=RED)
        for iid in list(self.items) + list(self.pl_titles):
            self.set_img(iid, self.is_checked(iid))
        self.redraw_bars()

    def toggle_links_tab(self):
        self.cfg["show_links"] = self.v_links.get()
        self.show_links_tab(self.cfg["show_links"])
        save_cfg(self.cfg)

    def choose_folder(self):
        d = filedialog.askdirectory(initialdir=self.v_folder.get())
        if d:
            self.v_folder.set(os.path.normpath(d))
            self.save_settings()

    def open_backups(self):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        os.startfile(BACKUP_DIR)

    def choose_db_dir(self):
        """Folder wspólny dla kilku komputerów (np. OneDrive). Baza zostaje lokalnie, a w folderze każdy komputer
        zapisuje swoje zmiany do własnego pliku (sync/<komputer>.jsonl) – bez konfliktów przy synchronizacji."""
        d = filedialog.askdirectory(title=T("Folder bazy linków (np. OneDrive)"), initialdir=self.v_db.get())
        if not d:
            return
        d = os.path.normpath(d)
        cur = os.path.normpath(self.cfg["db_dir"] or DATA_DIR)
        if d == cur:
            return
        if os.path.normpath(self.cfg["folder"]) == d:
            messagebox.showwarning(T("Folder bazy"), T("Wybierz inny folder niż folder pobranych plików."))
            return
        self.links.save()
        self.save_history()
        old_thumbs = THUMB_DIR
        set_db_dir(d)
        os.makedirs(THUMB_DIR, exist_ok=True)
        if os.path.isdir(old_thumbs) and os.path.normcase(old_thumbs) != os.path.normcase(THUMB_DIR):
            for f in os.listdir(old_thumbs):
                dst = os.path.join(THUMB_DIR, f)
                if not os.path.exists(dst):
                    shutil.copy2(os.path.join(old_thumbs, f), dst)
        import_old_files(self.db, d)            # folder starszej wersji programu (linki.json itd.) – dołącz
        self.cfg["db_dir"] = "" if d == os.path.normpath(DATA_DIR) else d
        save_cfg(self.cfg)
        self.v_db.set(d)
        self.dbsync.poke()                      # wymiana w tle – okno nie czeka na sieć
        self.on_db_changed(set(lgdb_mod().TABLES))
        messagebox.showinfo(T("Folder bazy"), T("Baza jest teraz w:\n{d}\n\nLinków w bazie: {n}",
                                                d=d, n=len(self.links.data)))

    # ---------- zakładka O programie ----------
    def build_about_tab(self):
        t = self.tab_about
        box = ttk.Frame(t)
        box.place(relx=0.5, rely=0.44, anchor="center")
        self._about_ph = ImageTk.PhotoImage(self.icon_img.resize((128, 128), Image.LANCZOS))
        ttk.Label(box, image=self._about_ph).pack()
        ttk.Label(box, text=APP_NAME, style="H1.TLabel").pack(pady=(10, 0))
        self.L(ttk.Label(box, style="Muted.TLabel"), "Wersja {v}", v=APP_VERSION).pack()
        self.L(ttk.Label(box, style="Muted.TLabel"), "Autor: {a}", a=APP_AUTHOR).pack()
        self.L(ttk.Label(box, wraplength=560, justify="center"),
               "Pobieranie muzyki i filmów oraz zbieranie linków – YouTube i ponad 1700 innych serwisów.").pack(
            pady=(14, 18))

        info = ttk.Frame(box)
        info.pack()
        rt = ", ".join(k for k in js_runtimes() if shutil.which(k)) or "—"
        self.ver_var = tk.StringVar(value=yt_dlp.version.__version__)
        ttk.Label(info, text="yt-dlp", style="Muted.TLabel").grid(row=0, column=0, sticky="e", padx=(0, 14), pady=2)
        ttk.Label(info, textvariable=self.ver_var).grid(row=0, column=1, sticky="w")
        ttk.Label(info, text="FFmpeg", style="Muted.TLabel").grid(row=1, column=0, sticky="e", padx=(0, 14), pady=2)
        if self.ffmpeg:
            ttk.Label(info, text="✓").grid(row=1, column=1, sticky="w")
        else:
            lbl = ttk.Label(info)
            self.tr.append(lambda: lbl.configure(text="✗ " + T("nie znaleziono")))
            self.tr[-1]()
            lbl.grid(row=1, column=1, sticky="w")
        for i, (k, v) in enumerate((("JavaScript", rt), ("Python", sys.version.split()[0])), start=2):
            ttk.Label(info, text=k, style="Muted.TLabel").grid(row=i, column=0, sticky="e", padx=(0, 14), pady=2)
            ttk.Label(info, text=v).grid(row=i, column=1, sticky="w")

        btns = ttk.Frame(box)
        btns.pack(pady=(22, 0))
        self.L(ttk.Button(btns, style="Accent.TButton", command=self.update_ytdlp), "Aktualizuj yt-dlp").pack(
            side="left")
        self.L(ttk.Button(btns, command=self.start_tour), "Przewodnik (F1)").pack(side="left", padx=8, ipady=2)
        self.L(ttk.Button(btns, command=lambda: os.startfile(APP_DIR)), "Folder programu").pack(side="left", ipady=2)
        manual = next((m for m in (os.path.join(APP_DIR, "LinkGrabber-instrukcja.pdf"),
                                   os.path.join(APP_DIR, "instalator", "LinkGrabber-instrukcja.pdf"))
                       if os.path.isfile(m)), None)
        if manual:
            self.L(ttk.Button(btns, command=lambda: os.startfile(manual)), "Instrukcja (PDF)").pack(
                side="left", padx=(8, 0), ipady=2)
        lic = next((m for m in (os.path.join(APP_DIR, "LICENCJE.txt"), os.path.join(APP_DIR, "instalator", "licencje.txt"))
                    if os.path.isfile(m)), None)
        if lic:
            self.L(ttk.Button(btns, command=lambda: os.startfile(lic)), "Licencje").pack(
                side="left", padx=(8, 0), ipady=2)
        self.L(ttk.Checkbutton(box, variable=self.v_upd, command=self.save_settings),
               "Codziennie sprawdzaj nową wersję yt-dlp").pack(pady=(14, 0))
        self.L(ttk.Label(box, style="Muted.TLabel"), "Działa dzięki yt-dlp i FFmpeg.").pack(pady=(26, 0))
        self.L(ttk.Label(box, style="Muted.TLabel"),
               "Wolne oprogramowanie na licencji GNU GPL v3 lub nowszej. Bez gwarancji.").pack(pady=(4, 0))

    @staticmethod
    def pypi_latest():
        """Najnowsze wydanie yt-dlp z PyPI: (wersja, adres pliku .whl, sha256)."""
        req = urllib.request.Request("https://pypi.org/pypi/yt-dlp/json", headers={"User-Agent": APP_NAME})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        ver = data["info"]["version"]
        for f in data.get("urls", []):
            if f.get("packagetype") == "bdist_wheel" and f["filename"].endswith("py3-none-any.whl"):
                return ver, f["url"], f["digests"]["sha256"], f["filename"]
        raise RuntimeError("no wheel")

    def check_ytdlp_version(self):
        def run():
            try:
                ver = self.pypi_latest()[0]
            except Exception:
                return
            if ver_tuple(ver) > ver_tuple(yt_dlp.version.__version__):
                self.latest_ytdlp = ver
                self.ui_q.put(("ver", T("{v} (dostępna {n})", v=yt_dlp.version.__version__, n=ver)))
        threading.Thread(target=run, daemon=True).start()

    def update_ytdlp(self, auto=False):
        """Pobiera najnowsze yt-dlp (plik .whl z PyPI, sprawdzony sumą SHA-256) do folderu lib/.
        auto=True – codzienne sprawdzenie w tle: bez pytań, nowa wersja działa od następnego uruchomienia."""
        if not auto:
            self.ver_var.set(T("Aktualizuję…"))

        def run():
            import hashlib
            try:
                ver, url, sha, fname = self.pypi_latest()
                if ver_tuple(ver) <= ver_tuple(yt_dlp.version.__version__):
                    if not auto:
                        self.ui_q.put(("ver", T("{v} – najnowsza", v=yt_dlp.version.__version__)))
                    return
                if auto and os.path.exists(os.path.join(LIB_DIR, fname)):
                    return                  # już pobrana, czeka na ponowne uruchomienie
                req = urllib.request.Request(url, headers={"User-Agent": APP_NAME})
                with urllib.request.urlopen(req, timeout=120) as r:
                    blob = r.read()
                if hashlib.sha256(blob).hexdigest() != sha:
                    raise RuntimeError("SHA-256")
                os.makedirs(LIB_DIR, exist_ok=True)
                dst = os.path.join(LIB_DIR, fname)
                with open(dst + ".tmp", "wb") as f:
                    f.write(blob)
                os.replace(dst + ".tmp", dst)
                for old in glob.glob(os.path.join(LIB_DIR, "yt_dlp-*.whl")):
                    if os.path.normcase(old) != os.path.normcase(dst):
                        try:
                            os.remove(old)
                        except OSError:
                            pass
                self.ui_q.put(("ver", T("Zaktualizowano do {v}", v=ver)))
                self.ui_q.put(("upd_auto" if auto else "restart_ask", ver))
            except Exception:
                if not auto:
                    self.ui_q.put(("ver", T("Błąd aktualizacji")))

        threading.Thread(target=run, daemon=True).start()

    # ---------- zakładki: przeciąganie ----------
    def tab_at(self, x, y):
        try:
            return self.nb.index(f"@{x},{y}")
        except tk.TclError:
            return None

    def tab_press(self, e):
        i = self.tab_at(e.x, e.y)
        self.drag_tab = self.nb.tabs()[i] if i is not None else None

    def tab_drag(self, e):
        if not self.drag_tab:
            return
        i = self.tab_at(e.x, e.y)
        if i is not None and self.nb.tabs()[i] != self.drag_tab:
            self.nb.insert(i, self.drag_tab)

    def tab_release(self, _):
        if self.drag_tab:
            self.drag_tab = None
            by_widget = {str(w): k for k, (w, _) in self.tabs.items()}
            self.cfg["tab_order"] = [by_widget[t] for t in self.nb.tabs() if t in by_widget]
            save_cfg(self.cfg)

    def show_links_tab(self, show):
        if show:
            self.nb.add(self.tab_links)
        else:
            self.nb.hide(self.tab_links)

    # ---------- przewodnik ----------
    def tab_rect(self, tab):
        nb = self.nb
        try:
            idx = nb.index(tab)
        except tk.TclError:
            return None
        xs = []
        for y in (12, 18, 24):
            for x in range(0, nb.winfo_width(), 3):
                if self.tab_at(x, y) == idx:
                    xs.append(x)
            if xs:
                break
        if not xs:
            return None
        return (nb.winfo_rootx() + min(xs), nb.winfo_rooty() + 2, max(xs) - min(xs) + 3, 36)

    def col_rect(self, col):
        t = self.tree
        x = 0
        for c in ("#0",) + tuple(t["columns"]):
            w = int(t.column(c, "width"))
            if c == col:
                return (t.winfo_rootx() + x, t.winfo_rooty(), min(w, t.winfo_width() - x), t.winfo_height())
            x += w
        return None

    def start_tour(self):
        if self.tour or self.hidden:
            return
        dl = lambda: self.nb.select(self.tab_dl)
        steps = [
            (None, dl, T("Witaj w LinkGrabber"),
             T("Krótki przewodnik pokaże, co i gdzie jest. Zajmie pół minuty.\n"
               "Strzałki ← → lub przyciski poniżej, Esc – zakończ.")),
            (lambda: self.url_entry, dl, T("1. Wklej link"),
             T("Wklej tu link z YouTube, CDA, TVP, SoundCloud i ponad 1700 innych serwisów.\n"
               "Wystarczy też skopiować link w przeglądarce (Ctrl+C) – program sam go złapie. "
               "Możesz też przeciągnąć link lub plik .txt z linkami na okno albo nacisnąć Ctrl+Alt+D "
               "w dowolnym programie.")),
            (lambda: self.tree, dl, T("2. Lista i zaznaczanie"),
             T("Tu pojawiają się utwory, filmy i całe playlisty – z tytułem, czasem i miniaturą. "
               "Lista zostaje po zamknięciu programu.\n"
               "Kliknij wiersz, aby go zaznaczyć. Kliknięcie nagłówka playlisty zaznacza całą.")),
            (lambda: self.tree, dl, T("3. Prawy przycisk myszy"),
             T("Menu pod prawym przyciskiem: pobierz jako audio lub wideo, tylko fragment albo z podziałem "
               "na rozdziały, wstrzymaj, wznów, odtwórz, pokaż w folderze, historia pobrań (Ctrl+H).")),
            (lambda: self.dl_btn, dl, T("4. Pobierz"),
             T("Pobiera zaznaczone pozycje. Przed pobraniem zapyta: audio czy wideo, "
               "format i jakość – i zapamięta wybór.")),
            (lambda: self.col_rect("status"), dl, T("5. Postęp"),
             T("Przy każdym pobieranym pliku pojawi się pasek postępu z prędkością i pozostałym czasem.\n"
               "Kliknij pasek, aby wstrzymać lub wznowić pobieranie. Gotowe pliki są wyróżnione kolorem.")),
            (lambda: self.folder_btn, dl, T("6. Folder"), T("Otwiera folder z pobraną muzyką i filmami.")),
        ]
        if self.nb.tab(self.tab_links, "state") != "hidden":
            steps.append((lambda: self.tab_rect(self.tab_links), dl, T("7. Linki"),
                          T("Każdy wklejony lub skopiowany link trafia do zakładki Linki – z miniaturą. "
                            "Możesz do niego wrócić i pobrać go później. Prawy przycisk na kanale lub "
                            "playliście – Obserwuj: nowe filmy pobiorą się same.")))
        steps += [
            (lambda: self.tab_rect(self.tab_set), dl, T("Ustawienia"),
             T("Folder pobierania, język, motyw, start z Windows, liczba równoczesnych pobrań, "
               "nazwy plików, limit prędkości, godziny pobierania, folder bazy (np. OneDrive), "
               "eksport, import i kopie zapasowe.")),
            (lambda: self.tab_rect(self.tab_about), dl, T("O programie"),
             T("Wersja programu, aktualizacja yt-dlp i ten przewodnik.")),
            (None, dl, T("Gotowe!"),
             T("Przewodnik możesz otworzyć ponownie klawiszem F1 lub w zakładce O programie.")),
        ]
        self.tour = Tour(self.root, steps, self.end_tour)

    def end_tour(self):
        self.tour = None
        self.cfg["tour_done"] = True
        save_cfg(self.cfg)
        if not self.cfg.get("folder"):         # pierwsze uruchomienie: po przewodniku – wybór folderu
            self.root.after(300, self.need_folder)

    # ---------- wspólne opcje yt-dlp ----------
    def base_opts(self):
        o = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": QuietLogger(),
            "js_runtimes": js_runtimes(),
            "windowsfilenames": True,
            "ignoreerrors": False,
            "retries": 10,
            "fragment_retries": 10,
            "extractor_retries": 3,
            "file_access_retries": 5,
            "socket_timeout": 30,
            "concurrent_fragment_downloads": 4,
            "continuedl": True,
        }
        if self.ffmpeg:
            o["ffmpeg_location"] = self.ffmpeg
        ck = self.cfg.get("cookies")
        # Firefox odinstalowany albo bez profilu: bez cookies, zamiast błędu przy każdym linku
        if ck and (ck != "firefox" or firefox_installed()):
            o["cookiesfrombrowser"] = (ck,)
        return o

    # ---------- wczytywanie linków ----------
    def paste(self):
        try:
            txt = self.root.clipboard_get()
        except tk.TclError:
            return
        self.url_var.set(txt.strip())

    def supported(self, url):
        return bool(SHARE_RE.match(url)) or any(ie.suitable(url) for ie in self.ies)

    def watch_clipboard(self):
        try:
            txt = self.root.clipboard_get()
        except tk.TclError:
            txt = None
        if txt and txt != self.last_clip:
            self.last_clip = txt
            found = URL_RE.findall(txt)
            if self.cfg.get("save_clip"):
                for u in found:
                    self.links.add_url(u)
            urls = [u for u in found if u not in self.analyzed and self.supported(u)]
            if urls:
                self.url_var.set(" ".join(urls))
                if self.hidden:
                    self.notify(T("Link dodany do listy pobierania"))
        self.root.after(500, self.watch_clipboard)

    def on_url_change(self, *_):
        if self.pending_url:
            self.root.after_cancel(self.pending_url)
        txt = self.url_var.get()
        if txt.strip() and not URL_RE.search(txt):     # zwykły tekst – szukaj na liście
            self.pending_url = self.root.after(150, lambda: self.filter_list(self.url_var.get()))
            return
        if self.flt_snap:
            self.filter_list("")
        self.pending_url = self.root.after(350, lambda: self.analyze(self.url_var.get(), auto=True))

    def analyze(self, text, auto=False):
        urls = URL_RE.findall(text or "")
        urls = [u for u in urls if not (auto and u in self.analyzed)]
        if not urls:
            return
        for u in urls:
            self.analyzed.add(u)
            self.links.add_url(u)
            if u in self.pl_src.values() or any(i.url == u for i in self.items.values()):
                self.info_var.set(T("Już jest na liście"))
                continue
            self.info_var.set(T("Wczytuję…"))
            threading.Thread(target=self._analyze_worker, args=(u,), daemon=True).start()
        self.url_var.set("")

    def _analyze_worker(self, url, whole=False):
        with self.an_sem:
            self._analyze(url, whole)

    def load_whole_playlist(self):
        """Menu: dla pozycji dodanych z linku „utwór z playlisty” – wczytaj całą tę playlistę."""
        srcs = []
        for it in self.selected_items():
            if it.pl_url and it.pl_url not in srcs:
                srcs.append(it.pl_url)
        if not srcs:
            self.info_var.set(T("Zaznacz pozycję dodaną z linku do playlisty"))
            return
        for u in srcs:
            if u in self.pl_src.values():
                self.info_var.set(T("Już jest na liście"))
                continue
            self.info_var.set(T("Wczytuję…"))
            threading.Thread(target=self._analyze_worker, args=(u, True), daemon=True).start()

    def _analyze(self, url, whole=False):
        opts = self.base_opts()
        opts["extract_flat"] = "in_playlist"
        opts["lazy_playlist"] = False
        src = resolve_share(url) if SHARE_RE.match(url) else url
        pl_url = None
        if not whole:
            src, pl_url = split_playlist(src)
        if pl_url:
            opts["noplaylist"] = True
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(src, download=False)
        except Exception as e:
            self.analyzed.discard(url)
            if LOGIN_RE.search(str(e)):
                self.ui_q.put(("need_login", (url, None)))
            err = self.short_err(e)
            if "Unsupported URL" in err or "No video" in err:
                err = T("Brak materiału do pobrania – link zapisany w zakładce Linki")
            else:
                err = T("Błąd: {e}", e=err)
            self.ui_q.put(("info", err))
            return
        if info.get("_type") in ("playlist", "multi_video") or info.get("entries") is not None:
            entries = channel_videos([e for e in (info.get("entries") or []) if e])
            pl_title = info.get("title") or T("Playlista")
            want_id = None
            m = re.search(r"[?&]v=([\w-]{11})", url)
            if m:
                want_id = m.group(1)
            items = []
            for n, e in enumerate(entries, 1):
                u = e.get("webpage_url") or e.get("url")
                if not u:
                    continue
                if not u.startswith("http") and e.get("ie_key") == "Youtube":
                    u = f"https://www.youtube.com/watch?v={e.get('id')}"
                it = Item(u, e.get("title"), e.get("id"), e.get("ie_key") or e.get("extractor_key"),
                          e.get("duration"), pick_thumb(e), playlist=pl_title)
                it.checked = bool(want_id and e.get("id") == want_id)
                if it.checked:
                    want_id = None      # miks potrafi mieć ten sam utwór wiele razy
                it.index = n
                items.append(it)
            if not items:           # strona bez filmów (yt-dlp widzi ją jako pustą playlistę)
                self.ui_q.put(("info", T("Brak materiału do pobrania – link zapisany w zakładce Linki")))
                return
            pl_thumb = (items[0].thumb if items else None) or pick_thumb(info)
            self.ui_q.put(("playlist", (pl_title, items, pl_thumb, url)))
            self.ui_q.put(("link", {"url": url, "title": pl_title, "thumb": pl_thumb,
                                    "type": T("Playlista ({n})", n=len(items))}))
        else:
            page, title, ek = info.get("webpage_url") or url, info.get("title"), info.get("extractor_key")
            if ek in ("Facebook", "Instagram"):
                title = clean_title(info) or title
            if ek == "Facebook" and info.get("id") and re.search(r"/share/r/|/reels?/", url) \
                    and not is_short(page):
                # rolka z „Udostępnij” rozwija się do /watch/?v=… – zostaw adres rolki, żeby dalej
                # trafiała do „Krótkich filmów” jako wideo (i z krótką nazwą pliku)
                page = f"https://www.facebook.com/reel/{info['id']}"
            it = Item(page, title, info.get("id"), ek, info.get("duration"), pick_thumb(info),
                      formats=info.get("formats"))
            it.checked = True
            it.pl_url = pl_url
            if url in self.auto_urls:   # z telefonu: True albo format wybrany w aplikacji
                it.auto = self.auto_urls.pop(url) or True
            self.ui_q.put(("single", it))
            self.ui_q.put(("link", {"url": url, "title": it.title, "thumb": it.thumb,
                                    "type": fmt_dur(it.duration) or T("Film")}))

    @staticmethod
    def short_err(e):
        s = str(e)
        s = re.sub(r"\x1b\[[0-9;]*m", "", s)
        s = s.replace("ERROR: ", "")
        return s.splitlines()[0][:160] if s else T("nieznany")

    # ---------- lista: zapis i przywracanie ----------
    def dirty(self):
        if self.restoring:
            return
        if not self._save_job:
            self._save_job = self.root.after(800, self.save_list)

    def save_list(self):
        if self._save_job:
            try:
                self.root.after_cancel(self._save_job)
            except tk.TclError:
                pass
        self._save_job = None
        rows = []
        for top in self.kids(""):
            if top in self.items:
                rows.append(self.items[top].to_dict())
            else:
                rows.append({"pl": self.pl_titles.get(top, ""), "thumb": self.pl_thumbs.get(top),
                             "src": self.pl_src.get(top), "open": bool(self.tree.item(top, "open")),
                             "items": [self.items[k].to_dict() for k in self.kids(top)
                                       if k in self.items]})
        try:
            write_json(LIST_PATH, {"v": 1, "rows": rows})
        except OSError:
            pass

    def load_list(self):
        try:
            with open(LIST_PATH, encoding="utf-8") as f:
                rows = json.load(f).get("rows", [])
        except FileNotFoundError:
            return
        except Exception:
            try:
                shutil.copy2(LIST_PATH, LIST_PATH + ".uszkodzony")
            except OSError:
                pass
            return
        self.restoring = True
        try:
            for r in rows:
                if "pl" in r:
                    items = [Item.from_dict(d) for d in r.get("items", []) if d.get("url")]
                    if items:
                        self.add_playlist(r["pl"], items, r.get("thumb"), r.get("src"), r.get("open", True))
                elif r.get("url"):
                    self.add_item(Item.from_dict(r))
            for it in self.items.values():
                self.analyzed.add(it.url)
                self.sync_bar(it)
            self.analyzed |= {u for u in self.pl_src.values() if u}
        finally:
            self.restoring = False
        self.update_count()
        self.update_pause_btn()

    # ---------- lista ----------
    def add_item(self, it, parent=""):
        if self.sort_by and not self.restoring:     # nowa pozycja trafia na koniec – lista już nie jest posortowana
            self.sort_by = None
            self.set_headings()
        it.iid = self.tree.insert(parent, "end", text="", values=(it.title, fmt_dur(it.duration), ""))
        self.items[it.iid] = it
        self.refresh_row(it)
        self.want_thumbs()          # miniatura – gdy wiersz będzie widoczny

    def add_playlist(self, title, items, pl_thumb, src, open_=True):
        total = sum(i.duration or 0 for i in items)
        pid = self.tree.insert("", "end", text="", open=open_, tags=("pl",),
                               values=(f"{title}  ({len(items)})", fmt_dur(total), ""))
        self.pl_titles[pid] = title
        self.pl_thumbs[pid] = pl_thumb
        self.pl_src[pid] = src
        for it in items:
            self.add_item(it, pid)
        self.update_parent(pid)
        return pid

    def want_thumbs(self):
        if not self._thumb_job:
            self._thumb_job = self.root.after(120, self.load_visible_thumbs)

    def visible_rows(self):
        out, h, y = [], self.tree.winfo_height(), 1
        while y < h:
            iid = self.tree.identify_row(y)
            if not iid:
                y += 8
                continue
            out.append(iid)
            bb = self.tree.bbox(iid)
            y = bb[1] + bb[3] + 1 if bb else y + THUMB_H
        return out

    def load_visible_thumbs(self):
        """Miniatury tylko dla wierszy na ekranie (lista może mieć tysiące pozycji)."""
        self._thumb_job = None
        try:
            vis = self.visible_rows() if self.root.state() != "withdrawn" else []
        except tk.TclError:
            return
        self.thumb_vis = set(vis)
        for iid in vis:
            if iid in self.raw or iid in self.thumb_req:
                continue
            url = self.items[iid].thumb if iid in self.items else self.pl_thumbs.get(iid)
            if url:
                self.thumb_req.add(iid)
                self.thumb_pool.submit(self._thumb_worker, iid, url)

    def _thumb_worker(self, iid, url):
        if iid not in self.thumb_vis:      # przewinięte, zanim przyszła kolej – wczyta się, gdy wróci na ekran
            self.thumb_req.discard(iid)
            return
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=15).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            im = im.resize((THUMB_W, THUMB_H), Image.LANCZOS)
            self.ui_q.put(("thumb", (iid, im)))
        except Exception:
            self.thumb_req.discard(iid)

    def typical_song_len(self):
        """Typowa (środkowa) długość utworu na liście pobierania – do szacowania, ile się zmieści."""
        ds = sorted(i.duration for i in self.items.values() if i.duration and 30 <= i.duration <= 1200)
        return int(ds[len(ds) // 2]) if len(ds) >= 3 else 240

    # ---------- sortowanie (klik w nagłówek) ----------
    SORT_COLS = (("title", "Tytuł"), ("dur", "Czas"), ("status", "Status"))

    def head_text(self, col, key):
        s = T(key)
        if self.sort_by and self.sort_by[0] == col:
            s += "  ▼" if self.sort_by[1] else "  ▲"
        return s

    def set_headings(self):
        for col, key in self.SORT_COLS:
            self.tree.heading(col, text=self.head_text(col, key))

    def sort_key(self, iid, col):
        if iid in self.items:
            its = [self.items[iid]]
            title = its[0].title or ""
        else:
            its = [self.items[k] for k in self.kids(iid) if k in self.items]
            title = self.pl_titles.get(iid, "")
        if col == "title":
            return (fold(title),)
        if col == "dur":
            return (sum(i.duration or 0 for i in its), fold(title))
        order = {"running": 0, "queued": 1, "paused": 2, "error": 3, "done": 5}

        def rank(i):
            if i.state in order:
                return order[i.state]
            return 4 if i.key and i.key in self.archive else 6
        return (min((rank(i) for i in its), default=6), fold(title))

    def sort_list(self, col):
        desc = bool(self.sort_by and self.sort_by[0] == col and not self.sort_by[1])
        self.sort_by = (col, desc)
        parents = [""] + [p for p in self.kids("") if p not in self.items]
        for p in parents:
            ordered = sorted(self.kids(p), key=lambda i: self.sort_key(i, col), reverse=desc)
            if self.flt_snap and p in self.flt_snap:
                self.flt_snap[p] = ordered
            n = 0
            vis = set(self.tree.get_children(p))
            for iid in ordered:
                if not self.flt_snap or iid in vis:
                    self.tree.move(iid, p, n)
                    n += 1
        self.set_headings()
        self.tree.after_idle(self.place_bars)
        self.dirty()

    # ---------- wyszukiwanie na liście (pole linku) ----------
    def kids(self, parent=""):
        """Wszystkie dzieci wiersza – także te ukryte przez wyszukiwanie, w pierwotnej kolejności."""
        vis = list(self.tree.get_children(parent))
        snap = self.flt_snap.get(parent) if self.flt_snap else None
        if snap is None:
            return vis
        seen = set(snap)
        return [i for i in snap if self.tree.exists(i)] + [i for i in vis if i not in seen]

    def filter_list(self, text):
        q = fold(text.strip())
        if not q:
            if self.flt_snap:
                for p in [""] + [x for x in self.kids("") if x not in self.items]:
                    for n, iid in enumerate(self.kids(p)):
                        self.tree.move(iid, p, n)
                self.flt_snap = {}
                self.info_var.set("")
                self.tree.after_idle(self.place_bars)
            return
        if not self.flt_snap:
            self.flt_snap = {"": list(self.tree.get_children(""))}
            for p in self.flt_snap[""]:
                if p not in self.items:
                    self.flt_snap[p] = list(self.tree.get_children(p))
        words = q.split()
        hit = lambda s: all(w in fold(s) for w in words)
        found, n = 0, 0
        for top in self.kids(""):
            if top in self.items:
                show = hit(self.items[top].title)
                found += show
            else:
                whole = hit(self.pl_titles.get(top, ""))
                k = 0
                for iid in self.kids(top):
                    if whole or (iid in self.items and hit(self.items[iid].title)):
                        self.tree.move(iid, top, k)
                        k += 1
                    elif self.tree.parent(iid) == top:
                        self.tree.detach(iid)
                show = k > 0
                found += k
                if show and not whole:
                    self.tree.item(top, open=True)
            if show:
                self.tree.move(top, "", n)
                n += 1
            else:
                self.tree.detach(top)
        self.info_var.set(T("Znaleziono: {n}", n=found) if found else T("Nic na liście nie pasuje do „{q}”",
                                                                           q=text.strip()))
        self.tree.after_idle(self.place_bars)

    def status_of(self, it):
        if it.state == "done":
            if it.phone == "copy":
                return T("⇄ Kopiowanie na telefon…"), "done"
            if it.phone == "ok":
                return T("✓ Na telefonie"), "done"
            if it.phone == "fail":
                return T("✓ Pobrano – nie skopiowano na telefon"), "done"
            return (T("✓ Pobrano (wideo)") if it.kind == "video" else T("✓ Pobrano (audio)")), "done"
        if it.state == "error":
            return "✗ " + it.err, "err"
        if it.state in ("queued", "running", "paused"):
            return "", ""
        if it.key and it.key in self.archive:
            return T("✓ Pobrano wcześniej"), "done"
        return "", ""

    def refresh_row(self, it):
        if not self.tree.exists(it.iid):
            return
        status, tag = self.status_of(it)
        vals = list(self.tree.item(it.iid, "values"))
        vals[2] = status
        self.tree.item(it.iid, values=vals, tags=(tag,) if tag else ())
        self.set_img(it.iid, it.checked)
        parent = self.tree.parent(it.iid)
        if parent:
            self.queue_parent(parent)
        self.dirty()

    def queue_parent(self, pid):
        """Nagłówek playlisty przeliczany raz po serii zmian – inaczej dodanie albo zaznaczenie
        tysięcy pozycji przeliczałoby całą playlistę przy każdej z nich."""
        self._parents.add(pid)
        if not self._parents_job:
            self._parents_job = self.root.after_idle(self.flush_parents)

    def flush_parents(self):
        self._parents_job = None
        ps, self._parents = self._parents, set()
        for p in ps:
            self.update_parent(p)

    def shared_img(self, checked):
        key = (bool(checked), DARK)
        if key not in self.ph_shared:
            self.ph_shared[key] = ImageTk.PhotoImage(compose(None, checked))
        return self.ph_shared[key]

    def set_img(self, iid, checked):
        if not self.tree.exists(iid):
            return
        im = self.raw.get(iid)
        if im is None:
            self.imgs.pop(iid, None)
            self.tree.item(iid, image=self.shared_img(checked))
            return
        ph = ImageTk.PhotoImage(compose(im, checked))
        self.imgs[iid] = ph
        self.tree.item(iid, image=ph)

    def set_thumb(self, iid, im):
        self.thumb_req.discard(iid)
        if not self.tree.exists(iid):
            return
        self.raw[iid] = im
        self.thumb_lru[iid] = None
        self.thumb_lru.move_to_end(iid)
        while len(self.thumb_lru) > THUMB_CAP:
            old, _ = self.thumb_lru.popitem(last=False)
            self.raw.pop(old, None)
            if self.tree.exists(old):
                self.set_img(old, self.is_checked(old))
            else:
                self.imgs.pop(old, None)
        self.set_img(iid, self.is_checked(iid))

    def is_checked(self, iid):
        if iid in self.items:
            return self.items[iid].checked
        kids = [self.items[k] for k in self.kids(iid) if k in self.items]
        return bool(kids) and all(k.checked for k in kids)

    def update_parent(self, pid):
        if not self.tree.exists(pid):
            return
        kids = [self.items[k] for k in self.kids(pid) if k in self.items]
        if not kids:
            self.tree.delete(pid)
            for d in (self.pl_titles, self.pl_thumbs, self.pl_src):
                d.pop(pid, None)
            self.dirty()
            return
        total = sum(k.duration or 0 for k in kids)
        vals = list(self.tree.item(pid, "values"))
        vals[0] = f"{self.pl_titles.get(pid) or T('Playlista')}  ({len(kids)})"
        vals[1] = fmt_dur(total)
        self.tree.item(pid, values=vals)
        self.set_img(pid, self.is_checked(pid))

    def update_count(self):
        n = sum(1 for i in self.items.values() if i.checked)
        self.count_var.set(T("Zaznaczone: {n}", n=n) if n else "")
        allc = bool(self.items) and all(i.checked for i in self.items.values())
        self.tree.heading("#0", text=("☑" if allc else "☐") + "  " + T("Wszystko"))

    def on_click(self, e):
        if self.tree.identify("region", e.x, e.y) == "heading":
            return
        iid = self.tree.identify_row(e.y)
        if not iid or e.state & 0x0005:
            return
        if iid in self.items:
            it = self.items[iid]
            it.checked = not it.checked
            self.refresh_row(it)
        else:
            kids = [self.items[k] for k in self.tree.get_children(iid) if k in self.items]
            state = not all(k.checked for k in kids)
            for k in kids:
                k.checked = state
                self.refresh_row(k)
        self.update_count()

    def on_space(self, _):
        sel = [self.items[i] for i in self.tree.selection() if i in self.items]
        if sel:
            state = not all(i.checked for i in sel)
            for i in sel:
                i.checked = state
                self.refresh_row(i)
            self.update_count()
        return "break"

    def on_right(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.menu.tk_popup(e.x_root, e.y_root)

    def selected_items(self):
        out = []
        for iid in self.tree.selection():
            targets = [iid] if iid in self.items else list(self.tree.get_children(iid))
            out += [self.items[t] for t in targets if t in self.items and self.items[t] not in out]
        return out

    def set_checked_selected(self, state):
        for it in self.selected_items():
            it.checked = state
            self.refresh_row(it)
        self.update_count()

    def toggle_all(self):
        its = list(self.items.values())
        if self.flt_snap:           # przy wyszukiwaniu – tylko to, co widać
            vis = []
            for top in self.tree.get_children(""):
                vis += [top] if top in self.items else list(self.tree.get_children(top))
            its = [self.items[i] for i in vis if i in self.items]
        state = not all(i.checked for i in its) if its else True
        for i in its:
            i.checked = state
            self.refresh_row(i)
        self.update_count()

    def forget_item(self, it):
        it.stop = True
        it.token += 1
        self.drop_bar(it.iid)
        self.items.pop(it.iid, None)
        for d in (self.raw, self.imgs, self.thumb_lru):
            d.pop(it.iid, None)

    def remove_selected(self):
        parents = set()
        for iid in self.tree.selection():
            if not self.tree.exists(iid):
                continue
            for k in self.kids(iid):
                if k in self.items:
                    self.forget_item(self.items[k])
            p = self.tree.parent(iid)
            if p:
                parents.add(p)
            if iid in self.items:
                self.forget_item(self.items[iid])
            if iid in self.pl_titles:
                for d in (self.pl_titles, self.pl_thumbs, self.pl_src):
                    d.pop(iid, None)
            self.tree.delete(iid)
        for p in parents:
            self.update_parent(p)
        self.update_count()
        self.update_progress()
        self.update_pause_btn()
        self.dirty()

    def clear_done(self):
        for iid, it in list(self.items.items()):
            if it.done:
                self.tree.delete(iid)
                del self.items[iid]
        for p in self.kids(""):
            if p not in self.items:
                self.update_parent(p)
        self.update_count()
        self.dirty()

    def need_folder(self):
        """Folder na pobrane pliki wybiera użytkownik – przy pierwszym uruchomieniu albo przed pierwszym pobraniem."""
        if self.cfg.get("folder"):
            return True
        if time.time() - getattr(self, "_folder_ask", 0) < 3:     # anulowane przed chwilą – nie pytaj w kółko
            return False
        if self.hidden:
            self.show_window()
        messagebox.showinfo(APP_NAME, T("Wybierz folder, w którym program ma zapisywać pobrane pliki.\n"
                                        "Możesz go później zmienić w Ustawieniach."), parent=self.root)
        d = filedialog.askdirectory(title=T("Folder na pobrane pliki"), parent=self.root)
        self._folder_ask = time.time()
        if not d:
            self.info_var.set(T("Nie wybrano folderu na pobrane pliki – wybierz go w Ustawieniach"))
            return False
        d = os.path.normpath(d)
        self.cfg["folder"] = d
        self.v_folder.set(d)
        save_cfg(self.cfg)
        return True

    def open_folder(self):
        if not self.need_folder():
            return
        d = self.cfg["folder"]
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    def open_screens(self):
        if not self.need_folder():
            return
        d = screens_dir(self.cfg)
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    def open_in_browser(self):
        import webbrowser
        for it in self.selected_items()[:10]:
            webbrowser.open(it.url)

    # ---------- pobieranie ----------
    def checked_items(self):
        return [i for i in self.items.values() if i.checked]

    def choice_for(self, kind):
        c = self.cfg
        return (c["audio_fmt"], c["audio_q"]) if kind == "audio" else (c["video_q"], c["video_ext"])

    def pick_kind(self, items):
        """Audio czy wideo – pyta (jeśli tak ustawiono) albo bierze zapamiętany wybór."""
        kind = self.cfg["dl_kind"]
        if self.cfg["ask"]:
            formats = items[0].formats if len(items) == 1 else None
            kind = DownloadDialog(self.root, self.cfg, formats, len(items)).result
            if not kind:
                return None
            self.v_ask.set(self.cfg["ask"])
        return kind

    def download(self):
        items = self.checked_items()
        if not items:
            self.info_var.set(T("Zaznacz coś na liście"))
            return
        if self.cfg.get("shorts", True):      # TikTok, rolki, Shorts – bez pytania, jako wideo
            shorts = [i for i in items if is_short(i.url)]
            for it in shorts:
                self.queue_item(it, "video", self.choice_for("video"))
            items = [i for i in items if i not in shorts]
            if not items:
                return
        kind = self.pick_kind(items)
        if not kind:
            return
        for it in items:
            self.queue_item(it, kind, self.choice_for(kind))

    def download_fragment(self):
        items = self.selected_items()
        if not items:
            self.info_var.set(T("Zaznacz coś na liście"))
            return
        it = items[0]
        rng = FragmentDialog(self.root, it).result
        if not rng:
            return
        kind = self.pick_kind([it])
        if kind:
            self.queue_item(it, kind, self.choice_for(kind), section=list(rng))

    def download_chapters(self):
        items = self.selected_items()
        if not items:
            self.info_var.set(T("Zaznacz coś na liście"))
            return
        kind = self.pick_kind(items)
        if not kind:
            return
        for it in items:
            self.queue_item(it, kind, self.choice_for(kind), split=True)

    def selected_file(self):
        for it in self.selected_items():
            if it.path and os.path.exists(it.path):
                return it.path
        return None

    def play_selected(self):
        p = self.selected_file()
        if p:
            os.startfile(p)
        elif any(i.phone == "ok" for i in self.selected_items()):
            self.info_var.set(T("Plik jest na telefonie"))
        else:
            self.info_var.set(T("Ten plik nie został jeszcze pobrany"))

    def reveal_selected(self):
        if not show_in_folder(self.selected_file()):
            self.open_folder()

    # ---------- przeciągnij i upuść, linki z pliku ----------
    def setup_dnd(self):
        try:
            from tkinterdnd2 import DND_FILES, DND_TEXT
            self.root.tk.call("package", "present", "tkdnd")
            self.root.drop_target_register(DND_TEXT, DND_FILES)
            self.root.dnd_bind("<<DropEnter>>", lambda e: "copy")
            self.root.dnd_bind("<<DropPosition>>", lambda e: "copy")
            self.root.dnd_bind("<<Drop>>", self.on_drop)
        except Exception:
            pass

    @staticmethod
    def urls_from_file(path):
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                txt = f.read(5_000_000)
        except OSError:
            return []
        return URL_RE.findall(txt)

    def on_drop(self, e):
        data = e.data or ""
        urls = URL_RE.findall(data)
        if not urls:
            try:
                files = self.root.tk.splitlist(data)
            except tk.TclError:
                files = [data]
            for f in files:
                if os.path.isfile(f):
                    urls += self.urls_from_file(f)
        self.add_urls(urls)
        return "copy"

    def add_urls(self, urls):
        urls = list(dict.fromkeys(u.rstrip(".,);]'\"") for u in urls))
        if not urls:
            self.info_var.set(T("Nie znaleziono linków"))
            return
        if self.nb.select() == str(self.tab_links):
            for u in urls:
                self.links.add_url(u)
            return
        self.nb.select(self.tab_dl)
        self.analyze(" ".join(urls))
        if len(urls) > 1:
            self.info_var.set(T("Wczytuję {n} linków…", n=len(urls)))

    def import_txt(self):
        path = filedialog.askopenfilename(title=T("Wczytaj linki z pliku…"),
                                          filetypes=[(T("Pliki tekstowe"), "*.txt *.url *.csv *.html *.htm"),
                                                     (T("Wszystkie pliki"), "*.*")])
        if path:
            self.add_urls(self.urls_from_file(path))

    # ---------- historia pobrań ----------
    def load_history(self):
        if self.history is None:
            self.history = self.db.rows("history", order="date, m")
            self.hist_ids = {h["_id"] for h in self.history}
        return self.history

    def save_history(self):
        """Nowe wpisy do bazy, usunięte z listy – usunięte z bazy (też na innych urządzeniach)."""
        if self.history is None:
            return
        import secrets
        new = []
        for h in self.history:
            if not h.get("_id"):
                h["_id"] = "h" + secrets.token_hex(10)
                new.append((h["_id"], h))
        if new:
            self.db.put_many("history", new)
        cur = {h["_id"] for h in self.history}
        gone = self.hist_ids - cur
        if gone:
            self.db.delete("history", gone)
        self.hist_ids = cur

    def add_history(self, it):
        import datetime
        self.load_history().append({"title": it.title, "url": it.url, "path": it.path, "kind": it.kind,
                                    "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")})
        self.save_history()
        if self.hist_win:
            self.hist_win.render()

    def archive_add(self, key):
        """Pobrany materiał (klucz yt-dlp, np. „youtube <id>”) – program nie pobierze go drugi raz."""
        with self.archive_lock:
            if key not in self.archive:
                self.archive.add(key)
                import datetime
                self.db.put("archive", key, {"date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")})

    def on_db_changed(self, tables):
        """Zmiany z innych urządzeń (telefon, serwer, wspólny folder) – odśwież to, co widać."""
        if "archive" in tables:
            with self.archive_lock:
                self.archive = self.db.ids("archive")
        if "history" in tables and self.history is not None:
            self.history = None
            if self.hist_win:
                self.hist_win.render()
        if "links" in tables:
            self.links.reload()
        if "watch" in tables:
            self.links.reload_watch()

    def show_history(self):
        if self.hist_win and self.hist_win.top.winfo_exists():
            self.hist_win.top.deiconify()
            self.hist_win.top.lift()
            return
        if self.hidden:
            self.show_window()
        self.hist_win = HistoryWindow(self)

    # ---------- harmonogram, limit prędkości, pasek zadań ----------
    def in_window(self):
        c = self.cfg
        return not c.get("sched") or in_hours(c["sched_from"], c["sched_to"])

    def limit_bps(self):
        """Łączny limit (bajty/s) podzielony na trwające pobierania; 0 = brak."""
        c = self.cfg
        lim = float(c.get("limit") or 0)
        if lim <= 0 or (c.get("limit_hours") and not in_hours(c["limit_from"], c["limit_to"])):
            return 0
        running = sum(1 for i in self.items.values() if i.state == "running")
        return lim * 1048576 / max(1, running)

    def tick(self):
        if self.waiting and self.in_window():
            for iid in list(self.waiting):
                it = self.items.get(iid)
                if it and it.state == "queued":
                    self.dl_pool.submit(self._download_worker, it, it.kind, tuple(it.choice), it.token)
                    self.set_bar(iid, it.pct, T("Oczekuje…"))
            self.waiting.clear()
        self.root.after(20000, self.tick)

    def update_taskbar(self):
        if not self.taskbar:
            return
        tb = self.taskbar
        items = [self.items[i] for i in self.batch if i in self.items]
        active = [i for i in items if i.state in ("queued", "running")]
        if not active:
            paused = [i for i in items if i.state == "paused"]
            if paused:
                tb.set(tb.PAUSED, sum(i.pct or 0 for i in items) / len(items))
            else:
                tb.set(tb.NOPROGRESS)
            return
        pct = sum(100 if i.state in ("done", "error") else (i.pct or 0) for i in items) / len(items)
        only_waiting = all(i.iid in self.waiting for i in active)
        tb.set(tb.PAUSED if only_waiting else tb.NORMAL, pct)

    def download_selected(self, kind):
        items = self.selected_items() or self.checked_items()
        for it in items:
            self.queue_item(it, kind, self.choice_for(kind))

    def queue_item(self, it, kind, choice, section=None, split=False):
        if not self.need_folder():
            return
        it.checked = False
        if it.state in ("queued", "running"):
            self.refresh_row(it)
            self.update_count()
            return
        same = (it.state == "paused" and it.kind == kind and list(it.choice or []) == list(choice)
                and it.section == section and bool(it.split) == split)
        it.kind, it.choice = kind, list(choice)
        it.section, it.split = section, split
        it.retries = 0
        if not same:
            it.pct = 0
        self.start_item(it)
        self.update_count()

    def start_item(self, it):
        if not (self.batch - self.batch_done) or not self.active_items():
            self.batch.clear()
            self.batch_done.clear()
        self.batch.add(it.iid)
        self.batch_done.discard(it.iid)
        it.stop = False
        it.token += 1
        it.state = "queued"
        it.err = ""
        self.waiting.discard(it.iid)
        if not self.in_window():
            self.waiting.add(it.iid)
        self.refresh_row(it)
        self.sync_bar(it)
        self.update_progress()
        self.update_pause_btn()
        if it.iid not in self.waiting:
            self.dl_pool.submit(self._download_worker, it, it.kind, tuple(it.choice), it.token)

    def pause(self, items):
        for it in items:
            if it.state in ("queued", "running"):
                it.stop = True
                it.state = "paused"
                self.sync_bar(it)
                self.refresh_row(it)
        self.update_progress()
        self.update_pause_btn()

    def resume(self, items):
        for it in items:
            if it.state == "paused":
                self.start_item(it)

    def toggle_pause(self, iid):
        it = self.items.get(iid)
        if not it:
            return
        if it.state == "paused":
            self.resume([it])
        elif it.state in ("queued", "running"):
            self.pause([it])

    def pause_resume_all(self):
        if self.active_items():
            self.pause(self.active_items())
        else:
            self.resume([i for i in self.items.values() if i.state == "paused"])

    def update_pause_btn(self):
        active = bool(self.active_items())
        paused = any(i.state == "paused" for i in self.items.values())
        if active or paused:
            self.pause_btn.configure(text=T("⏸  Wstrzymaj wszystko") if active else T("▶  Wznów wszystko"))
            if not self.pause_btn.winfo_ismapped():
                self.pause_btn.pack(side="right", padx=(0, 8), ipady=2, after=self.dl_btn)
        else:
            self.pause_btn.pack_forget()

    def update_progress(self):
        total = len(self.batch)
        self.prog_var.set(T("Pobrano {a} z {b}", a=len(self.batch_done), b=total)
                          if total > 1 and self.active_items() else "")
        self.update_taskbar()

    # ---------- segmentowe paski postępu (styl XP) ----------
    def sync_bar(self, it):
        if it.state == "queued" and it.iid in self.waiting:
            self.set_bar(it.iid, it.pct, T("Zaplanowano · start o {h}", h=self.HOURS[int(self.cfg["sched_from"]) % 24]),
                         paused=True)
        elif it.state == "queued":
            self.set_bar(it.iid, it.pct, T("Oczekuje…"))
        elif it.state == "paused":
            self.set_bar(it.iid, it.pct, T("Wstrzymano · {p}% · kliknij, aby wznowić", p=int(it.pct)), paused=True)
        elif it.state == "running":
            if it.iid not in self.bars:
                self.set_bar(it.iid, it.pct, "…")
        else:
            self.drop_bar(it.iid)

    def set_bar(self, iid, pct, text, paused=False):
        b = self.bars.get(iid)
        if not b:
            cv = tk.Canvas(self.tree, highlightthickness=0, bd=0, cursor="hand2")
            cv.bind("<Configure>", lambda e, i=iid: self.draw_bar(i))
            cv.bind("<Button-1>", lambda e, i=iid: self.toggle_pause(i))
            cv.bind("<Button-3>", lambda e, i=iid: (self.tree.selection_set(i), self.on_right(e)))
            b = self.bars[iid] = {"cv": cv, "pct": 0, "text": "", "paused": False}
        if pct is not None:
            b["pct"] = pct
        b["text"] = text
        b["paused"] = paused
        self.draw_bar(iid)
        self.place_bars()

    def drop_bar(self, iid):
        b = self.bars.pop(iid, None)
        if b:
            b["cv"].destroy()

    def place_bars(self):
        for iid in list(self.bars):
            cv = self.bars[iid]["cv"]
            if not self.tree.exists(iid):
                self.drop_bar(iid)
                continue
            bb = self.tree.bbox(iid, "status")
            geo = None
            if bb and bb[1] >= 28:
                x, y, w, h = bb
                geo = (x + 10, y + 4, w - 20, h - 8)
            if geo == self.bars[iid].get("geo"):
                continue            # bez zmian – nie ruszaj okna paska (to powodowało miganie)
            self.bars[iid]["geo"] = geo
            if geo is None:
                cv.place_forget()
            else:
                cv.place(x=geo[0], y=geo[1], width=geo[2], height=geo[3])

    def draw_bar(self, iid):
        b = self.bars.get(iid)
        if not b:
            return
        cv = b["cv"]
        w = cv.winfo_width()
        if w < 30:
            return
        cv.configure(bg=pal("#fafafa", "#1c1c1c"))
        cv.delete("all")
        y0, bh = 8, 18
        cv.create_rectangle(0, y0, w - 1, y0 + bh, outline=pal("#8c8c8c", "#5c5c5c"),
                            fill=pal("#ffffff", "#262626"), width=1)
        cv.create_line(1, y0 + 1, w - 2, y0 + 1, fill=pal("#e6e6e6", "#303030"))
        seg, gap, pad = 8, 2, 3
        n = max(1, (w - 2 * pad + gap) // (seg + gap))
        filled = int(n * min(100, max(0, b["pct"] or 0)) / 100 + 0.0001)
        top, bot = y0 + pad, y0 + bh - pad + 1
        # pomarańczowe segmenty jak na ekranie powitalnym; wstrzymane – przygaszony brąz
        c1, c2, c3 = ("#8f7b6a", "#ab9785", "#d4c6b8") if b["paused"] else ("#d2561a", "#f07f32", "#ffc07a")
        for k in range(filled):
            x0 = pad + k * (seg + gap)
            cv.create_rectangle(x0, top, x0 + seg - 1, bot - 1, fill=c1, outline="")
            cv.create_rectangle(x0, top + 3, x0 + seg - 1, bot - 4, fill=c2, outline="")
            cv.create_rectangle(x0 + 1, top + 5, x0 + seg - 2, bot - 6, fill=c3, outline="")
        cv.create_text(w // 2, y0 + bh + 14, text=b["text"], fill=pal("#3a3a3a", "#d6d6d6"),
                       font=("Segoe UI", 9))

    def redraw_bars(self):
        for iid in self.bars:
            self.draw_bar(iid)

    def build_opts(self, it, kind, choice):
        c = self.cfg
        o = self.base_opts()
        folder = c["folder"]
        if it.playlist and c["playlist_folder"]:
            folder = os.path.join(folder, re.sub(r'[\\/:*?"<>|]', "_", it.playlist).strip() or "Playlista")
        short = kind == "video" and c.get("shorts", True) and is_short(it.url)
        if short:
            folder = os.path.join(c["folder"], SHORTS_DIR)
        o["paths"] = {"home": folder}
        name = self.name_template(it)
        if short and not it.section:        # opisy z TikToka bywają bardzo długie – skróć do pełnego słowa
            t = re.sub(r"\s+", " ", it.title or "").strip()
            if len(t) > 70:
                t = t[:70].rsplit(" ", 1)[0]
            t = t.rstrip(" .,;:-–#")
            t = safe_name(t).replace("%", "%%") if t else "%(id)s"
            # dwa filmy o tym samym tytule naraz w kolejce – bez id zapisałyby się do jednego pliku
            if t != "%(id)s" and any(o is not it and o.title == it.title and o.state in ("queued", "running", "paused")
                                     for o in list(self.items.values())):
                t += " [%(id)s]"
            name = "%(uploader,creator,channel&{} - |)s" + t
        o["outtmpl"] = {"default": name + ".%(ext)s", "thumbnail": name + ".%(ext)s",
                        "chapter": "%(title)s/%(section_number)02d. %(section_title)s.%(ext)s"}
        if it.section:
            a, b = it.section
            o["download_ranges"] = yt_dlp.utils.download_range_func(None, [(a, b if b else float("inf"))])
            o["force_keyframes_at_cuts"] = True     # dokładne cięcie (bez tego audio zaczyna się wcześniej)
        o["noplaylist"] = True
        o["overwrites"] = False
        o["trim_file_name"] = 150       # za długa nazwa (np. opis z Facebooka) = błąd zapisu w Windows
        pps = []
        if c["sponsorblock"]:
            cats = ["sponsor", "selfpromo", "interaction", "intro", "outro"] + (
                ["music_offtopic"] if kind == "audio" else [])
            pps.append({"key": "SponsorBlock", "categories": cats, "when": "after_filter"})
            pps.append({"key": "ModifyChapters", "remove_sponsor_segments": cats})
        if kind == "audio":
            o["format"] = "bestaudio/best"
            pps.append({"key": "FFmpegExtractAudio", "preferredcodec": choice[0],
                        "preferredquality": choice[1], "nopostoverwrites": False})
        else:
            q, ext = choice
            sort = []
            if q != "best":
                sort.append(f"res:{q}")
            if ext == "mp4":
                sort += ["vcodec:h264", "ext:mp4:m4a"]
            o["format"] = "bv*+ba/b"
            o["format_sort"] = sort
            o["merge_output_format"] = ext
            if c["subs"]:
                o["writesubtitles"] = True
                o["subtitleslangs"] = ["pl", "en", "-live_chat"]
                pps.append({"key": "FFmpegEmbedSubtitle", "already_have_subtitle": False})
        if c["metadata"]:
            pps.append({"key": "FFmpegMetadata", "add_chapters": True, "add_metadata": True})
        target = choice[0] if kind == "audio" else choice[1]
        if c["embed_thumb"] and target not in ("wav", "webm", "best"):
            o["writethumbnail"] = True
            pps.insert(0, {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
            pps.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
        if it.split:
            pps.append({"key": "FFmpegSplitChapters", "force_keyframes": False})
        o["postprocessors"] = pps
        return o

    def name_template(self, it):
        k = self.cfg.get("name_tpl", "title")
        name = {"artist": "%(artist,creator,uploader&{} - |)s%(track,title)s",
                "channel": "%(uploader,channel&{} - |)s%(title)s",
                "date": "%(upload_date>%Y-%m-%d&{} - |)s%(title)s"}.get(k, "%(title)s")
        if k == "num" and it.index:
            name = f"{int(it.index):02d}. " + name
        if it.section:
            a, b = it.section
            name += " [" + safe_name(fmt_dur(a) or "0:00") + "-" + safe_name(fmt_dur(b) if b else "") + "]"
        return name

    def _download_worker(self, it, kind, choice, token):
        if it.token != token or it.stop or it.state != "queued":
            return
        put = self.ui_q.put
        if not self.in_window():
            put(("wait", (it, token)))
            return
        it.state = "running"
        last = [0.0]
        part = [0]
        final = [None]
        thr = {"t": time.monotonic(), "b": None}
        sp = {"t": 0.0, "b": None, "v": None, "txt": [], "txt_t": 0.0}
        lock = threading.Lock()

        def throttle(d):
            """Limit prędkości – działa też przy pobieraniu w częściach i można go zmieniać w trakcie."""
            lim = self.limit_bps()
            b = d.get("downloaded_bytes") or 0
            with lock:
                now = time.monotonic()
                if not lim or thr["b"] is None or b < thr["b"]:
                    thr["t"], thr["b"] = now, b
                    return
                ahead = (b - thr["b"]) / lim - (now - thr["t"])
                if now - thr["t"] > 5:
                    thr["t"], thr["b"] = now, b
            if ahead > 0:
                time.sleep(min(ahead, 2))

        class Stopped(Exception):
            pass

        def hook(d):
            if it.stop or it.token != token:
                raise Stopped()
            st = d.get("status")
            if st == "downloading":
                throttle(d)
                now = time.monotonic()
                if now - last[0] < 0.2:
                    return
                last[0] = now
                tot = d.get("total_bytes") or d.get("total_bytes_estimate")
                done_b = d.get("downloaded_bytes") or 0
                p = done_b * 100 / tot if tot else None
                # yt-dlp podaje prędkość skaczącą od 0,5 do 50 MB/s i co chwilę pustą –
                # liczymy własną, uśrednioną z okien ≥1 s, a napis zmieniamy najwyżej raz na sekundę
                with lock:
                    if sp["b"] is None or done_b < sp["b"]:
                        sp["t"], sp["b"] = now, done_b
                    elif now - sp["t"] >= 1.0:
                        inst = (done_b - sp["b"]) / (now - sp["t"])
                        sp["v"] = inst if sp["v"] is None else 0.35 * inst + 0.65 * sp["v"]
                        sp["t"], sp["b"] = now, done_b
                    if sp["v"] is None and d.get("speed") and now - sp["t"] > 0.3:
                        sp["v"] = d["speed"]
                    fresh = (now - sp["txt_t"] >= 1.0 or not sp["txt"]
                             or (sp["v"] and sp["txt"][0] == "…"))
                    if fresh:
                        spd = sp["v"]
                        bits = [human_speed(spd) if spd else "…"]
                        if spd and tot and tot > done_b:
                            bits.append(T("zostało {t}", t=fmt_dur(max(1, (tot - done_b) / spd))))
                        sp["txt"], sp["txt_t"] = bits, now
                    bits = ([f"{p:.0f}%"] if p is not None else []) + sp["txt"]
                if part[0]:
                    bits.append(T("część {n}", n=part[0] + 1))
                put(("bar", (it, token, p, "   ·   ".join(bits))))
            elif st == "finished":
                part[0] += 1
                final[0] = d.get("filename") or final[0]
                put(("bar", (it, token, 100, T("Przetwarzanie…"))))

        chapters = []

        def pphook(d):
            # okładka jest konwertowana jeszcze przed pobraniem – wtedy nie ruszaj paska
            if d.get("status") == "started" and part[0]:
                put(("bar", (it, token, None, T("Konwersja…"))))
            elif d.get("status") == "finished" and part[0]:
                info = d.get("info_dict") or {}
                fp = info.get("filepath")
                if fp:
                    final[0] = fp
                if it.split:
                    for ch in info.get("chapters") or []:
                        if ch.get("filepath") and ch["filepath"] not in chapters:
                            chapters.append(ch["filepath"])

        put(("bar", (it, token, it.pct, "…")))
        opts = self.build_opts(it, kind, choice)
        opts["progress_hooks"] = [hook]
        opts["postprocessor_hooks"] = [pphook]
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ret = ydl.download([it.url])
            if ret:
                raise RuntimeError(T("Pobieranie nie powiodło się"))
            if final[0]:
                it.path = os.path.abspath(final[0])
            it.files = [os.path.abspath(f) for f in chapters if os.path.isfile(f)] or ([it.path] if it.path else [])
            if kind == "audio" and self.cfg.get("loudnorm"):
                ff = ffmpeg_exe(self.ffmpeg)
                if ff:
                    put(("bar", (it, token, None, T("Wyrównywanie głośności…"))))
                    for f in it.files:
                        if it.stop or it.token != token:
                            break
                        normalize_audio(f, choice[1], ff)
            it.phone = ""
            put(("done", (it, token)))
        except BaseException as e:
            if it.stop or it.token != token:
                put(("stopped", (it, token)))
            else:
                if LOGIN_RE.search(str(e)):
                    put(("need_login", (it.url, it)))
                put(("fail", (it, token, self.short_err(e)[:60])))

    def mark_done(self, it):
        it.state = "done"
        it.pct = 100
        self.drop_bar(it.iid)
        self.refresh_row(it)
        self.notify(T("Pobrano: {t}", t=it.title))
        self.add_history(it)
        if self.using_usb() and self.phone_cfg():
            self.queue_phone_copy(it)
        if it.key:
            self.archive_add(it.key)

    # ---------- kolejka zdarzeń UI ----------
    def pump(self):
        try:
            while True:
                kind, data = self.ui_q.get_nowait()
                try:
                    self.handle(kind, data)
                except Exception:
                    import traceback
                    traceback.print_exc()
        except queue.Empty:
            pass
        if self.bars:
            self.place_bars()
            now = time.monotonic()
            if now - getattr(self, "_tb_t", 0) > 0.5:
                self._tb_t = now
                self.update_taskbar()
        self.root.after(80, self.pump)

    def handle(self, kind, data):
        """Jedno zdarzenie z kolejki – błąd w nim nie zatrzymuje programu."""
        if True:
            if True:
                if kind == "info":
                    self.info_var.set(data)
                elif kind == "link":
                    self.links.add(data)
                elif kind == "link_meta":
                    self.links.set_meta(*data)
                elif kind == "link_thumb":
                    self.links.set_thumb(*data)
                elif kind == "single":
                    dup = next((i for i in self.items.values() if data.key and i.key == data.key), None)
                    if dup:
                        self.info_var.set(T("Już jest na liście"))
                        self.tree.see(dup.iid)
                        self.tree.selection_set(dup.iid)
                        return
                    self.add_item(data)
                    self.info_var.set(T("Dodano sam utwór – link pochodzi z playlisty. Całą playlistę "
                                        "wczytasz prawym przyciskiem → „Wczytaj całą playlistę”.")
                                      if data.pl_url else "")
                    self.update_count()
                    self.tree.see(data.iid)
                    if data.auto:           # z telefonu – od razu do pobierania
                        if data.auto in ("audio", "video"):     # format wybrany w aplikacji na telefonie
                            k = data.auto
                        else:
                            k = "video" if self.cfg.get("shorts", True) and is_short(data.url) else self.cfg["dl_kind"]
                        self.queue_item(data, k, self.choice_for(k))
                elif kind == "playlist":
                    title, items, pl_thumb, src = data
                    pid = self.add_playlist(title, items, pl_thumb, src)
                    self.info_var.set("")
                    self.update_count()
                    if self.tree.exists(pid):
                        self.tree.see(pid)
                elif kind == "thumb":
                    self.set_thumb(*data)
                elif kind == "wait":
                    it, token = data
                    if it.token == token and it.state == "queued" and it.iid in self.items:
                        self.waiting.add(it.iid)
                        self.sync_bar(it)
                        self.update_taskbar()
                elif kind in ("bar", "done", "fail", "stopped"):
                    it, token = data[0], data[1]
                    if it.token != token or it.iid not in self.items:
                        return
                    if kind == "bar":
                        p, text = data[2], data[3]
                        if it.state == "running":
                            if p is not None:
                                it.pct = p
                            self.set_bar(it.iid, p, text)
                    elif kind == "done":
                        it.retries = 0
                        self.mark_done(it)
                        self.batch_done.add(it.iid)
                        if not self.active_items() and self.cfg.get("sound", True):
                            play_done_sound()
                    elif kind == "fail" and self.retry_later(it, data[2]):
                        return
                    elif kind == "fail":
                        it.state = "error"
                        it.err = data[2]
                        self.drop_bar(it.iid)
                        self.refresh_row(it)
                        self.batch_done.add(it.iid)
                    elif kind == "stopped":
                        if it.state in ("queued", "running"):
                            it.state = "paused"
                        self.sync_bar(it)
                        self.dirty()
                    if kind != "bar":
                        self.update_progress()
                        self.update_pause_btn()
                elif kind == "ver":
                    self.ver_var.set(data)
                elif kind == "restart_ask":
                    if messagebox.askyesno(APP_NAME, T("Zaktualizowano yt-dlp do wersji {v}.\n"
                                                       "Uruchomić program ponownie teraz?", v=data)):
                        self.quit(restart=True)
                elif kind == "hotkey":
                    self.on_hotkey()
                elif kind == "history":
                    self.show_history()
                elif kind == "watch_new":
                    self.add_watched(*data)
                elif kind == "links_render":
                    self.links.render()
                    if data:
                        self.links.cnt.set(data)
                elif kind == "usb_new":
                    self.on_usb_new(*data)
                elif kind == "usb_gone":
                    self.on_usb_gone(data)
                elif kind == "phone_copied":
                    self.phone_copied(*data)
                elif kind == "phone_link":
                    self.on_phone_links(*data)
                elif kind == "phone_file":
                    self.on_phone_file(data)
                elif kind == "db_changed":
                    self.on_db_changed(data)
                elif kind == "relay_saved":
                    save_cfg(self.cfg)
                elif kind == "phone_seen":
                    save_cfg(self.cfg)
                    self.update_sync_btn()
                elif kind == "clip_in":
                    self.notify(T("Zrzut ekranu z telefonu jest w schowku (Ctrl+V) i w folderze „Zrzuty ekranu”")
                                if data else T("Zrzut ekranu z telefonu jest w schowku – wklej go (Ctrl+V)"), always=True)
                elif kind == "clip_out":
                    if not self.hidden:            # w zasobniku bez dymka przy każdym zrzucie
                        self.info_var.set(T("Zrzut ekranu wysłany na telefon"))
                elif kind == "quick_sync":
                    self.quick_sync_done(*data)
                elif kind == "phone_menu":
                    self.show_window()
                    self.show_phone_link()
                elif kind == "need_login":
                    self.on_need_login(*data)
                elif kind == "upd_auto":
                    self.notify(T("yt-dlp zaktualizowano do {v} – zadziała po ponownym uruchomieniu programu", v=data),
                                always=True)
                elif kind == "usb_menu":
                    self.show_window()
                    self.show_usb()
                elif kind == "usb_ready":
                    self.check_usb_folder()
                elif kind == "show":
                    self.show_window()
                elif kind == "quit":
                    self.quit()

    # ---------- codzienna aktualizacja yt-dlp ----------
    def auto_update_tick(self):
        c = self.cfg
        if c.get("auto_update", True) and time.time() - float(c.get("upd_last") or 0) > 86400:
            c["upd_last"] = time.time()
            save_cfg(c)
            self.update_ytdlp(auto=True)
        self.root.after(6 * 3600 * 1000, self.auto_update_tick)

    # ---------- szybka synchronizacja z telefonem ----------
    def update_sync_btn(self):
        if not hasattr(self, "sync_btn"):
            return
        if phone_paired(self.cfg) and self.cfg.get("phone_link"):
            if not self.sync_btn.winfo_ismapped():
                self.sync_btn.pack(side="left", padx=(8, 0), ipady=3)
        else:
            self.sync_btn.pack_forget()

    def quick_sync(self):
        self.sync_btn.state(["disabled"])
        self.info_var.set(T("Synchronizuję z telefonem…"))
        threading.Thread(target=lambda: self.ui_q.put(("quick_sync", self.clips.sync_now())), daemon=True).start()

    def quick_sync_done(self, rel, err):
        self.sync_btn.state(["!disabled"])
        wifi = time.time() - self.phone_link.last_seen < 90
        if rel is False and not wifi:
            self.info_var.set(T("Nie udało się połączyć z serwerem – telefon dostanie zmiany, gdy wróci połączenie"))
        elif rel or wifi:
            self.info_var.set(T("Zsynchronizowano – telefon pobierze zmiany za chwilę"))
        else:
            self.info_var.set(T("Zsynchronizowano – telefon pobierze zmiany, gdy połączy się z Wi-Fi"))

    # ---------- linki z telefonu ----------
    def set_phone_link(self, on):
        if on:
            lan, rel = self.phone_link.start(), self.relay.start()
            if not lan and not rel:
                messagebox.showerror(APP_NAME, T("Nie udało się uruchomić odbierania linków z telefonu."),
                                     parent=self.root)
                on = False
        if not on:
            self.phone_link.stop()
            self.relay.stop()
        self.cfg["phone_link"] = on
        save_cfg(self.cfg)
        if hasattr(self, "v_plink"):
            self.v_plink.set(on)
        self.clips.restart()
        self.update_sync_btn()
        return on

    def show_phone_link(self):
        if self.phone_dialog and self.phone_dialog.top.winfo_exists():
            self.phone_dialog.top.lift()
            return
        if self.set_phone_link(True):
            self.phone_dialog = PhoneLinkDialog(self)

    def toggle_phone_link(self):
        if self.v_plink.get():
            self.show_phone_link()
        else:
            self.set_phone_link(False)

    def on_phone_links(self, urls, dl=True, kind=None):
        if not dl:                      # „Zapisz” – tylko do zakładki Linki, jak wklejenie w jej pole
            for u in urls:
                self.links.add_url(u)
            self.notify(T("Zapisano link z telefonu w zakładce Linki"), always=True)
            return
        self.auto_urls.update(dict.fromkeys(urls, kind))
        self.analyze(" ".join(urls))
        self.notify(T("Odebrano link z telefonu"), always=True)

    def on_phone_file(self, d):
        """Plik pobrany na telefonie i przysłany przez Wi-Fi: do historii i do archiwum (bez ponownego pobierania)."""
        import datetime
        hist = self.load_history()
        hid = d.get("hid") or ""
        h = next((h for h in hist if hid and h.get("_id") == hid), None)
        if h:                           # wpis z telefonu (przyszedł z synchronizacją) – teraz plik jest i tutaj
            h["path"] = d["path"]
            self.db.put("history", hid, h)
        else:
            h = {"title": d["title"], "url": d["url"], "path": d["path"], "kind": d["kind"],
                 "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "phone": True}
            if hid:
                h["_id"] = hid
                self.db.put("history", hid, h)
                self.hist_ids.add(hid)
            hist.append(h)
            self.save_history()
        if self.hist_win:
            self.hist_win.render()
        key = d.get("key") or ""
        if re.fullmatch(r"[\w.-]+ [\w.@-]+", key):
            self.archive_add(key)
        self.notify(T("Odebrano plik z telefonu: {t}", t=d["title"]), always=True)

    # ---------- serwis wymaga zalogowania ----------
    def on_need_login(self, url, it):
        site = site_name(url)
        if site in self.login_asked:
            return
        self.login_asked.add(site)
        c = self.cfg
        if c.get("cookies"):
            messagebox.showinfo(APP_NAME, T("{site} wymaga zalogowania, żeby pobrać ten materiał.\n\n"
                                            "Zaloguj się na {site} w przeglądarce {b} i spróbuj ponownie.",
                                            site=site, b=c["cookies"].capitalize()), parent=self.root)
            return
        if not firefox_installed():
            messagebox.showinfo(APP_NAME, T("{site} wymaga zalogowania, żeby pobrać ten materiał.\n\n"
                                            "Program może korzystać z logowania w Firefoksie: zainstaluj Firefoksa, "
                                            "zaloguj się w nim na {site}, a potem w Ustawieniach wybierz "
                                            "„Cookies z: firefox”. (Chrome i Edge nie udostępniają logowania "
                                            "innym programom.)", site=site), parent=self.root)
            return
        if not messagebox.askyesno(APP_NAME, T("{site} wymaga zalogowania, żeby pobrać ten materiał.\n\n"
                                               "Program może skorzystać z Twojego logowania w Firefoksie "
                                               "(musisz być tam zalogowany na {site}). Hasło nie jest odczytywane.\n\n"
                                               "Użyć logowania z Firefoksa?", site=site), parent=self.root):
            return
        c["cookies"] = "firefox"
        save_cfg(c)
        self.refresh_combos()
        if it and it.iid in self.items:
            it.retries = 0
            k = it.kind or "video"
            self.queue_item(it, k, it.choice or self.choice_for(k))
        else:
            self.analyzed.discard(url)
            self.analyze(url)

    # ---------- nośniki USB i telefony ----------
    def phone_cfg(self):
        return self.cfg.get("phone") or {}

    def using_usb(self, dev=None):
        """Czy pobrane pliki idą teraz na nośnik USB lub telefon (ten konkretny, jeśli podano)."""
        c = self.cfg
        ph = self.phone_cfg()
        if ph.get("id"):
            cur = self.usb_devs.get(ph["id"])
            return bool(cur) and (dev is None or dev["key"] == cur["key"])
        if not c.get("usb_serial"):
            return False
        cur = self.usb_devs.get(drive_of(c["folder"]))
        ok = bool(cur) and cur["serial"] == c["usb_serial"]
        return ok and (dev is None or dev["key"] == cur["key"])

    def usb_where(self, dev):
        return f" ({dev['letter']}:)" if dev.get("letter") else ""

    def on_usb_new(self, dev, first):
        self.usb_devs[dev["key"]] = dev
        dlg = self.usb_dialog
        if dlg and dlg.dev["key"] == dev["key"]:
            dlg.dev = dev
            dlg.build()
            return
        if self.using_usb(dev):
            self.info_var.set(T("Pobieranie na urządzenie {n}", n=self.usb_name(dev) + self.usb_where(dev)))
            return
        c = self.cfg
        if dev["kind"] == "disk" or not c.get("usb_ask", True) or dev["serial"] in c.get("usb_ignore", []):
            return
        if self.hidden:
            if first:
                return                 # start z Windows: nie pytamy o urządzenie, które już było podłączone
            self.usb_pending.append(dev)
            k = self.usb_kind(dev)
            self.notify(T("Wykryto {k}: {n}. Otwórz program, by na nim zapisywać.",
                          k=k[0].lower() + k[1:], n=self.usb_name(dev) + self.usb_where(dev)))
            return
        self.open_usb(dev, ask=True)

    def on_usb_gone(self, dev):
        key = dev["key"]
        self.usb_devs.pop(key, None)
        self.usb_pending = [d for d in self.usb_pending if d["key"] != key]
        dlg = self.usb_dialog
        if dlg and dlg.dev["key"] == key:
            dlg.close()
        c = self.cfg
        name = self.usb_name(dev) + self.usb_where(dev)
        if dev.get("phone"):
            if self.phone_cfg().get("id") == key:
                self.stop_usb(T("Odłączono {n} – pliki zostają na komputerze w {f}", n=name, f="{f}"))
        elif c.get("usb_serial") == dev["serial"] and drive_of(c["folder"]) == dev["letter"]:
            self.stop_usb(T("Odłączono {n} – pobieranie wraca do folderu {f}", n=name, f="{f}"))

    def check_usb_folder(self):
        """Po starcie: wybrane urządzenie nie jest podłączone – wracamy do folderu na komputerze."""
        c = self.cfg
        if (c.get("usb_serial") or self.phone_cfg().get("id")) and not self.using_usb():
            self.stop_usb(T("Nie ma urządzenia USB – pobieranie do folderu {f}", f="{f}"))

    def usb_name(self, dev):
        return dev["label"] or dev["model"] or T("Urządzenie USB")

    def usb_kind(self, dev):
        return {"player": T("Odtwarzacz MP3"), "card": T("Karta pamięci"), "disk": T("Dysk zewnętrzny"),
                "phone": T("Telefon"), "iphone": T("Telefon")}.get(dev["kind"], T("Pamięć USB"))

    def use_usb(self, dev, target, storage="", delete=False):
        c = self.cfg
        if dev.get("phone"):
            if c.get("usb_serial"):
                self.stop_usb(quiet=True)
            c["phone"] = {"id": dev["id"], "name": self.usb_name(dev), "storage": storage,
                          "folder": target.strip("\\/ ") or "Music", "delete": bool(delete)}
        else:
            if self.phone_cfg():
                c["phone"] = {}
            if not self.using_usb():
                c["usb_prev"] = c["folder"]
            c["folder"] = os.path.normpath(target)
            c["usb_serial"] = dev["serial"]
            self.v_folder.set(c["folder"])
        if dev["serial"] in c.get("usb_ignore", []):
            c["usb_ignore"].remove(dev["serial"])
        save_cfg(c)
        if dev.get("phone"):
            self.info_var.set(T("Pobrane pliki będą kopiowane na telefon {n}", n=self.usb_name(dev)))
        else:
            self.info_var.set(T("Pobrane pliki będą zapisywane na: {n}", n=self.usb_name(dev) + self.usb_where(dev)))

    def stop_usb(self, msg=None, quiet=False):
        c = self.cfg
        if self.phone_cfg():
            c["phone"] = {}
            prev = c["folder"]
        else:
            prev = c.get("usb_prev") or DEFAULTS["folder"]
            if drive_of(prev) in self.usb_devs or not os.path.isdir(os.path.splitdrive(os.path.abspath(prev))[0] + "\\"):
                prev = DEFAULTS["folder"]
            c["folder"], c["usb_serial"], c["usb_prev"] = prev, "", ""
            self.v_folder.set(prev)
        save_cfg(c)
        if quiet:
            return
        text = (msg or T("Pobieranie wraca do folderu {f}", f="{f}")).replace("{f}", prev)
        self.info_var.set(text)
        self.notify(text)

    def open_usb(self, dev, ask=False):
        if self.usb_dialog:
            self.usb_dialog.close()
        self.usb_dialog = UsbDialog(self, dev, ask)

    def show_usb(self):
        devs = sorted(self.usb_devs.values(), key=lambda d: (d.get("phone", False), d.get("letter", ""), d["key"]))
        if not devs:
            messagebox.showinfo(T("Urządzenia USB"), T("Nie wykryto telefonu, pamięci USB ani odtwarzacza MP3.\n"
                                                      "Podłącz urządzenie – program sam je zauważy.\n\n"
                                                      "Telefon z Androidem: po podłączeniu wybierz na nim "
                                                      "„Przesyłanie plików”."))
            return
        cur = next((d for d in devs if self.using_usb(d)), None)
        self.open_usb(cur or next((d for d in devs if d["kind"] != "disk"), devs[0]))

    def recheck_phone(self, dev):
        def work():
            d = phone_info(dev["id"])
            if d:
                self.ui_q.put(("usb_new", (d, False)))
        threading.Thread(target=work, daemon=True).start()

    # ---------- kopiowanie na telefon ----------
    def queue_phone_copy(self, it):
        ph = self.phone_cfg()
        files = [f for f in (it.files or ([it.path] if it.path else [])) if f and os.path.isfile(f)]
        if not ph.get("id") or not files:
            return
        it.phone = "copy"
        self.refresh_row(it)
        if not getattr(self, "phone_q", None):
            self.phone_q = queue.Queue()
            threading.Thread(target=self._phone_worker, daemon=True).start()
        self.phone_q.put((it, files, dict(ph), self.cfg["folder"]))

    def _phone_worker(self):
        while True:
            it, files, ph, base = self.phone_q.get()
            lst = []
            for f in files:
                rel = os.path.relpath(os.path.dirname(f), base)
                lst.append({"path": f, "sub": "" if rel == "." or rel.startswith("..") else rel})
            size = sum(os.path.getsize(x["path"]) for x in lst)
            try:
                r = run_phone("copy", timeout=90 + size / 300000, id=ph["id"], storage=ph["storage"],
                              folder=ph["folder"], files=lst)
            except Exception as e:
                r = {"error": str(e)}
            res = r.get("files") or []
            ok = bool(res) and all(x.get("ok") for x in res if isinstance(x, dict))
            deleted = False
            if ok and ph.get("delete"):
                for x in lst:
                    try:
                        os.remove(x["path"])
                        deleted = True
                        d = os.path.dirname(x["path"])
                        while os.path.normcase(d) != os.path.normcase(base) and not os.listdir(d):
                            os.rmdir(d)
                            d = os.path.dirname(d)
                    except OSError:
                        pass
            self.ui_q.put(("phone_copied", (it, ok, deleted, r.get("error") or "")))

    def phone_copied(self, it, ok, deleted, err):
        it.phone = "ok" if ok else "fail"
        if deleted:
            it.path = None
        self.refresh_row(it)
        name = self.phone_cfg().get("name") or T("telefon")
        if ok:
            self.notify(T("Skopiowano na {n}: {t}", n=name, t=it.title))
        else:
            self.info_var.set(T("Nie udało się skopiować na telefon: {t} – plik jest na komputerze", t=it.title))
            self.notify(T("Nie udało się skopiować na telefon: {t} – plik jest na komputerze", t=it.title),
                        always=True)

    # ---------- ponawianie po błędzie ----------
    PERMANENT = ("unavailable", "private", "unsupported url", "copyright", "drm", "sign in", "members",
                 "premiere", "not available", "removed", "does not exist", "404", "no video formats",
                 "requested format", "ffmpeg", "nie powiodło", "is not a valid url",
                 "no space left", "errno 28", "disk full", "not enough space",
                 "log in", "login", "cookies", "authenticat")
    RETRY_DELAYS = (10, 30, 90)

    def retry_later(self, it, err):
        """Błąd sieci – spróbuj ponownie po chwili (do 3 razy)."""
        if it.retries >= len(self.RETRY_DELAYS) or any(p in err.lower() for p in self.PERMANENT):
            return False
        delay = self.RETRY_DELAYS[it.retries]
        it.retries += 1
        it.state = "queued"
        token = it.token
        self.set_bar(it.iid, it.pct, T("Błąd sieci – ponowienie za {sec} s ({n}/{m})", sec=delay, n=it.retries,
                                       m=len(self.RETRY_DELAYS)), paused=True)

        def go():
            if it.token == token and it.state == "queued" and it.iid in self.items:
                self.start_item(it)
        self.root.after(delay * 1000, go)
        return True

    # ---------- obserwowane kanały i playlisty ----------
    def add_watched(self, title, entries, src, kind, choice):
        items = []
        for e in entries:
            it = Item(e["url"], e.get("title"), e.get("id"), e.get("ie"), e.get("duration"), e.get("thumb"),
                      playlist=title)
            it.index = e.get("index")
            items.append(it)
        if not items:
            return
        self.add_playlist(title, items, items[0].thumb, src)
        for it in items:
            self.analyzed.add(it.url)
            self.queue_item(it, kind, choice)
        msg = T("Nowe w obserwowanych „{t}”: {n}", t=title, n=len(items))
        self.info_var.set(msg)
        self.notify(msg)


def page_meta(url):
    """Tytuł i obrazek (og:title / og:image / <title>) dowolnej strony."""
    from html.parser import HTMLParser
    from html import unescape
    from urllib.parse import urljoin

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.meta, self.title, self.in_title = {}, "", False

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "meta":
                k = (a.get("property") or a.get("name") or "").lower()
                if k and a.get("content") and k not in self.meta:
                    self.meta[k] = a["content"]
            elif tag == "title":
                self.in_title = True

        def handle_endtag(self, tag):
            if tag == "title":
                self.in_title = False

        def handle_data(self, data):
            if self.in_title:
                self.title += data

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                                                   "Accept-Language": "pl,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=15) as r:
            if "html" not in (r.headers.get("Content-Type") or "html"):
                return None, None
            raw = r.read(1_500_000)
            cs = r.headers.get_content_charset()
        if not cs:
            m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000])
            cs = m.group(1).decode() if m else "utf-8"
        p = P()
        p.feed(raw.decode(cs, errors="replace"))
        m = p.meta
        title = m.get("og:title") or m.get("twitter:title") or p.title.strip()
        img = m.get("og:image") or m.get("og:image:url") or m.get("twitter:image") or m.get("twitter:image:src")
        title = " ".join(unescape(title).split()) if title else None
        return title, urljoin(url, unescape(img)) if img else None
    except Exception:
        return None, None


# ====================================================================== zakładka Linki
class LinksTab:
    def __init__(self, app, frame):
        self.app = app
        self.imgs = {}
        self.db = app.db
        self.data, self.snap = [], {}
        self.load_db()
        self.deleted = set()
        self.watch, self.watch_snap = {}, {}
        self.watch_lock = threading.Lock()
        self.reload_watch()
        self.checking = False
        backup_links(self.data)
        L = app.L

        top = ttk.Frame(frame)
        top.pack(fill="x")
        self.q = tk.StringVar()
        self.q.trace_add("write", self.on_q)
        ent = ttk.Entry(top, textvariable=self.q, font=("Segoe UI", 11))
        ent.pack(side="left", fill="x", expand=True, ipady=6)
        L(placeholder(ent, self.q), "Wklej link, aby go zapisać, lub wpisz tekst, aby szukać…")
        ent.bind("<Return>", lambda e: self.on_q())

        bot = ttk.Frame(frame)
        bot.pack(side="bottom", fill="x", pady=(10, 0))
        L(ttk.Button(bot, command=self.remove), "Usuń").pack(side="left", ipady=2)
        L(ttk.Button(bot, command=self.browser), "Przeglądarka").pack(side="left", padx=8, ipady=2)
        self.cnt = tk.StringVar()
        ttk.Label(bot, textvariable=self.cnt, style="Muted.TLabel").pack(side="left", padx=8)
        L(ttk.Button(bot, style="Accent.TButton", command=self.load), "Wczytaj do pobierania").pack(side="right")

        mid = ttk.Frame(frame)
        mid.pack(fill="both", expand=True, pady=(12, 0))
        self.tree = ttk.Treeview(mid, style="List.Treeview", columns=("title", "type", "date"),
                                 show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="")
        for col, key in (("title", "Tytuł"), ("type", "Rodzaj"), ("date", "Dodano")):
            f = (lambda c=col, k=key: self.tree.heading(c, text=T(k)))
            f()
            app.tr.append(f)
        self.tree.column("#0", width=THUMB_W + 20, stretch=False)
        self.tree.column("title", width=420)
        self.tree.column("type", width=120, anchor="center", stretch=False)
        self.tree.column("date", width=130, anchor="center", stretch=False)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.on_double)
        self.tree.bind("<Return>", lambda e: self.load())
        self.tree.bind("<Delete>", lambda e: self.remove())
        self.tree.bind("<Control-a>", lambda e: (self.tree.selection_set(self.tree.get_children()), "break")[1])
        self.tree.bind("<Button-3>", self.on_right)
        self.render()

    # ---------- menu pod prawym przyciskiem ----------
    def on_right(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        sel = self.selected()
        m = tk.Menu(self.tree, tearoff=0)
        m.add_command(label=T("Wczytaj do pobierania"), command=self.load)
        m.add_command(label=T("Otwórz w przeglądarce"), command=self.browser)
        m.add_separator()
        m.add_command(label=T("⟳  Obserwuj – nowe pobieraj jako audio"), command=lambda: self.start_watch("audio"))
        m.add_command(label=T("⟳  Obserwuj – nowe pobieraj jako wideo"), command=lambda: self.start_watch("video"))
        if any(u in self.watch for u in sel):
            m.add_command(label=T("Przestań obserwować"), command=self.stop_watch)
        if self.watch:
            m.add_command(label=T("Sprawdź obserwowane teraz"), command=lambda: self.check_watched(force=True))
        m.add_separator()
        m.add_command(label=T("Usuń"), command=self.remove)
        m.tk_popup(e.x_root, e.y_root)

    # ---------- obserwowane ----------
    def reload_watch(self):
        """Obserwowane z bazy. Słownik i jego wpisy zostają tymi samymi obiektami – wątek sprawdzający kanały
        pracuje na nich i jego zmiany nie przepadną."""
        new = {w.pop("_id"): w for w in self.db.rows("watch")}
        with self.watch_lock:
            for u in [u for u in self.watch if u not in new]:
                del self.watch[u]
            for u, w in new.items():
                if u in self.watch:
                    self.watch[u].clear()
                    self.watch[u].update(w)
                else:
                    self.watch[u] = w
            self.watch_snap = {u: rec_sig(w) for u, w in self.watch.items()}

    def save_watch(self, merge=False):
        """Obserwowane do bazy: zmienione zapisuje, zatrzymane usuwa (też na innych urządzeniach)."""
        with self.watch_lock:
            cur = {u: rec_sig(w) for u, w in self.watch.items()}
            changed = [(u, w) for u, w in self.watch.items() if self.watch_snap.get(u) != cur[u]]
            if changed:
                self.db.put_many("watch", changed)
            gone = set(self.watch_snap) - set(cur)
            if gone:
                self.db.delete("watch", gone)
            self.watch_snap = cur

    def start_watch(self, kind):
        urls = self.selected()
        if not urls:
            return
        for u in urls:
            d = self.find(u) or {}
            w = self.watch.get(u) or {"known": None, "last": 0}
            w.update(kind=kind, choice=list(self.app.choice_for(kind)), title=d.get("title") or u)
            self.watch[u] = w
        self.save_watch()
        self.render()
        self.cnt.set(T("Sprawdzam…"))
        self.check_watched(only=urls)

    def stop_watch(self):
        for u in self.selected():
            self.watch.pop(u, None)
        self.save_watch()
        self.render()

    def watch_tick(self):
        self.check_watched()
        self.tree.after(10 * 60 * 1000, self.watch_tick)

    def check_watched(self, force=False, only=None):
        if self.checking or not self.watch:
            return
        hours = max(1, int(self.app.cfg.get("watch_hours", 6)))
        now = time.time()
        due = [u for u, w in self.watch.items()
               if (only and u in only) or (not only and (force or now - w.get("last", 0) >= hours * 3600))]
        if not due:
            return
        self.checking = True
        threading.Thread(target=self._check_worker, args=(due,), daemon=True).start()

    def list_entries(self, url):
        """Najnowsze pozycje kanału lub playlisty (bez pobierania)."""
        app = self.app
        opts = app.base_opts()
        opts["extract_flat"] = "in_playlist"
        channel = re.search(r"youtube\.com/(@|channel/|c/|user/)", url) is not None
        if channel:
            opts["playlistend"] = 60
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            entries = channel_videos([e for e in (info.get("entries") or []) if e])
            tabs = [e for e in entries if e.get("ie_key") == "YoutubeTab" or "/videos" in (e.get("url") or "")]
            if tabs and len(tabs) == len(entries):
                tab = next((t for t in tabs if (t.get("url") or "").rstrip("/").endswith("/videos")), tabs[0])
                info2 = ydl.extract_info(tab["url"], download=False)
                entries = channel_videos([e for e in (info2.get("entries") or []) if e])
        out = []
        for n, e in enumerate(entries, 1):
            u = e.get("webpage_url") or e.get("url")
            if not u or not e.get("id"):
                continue
            if not u.startswith("http") and e.get("ie_key") == "Youtube":
                u = f"https://www.youtube.com/watch?v={e['id']}"
            out.append({"id": e["id"], "url": u, "title": e.get("title"), "duration": e.get("duration"),
                        "ie": e.get("ie_key") or e.get("extractor_key") or "", "thumb": pick_thumb(e), "index": n})
        return info.get("title") or url, out

    def _check_worker(self, urls):
        found = 0
        try:
            for u in urls:
                w = self.watch.get(u)
                if not w:
                    continue
                try:
                    title, entries = self.list_entries(u)
                except Exception:
                    w["last"] = time.time()
                    continue
                ids = [e["id"] for e in entries]
                if w.get("known") is None:
                    # pierwsze sprawdzenie: zapamiętaj to, co już jest – pobieraj tylko nowości
                    w["known"] = ids
                    self.app.ui_q.put(("links_render", T("Obserwuję „{t}” – zapamiętano {n} pozycji", t=title,
                                                         n=len(ids))))
                else:
                    known = set(w["known"])
                    new = [e for e in entries if e["id"] not in known
                           and f"{e['ie'].lower()} {e['id']}" not in self.app.archive]
                    w["known"] = (w["known"] + [e["id"] for e in entries if e["id"] not in known])[-5000:]
                    if new:
                        found += len(new)
                        self.app.ui_q.put(("watch_new", (w.get("title") or title, new, u, w["kind"],
                                                         tuple(w["choice"]))))
                w["last"] = time.time()
                if not w.get("title") or w["title"] == u:
                    w["title"] = title
            self.save_watch()
        finally:
            self.checking = False
            self.app.ui_q.put(("links_render", None))

    def load_db(self):
        self.data = self.db.rows("links", order="date DESC")
        self.snap = {d["url"]: rec_sig(d) for d in self.data}

    def reload(self):
        """Linki zmienione na innym urządzeniu (telefon, serwer, wspólny folder) – wczytaj z bazy."""
        self.load_db()
        self.render()

    def save(self):
        """Do bazy idą tylko linki zmienione od wczytania; usunięte z listy – usuwane z bazy."""
        cur = {}
        for d in self.data:
            cur[d["url"]] = rec_sig(d)
        changed = [(d["url"], d) for d in self.data if self.snap.get(d["url"]) != cur[d["url"]]]
        if changed:
            self.db.put_many("links", changed)
        gone = set(self.snap) - set(cur)
        if gone:
            self.db.delete("links", gone)
        self.snap = cur

    # ---------- eksport / import ----------
    def export(self):
        import datetime
        import zipfile
        path = filedialog.asksaveasfilename(
            title=T("Eksportuj bazę linków"), defaultextension=".zip",
            initialfile=f"Linki-{datetime.date.today():%Y-%m-%d}.zip",
            filetypes=[(T("Baza linków"), "*.zip")])
        if not path:
            return
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("linki.json", json.dumps([{k: v for k, v in d.items() if not k.startswith("_")}
                                                 for d in self.data], indent=1, ensure_ascii=False))
            for d in self.data:
                tf = self.thumb_file(d["url"])
                if os.path.exists(tf):
                    z.write(tf, "miniatury/" + os.path.basename(tf))
            z.writestr("pobrane.txt", "".join(k + "\n" for k in sorted(self.app.archive)))
        messagebox.showinfo(T("Eksport"), T("Zapisano {n} linków do:\n{p}", n=len(self.data), p=path))

    def import_(self, initialdir=None):
        import zipfile
        path = filedialog.askopenfilename(
            title=T("Importuj bazę linków"), initialdir=initialdir,
            filetypes=[(T("Baza linków"), "*.zip *.json"), (T("Wszystkie pliki"), "*.*")])
        if not path:
            return
        try:
            thumbs, history = {}, []
            if path.lower().endswith(".zip"):
                with zipfile.ZipFile(path) as z:
                    incoming = json.loads(z.read("linki.json").decode("utf-8"))
                    for n in z.namelist():
                        if n.startswith("miniatury/") and n.endswith(".jpg"):
                            thumbs[os.path.basename(n)] = z.read(n)
                    if "pobrane.txt" in z.namelist():
                        history = [ln.strip() for ln in z.read("pobrane.txt").decode("utf-8").splitlines()]
            else:
                with open(path, encoding="utf-8") as f:
                    incoming = json.load(f)
            if not isinstance(incoming, list):
                raise ValueError(T("to nie jest baza linków"))
        except Exception as e:
            messagebox.showerror(T("Import"), T("Nie udało się wczytać pliku:\n{e}", e=e))
            return
        backup_links(self.data, "przed-importem")
        known = {d["url"] for d in self.data}
        added = 0
        os.makedirs(THUMB_DIR, exist_ok=True)
        for d in incoming:
            if not isinstance(d, dict) or not d.get("url") or d["url"] in known:
                continue
            d.setdefault("title", d["url"])
            d.setdefault("type", "")
            d.setdefault("src", "page")
            self.data.append(d)
            known.add(d["url"])
            added += 1
            tf = self.thumb_file(d["url"])
            blob = thumbs.get(os.path.basename(tf))
            if blob and not os.path.exists(tf):
                with open(tf, "wb") as f:
                    f.write(blob)
            elif d.get("thumb") and not os.path.exists(tf):
                self.app.thumb_pool.submit(self._fetch, d["url"], d["thumb"], tf)
        self.data.sort(key=lambda x: x.get("date", ""), reverse=True)
        self.save()
        for h in history:
            if h:
                self.app.archive_add(h)
        self.render()
        messagebox.showinfo(T("Import"), T("Dodano {a} nowych linków.\nPominięto {b} (już były w bazie).",
                                           a=added, b=len(incoming) - added))

    @staticmethod
    def thumb_file(url):
        import hashlib
        return os.path.join(THUMB_DIR, hashlib.md5(url.encode()).hexdigest()[:16] + ".jpg")

    def on_q(self, *_):
        urls = URL_RE.findall(self.q.get())
        if urls:
            for u in urls:
                self.add_url(u)
            self.tree.after_idle(lambda: self.q.set(""))
        else:
            self.render()

    def on_double(self, e):
        u = self.tree.identify_row(e.y)
        if not u:
            return
        if self.app.supported(u):
            self.load()
        else:
            import webbrowser
            webbrowser.open(u)

    def find(self, url):
        return next((x for x in self.data if x["url"] == url), None)

    @staticmethod
    def now():
        import datetime
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    def add_url(self, url):
        """Każdy link trafia od razu do bazy; tytuł i miniatura dociągane ze strony."""
        url = url.rstrip(".,);]'\"")
        self.deleted.discard(url)
        e = self.find(url)
        if e:
            self.data.remove(e)
            e["date"] = self.now()
        else:
            from urllib.parse import urlparse
            e = {"url": url, "title": url, "type": urlparse(url).netloc.removeprefix("www."),
                 "thumb": None, "src": "url", "date": self.now()}
        self.data.insert(0, e)
        self.later()
        if e.get("src") == "url":
            self.app.thumb_pool.submit(self._meta, url)

    def later(self):
        """Zapis i przerysowanie raz po serii zmian (np. setki linków z telefonu naraz) – zamiast po każdej."""
        if not getattr(self, "_later_job", None):
            self._later_job = self.app.root.after_idle(self.flush)

    def flush(self):
        job, self._later_job = getattr(self, "_later_job", None), None
        if job:
            try:
                self.app.root.after_cancel(job)
            except tk.TclError:
                pass
        self.save()
        self.render()

    def _meta(self, url):
        title, thumb = page_meta(url)
        self.app.ui_q.put(("link_meta", (url, title, thumb)))

    def set_meta(self, url, title, thumb):
        e = self.find(url)
        if not e or e.get("src") == "ytdlp":
            return
        e["src"] = "page"
        if title:
            e["title"] = title
        if thumb:
            e["thumb"] = thumb
            self.app.thumb_pool.submit(self._fetch, url, thumb, self.thumb_file(url))
        # tylko ten wiersz – przy tysiącach linków przerysowanie całej listy po każdym tytule blokowało okno
        if self.tree.exists(url) and not getattr(self, "_later_job", None):
            self.tree.item(url, values=self.row_values(e))
            self.save_later()
        else:
            self.later()

    def row_values(self, d):
        title, typ = str(d.get("title") or d["url"]), str(d.get("type") or "")
        return (title, ("⟳ " + typ) if d["url"] in self.watch else typ, d.get("date", ""))

    def save_later(self):
        if not getattr(self, "_save_job", None):
            self._save_job = self.app.root.after(1500, self._save_now)

    def _save_now(self):
        self._save_job = None
        self.save()

    def add(self, d):
        """Dane z yt-dlp – najdokładniejsze, nadpisują dane ze strony."""
        self.deleted.discard(d["url"])
        e = self.find(d["url"])
        old_thumb = e.get("thumb") if e else None
        if e:
            self.data.remove(e)
        e = dict(e or {}, **d, src="ytdlp", date=self.now())
        self.data.insert(0, e)
        self.save()
        path = self.thumb_file(e["url"])
        if e.get("thumb") and (e["thumb"] != old_thumb or not os.path.exists(path)):
            self.app.thumb_pool.submit(self._fetch, e["url"], e["thumb"], path)
        self.render()

    def _fetch(self, url, thumb, path):
        try:
            from PIL import ImageOps
            req = urllib.request.Request(thumb, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=15).read()
            im = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (THUMB_W, THUMB_H), Image.LANCZOS)
            os.makedirs(THUMB_DIR, exist_ok=True)
            im.save(path, quality=90)
            self.app.ui_q.put(("link_thumb", (url, path)))
        except Exception:
            pass

    def set_thumb(self, url, path):
        if self.tree.exists(url) and (url in self.imgs or len(self.imgs) < THUMB_CAP):
            self.imgs[url] = ImageTk.PhotoImage(Image.open(path))
            self.tree.item(url, image=self.imgs[url])

    def render(self):
        self.tree.delete(*self.tree.get_children())
        q = self.q.get().lower().strip()
        shown = 0
        keep = {}                   # miniatury tylko dla najnowszych THUMB_CAP wierszy (limit uchwytów GDI)
        for d in self.data:
            title, typ = str(d.get("title") or d["url"]), str(d.get("type") or "")   # wpis z innego urządzenia może być niepełny
            if q and q not in title.lower() and q not in d["url"].lower() and q not in typ.lower():
                continue
            typ = ("⟳ " + typ) if d["url"] in self.watch else typ
            self.tree.insert("", "end", iid=d["url"], values=(title, typ, d.get("date", "")))
            shown += 1
            if len(keep) >= THUMB_CAP:
                continue
            path = self.thumb_file(d["url"])
            if os.path.exists(path):
                ph = self.imgs.get(d["url"])
                if ph is None:
                    try:
                        ph = ImageTk.PhotoImage(Image.open(path))
                    except Exception:
                        continue
                keep[d["url"]] = ph
                self.tree.item(d["url"], image=ph)
        self.imgs = keep
        self.cnt.set(f"{shown} / {len(self.data)}" if q else f"{len(self.data)}")

    def selected(self):
        return list(self.tree.selection())

    def load(self):
        urls = self.selected()
        if not urls:
            return
        for u in urls:
            self.app.analyze(u)
        self.app.nb.select(self.app.tab_dl)

    def browser(self):
        import webbrowser
        for u in self.selected():
            webbrowser.open(u)

    def remove(self):
        urls = set(self.selected())
        if not urls:
            return
        if not messagebox.askyesno(T("Usuń"), plural_links(len(urls))):
            return
        backup_links(self.data, "przed-usunieciem")
        if any(u in self.watch for u in urls):
            for u in urls:
                self.watch.pop(u, None)
            self.save_watch()
        self.data = [x for x in self.data if x["url"] not in urls]
        self.deleted |= urls
        for u in urls:
            self.imgs.pop(u, None)
            try:
                os.remove(self.thumb_file(u))
            except OSError:
                pass
        self.save()
        self.render()


def placeholder(entry, var):
    """Szary tekst-podpowiedź wewnątrz pola, znika przy wpisywaniu. Zwraca etykietę (tekst ustawia App.L)."""
    lbl = ttk.Label(entry, style="Ph.TLabel", cursor="xterm")
    lbl.bind("<Button-1>", lambda e: entry.focus_set())

    def upd(*_):
        if var.get():
            lbl.place_forget()
        else:
            lbl.place(x=10, rely=0.5, anchor="w")
    var.trace_add("write", upd)
    upd()
    return lbl


# ====================================================================== przewodnik
class Tour:
    """Przyciemnia okno i podświetla kolejne elementy z dymkiem objaśnienia."""
    KEY = "#ff00fe"
    PAD = 6

    def __init__(self, root, steps, on_end):
        self.root, self.steps, self.on_end, self.i = root, steps, on_end, 0
        ov = self.ov = tk.Toplevel(root)
        ov.overrideredirect(True)
        ov.attributes("-alpha", 0.62)
        try:
            ov.attributes("-transparentcolor", self.KEY)
        except tk.TclError:
            pass
        ov.transient(root)
        self.cv = tk.Canvas(ov, bg="#140c06", highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", lambda e: self.next())

        bb = self.bb = tk.Toplevel(root)
        bb.overrideredirect(True)
        bb.transient(ov)
        outer = tk.Frame(bb, bg=pal("#005fb8", "#57c8ff"), padx=2, pady=2)
        outer.pack(fill="both", expand=True)
        f = ttk.Frame(outer, padding=(18, 14))
        f.pack(fill="both", expand=True)
        self.t_title = ttk.Label(f, font=("Segoe UI Semibold", 12))
        self.t_title.pack(anchor="w")
        self.t_body = ttk.Label(f, wraplength=380, justify="left")
        self.t_body.pack(anchor="w", pady=(6, 12))
        row = ttk.Frame(f)
        row.pack(fill="x")
        self.t_step = ttk.Label(row, style="Muted.TLabel")
        self.t_step.pack(side="left")
        self.b_next = ttk.Button(row, text=T("Dalej"), style="Accent.TButton", command=self.next)
        self.b_next.pack(side="right")
        self.b_back = ttk.Button(row, text=T("Wstecz"), command=self.back)
        self.b_back.pack(side="right", padx=6)
        self.b_skip = ttk.Button(row, text=T("Pomiń"), command=self.close)
        self.b_skip.pack(side="right")

        for w in (root, ov, bb):
            w.bind("<Right>", lambda e: self.next())
            w.bind("<Return>", lambda e: self.next())
            w.bind("<Left>", lambda e: self.back())
            w.bind("<Escape>", lambda e: self.close())
        self.cfg_id = root.bind("<Configure>", lambda e: root.after_idle(self.show), add="+")
        self.show()
        bb.focus_force()

    def rect(self):
        target = self.steps[self.i][0]
        if not target:
            return None
        t = target()
        if t is None:
            return None
        if isinstance(t, tuple):
            return t
        t.update_idletasks()
        return (t.winfo_rootx(), t.winfo_rooty(), t.winfo_width(), t.winfo_height())

    def show(self):
        if not self.ov.winfo_exists():
            return
        target, prep, title, body = self.steps[self.i]
        if prep:
            prep()
        r = self.root
        r.update_idletasks()
        rx, ry, rw, rh = r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()
        self.ov.geometry(f"{rw}x{rh}+{rx}+{ry}")
        cv = self.cv
        cv.delete("all")
        cv.create_rectangle(0, 0, rw, rh, fill="#140c06", outline="")
        hole = self.rect()
        if hole:
            x, y, w, h = hole
            x, y = x - rx - self.PAD, y - ry - self.PAD
            w, h = w + 2 * self.PAD, h + 2 * self.PAD
            cv.create_rectangle(x, y, x + w, y + h, fill=self.KEY, outline="")
            cv.create_rectangle(x - 3, y - 3, x + w + 3, y + h + 3,
                                outline=pal("#4aa8ff", "#57c8ff"), width=3)

        self.t_title.configure(text=title)
        self.t_body.configure(text=body)
        last = self.i == len(self.steps) - 1
        self.t_step.configure(text=f"{self.i + 1} / {len(self.steps)}")
        self.b_next.configure(text=T("Zakończ") if last else T("Dalej"))
        self.b_back.state(["disabled"] if self.i == 0 else ["!disabled"])
        self.b_skip.pack_forget() if last else self.b_skip.pack(side="right", before=self.b_back)

        bb = self.bb
        bb.update_idletasks()
        bw, bh = bb.winfo_reqwidth(), bb.winfo_reqheight()
        if hole:
            x, y, w, h = hole
            gap = 18
            if y + h + gap + bh < ry + rh:
                bx, by = x + w // 2 - bw // 2, y + h + gap
            elif y - gap - bh > ry:
                bx, by = x + w // 2 - bw // 2, y - gap - bh
            elif x - gap - bw > rx:
                bx, by = x - gap - bw, y + h // 2 - bh // 2
            else:
                bx, by = x + w // 2 - bw // 2, y + h // 2 - bh // 2
        else:
            bx, by = rx + (rw - bw) // 2, ry + (rh - bh) // 2
        bx = max(rx + 10, min(bx, rx + rw - bw - 10))
        by = max(ry + 10, min(by, ry + rh - bh - 10))
        bb.geometry(f"+{bx}+{by}")
        bb.lift()

    def next(self):
        if self.i >= len(self.steps) - 1:
            self.close()
        else:
            self.i += 1
            self.show()

    def back(self):
        if self.i > 0:
            self.i -= 1
            self.show()

    def close(self):
        for k in ("<Right>", "<Return>", "<Left>", "<Escape>"):
            self.root.unbind(k)
        try:
            self.root.unbind("<Configure>", self.cfg_id)
        except tk.TclError:
            pass
        self.bb.destroy()
        self.ov.destroy()
        self.on_end()


# ====================================================================== okno wyboru formatu
class DownloadDialog:
    """Pyta przed pobraniem: audio czy wideo + format; zapamiętuje wybór."""
    AUDIO_FMTS = ["mp3", "m4a", "opus", "flac", "wav", "ogg"]
    AUDIO_QS = ["0", "320K", "256K", "192K", "128K"]
    VIDEO_EXTS = ["mp4", "mkv", "webm"]

    def __init__(self, parent, cfg, formats, count):
        self.cfg = cfg
        self.result = None
        top = self.top = tk.Toplevel(parent)
        top.withdraw()
        top.title(T("Pobierz"))
        top.transient(parent)
        top.resizable(False, False)

        quals = [("best", T("Najlepsza"))] + [(str(h), f"{h}p") for h in (2160, 1440, 1080, 720, 480, 360)]
        if formats:
            hs = sorted({f.get("height") for f in formats if f.get("height") and f.get("vcodec") != "none"},
                        reverse=True)
            if hs:
                quals = [("best", T("Najlepsza ({h}p)", h=hs[0]))] + [(str(h), f"{h}p") for h in hs if h >= 144]
        self.quals = quals
        self.aqs = [(k, T("Najlepsza") if k == "0" else f"{k[:-1]} kbps") for k in self.AUDIO_QS]

        self.kind = tk.StringVar(value=cfg.get("dl_kind", "audio"))
        self.afmt = tk.StringVar(value=(cfg["audio_fmt"] if cfg["audio_fmt"] in self.AUDIO_FMTS else "mp3").upper())
        self.aq = tk.StringVar(value=dict(self.aqs).get(cfg["audio_q"], T("Najlepsza")))
        qd = dict(quals)
        vq = cfg["video_q"] if cfg["video_q"] in qd else ("1080" if "1080" in qd else "best")
        self.vq = tk.StringVar(value=qd[vq])
        self.vext = tk.StringVar(value=cfg["video_ext"].upper())
        self.noask = tk.BooleanVar(value=False)

        f = ttk.Frame(top, padding=22)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=T("Pobierz {n} pozycji", n=count) if count > 1 else T("Pobierz zaznaczone"),
                  font=("Segoe UI Semibold", 13)).pack(anchor="w")

        seg = ttk.Frame(f)
        seg.pack(fill="x", pady=(14, 14))
        for val, txt in (("audio", T("♪   Audio")), ("video", T("▶   Wideo"))):
            try:
                rb = ttk.Radiobutton(seg, text=txt, value=val, variable=self.kind, style="Toggle.TButton",
                                     command=self.switch)
            except tk.TclError:
                rb = ttk.Radiobutton(seg, text=txt, value=val, variable=self.kind, command=self.switch)
            rb.pack(side="left", fill="x", expand=True, padx=(0, 6) if val == "audio" else (6, 0), ipady=6)

        self.opts = ttk.Frame(f)
        self.opts.pack(fill="x")
        self.a_frame = self.row_pair(self.opts, T("Format"), self.afmt, [x.upper() for x in self.AUDIO_FMTS],
                                     T("Jakość"), self.aq, [t for _, t in self.aqs])
        self.v_frame = self.row_pair(self.opts, T("Jakość"), self.vq, [t for _, t in quals],
                                     T("Format"), self.vext, [x.upper() for x in self.VIDEO_EXTS])
        self.switch()

        ttk.Checkbutton(f, text=T("Zapamiętaj i nie pytaj ponownie"), variable=self.noask).pack(anchor="w", pady=(16, 0))
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(18, 0))
        ttk.Button(b, text=T("Pobierz"), style="Accent.TButton", command=self.ok).pack(side="right")
        ttk.Button(b, text=T("Anuluj"), command=top.destroy).pack(side="right", padx=8, ipady=2)
        top.bind("<Return>", lambda e: self.ok())
        top.bind("<Escape>", lambda e: top.destroy())

        top.update_idletasks()
        w, h = max(top.winfo_reqwidth(), 420), top.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
        top.geometry(f"{w}x{h}+{x}+{y}")
        top.deiconify()
        dark_titlebar(top)
        top.grab_set()
        top.focus_set()
        parent.wait_window(top)

    @staticmethod
    def row_pair(parent, l1, v1, vals1, l2, v2, vals2):
        fr = ttk.Frame(parent)
        for col, (lbl, var, vals) in enumerate(((l1, v1, vals1), (l2, v2, vals2))):
            ttk.Label(fr, text=lbl, style="Muted.TLabel").grid(row=0, column=col, sticky="w",
                                                               padx=(0, 12) if col == 0 else 0)
            ttk.Combobox(fr, textvariable=var, values=vals, state="readonly", width=16).grid(
                row=1, column=col, sticky="we", padx=(0, 12) if col == 0 else 0, pady=(4, 0))
            fr.columnconfigure(col, weight=1)
        return fr

    def switch(self):
        self.a_frame.pack_forget()
        self.v_frame.pack_forget()
        (self.a_frame if self.kind.get() == "audio" else self.v_frame).pack(fill="x")

    def ok(self):
        c = self.cfg
        kind = self.kind.get()
        c["dl_kind"] = kind
        c["audio_fmt"] = self.afmt.get().lower()
        c["audio_q"] = {t: k for k, t in self.aqs}.get(self.aq.get(), "0")
        c["video_q"] = {t: k for k, t in self.quals}.get(self.vq.get(), c["video_q"])
        c["video_ext"] = self.vext.get().lower()
        if self.noask.get():
            c["ask"] = False
        save_cfg(c)
        self.result = kind
        self.top.destroy()


# ====================================================================== urządzenie USB
class PhoneLinkDialog:
    """Kod QR do strony, przez którą telefon wysyła linki. W tym samym oknie – opcjonalnie – podłączenie
    własnego serwera (VPS albo serwer domowy widoczny z internetu), żeby strona działała także poza domem."""
    def __init__(self, app, expand=False):
        self.app = app
        parent = app.root
        top = self.top = tk.Toplevel(parent)
        top.withdraw()
        top.title(T("Linki z telefonu"))
        top.transient(parent)
        top.resizable(False, False)
        top.protocol("WM_DELETE_WINDOW", self.close)
        top.bind("<Escape>", lambda e: self.close())
        self.busy, self.q = False, queue.Queue()
        f = self.f = ttk.Frame(top, padding=22)
        f.pack(fill="both", expand=True)
        c = app.cfg
        relay = self.relay = bool(parse_relay(c.get("relay")) and c.get("relay_send"))
        url = c["relay_send"].rstrip("/") + "/" if relay else app.phone_link.url() if app.phone_link.srv else ""
        ttk.Label(f, text=T("Wysyłaj linki z telefonu"), font=("Segoe UI Semibold", 13)).pack(anchor="w")
        bg = ttk.Style().lookup("TFrame", "background") or pal("#fafafa", "#1c1c1c")
        lan = self.lan = ttk.Frame(f)    # kod QR – chowany na czas konfiguracji serwera, żeby okno nie rosło
        lan.pack(fill="x")
        ttk.Label(lan, text=T("Zeskanuj kod aparatem telefonu i wklej link na stronie, która się otworzy. "
                              "Link trafi do zakładki Linki, a film lub muzyka od razu się pobierze."),
                  style="Muted.TLabel", wraplength=440, justify="left").pack(anchor="w", pady=(2, 0))
        if url:
            self.qr = ImageTk.PhotoImage(qr_styled(url, 232))
            self.l_qr = tk.Label(lan, image=self.qr, bg=bg, bd=0)
            self.l_qr.pack(pady=(16, 10))
            e = self.e_url = ttk.Entry(lan, justify="center")
            e.insert(0, url)
            e.configure(state="readonly")
            e.pack(fill="x")
            # aplikacja na Androida odsyła pobrane pliki tylko w domowym Wi-Fi – potrzebuje też tego kodu
            if relay and app.phone_link.srv:
                self.urls, self.url_i = [url, app.phone_link.url()], 0
                self.b_swap = ttk.Button(lan, text=T("Kod domowego Wi-Fi (aplikacja na Androida)"),
                                         command=self.swap_qr)
                self.b_swap.pack(pady=(8, 0))
        note = (T("Strona działa przez Twój serwer – także poza domem, na danych mobilnych.") if relay else
                T("Strona działa na tym komputerze, więc telefon musi być w domowym Wi-Fi."))
        ttk.Label(lan, text=note, style="Muted.TLabel", wraplength=440, justify="left").pack(anchor="w",
                                                                                             pady=(10, 0))
        self.sep = ttk.Separator(f)
        self.sep.pack(fill="x", pady=(14, 10))
        self.v_stat = tk.StringVar()
        if relay:
            row = ttk.Frame(f)
            row.pack(fill="x")
            ttk.Label(row, textvariable=self.v_stat).pack(side="left")
            ttk.Button(row, text=T("Odłącz serwer"), command=self.relay_off).pack(side="right")
            self.relay_status()
        else:
            row = ttk.Frame(f)
            row.pack(fill="x")
            ttk.Label(row, text=T("Poza domem"), font=("Segoe UI Semibold", 10)).pack(side="left")
            self.b_more = ttk.Button(row, text=T("Skonfiguruj ▾"), command=self.toggle)
            self.b_more.pack(side="right")
            ttk.Label(f, text=T("Żeby linki dało się wysyłać także spoza domu (na danych mobilnych), program może "
                                "zainstalować pośrednika na Twoim serwerze z Linuksem (VPS albo serwer domowy "
                                "widoczny z internetu). Gdy komputer jest wyłączony, linki na nim poczekają."),
                      style="Muted.TLabel", wraplength=440, justify="left").pack(anchor="w", pady=(4, 0))
            self.form = self.build_form(f)
        b = self.bottom = ttk.Frame(f)
        b.pack(fill="x", pady=(18, 0), side="bottom")
        ttk.Button(b, text=T("Zamknij"), style="Accent.TButton", command=self.close).pack(side="right")
        ttk.Button(b, text=T("Wyłącz odbieranie"), command=self.off).pack(side="left", ipady=2)
        top.update_idletasks()
        w, h = max(top.winfo_reqwidth(), 480), top.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
        top.geometry(f"+{max(0, x)}+{max(0, min(y, top.winfo_screenheight() - h - 120))}")
        top.deiconify()
        dark_titlebar(top)
        top.lift()
        top.focus_force()
        if expand and not relay:
            self.toggle()

    def swap_qr(self):
        """Przełącza kod QR: serwer (poza domem) ↔ domowe Wi-Fi (dla aplikacji na Androida)."""
        self.url_i = 1 - self.url_i
        url = self.urls[self.url_i]
        self.qr = ImageTk.PhotoImage(qr_styled(url, 232))
        self.l_qr.configure(image=self.qr)
        self.e_url.configure(state="normal")
        self.e_url.delete(0, "end")
        self.e_url.insert(0, url)
        self.e_url.configure(state="readonly")
        self.b_swap.configure(text=T("Kod serwera (poza domem)") if self.url_i else
                              T("Kod domowego Wi-Fi (aplikacja na Androida)"))

    # ---------- formularz serwera (w tym samym oknie)
    def build_form(self, parent):
        prev = self.app.cfg.get("relay_ssh") or {}
        g = ttk.Frame(parent)
        g.columnconfigure(1, weight=1)
        self.v_host = tk.StringVar(value=prev.get("host", ""))
        self.v_port = tk.StringVar(value=str(prev.get("port", 22)))
        self.v_user = tk.StringVar(value=prev.get("user", "root"))
        self.v_pw = tk.StringVar()
        self.v_dom = tk.StringVar(value=prev.get("domain", ""))
        self.v_addr = tk.StringVar()
        hint = lambda text, r: ttk.Label(g, text=text, style="Muted.TLabel", wraplength=340,  # noqa: E731
                                         justify="left").grid(row=r, column=1, columnspan=3, sticky="w")
        ttk.Label(g, text=T("Serwer")).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=(10, 0))
        self.e_host = ttk.Entry(g, textvariable=self.v_host)
        self.e_host.grid(row=0, column=1, columnspan=3, sticky="we", pady=(10, 0))
        hint(T("adres IP lub nazwa, pod którą logujesz się na serwer przez SSH – albo gotowy kod połączenia"), 1)
        self.ssh_rows = []
        lp = ttk.Label(g, text=T("Port SSH"))
        ep = ttk.Entry(g, textvariable=self.v_port, width=7)
        lu = ttk.Label(g, text=T("Użytkownik"))
        eu = ttk.Entry(g, textvariable=self.v_user, width=14)
        lp.grid(row=2, column=0, sticky="w", pady=(6, 0))
        ep.grid(row=2, column=1, sticky="w", pady=(6, 0))
        lu.grid(row=2, column=2, sticky="e", padx=(10, 8), pady=(6, 0))
        eu.grid(row=2, column=3, sticky="we", pady=(6, 0))
        lh = ttk.Label(g, text=T("Hasło"))
        eh = ttk.Entry(g, textvariable=self.v_pw, show="•")
        lh.grid(row=3, column=0, sticky="w", pady=(6, 0))
        eh.grid(row=3, column=1, columnspan=3, sticky="we", pady=(6, 0))
        hh = ttk.Label(g, text=T("potrzebne tylko do instalacji – nie jest zapisywane"), style="Muted.TLabel")
        hh.grid(row=4, column=1, columnspan=3, sticky="w")
        ld = ttk.Label(g, text=T("Domena"))
        ed = ttk.Entry(g, textvariable=self.v_dom)
        ld.grid(row=5, column=0, sticky="w", pady=(6, 0))
        ed.grid(row=5, column=1, columnspan=3, sticky="we", pady=(6, 0))
        hd = ttk.Label(g, text=T("opcjonalnie – adres, pod którym serwer jest widoczny z internetu"),
                       style="Muted.TLabel")
        hd.grid(row=6, column=1, columnspan=3, sticky="w")
        self.ssh_rows = [lp, ep, lu, eu, lh, eh, hh, ld, ed, hd]
        self.inputs = [self.e_host, ep, eu, eh, ed]
        self.l_addr = ttk.Label(g, textvariable=self.v_addr, wraplength=430, justify="left")
        self.l_addr.grid(row=7, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self.b_go = ttk.Button(g, text=T("Zainstaluj i połącz"), style="Accent.TButton", command=self.go)
        self.b_go.grid(row=8, column=0, columnspan=4, sticky="e", pady=(10, 0))
        self.log = tk.Text(g, height=8, width=58, wrap="word", relief="flat", font=("Consolas", 9),
                           bg=pal("#f3f3f3", "#141414"), fg=pal("#333333", "#cfcfcf"), state="disabled")
        for v in (self.v_host, self.v_port, self.v_dom):
            v.trace_add("write", lambda *a: self.preview())
        for e in self.inputs:
            e.bind("<Return>", lambda ev: self.go())
        self.preview()
        return g

    def fit(self):
        self.top.update_idletasks()
        self.top.geometry("")           # dopasuj wysokość okna do zawartości

    def toggle(self):
        if self.busy:
            return
        if self.form.winfo_ismapped():
            self.form.pack_forget()
            self.lan.pack(fill="x", before=self.sep)
            self.b_more.configure(text=T("Skonfiguruj ▾"))
        else:
            self.lan.pack_forget()
            self.form.pack(fill="x", before=self.bottom)
            self.b_more.configure(text=T("Zwiń ▴"))
            (self.e_host if not self.v_host.get() else self.inputs[3]).focus_set()
        self.fit()

    def is_code(self):
        return bool(parse_relay(self.v_host.get()))

    def port(self):
        try:
            p = int(self.v_port.get().strip())
            return p if 0 < p < 65536 else None
        except ValueError:
            return None

    def preview(self):
        code = self.is_code()
        for w in self.ssh_rows:         # gotowy kod połączenia – reszta pól niepotrzebna
            if code:
                w.grid_remove()
            else:
                w.grid()
        self.b_go.configure(text=T("Połącz") if code else T("Zainstaluj i połącz"))
        host, p, dom = self.v_host.get().strip().lower(), self.port(), self.v_dom.get().strip()
        if code:
            self.v_addr.set("")
        elif not host or not p:
            self.v_addr.set("")
        elif dom:
            self.v_addr.set(T("Strona dla telefonu: https://{a}\nDomena musi prowadzić z internetu do tego "
                              "serwera (porty 80 i 443).", a=re.sub(r"^https?://", "", dom).strip("/")))
        elif is_private_host(host):
            self.v_addr.set(T("To adres w sieci domowej – telefon poza domem go nie zobaczy. Wpisz domenę, pod "
                              "którą ten serwer jest dostępny z internetu (np. przez przekierowanie portów 80 i 443 "
                              "w routerze)."))
        else:
            try:
                a, svc = relay_target(host, p) if host.endswith(".mikr.us") else (None, None)
            except Exception:
                a = None
            self.v_addr.set(T("Strona dla telefonu: https://{a}", a=a) if a else
                            T("Strona dostanie darmowy adres utworzony z adresu IP serwera. Porty 80 i 443 "
                              "serwera muszą być dostępne z internetu."))
        if hasattr(self, "form") and self.form.winfo_ismapped():
            self.fit()

    def say(self, text):
        if not self.log.winfo_ismapped():
            self.log.grid(row=9, column=0, columnspan=4, sticky="we", pady=(10, 0))
            self.fit()
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def lock(self, on):
        self.busy = on
        for e in self.inputs:
            e.configure(state="disabled" if on else "normal")
        self.b_go.configure(state="disabled" if on else "normal")

    def go(self):
        if self.busy:
            return
        if self.is_code():
            code = self.v_host.get().strip()
            job = lambda: (code, relay_check(code))         # noqa: E731
        else:
            host, p, user, pw = self.v_host.get().strip(), self.port(), self.v_user.get().strip(), self.v_pw.get()
            dom = self.v_dom.get().strip()
            if not host or not p or not user or not pw:
                return self.v_addr.set(T("Uzupełnij serwer, port, użytkownika i hasło."))
            if not dom and is_private_host(host):
                return self.preview()
            self.app.cfg["relay_ssh"] = {"host": host, "port": p, "user": user, "domain": dom}
            save_cfg(self.app.cfg)

            def job():
                public, svc = relay_target(host, p, dom)
                code = relay_install(host, p, user, pw, public, svc, lambda s: self.q.put(("log", s)))
                self.q.put(("log", T("Sprawdzam połączenie…")))
                for k in range(10):         # HTTPS (certyfikat, pośrednik) może potrzebować chwili
                    try:
                        return code, relay_check(code)
                    except ValueError:
                        if k == 9:
                            raise
                        time.sleep(3)
        self.lock(True)
        self.v_addr.set(T("Sprawdzam serwer…") if self.is_code() else "")

        def work():
            try:
                self.q.put(("ok", job()))
            except Exception as e:
                self.q.put(("err", str(e)))

        threading.Thread(target=work, daemon=True).start()
        self.top.after(100, self.pump)

    def pump(self):
        if not self.top.winfo_exists():
            return
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == "log":
                    self.say(data)
                elif kind == "err":
                    self.lock(False)
                    if self.log.winfo_ismapped():
                        self.say("✗ " + data)
                    else:
                        self.v_addr.set("✗ " + data)
                    return
                elif kind == "ok":
                    self.busy = False
                    return self.connected(*data)
        except queue.Empty:
            pass
        self.top.after(100, self.pump)

    def connected(self, code, send):
        c = self.app.cfg
        if c.get("relay") != code:      # inny serwer – licz linki od początku
            c["relay_last"] = 0
        c["relay"], c["relay_send"] = code, send
        save_cfg(c)
        self.app.relay.stop()
        self.app.set_phone_link(True)
        self.reopen()

    # ---------- połączony serwer
    def relay_status(self):
        if not self.top.winfo_exists():
            return
        r = self.app.relay
        self.v_stat.set(T("✓ Połączono z Twoim serwerem") if r.ok else
                        T("✗ Brak połączenia z serwerem: {e}", e=r.err) if r.err else T("Łączenie z serwerem…"))
        self.top.after(1500, self.relay_status)

    def relay_off(self):
        c = self.app.cfg
        c["relay"], c["relay_send"], c["relay_last"] = "", "", 0
        self.app.relay.stop()
        save_cfg(c)
        if not self.app.set_phone_link(True):
            return self.close()
        self.reopen()

    def reopen(self):
        self.close(force=True)
        self.app.show_phone_link()

    def off(self):
        if self.busy:
            return
        self.app.set_phone_link(False)
        self.close()

    def close(self, force=False):
        if self.busy and not force:
            return
        self.app.phone_dialog = None
        self.top.destroy()


class UsbDialog:
    """Wykryty nośnik lub telefon: pojemność, wolne miejsce, utwory; czy zapisywać na nim pobrane pliki."""
    def __init__(self, app, dev, ask):
        self.app, self.dev, self.ask = app, dev, ask
        parent = app.root
        top = self.top = tk.Toplevel(parent)
        top.withdraw()
        top.title(T("Urządzenia USB"))
        top.transient(parent)
        top.resizable(False, False)
        top.protocol("WM_DELETE_WINDOW", self.close)
        self.f = ttk.Frame(top, padding=22)
        self.f.pack(fill="both", expand=True)
        self.v_storage = tk.StringVar()
        self.build(first=True)
        top.bind("<Escape>", lambda e: self.close())
        top.update_idletasks()
        w, h = max(top.winfo_reqwidth(), 460), top.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
        top.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
        top.deiconify()
        dark_titlebar(top)
        top.lift()
        top.focus_force()

    def storage(self):
        st = self.dev.get("storages") or []
        return next((x for x in st if x["name"] == self.v_storage.get()), st[0] if st else None)

    def build(self, first=False):
        app, dev, f = self.app, self.dev, self.f
        for w in f.winfo_children():
            w.destroy()
        c = app.cfg
        phone = dev.get("phone")
        ph = app.phone_cfg()
        using = app.using_usb(dev)
        if not phone:
            try:
                du = shutil.disk_usage(dev["root"])
                dev["total"], dev["free"] = du.total, du.free
            except OSError:
                pass
        kind = app.usb_kind(dev)
        head = T("Wykryto: {k}", k=kind[0].lower() + kind[1:]) if self.ask and not using else kind
        ttk.Label(f, text=head, font=("Segoe UI Semibold", 13)).pack(anchor="w")
        sub = app.usb_name(dev) + app.usb_where(dev)
        if dev["model"] and dev["model"] != dev["label"]:
            sub += " · " + dev["model"]
        ttk.Label(f, text=sub, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))

        others = sorted((d for d in app.usb_devs.values() if d["key"] != dev["key"]),
                        key=lambda d: (d.get("phone", False), d.get("letter", "")))
        if others:
            row = ttk.Frame(f)
            row.pack(anchor="w", pady=(6, 0))
            ttk.Label(row, text=T("Inne:"), style="Muted.TLabel").pack(side="left")
            for d in others:
                ttk.Button(row, text=app.usb_name(d) + app.usb_where(d),
                           command=lambda d=d: self.switch(d)).pack(side="left", padx=(6, 0))

        def note(text):
            ttk.Label(f, text=text, wraplength=420, justify="left").pack(anchor="w", pady=(16, 0))

        def buttons(main=None, main_cmd=None):
            b = ttk.Frame(f)
            b.pack(fill="x", pady=(18, 0))
            if main:
                ttk.Button(b, text=main, style="Accent.TButton", command=main_cmd).pack(side="right")
            ttk.Button(b, text=T("Zamknij"), command=self.close).pack(side="right", padx=8, ipady=2)
            return b

        if dev["kind"] == "iphone":
            note(T("iPhone i iPad nie pozwalają kopiować muzyki przez kabel jak na dysk – Apple dopuszcza "
                   "do tego tylko aplikację Apple Devices / iTunes. Pobieraj na komputer i synchronizuj "
                   "muzykę w tej aplikacji."))
            buttons()
            return
        st_list = dev.get("storages") or []
        if phone and not st_list:
            note(T("Odblokuj telefon i na powiadomieniu USB wybierz „Przesyłanie plików” (MTP). "
                   "Program sam to zauważy."))
            buttons(T("Sprawdź ponownie"), lambda: app.recheck_phone(dev))
            return

        if phone:
            names = [x["name"] for x in st_list]
            if first or self.v_storage.get() not in names:
                best = next((x["name"] for x in st_list if x["music"]), names[0])   # zwykle pamięć wewnętrzna
                self.v_storage.set(ph.get("storage") if using and ph.get("storage") in names else best)
            st = self.storage()
            total, free = st["capacity"], st["free"]
            n, nsize, partial = st["songs"], st["songs_size"], st["partial"]
        else:
            total, free = dev.get("total", 0), dev.get("free", 0)
            n, nsize, partial = dev.get("songs", 0), dev.get("songs_size", 0), dev.get("partial")
        used = max(0, total - free)

        g = ttk.Frame(f)
        g.pack(fill="x", pady=(16, 0))
        # (kolor w legendzie, nazwa, wartość) – kolory jak na wykresie kołowym
        rows = []
        C_USED, C_FREE = pie_colors()
        if phone and len(st_list) > 1:
            rows.append((None, T("Pamięć"), None))
        pct = round(free * 100 / total) if total else 0
        if total:
            rows.append((C_USED, T("Zajęte"), human_size(used)))
        rows.append((C_FREE if total else None, T("Wolne miejsce"),
                     T("{a} ({p}%)", a=human_size(free), p=pct) if total else T("nieznane")))
        rows.append((None, T("Pojemność"), human_size(total) if total else T("nieznana")))
        if not phone:
            fs = dev["fs"] or "?"
            if fs.upper().startswith("FAT"):
                fs = T("{fs} – pliki do 4 GB", fs=fs)
            rows.append((None, T("System plików"), fs))
        if n:
            songs = T("{n} ({size})", n=n, size=human_size(nsize))
            if partial:
                songs = T("co najmniej {x}", x=songs)
        else:
            songs = T("nie sprawdzono w całości") if partial else T("brak")
        rows.append((None, T("Utwory w folderze Music") if phone else T("Utwory na urządzeniu"), songs))
        # ile jeszcze się zmieści: ustawiony bitrate × typowa długość utworów z listy pobierania
        q = str(c.get("audio_q", "0"))
        kbps = {"flac": 900, "wav": 1411}.get(c.get("audio_fmt"),
                                              245 if q == "0" else int(re.sub(r"\D", "", q) or 192))
        secs = app.typical_song_len()
        if total:
            rows.append((None, T("Zmieści się jeszcze"),
                         T("ok. {n} utworów {f}", n=f"{int(free // (kbps * 125 * secs)):,}".replace(",", " "),
                           f=c.get("audio_fmt", "mp3").upper()) + "\n"
                         + T("przy ~{k} kb/s i ok. {t} na utwór", k=kbps, t=fmt_dur(secs))))
        bg = ttk.Style().lookup("TFrame", "background") or pal("#fafafa", "#1c1c1c")
        for r, (sq, k, v) in enumerate(rows):
            if sq:
                box = tk.Canvas(g, width=13, height=13, highlightthickness=0, bd=0, bg=bg)
                box.create_rectangle(0, 0, 12, 12, fill="#%02x%02x%02x" % sq,
                                    outline="#%02x%02x%02x" % tuple(int(v * 0.68) for v in sq))
                box.grid(row=r, column=0, sticky="w", padx=(0, 8))
            ttk.Label(g, text=k, style="Muted.TLabel").grid(row=r, column=1, sticky="nw", padx=(0, 18), pady=2)
            if v is None:
                cb = ttk.Combobox(g, textvariable=self.v_storage, values=[x["name"] for x in st_list],
                                  state="readonly", width=24)
                cb.grid(row=r, column=2, sticky="w", pady=2)
                cb.bind("<<ComboboxSelected>>", lambda e: self.build())
            else:
                lb = ttk.Label(g, text=v, justify="left")
                if sq == C_FREE and free / total < 0.1:
                    lb.configure(foreground=RED)
                lb.grid(row=r, column=2, sticky="w", pady=2)
        if total:
            rgb = tuple(x >> 8 for x in self.top.winfo_rgb(bg))
            self.pie = ImageTk.PhotoImage(pie_image(used / total, 150, 92, rgb))
            tk.Label(g, image=self.pie, bg=bg, bd=0).grid(row=0, column=3, rowspan=min(len(rows), 5),
                                                          sticky="ne", padx=(18, 0))
        g.columnconfigure(2, weight=1)

        ttk.Label(f, text=T("Folder na urządzeniu"), style="Muted.TLabel").pack(anchor="w", pady=(14, 0))
        fr = ttk.Frame(f)
        fr.pack(fill="x", pady=(4, 0))
        if phone:
            start = ph.get("folder") if using else "Music"
            self.v_target = tk.StringVar(value=start)
            ttk.Entry(fr, textvariable=self.v_target).pack(side="left", fill="x", expand=True)
            self.v_delete = tk.BooleanVar(value=bool(ph.get("delete")) if using else False)
            ttk.Label(f, text=T("Pliki pobierają się najpierw na komputer, potem program kopiuje je na telefon."),
                      style="Muted.TLabel", wraplength=420, justify="left").pack(anchor="w", pady=(8, 0))
            ttk.Checkbutton(f, text=T("Usuwaj z komputera po skopiowaniu na telefon"),
                            variable=self.v_delete).pack(anchor="w", pady=(8, 0))
        else:
            start = c["folder"] if using else dev.get("target", dev["root"])
            self.v_target = tk.StringVar(value=start)
            ttk.Entry(fr, textvariable=self.v_target, state="readonly").pack(side="left", fill="x", expand=True)
            ttk.Button(fr, text=T("Zmień…"), command=self.pick).pack(side="left", padx=(8, 0))

        self.v_noask = tk.BooleanVar(value=dev["serial"] in c.get("usb_ignore", []))
        if not using:
            ttk.Checkbutton(f, text=T("Nie pytaj ponownie o to urządzenie"), variable=self.v_noask).pack(
                anchor="w", pady=(8 if phone else 14, 0))
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(18, 0))
        if using:
            ttk.Button(b, text=T("Zapisz tutaj"), style="Accent.TButton", command=self.use).pack(side="right")
            ttk.Button(b, text=T("Pobieraj na komputer"), command=self.back).pack(side="right", padx=8, ipady=2)
        else:
            ttk.Button(b, text=T("Pobieraj na to urządzenie"), style="Accent.TButton", command=self.use).pack(
                side="right")
            ttk.Button(b, text=T("Nie teraz"), command=self.later).pack(side="right", padx=8, ipady=2)
        ttk.Button(b, text=T("Otwórz"), command=self.open_dev).pack(side="left", ipady=2)
        self.top.bind("<Return>", lambda e: self.use())
        if not first:
            self.top.update_idletasks()
            self.top.geometry(f"{max(self.top.winfo_reqwidth(), 460)}x{self.top.winfo_reqheight()}")

    def open_dev(self):
        dev = self.dev
        try:
            if dev.get("phone"):
                subprocess.Popen(["explorer.exe", dev.get("shell") or "shell:MyComputerFolder"])
            else:
                os.startfile(self.v_target.get() if self.app.using_usb(dev) else dev["root"])
        except OSError:
            pass

    def switch(self, dev):
        self.dev = dev
        self.ask = False
        self.build(first=True)
        self.top.update_idletasks()
        self.top.geometry(f"{max(self.top.winfo_reqwidth(), 460)}x{self.top.winfo_reqheight()}")

    def pick(self):
        d = filedialog.askdirectory(parent=self.top, initialdir=self.v_target.get(), title=T("Folder na urządzeniu"))
        if not d:
            return
        d = os.path.normpath(d)
        if drive_of(d) != self.dev["letter"]:
            messagebox.showwarning(T("Urządzenia USB"), T("Wybierz folder na urządzeniu {l}:", l=self.dev["letter"]),
                                   parent=self.top)
            return
        self.v_target.set(d)

    def remember(self):
        c = self.app.cfg
        ign = c.setdefault("usb_ignore", [])
        s = self.dev["serial"]
        if self.v_noask.get() and s not in ign:
            ign.append(s)
        elif not self.v_noask.get() and s in ign:
            ign.remove(s)
        save_cfg(c)

    def use(self):
        dev = self.dev
        if dev["kind"] == "iphone" or (dev.get("phone") and not dev.get("storages")):
            return
        target = self.v_target.get()
        if dev.get("phone"):
            target = re.sub(r'[:*?"<>|]', "_", target).strip("\\/ ") or "Music"
            self.app.use_usb(dev, target, storage=self.storage()["name"], delete=self.v_delete.get())
            self.close()
            return
        try:
            os.makedirs(target, exist_ok=True)
            test = os.path.join(target, ".linkgrabber-test")
            with open(test, "w") as fh:
                fh.write("ok")
            os.remove(test)
        except OSError as e:
            messagebox.showerror(T("Urządzenia USB"), T("Nie można zapisywać na urządzeniu:\n{e}", e=e),
                                 parent=self.top)
            return
        self.app.use_usb(dev, target)
        self.close()

    def back(self):
        self.app.stop_usb()
        self.close()

    def later(self):
        self.remember()
        self.close()

    def close(self):
        if self.app.usb_dialog is self:
            self.app.usb_dialog = None
        try:
            self.top.destroy()
        except tk.TclError:
            pass


# ====================================================================== fragment
class FragmentDialog:
    """Od–do: pobieranie tylko części filmu lub utworu."""
    def __init__(self, parent, it):
        self.result = None
        top = self.top = tk.Toplevel(parent)
        top.withdraw()
        top.title(T("Pobierz fragment"))
        top.transient(parent)
        top.resizable(False, False)
        f = ttk.Frame(top, padding=22)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=T("Pobierz fragment"), font=("Segoe UI Semibold", 13)).pack(anchor="w")
        ttk.Label(f, text=it.title, style="Muted.TLabel", wraplength=380).pack(anchor="w", pady=(4, 14))
        sec = it.section or [0, None]
        self.a = tk.StringVar(value=fmt_dur(sec[0]) or "0:00")
        self.b = tk.StringVar(value=fmt_dur(sec[1] or it.duration) if (sec[1] or it.duration) else "")
        row = ttk.Frame(f)
        row.pack(fill="x")
        for col, (lbl, var) in enumerate(((T("Od"), self.a), (T("Do"), self.b))):
            ttk.Label(row, text=lbl, style="Muted.TLabel").grid(row=0, column=col, sticky="w", padx=(0, 12))
            e = ttk.Entry(row, textvariable=var, width=14, font=("Segoe UI", 11))
            e.grid(row=1, column=col, sticky="we", padx=(0, 12), pady=(4, 0))
            row.columnconfigure(col, weight=1)
            if col == 0:
                e.focus_set()
                e.select_range(0, "end")
        self.err = ttk.Label(f, style="Muted.TLabel", text=T("np. 1:20 lub 1:02:03 · puste „Do” = do końca"))
        self.err.pack(anchor="w", pady=(10, 0))
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(18, 0))
        ttk.Button(b, text=T("Dalej"), style="Accent.TButton", command=self.ok).pack(side="right")
        ttk.Button(b, text=T("Anuluj"), command=top.destroy).pack(side="right", padx=8, ipady=2)
        top.bind("<Return>", lambda e: self.ok())
        top.bind("<Escape>", lambda e: top.destroy())
        top.update_idletasks()
        w, h = max(top.winfo_reqwidth(), 420), top.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
        top.geometry(f"{w}x{h}+{x}+{y}")
        top.deiconify()
        dark_titlebar(top)
        top.grab_set()
        parent.wait_window(top)

    def ok(self):
        try:
            a = parse_time(self.a.get()) or 0
            b = parse_time(self.b.get())
        except ValueError:
            a, b = None, None
        if a is None or (b is not None and b <= a):
            self.err.configure(text=T("Nieprawidłowy czas – wpisz np. 1:20"), foreground=RED)
            return
        self.result = (a, b)
        self.top.destroy()


# ====================================================================== historia pobrań
class HistoryWindow:
    def __init__(self, app):
        self.app = app
        top = self.top = tk.Toplevel(app.root)
        top.withdraw()
        top.title(T("Historia pobrań") + " – " + APP_NAME)
        top.transient(app.root)
        top.geometry("820x520")
        top.minsize(520, 300)
        f = ttk.Frame(top, padding=12)
        f.pack(fill="both", expand=True)
        self.q = tk.StringVar()
        ent = ttk.Entry(f, textvariable=self.q, font=("Segoe UI", 11))
        ent.pack(fill="x", ipady=6)
        lbl = placeholder(ent, self.q)
        lbl.configure(text=T("Szukaj w historii…"))
        self.q.trace_add("write", lambda *_: self.render())
        bot = ttk.Frame(f)
        bot.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(bot, text=T("Pokaż w folderze"), command=self.reveal).pack(side="left", ipady=2)
        ttk.Button(bot, text=T("Otwórz w przeglądarce"), command=self.browser).pack(side="left", padx=8, ipady=2)
        self.cnt = tk.StringVar()
        ttk.Label(bot, textvariable=self.cnt, style="Muted.TLabel").pack(side="left", padx=8)
        ttk.Button(bot, text=T("Odtwórz"), style="Accent.TButton", command=self.play).pack(side="right")
        mid = ttk.Frame(f)
        mid.pack(fill="both", expand=True, pady=(12, 0))
        self.tree = ttk.Treeview(mid, columns=("title", "kind", "date"), show="headings", selectmode="extended")
        for col, key, w, st in (("title", "Tytuł", 460, True), ("kind", "Rodzaj", 90, False),
                                ("date", "Pobrano", 140, False)):
            self.tree.heading(col, text=T(key))
            self.tree.column(col, width=w, stretch=st, anchor="w" if st else "center")
        self.tree.tag_configure("gone", foreground=MUTED)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.play())
        self.tree.bind("<Return>", lambda e: self.play())
        self.tree.bind("<Delete>", lambda e: self.remove())
        self.tree.bind("<Control-a>", lambda e: (self.tree.selection_set(self.tree.get_children()), "break")[1])
        self.tree.bind("<Button-3>", self.on_right)
        top.bind("<Escape>", lambda e: top.destroy())
        self.render()
        top.update_idletasks()
        r = app.root
        top.geometry(f"+{r.winfo_rootx() + 60}+{r.winfo_rooty() + 60}")
        top.deiconify()
        dark_titlebar(top)
        ent.focus_set()

    def render(self):
        if not self.top.winfo_exists():
            return
        self.tree.delete(*self.tree.get_children())
        q = self.q.get().lower().strip()
        hist = self.app.load_history()
        shown = 0
        for i in range(len(hist) - 1, -1, -1):
            h = hist[i]
            if q and q not in (h.get("title") or "").lower() and q not in (h.get("url") or "").lower() \
                    and q not in (h.get("date") or ""):
                continue
            kind = T("wideo") if h.get("kind") == "video" else T("audio")
            if h.get("phone") and not h.get("path"):
                kind += " · " + T("na telefonie")
            gone = not (h.get("path") and os.path.exists(h["path"]))
            self.tree.insert("", "end", iid=str(i), values=(h.get("title"), kind, h.get("date", "")),
                             tags=("gone",) if gone else ())
            shown += 1
        self.cnt.set(f"{shown} / {len(hist)}" if q else str(len(hist)))

    def sel(self):
        hist = self.app.load_history()
        return [hist[int(i)] for i in self.tree.selection() if int(i) < len(hist)]

    def play(self):
        for h in self.sel()[:1]:
            if h.get("path") and os.path.exists(h["path"]):
                os.startfile(h["path"])
            else:
                messagebox.showinfo(T("Historia pobrań"), T("Plik został przeniesiony lub usunięty."),
                                    parent=self.top)

    def reveal(self):
        for h in self.sel()[:1]:
            if not show_in_folder(h.get("path")):
                self.app.open_folder()

    def browser(self):
        import webbrowser
        for h in self.sel()[:10]:
            webbrowser.open(h["url"])

    def remove(self):
        idx = sorted((int(i) for i in self.tree.selection()), reverse=True)
        hist = self.app.load_history()
        for i in idx:
            if i < len(hist):
                del hist[i]
        self.app.save_history()
        self.render()

    def on_right(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        m = tk.Menu(self.tree, tearoff=0)
        m.add_command(label=T("Odtwórz"), command=self.play)
        m.add_command(label=T("Pokaż w folderze"), command=self.reveal)
        m.add_command(label=T("Otwórz w przeglądarce"), command=self.browser)
        m.add_separator()
        m.add_command(label=T("Usuń z historii"), command=self.remove)
        m.tk_popup(e.x_root, e.y_root)


# ====================================================================== start
def single_instance():
    """Jedna kopia programu: kolejne uruchomienie tylko pokazuje okno już działającej."""
    import socket
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        srv.bind(("127.0.0.1", SINGLE_PORT))
    except OSError:
        try:
            with socket.create_connection(("127.0.0.1", SINGLE_PORT), timeout=2) as c:
                c.sendall(b"show")
        except OSError:
            pass
        return None
    srv.listen(2)
    return srv


def main():
    hidden = "--tray" in sys.argv
    srv = single_instance()
    if srv is None:
        return
    # yt-dlp zapisuje pliki tymczasowe (np. przy sprawdzaniu formatów) w bieżącym folderze.
    # Skrót uruchamia program w Program Files, gdzie nie ma prawa zapisu – stąd „Permission denied”.
    try:
        import tempfile
        work = os.path.join(tempfile.gettempdir(), APP_NAME)
        os.makedirs(work, exist_ok=True)
        os.chdir(work)
    except OSError:
        pass
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_NAME)
    except Exception:
        pass
    set_lang(load_cfg()["lang"])
    root = tk.Tk()
    root.withdraw()
    try:
        from tkinterdnd2 import TkinterDnD
        TkinterDnD._require(root)       # przeciągnij i upuść
    except Exception:
        pass
    splash = None
    if not hidden and os.path.exists(SPLASH_PNG):
        try:
            splash = Splash(root, load_cfg().get("witraz", True))
        except Exception:
            splash = None
    app = App(root, hidden=hidden, step=splash.step if splash else None)

    def serve():
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            with conn:
                if conn.recv(16).startswith(b"show"):
                    app.ui_q.put(("show", None))

    threading.Thread(target=serve, daemon=True).start()
    app.on_quit = srv.close
    if splash:
        splash.finish(app.reveal)
    else:
        app.reveal()
    root.mainloop()


if __name__ == "__main__":
    main()
