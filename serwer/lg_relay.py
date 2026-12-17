#!/usr/bin/env python3
"""LinkGrabber Relay – pośrednik między telefonem a LinkGrabberem na komputerze.

Telefon (w Wi-Fi albo na danych mobilnych) otwiera stronę  https://<twoja-domena>/s/<klucz-wysyłania>
i wkleja dowolny link. LinkGrabber na komputerze sam pyta serwer o nowe linki (https://<twoja-domena>/r/<klucz-odbioru>),
zapisuje je w zakładce Linki, a filmy i muzykę od razu pobiera. Komputer nie musi być widoczny z internetu.

Każdy użytkownik stawia własny serwer – nie ma kont ani wspólnej usługi. Dwa losowe klucze:
  • klucz wysyłania – w adresie strony na telefonie; pozwala tylko DODAĆ link,
  • klucz odbioru   – zna go tylko LinkGrabber; pozwala odczytać linki.

Synchronizacja baz (linki, historia, lista pobranych, obserwowane) między komputerami i telefonem: POST …/sync
z kluczem odbioru (program) albo wysyłania (aplikacja na telefonie); baza serwera leży obok pliku danych
(lg_relay.db, moduł lgdb.py w tym samym folderze). Bez lgdb.py serwer działa jak dawniej, tylko bez synchronizacji.

Tylko biblioteka standardowa Pythona 3.8+. Serwer słucha na 127.0.0.1 – HTTPS zapewnia Caddy (patrz INSTRUKCJA.md).

  python3 lg_relay.py                       uruchom serwer
  python3 lg_relay.py kod https://domena    pokaż kod połączenia do wklejenia w LinkGrabberze
  python3 lg_relay.py nowe-klucze           wygeneruj nowe klucze (stare przestają działać)
"""
import argparse
import html
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = 2                     # 2: wspólny schowek zrzutów ekranu i „synchronizuj teraz” (/events, /clip, /poke)
MAX_ITEMS = 500                 # tyle linków najwyżej czeka na odbiór
MAX_AGE = 30 * 86400            # starsze niż 30 dni są usuwane
MAX_BODY = 16384
MAX_SYNC_BODY = 8 << 20         # jedna porcja zmian bazy
MAX_CLIP = 16 << 20             # zrzut ekranu (PNG/JPEG)
CLIP_TTL = 900                  # zrzut czeka na drugą stronę najwyżej 15 minut
MAX_WAIT = 30                   # długie odpytywanie: najdłużej tyle sekund czekania na nowy link
URL_RE = re.compile(r"https?://[^\s<>\"']+")


# ------------------------------------------------------------------ dane
class Store:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.d = {"send_key": "", "recv_key": "", "next_id": 1, "items": []}
        try:
            with open(path, encoding="utf-8") as f:
                self.d.update(json.load(f))
        except FileNotFoundError:
            pass
        if not self.d["send_key"] or not self.d["recv_key"]:
            self.new_keys()

    def new_keys(self):
        self.d["send_key"] = secrets.token_urlsafe(18)
        self.d["recv_key"] = secrets.token_urlsafe(24)
        self.save()

    def save(self):
        """Zapis atomowy. Gdy się nie uda (np. w Windows plik akurat ktoś czyta), serwer działa dalej
        na danych w pamięci – zapisze je przy następnej zmianie."""
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        for k in range(5):
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.d, f, ensure_ascii=False)
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
                os.replace(tmp, self.path)
                return
            except OSError as e:
                err = e
                time.sleep(0.05 * (k + 1))
        print(f"Nie udało się zapisać {self.path}: {err}", file=sys.stderr, flush=True)

    def add(self, urls, dl=True, kind=None):
        with self.cond:
            now = int(time.time())
            items = [i for i in self.d["items"] if now - i["t"] < MAX_AGE]
            for u in urls:
                it = {"id": self.d["next_id"], "url": u, "t": now, "dl": dl}
                if kind:
                    it["k"] = kind      # format z aplikacji: audio | video
                items.append(it)
                self.d["next_id"] += 1
            self.d["items"] = items[-MAX_ITEMS:]
            self.save()
            self.cond.notify_all()

    def take(self, after, wait):
        """Linki nowsze niż `after`; starsze (już odebrane przez program) są usuwane."""
        end = time.monotonic() + wait
        with self.cond:
            if any(i["id"] <= after for i in self.d["items"]):
                self.d["items"] = [i for i in self.d["items"] if i["id"] > after]
                self.save()
            while True:
                new = [i for i in self.d["items"] if i["id"] > after]
                left = end - time.monotonic()
                if new or left <= 0:
                    return new
                self.cond.wait(left)


class Hub:
    """Wspólny schowek zrzutów ekranu i prośby „synchronizuj teraz” między telefonem (strona "s")
    a komputerem (strona "r"). Tylko w pamięci: zrzut ekranu nie trafia na dysk serwera.
    Ten sam obiekt obsługuje też program na komputerze w domowym Wi-Fi (PhoneLink)."""
    def __init__(self):
        self.cv = threading.Condition()
        self.clip = {"s": None, "r": None}      # strona → (id, typ, dane, czas)
        self.poke = {"s": "0", "r": "0"}        # strona → znacznik ostatniej prośby o synchronizację
        self.on_clip = None                     # komputer: zrzut z telefonu → schowek Windows
        self.on_poke = None                     # komputer: telefon prosi o synchronizację

    @staticmethod
    def other(side):
        return "r" if side == "s" else "s"

    def put_clip(self, side, cid, ctype, data):
        with self.cv:
            self.clip[side] = (cid, ctype, data, time.time())
            self.cv.notify_all()
        if self.on_clip:
            self.on_clip(side, cid, ctype, data)

    def bump(self, side):
        with self.cv:
            self.poke[side] = str(int(time.time() * 1000))
            self.cv.notify_all()
        if self.on_poke:
            self.on_poke(side)

    def get_clip(self, side, cid):
        """Zrzut drugiej strony o tym id (albo None)."""
        with self.cv:
            c = self.clip[self.other(side)]
            return c if c and c[0] == cid and time.time() - c[3] < CLIP_TTL else None

    def state(self, side):
        c = self.clip[self.other(side)]
        if c and time.time() - c[3] >= CLIP_TTL:
            c = None
        return {"clip": c[0] if c else None, "sync": self.poke[self.other(side)]}

    def wait(self, side, clip, sync, wait):
        """Stan drugiej strony, gdy różni się od tego, co klient już zna (albo po `wait` sekundach).
        clip: id ostatniego zrzutu, który klient zna („-” – żadnego); None – sam stan, bez czekania."""
        end = time.monotonic() + wait
        with self.cv:
            while True:
                st = self.state(side)
                changed = (st["clip"] is not None and st["clip"] != clip) or st["sync"] != sync
                left = end - time.monotonic()
                if changed or left <= 0 or clip is None:
                    return dict(st, v=VERSION)
                self.cv.wait(min(left, 30))


CLIP_ID = re.compile(r"[\w-]{1,40}")
CLIP_TYPES = ("image/png", "image/jpeg", "image/webp")


def open_sync_db(data_path):
    """Baza do synchronizacji (None, gdy brak lgdb.py – starsza instalacja)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lgdb
    except ImportError:
        return None
    return lgdb, lgdb.Db(os.path.splitext(data_path)[0] + ".db", "relay")


# ------------------------------------------------------------------ strona na telefon
# Ta sama strona służy LinkGrabberowi w domowym Wi-Fi (program wczytuje ten plik) i serwerowi poza domem.
# Wszystkie adresy są względne: strona leży pod …/<klucz>/, obok niej manifest, ikona i service worker.
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ikona.png")

TXT = {
    "pl": {"sub": "Wyślij link do LinkGrabbera na komputerze",
           "ph": "Wklej tu link – film, muzykę, artykuł, przepis, cokolwiek…",
           "paste": "Wklej ze schowka", "save": "Zapisz", "btn": "Zapisz i pobierz",
           "ok": "✓ Wysłano – LinkGrabber zapisze link i pobierze film lub muzykę",
           "saved": "✓ Wysłano – link trafi do zakładki Linki",
           "bad": "To nie wygląda na link – skopiuj go jeszcze raz",
           "shared": "Link z udostępniania – wybierz, co z nim zrobić.",
           "what": "Zapisz – link trafia do zakładki Linki w programie. Zapisz i pobierz – jeśli prowadzi do filmu "
                   "albo muzyki, program od razu go też pobierze. Gdy komputer jest wyłączony, link poczeka na niego.",
           "tip_share": "Zainstaluj tę stronę na telefonie (przycisk niżej albo menu przeglądarki → Dodaj do ekranu "
                        "głównego). Wtedy LinkGrabber pojawi się w menu Udostępnij w TikToku, YouTube czy "
                        "przeglądarce – bez kopiowania i wklejania.",
           "tip_copy": "W aplikacji wybierz Udostępnij → Kopiuj link, potem przytrzymaj pole powyżej i wybierz Wklej. "
                       "Udostępnianie prosto z aplikacji działa, gdy w programie skonfigurujesz serwer (Z telefonu → "
                       "Poza domem).",
           "install": "Zainstaluj na telefonie",
           "offline": "Brak połączenia z internetem. Sprawdź połączenie i spróbuj ponownie."},
    "en": {"sub": "Send a link to LinkGrabber on your computer",
           "ph": "Paste a link here – a video, music, an article, a recipe, anything…",
           "paste": "Paste from clipboard", "save": "Save", "btn": "Save and download",
           "ok": "✓ Sent – LinkGrabber will save the link and download the video or music",
           "saved": "✓ Sent – the link will go to the Links tab",
           "bad": "That doesn't look like a link – copy it again",
           "shared": "Shared link – choose what to do with it.",
           "what": "Save – the link goes to the Links tab in the program. Save and download – if it leads to a video "
                   "or music, the program also downloads it right away. When the computer is off, the link waits for it.",
           "tip_share": "Install this page on your phone (button below or the browser menu → Add to Home screen). "
                        "LinkGrabber then appears in the Share menu of TikTok, YouTube or your browser – no copying "
                        "and pasting.",
           "tip_copy": "In the app choose Share → Copy link, then press and hold the box above and choose Paste. "
                       "Sharing straight from apps works once you set up a server in the program (From phone → "
                       "Away from home).",
           "install": "Install on phone",
           "offline": "No internet connection. Check your connection and try again."},
}

CSS = """*{box-sizing:border-box}
:root{color-scheme:light dark;--bg:#f2f2f5;--card:#fff;--fg:#1c1c1e;--mut:#6e6e73;--line:#d1d1d6;
--pri:#1c1c1e;--prifg:#fff;--okbg:#e7f4ea;--okfg:#1d6b34;--badbg:#fbeaea;--badfg:#a1261d}
@media(prefers-color-scheme:dark){:root{--bg:#000;--card:#1c1c1e;--fg:#f2f2f7;--mut:#98989f;--line:#3a3a3c;
--pri:#f2f2f7;--prifg:#1c1c1e;--okbg:#15301c;--okfg:#86d69a;--badbg:#3a1714;--badfg:#ff9d92}}
body{margin:0;background:var(--bg);color:var(--fg);
font:16px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;-webkit-text-size-adjust:100%}
main{max-width:520px;margin:0 auto;padding:22px 16px 32px}
header{display:flex;align-items:center;gap:12px;margin:0 2px 18px}
header img{width:46px;height:46px;flex:none}
h1{font-size:21px;line-height:1.2;margin:0;font-weight:650}
.sub{margin:2px 0 0;color:var(--mut);font-size:14px}
.card{background:var(--card);border-radius:16px;padding:14px;box-shadow:0 1px 3px rgba(0,0,0,.07)}
textarea{display:block;width:100%;min-height:104px;border:1px solid var(--line);border-radius:11px;
background:transparent;color:inherit;font:inherit;padding:11px 12px;resize:vertical}
textarea:focus{outline:none;border-color:var(--fg)}
button{font-family:inherit;font-size:16px;font-weight:600;line-height:1.2;border-radius:11px;padding:14px 10px;cursor:pointer;
border:1px solid var(--line);background:transparent;color:var(--fg);-webkit-tap-highlight-color:transparent}
button:active{opacity:.7}
button.pri{background:var(--pri);border-color:var(--pri);color:var(--prifg)}
.btns{display:flex;gap:10px;margin-top:12px}.btns button{flex:1}
#paste{width:100%;margin-bottom:10px;padding:11px;font-weight:500;font-size:15px}
#inst{width:100%;margin-top:14px}
.msg{padding:12px 14px;border-radius:12px;margin:0 0 14px;font-size:15px}
.ok{background:var(--okbg);color:var(--okfg)}.bad{background:var(--badbg);color:var(--badfg)}
.info{background:var(--card);color:var(--fg)}
.tip{color:var(--mut);font-size:14px;margin:16px 4px 0}
[hidden]{display:none!important}"""


def lang_of(accept_language):
    al = (accept_language or "pl").lower()
    return "pl" if al.split(",")[0].strip().startswith("pl") else "en"


def shared_urls(q):
    """Linki z menu Udostępnij (parametry url, text, title – aplikacje różnie je wypełniają)."""
    text = " ".join(q.get(k, [""])[0] for k in ("url", "text", "title"))
    out = []
    for u in URL_RE.findall(text):
        if u not in out:
            out.append(u)
    return out[:20]


def page(lang, state="", prefill=""):
    t = TXT[lang]
    note = ""
    if state in ("ok", "saved", "bad", "shared"):
        cls = {"bad": "bad", "shared": "info"}.get(state, "ok")
        note = f'<p class="msg {cls}">{html.escape(t[state])}</p>'
    return f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f2f2f5" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<meta name="robots" content="noindex"><title>LinkGrabber</title>
<link rel="manifest" href="manifest.webmanifest"><link rel="icon" href="ikona.png">
<link rel="apple-touch-icon" href="ikona.png"><style>{CSS}</style></head><body><main>
<header><img src="ikona.png" alt=""><div><h1>LinkGrabber</h1><p class="sub">{html.escape(t["sub"])}</p></div></header>
{note}<form class="card" method="post" action="./">
<button type="button" id="paste" hidden>{html.escape(t["paste"])}</button>
<textarea name="u" id="u" placeholder="{html.escape(t["ph"])}">{html.escape(prefill)}</textarea>
<div class="btns"><button name="a" value="save">{html.escape(t["save"])}</button>
<button name="a" value="dl" class="pri">{html.escape(t["btn"])}</button></div></form>
<button type="button" id="inst" hidden>{html.escape(t["install"])}</button>
<p class="tip">{html.escape(t["what"])}</p>
<p class="tip" id="t1" hidden>{html.escape(t["tip_share"])}</p>
<p class="tip" id="t2" hidden>{html.escape(t["tip_copy"])}</p>
<script>
(function(){{
var $=function(i){{return document.getElementById(i)}};
$(window.isSecureContext?"t1":"t2").hidden=false;
if(navigator.clipboard&&navigator.clipboard.readText){{
 $("paste").hidden=false;
 $("paste").onclick=function(){{navigator.clipboard.readText().then(function(s){{if(s){{$("u").value=s.trim()}}}},function(){{}})}};
}}
if(window.isSecureContext&&"serviceWorker" in navigator){{navigator.serviceWorker.register("sw.js").catch(function(){{}})}}
var dp=null;
window.addEventListener("beforeinstallprompt",function(e){{e.preventDefault();dp=e;$("inst").hidden=false}});
$("inst").onclick=function(){{if(dp){{dp.prompt();dp=null}}$("inst").hidden=true}};
if(location.search){{history.replaceState(null,"","./")}}
}})();
</script></main></body></html>"""


def asset(name, lang):
    """Pliki obok strony: (typ, treść) albo None."""
    t = TXT[lang]
    if name == "manifest.webmanifest":
        m = {"name": "LinkGrabber", "short_name": "LinkGrabber", "description": t["sub"], "lang": lang,
             "id": "./", "start_url": "./", "scope": "./", "display": "standalone",
             "background_color": "#f2f2f5", "theme_color": "#f2f2f5",
             "icons": [{"src": "ikona.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}],
             "share_target": {"action": "share", "method": "GET", "enctype": "application/x-www-form-urlencoded",
                              "params": {"title": "title", "text": "text", "url": "url"}}}
        return "application/manifest+json", json.dumps(m, ensure_ascii=False).encode()
    if name == "sw.js":
        off = ('<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
               'initial-scale=1"><body style="font:16px system-ui,sans-serif;padding:24px;color-scheme:light dark">'
               f'<h1 style="font-size:20px">LinkGrabber</h1><p>{html.escape(t["offline"])}</p>')
        js = ("self.addEventListener('install',function(){self.skipWaiting()});"
              "self.addEventListener('activate',function(e){e.waitUntil(self.clients.claim())});"
              "self.addEventListener('fetch',function(e){if(e.request.mode!=='navigate')return;"
              "e.respondWith(fetch(e.request).catch(function(){return new Response(" + json.dumps(off) +
              ",{headers:{'Content-Type':'text/html; charset=utf-8'}})}))});")
        return "text/javascript; charset=utf-8", js.encode()
    if name == "ikona.png":
        try:
            with open(ICON, "rb") as f:
                return "image/png", f.read()
        except OSError:
            return None
    return None


# ------------------------------------------------------------------ serwer
def make_handler(store, sync=None, hub=None):
    hub = hub or Hub()
    fails = {}                  # adres → (liczba nieudanych prób, czas ostatniej)

    class H(BaseHTTPRequestHandler):
        server_version = "lg-relay"
        sys_version = ""

        def log_message(self, fmt, *a):          # bez adresów stron – w nich są klucze
            pass

        def ip(self):
            return self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()

        def reply(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def route(self):
            """('s'|'r', reszta ścieżki, zapytanie) przy poprawnym kluczu, inaczej None."""
            path, _, query = self.path.partition("?")
            m = re.fullmatch(r"/([sr])/([\w-]{8,64})(/[\w.-]*)?/?", path)
            if not m:                   # /, /favicon.ico itp. – zwykłe 404 bez spowalniania
                return None
            if m:
                key = store.d["send_key"] if m.group(1) == "s" else store.d["recv_key"]
                if secrets.compare_digest(m.group(2), key):
                    return m.group(1), (m.group(3) or "").strip("/"), urllib.parse.parse_qs(query)
            # zgadywanie kluczy: każda kolejna zła próba z tego adresu odpowiada wolniej
            n, last = fails.get(self.ip(), (0, 0))
            n = n + 1 if time.time() - last < 600 else 1
            fails[self.ip()] = (n, time.time())
            if len(fails) > 10000:
                fails.clear()
            time.sleep(min(n * 0.5, 10))
            return None

        def lang(self):
            return lang_of(self.headers.get("Accept-Language"))

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            r = self.route()
            if not r:
                return self.reply(404, b"Not found")
            kind, sub, q = r
            if kind == "s":
                base = "/s/" + store.d["send_key"] + "/"
                path = self.path.partition("?")[0]
                if not sub and not path.endswith("/"):     # stare zakładki i kody QR: …/s/<klucz> → …/s/<klucz>/
                    query = self.path.partition("?")[2]
                    return self.reply(301, extra={"Location": base + ("?" + query if query else "")})
                if not sub:
                    return self.reply(200, page(self.lang(), q.get("s", [""])[0]).encode(), "text/html; charset=utf-8")
                if sub == "share":                         # z menu Udostępnij zainstalowanej strony
                    urls = shared_urls(q)
                    body = page(self.lang(), "shared" if urls else "bad", "\n".join(urls))
                    return self.reply(200, body.encode(), "text/html; charset=utf-8")
                a = asset(sub, self.lang())
                if a:
                    return self.reply(200, a[1], a[0])
            if kind == "r" and not sub:                # sprawdzenie połączenia przez LinkGrabbera
                body = {"app": "lg-relay", "v": VERSION, "send_key": store.d["send_key"], "sync": bool(sync), "clip": True}
                return self.reply(200, json.dumps(body).encode(), "application/json")
            if sub == "events":                        # długie odpytywanie: nowy zrzut / prośba o synchronizację
                try:
                    wait = max(0.0, min(float(q.get("wait", ["0"])[0]), MAX_WAIT))
                except ValueError:
                    return self.reply(400, b"Bad request")
                clip = q.get("clip", [None])[0]
                st = hub.wait(kind, clip, q.get("sync", [""])[0], wait)
                return self.reply(200, json.dumps(st).encode(), "application/json")
            if sub == "clip":                          # zrzut ekranu drugiej strony
                c = hub.get_clip(kind, q.get("id", [""])[0])
                if not c:
                    return self.reply(404, b"Not found")
                return self.reply(200, c[2], c[1], {"X-LG-Clip": c[0]})
            if kind == "r" and sub == "links":
                try:
                    after = int(q.get("after", ["0"])[0])
                    wait = max(0.0, min(float(q.get("wait", ["0"])[0]), MAX_WAIT))
                except ValueError:
                    return self.reply(400, b"Bad request")
                items = store.take(after, wait)
                body = {"items": [dict({"id": i["id"], "url": i["url"], "dl": i.get("dl", True)},
                                       **({"k": i["k"]} if i.get("k") else {})) for i in items]}
                return self.reply(200, json.dumps(body).encode(), "application/json")
            self.reply(404, b"Not found")

        def do_POST(self):
            r = self.route()
            if r and r[1] == "sync":
                return self.sync()
            if r and r[1] == "poke":                  # „synchronizuj teraz” – druga strona dostanie znak
                hub.bump(r[0])
                return self.reply(200, b'{"ok": true}', "application/json")
            if r and r[1] == "clip":
                return self.put_clip(r[0], r[2])
            if not r or r[0] != "s" or r[1] not in ("", "share"):
                return self.reply(404, b"Not found")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n < 0:                   # read(-n) czekałby na koniec połączenia
                return self.reply(400, b"Bad request")
            if n > MAX_BODY:
                return self.reply(413, b"Too large")
            raw = self.rfile.read(n).decode("utf-8", "replace")
            form = urllib.parse.parse_qs(raw)
            urls = URL_RE.findall(form.get("u", [""])[0])[:20]
            dl = form.get("a", ["dl"])[0] != "save"
            kind = form.get("k", [""])[0]
            if urls:
                store.add(urls, dl, kind if kind in ("audio", "video") else None)
            loc = "/s/" + store.d["send_key"] + "/" + ("?s=bad" if not urls else "?s=ok" if dl else "?s=saved")
            self.reply(303, extra={"Location": loc})   # odświeżenie strony nie wyśle linku drugi raz

        def put_clip(self, side, q):
            """POST …/clip?id=<id> – zrzut ekranu (treść: obraz) dla drugiej strony."""
            cid = q.get("id", [""])[0]
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if not CLIP_ID.fullmatch(cid) or ctype not in CLIP_TYPES or n <= 0:
                return self.reply(400, b"Bad request")
            if n > MAX_CLIP:
                return self.reply(413, b"Too large")
            data = self.rfile.read(n)
            if len(data) != n:
                return self.reply(400, b"Bad request")
            hub.put_clip(side, cid, ctype, data)
            return self.reply(200, b'{"ok": true}', "application/json")

        def sync(self):
            """Wymiana zmian baz: {"dev", "after", "changes"} → {"cursor", "changes", "more"}."""
            if not sync:
                return self.reply(404, b"Not found")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n < 0:
                return self.reply(400, b"Bad request")
            if n > MAX_SYNC_BODY:
                return self.reply(413, b"Too large")
            try:
                req = json.loads(self.rfile.read(n).decode("utf-8"))
                if not isinstance(req, dict):
                    raise ValueError
            except ValueError:
                return self.reply(400, b"Bad request")
            lgdb, db = sync
            out, _ = lgdb.serve_sync(db, req, "relay")
            self.reply(200, json.dumps(out, ensure_ascii=False).encode(), "application/json")

    return H


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # adres „::” = IPv6 i IPv4 naraz (np. Mikrus wymaga słuchania na IPv6)
        if self.address_family == socket.AF_INET6:
            try:
                self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            except (OSError, AttributeError):
                pass
        super().server_bind()

    def handle_error(self, request, client_address):
        # klient rozłączył się w trakcie czekania (zamknięty komputer, zgubiony zasięg) – nic złego
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="LinkGrabber Relay")
    ap.add_argument("cmd", nargs="?", default="serve", choices=["serve", "kod", "nowe-klucze"])
    ap.add_argument("url", nargs="?", help="adres serwera, np. https://lg.example.com (dla polecenia „kod”)")
    ap.add_argument("--host", default=os.environ.get("LG_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("LG_PORT", "8787")))
    ap.add_argument("--data", default=os.environ.get("LG_DATA", os.path.join(here, "lg_relay.json")),
                    help="plik z kluczami i kolejką linków")
    a = ap.parse_args()
    store = Store(a.data)

    if a.cmd == "nowe-klucze":
        store.new_keys()
        print("Nowe klucze zapisane. Uruchom ponownie usługę (systemctl restart lg-relay) i wklej nowy kod w "
              "LinkGrabberze.")
        a.cmd = "kod"
    if a.cmd == "kod":
        base = (a.url or "https://TWOJA-DOMENA").rstrip("/")
        if not base.startswith(("http://", "https://")):
            base = "https://" + base
        print("\nKod połączenia – wklej go w LinkGrabberze (Z telefonu → Poza domem → Skonfiguruj → pole „Serwer”):\n")
        print(f"   {base}/r/{store.d['recv_key']}\n")
        print(f"Strona na telefon (LinkGrabber pokaże ją też jako kod QR):\n   {base}/s/{store.d['send_key']}\n")
        return

    Server.address_family = socket.AF_INET6 if ":" in a.host else socket.AF_INET
    srv = Server((a.host, a.port), make_handler(store, open_sync_db(a.data)))
    print(f"LinkGrabber Relay słucha na {a.host}:{a.port} (dane: {a.data})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
