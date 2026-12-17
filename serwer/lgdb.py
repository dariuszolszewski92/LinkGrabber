"""Baza LinkGrabbera (SQLite) i synchronizacja zmian między urządzeniami.

Jeden plik linkgrabber.db w folderze danych (%APPDATA%\\LinkGrabber). Tabele:
  links    – zakładka Linki (id = adres),
  history  – historia pobranych (id losowe),
  archive  – lista pobranych w formacie yt-dlp, np. „youtube dQw4w9WgXcQ” (id = ten klucz),
  watch    – obserwowane kanały i playlisty (id = adres).

Każdy wiersz ma: m – czas zmiany (ms), d – urządzenie, które ją zrobiło, x – usunięty (1), seq – kolejny numer
zmiany w TEJ bazie, o – którędy zmiana przyszła (puste = zrobiona tutaj), żeby nie odsyłać jej tą samą drogą. Synchronizacja wymienia zmiany od ostatniego razu („co masz od seq N?”), a przy konflikcie
wygrywa nowsza zmiana (m, potem d). Kolejność i powtórki nie mają znaczenia, więc ten sam format działa przez
domowe Wi-Fi (telefon ↔ program), przez własny serwer (serwer/lg_relay.py) i przez wspólny folder (np. OneDrive).

Zmiana w formacie wymiany: {"t": tabela, "id": …, "m": ms, "d": urządzenie, "x": 0|1, "v": {pola}}.
"""
import json
import os
import sqlite3
import threading
import time

# kolumny każdej tabeli (poza id, extra i polami synchronizacji); pozostałe pola rekordu trafiają do „extra” (JSON)
TABLES = {
    "links": ("url", "title", "type", "thumb", "src", "date"),
    "history": ("title", "url", "path", "kind", "date"),
    "archive": ("date",),
    "watch": (),
}
INDEXES = ("CREATE INDEX IF NOT EXISTS links_date ON links(date)",
           "CREATE INDEX IF NOT EXISTS history_date ON history(date)",
           "CREATE INDEX IF NOT EXISTS history_url ON history(url)")
MAX_VALUE = 1 << 20           # jeden rekord z zewnątrz – nie więcej (obserwowany kanał bywa duży)
BATCH = 1000


def now_ms():
    return int(time.time() * 1000)


class Db:
    def __init__(self, path, dev):
        self.path, self.dev = path, dev
        self.lock = threading.RLock()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.c = sqlite3.connect(path, check_same_thread=False, timeout=15, isolation_level=None)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.execute("PRAGMA synchronous=NORMAL")
        with self.tx():
            for t, cols in TABLES.items():
                extra = "".join(f", {c} TEXT" for c in cols)
                self.c.execute(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY{extra}, extra TEXT, "
                               "m INTEGER NOT NULL, d TEXT NOT NULL, x INTEGER NOT NULL DEFAULT 0, "
                               "seq INTEGER NOT NULL, o TEXT)")
                self.c.execute(f"CREATE INDEX IF NOT EXISTS {t}_seq ON {t}(seq)")
            for s in INDEXES:
                self.c.execute(s)
            self.c.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        self._seq = int(self.meta("seq") or 0)
        self._last_m = 0
        self.on_local = None            # wywoływane po zmianie zrobionej tutaj (np. żeby od razu zsynchronizować)

    def close(self):
        with self.lock:
            self.c.close()

    # ---------- transakcje i meta
    class _Tx:
        def __init__(self, db):
            self.db = db

        def __enter__(self):
            self.db.lock.acquire()
            self.db.c.execute("BEGIN IMMEDIATE")

        def __exit__(self, et, ev, tb):
            try:
                if et:
                    self.db.c.execute("ROLLBACK")
                    self.db._seq = int(self.db.meta("seq") or 0)
                else:
                    self.db.c.execute("COMMIT")
            finally:
                self.db.lock.release()

    def tx(self):
        return Db._Tx(self)

    def meta(self, k, default=None):
        with self.lock:
            r = self.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def set_meta(self, k, v):
        with self.lock:
            self.c.execute("INSERT INTO meta(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                           (k, None if v is None else str(v)))

    def seq(self):
        return self._seq

    def _next_seq(self):
        self._seq += 1
        self.c.execute("INSERT INTO meta(k, v) VALUES('seq', ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                       (str(self._seq),))
        return self._seq

    def _stamp(self):
        """Czas zmiany: zegar w ms, ale zawsze rosnący w obrębie tej bazy."""
        m = max(now_ms(), self._last_m + 1)
        self._last_m = m
        return m

    # ---------- rekordy
    @staticmethod
    def _split(t, rec):
        cols = TABLES[t]
        vals = [None if rec.get(c) is None else str(rec.get(c)) for c in cols]
        rest = {k: v for k, v in rec.items() if k not in cols and not k.startswith("_")}
        return vals, (json.dumps(rest, ensure_ascii=False, sort_keys=True) if rest else None)

    @staticmethod
    def _join(t, row):
        rec = {}
        if row["extra"]:
            try:
                rec.update(json.loads(row["extra"]))
            except ValueError:
                pass
        for c in TABLES[t]:
            if row[c] is not None:
                rec[c] = row[c]
        rec["_id"] = row["id"]
        return rec

    def rows(self, t, order=None):
        """Aktualne (nieusunięte) rekordy tabeli jako słowniki; klucz „_id” to id wiersza."""
        q = f"SELECT * FROM {t} WHERE x=0" + (f" ORDER BY {order}" if order else "")
        with self.lock:
            return [self._join(t, r) for r in self.c.execute(q)]

    def ids(self, t):
        with self.lock:
            return {r[0] for r in self.c.execute(f"SELECT id FROM {t} WHERE x=0")}

    def get(self, t, id_):
        with self.lock:
            r = self.c.execute(f"SELECT * FROM {t} WHERE id=? AND x=0", (id_,)).fetchone()
        return self._join(t, r) if r else None

    def _write(self, t, id_, vals, extra, m, d, x, via=None):
        cols = TABLES[t]
        names = ", ".join(("id",) + cols + ("extra", "m", "d", "x", "seq", "o"))
        marks = ", ".join("?" * (len(cols) + 7))
        upd = ", ".join(f"{c}=excluded.{c}" for c in cols + ("extra", "m", "d", "x", "seq", "o"))
        self.c.execute(f"INSERT INTO {t}({names}) VALUES({marks}) ON CONFLICT(id) DO UPDATE SET {upd}",
                       (id_, *vals, extra, m, d, x, self._next_seq(), via))

    def _same(self, t, id_, vals, extra):
        r = self.c.execute(f"SELECT * FROM {t} WHERE id=?", (id_,)).fetchone()
        return r is not None and not r["x"] and [r[c] for c in TABLES[t]] == vals and r["extra"] == extra

    def put(self, t, id_, rec):
        """Zmiana zrobiona na tym urządzeniu. Bez zmian treści – nic nie zapisuje (bez zbędnej synchronizacji)."""
        return self.put_many(t, [(id_, rec)])

    def put_many(self, t, items):
        n = 0
        with self.tx():
            for id_, rec in items:
                vals, extra = self._split(t, rec)
                if self._same(t, id_, vals, extra):
                    continue
                self._write(t, id_, vals, extra, self._stamp(), self.dev, 0)
                n += 1
        if n and self.on_local:
            self.on_local()
        return n

    def delete(self, t, ids):
        n = 0
        with self.tx():
            for id_ in ids:
                r = self.c.execute(f"SELECT x FROM {t} WHERE id=?", (id_,)).fetchone()
                if r is None or r[0]:
                    continue
                self._write(t, id_, [None] * len(TABLES[t]), None, self._stamp(), self.dev, 1)
                n += 1
        if n and self.on_local:
            self.on_local()
        return n

    # ---------- wymiana zmian
    def changes_since(self, seq, limit=BATCH, skip_dev=None, skip_via=None):
        """Zmiany z numerem > seq (najstarsze najpierw): (lista, do którego numeru doczytano, czy jest więcej).
        skip_dev – bez zmian zrobionych przez to urządzenie, skip_via – bez zmian, które przyszły tą drogą."""
        out = []
        cond, extra = "", []
        if skip_dev:
            cond += " AND d<>?"
            extra.append(skip_dev)
        if skip_via:
            cond += " AND (o IS NULL OR o<>?)"
            extra.append(skip_via)
        with self.lock:
            cur = self._seq
            for t in TABLES:
                q = f"SELECT * FROM {t} WHERE seq>?{cond} ORDER BY seq LIMIT ?"
                for r in self.c.execute(q, (seq, *extra, limit + 1)):
                    v = {} if r["x"] else {k: val for k, val in self._join(t, r).items() if k != "_id"}
                    out.append((r["seq"], {"t": t, "id": r["id"], "m": r["m"], "d": r["d"], "x": r["x"], "v": v}))
        out.sort(key=lambda p: p[0])
        more = len(out) > limit
        out = out[:limit]
        last = out[-1][0] if more else max(cur, seq)     # bez „więcej” – przeczytane wszystko do bieżącego numeru
        return [c for _, c in out], last, more

    def apply(self, changes, via=None):
        """Zmiany z innego urządzenia; zostaje nowsza wersja. via – którędy przyszły (np. "relay", "folder",
        "lan:<urządzenie>"), żeby nie odsyłać ich tą samą drogą. Zwraca zbiór zmienionych tabel."""
        touched = set()
        with self.tx():
            for ch in changes:
                try:
                    t, id_, m, d, x = ch["t"], str(ch["id"]), int(ch["m"]), str(ch["d"])[:64], 1 if ch.get("x") else 0
                except (KeyError, TypeError, ValueError):
                    continue
                if t not in TABLES or not id_ or len(id_) > 4096:
                    continue
                v = ch.get("v") or {}
                if not isinstance(v, dict) or len(json.dumps(v)) > MAX_VALUE:
                    continue
                r = self.c.execute(f"SELECT m, d FROM {t} WHERE id=?", (id_,)).fetchone()
                if r is not None and (r[0], r[1]) >= (m, d):
                    continue                     # mamy tę samą albo nowszą wersję
                vals, extra = self._split(t, {} if x else v)
                self._write(t, id_, vals, extra, m, d, x, via)
                self._last_m = max(self._last_m, m)
                touched.add(t)
        return touched

    def stats(self):
        with self.lock:
            return {t: self.c.execute(f"SELECT COUNT(*) FROM {t} WHERE x=0").fetchone()[0] for t in TABLES}

    def backup(self, dst):
        """Kopia całej bazy (spójna także podczas zapisu)."""
        with self.lock:
            b = sqlite3.connect(dst)
            try:
                self.c.backup(b)
            finally:
                b.close()


# ---------------------------------------------------------------- przeniesienie starych plików JSON/TXT
def history_id(h):
    import hashlib
    s = "|".join(str(h.get(k, "")) for k in ("url", "date", "path", "title"))
    return "h" + hashlib.sha1(s.encode("utf-8")).hexdigest()[:20]


def import_legacy(db, folder, rename=True):
    """Jednorazowo: linki.json, historia.json, pobrane.txt, obserwowane.json → baza; stare pliki → *.bak."""
    done = {}

    def load(name):
        p = os.path.join(folder, name)
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f) if name.endswith(".json") else f.read()
        except (OSError, ValueError):
            return None

    links = load("linki.json")
    if isinstance(links, list):
        done["linki.json"] = db.put_many("links", [(d["url"], d) for d in links
                                                    if isinstance(d, dict) and isinstance(d.get("url"), str)])
    hist = load("historia.json")
    if isinstance(hist, list):
        done["historia.json"] = db.put_many("history", [(history_id(h), h) for h in hist if isinstance(h, dict)])
    arch = load("pobrane.txt")
    if isinstance(arch, str):
        keys = [k.strip() for k in arch.splitlines() if k.strip()]
        done["pobrane.txt"] = db.put_many("archive", [(k, {}) for k in dict.fromkeys(keys)])
    watch = load("obserwowane.json")
    if isinstance(watch, dict):
        done["obserwowane.json"] = db.put_many("watch", [(u, w) for u, w in watch.items() if isinstance(w, dict)])
    if rename:
        for name in done:
            p = os.path.join(folder, name)
            try:
                os.replace(p, p + ".bak")
            except OSError:
                pass
    return done


# ---------------------------------------------------------------- synchronizacja przez wspólny folder (OneDrive itp.)
class FolderSync:
    """Każde urządzenie dopisuje swoje zmiany do WŁASNEGO pliku sync/<urządzenie>.jsonl, a czyta pliki innych.
    Jeden plik ma jednego autora, więc OneDrive/Dropbox nie tworzą konfliktów (w przeciwieństwie do
    wspólnego pliku bazy). Gdy własny plik urośnie, autor zastępuje go zwięzłym stanem bieżącym."""
    MAX_OWN = 16 << 20

    def __init__(self, db, folder):
        self.db, self.dir = db, os.path.join(folder, "sync")

    def run(self):
        os.makedirs(self.dir, exist_ok=True)
        own = os.path.join(self.dir, self.db.dev + ".jsonl")
        got = set()
        # 1. cudze zmiany
        for name in sorted(os.listdir(self.dir)):
            p = os.path.join(self.dir, name)
            if not name.endswith(".jsonl") or os.path.normcase(p) == os.path.normcase(own):
                continue
            key = "fs_off:" + name
            off = int(self.db.meta(key) or 0)
            try:
                size = os.path.getsize(p)
                if size < off:
                    off = 0                       # autor skrócił plik – przeczytaj od nowa (powtórki nie szkodzą)
                if size == off:
                    continue
                with open(p, "rb") as f:
                    f.seek(off)
                    data = f.read()
            except OSError:
                continue
            end = data.rfind(b"\n") + 1          # tylko pełne linie (plik mógł być w trakcie zapisu)
            batch = []
            for line in data[:end].splitlines():
                try:
                    batch.append(json.loads(line))
                except ValueError:
                    pass
                if len(batch) >= BATCH:
                    got |= self.db.apply(batch, "folder")
                    batch = []
            got |= self.db.apply(batch, "folder")
            self.db.set_meta(key, off + end)
        # 2. zmiany z tego urządzenia i przyniesione innymi drogami (np. z telefonu) – bez tych z folderu
        pushed = int(self.db.meta("fs_pushed") or 0)
        try:
            if os.path.exists(own) and os.path.getsize(own) > self.MAX_OWN:
                self.compact(own)
                return got
            while True:
                ch, last, more = self.db.changes_since(pushed, skip_via="folder")
                if ch:
                    with open(own, "a", encoding="utf-8", newline="\n") as f:
                        f.write("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in ch))
                pushed = last
                self.db.set_meta("fs_pushed", pushed)
                if not more:
                    break
        except OSError:
            pass
        return got

    def compact(self, own):
        tmp = own + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            seq = 0
            while True:
                ch, last, more = self.db.changes_since(seq, skip_via="folder")
                f.write("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in ch))
                seq = last
                if not more:
                    break
        os.replace(tmp, own)
        self.db.set_meta("fs_pushed", self.db.seq())


# ---------------------------------------------------------------- synchronizacja przez serwer (lg_relay.py) i Wi-Fi
def sync_round(db, post, via):
    """Wysyła zmiany i odbiera cudze przez funkcję post(dict) → dict (serwer pośredniczący albo program w Wi-Fi).
    Kursory w meta: <via>:out – do którego numeru wysłano, <via>:in – kursor drugiej strony (co już odebrano).
    Zmian, które przyszły tą samą drogą, nie odsyła."""
    got = set()
    out = int(db.meta(via + ":out") or 0)
    inn = int(db.meta(via + ":in") or 0)
    for _ in range(10000):
        ch, last, more_out = db.changes_since(out, skip_via=via)
        r = post({"dev": db.dev, "after": inn, "changes": ch})
        out = last
        db.set_meta(via + ":out", out)
        got |= db.apply(r.get("changes") or [], via)
        inn = int(r.get("cursor", inn))
        db.set_meta(via + ":in", inn)
        if not more_out and not r.get("more"):
            break
    return got


def serve_sync(db, req, via_prefix="lan", limit=BATCH):
    """Druga strona sync_round – w programie (telefon w Wi-Fi) i podobnie w lg_relay.py.
    Przyjmuje {"dev", "after", "changes"}, zwraca {"cursor", "changes", "more"}."""
    dev = str(req.get("dev") or "?")[:64]
    via = f"{via_prefix}:{dev}"
    ch = req.get("changes") or []
    got = db.apply(ch if isinstance(ch, list) else [], via)
    try:
        after = int(req.get("after") or 0)
    except (TypeError, ValueError):
        after = 0
    out, last, more = db.changes_since(after, limit, skip_via=via)
    return {"cursor": last, "changes": out, "more": more, "v": 1}, got
