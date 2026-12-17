"""Testy bazy i synchronizacji (python -m unittest discover -s tests). Wszystko w folderze tymczasowym."""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "serwer"))
import lgdb  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dbs = []

    def tearDown(self):
        for d in self.dbs:
            d.close()
        self.tmp.cleanup()

    def db(self, name):
        d = lgdb.Db(os.path.join(self.tmp.name, name + ".db"), name)
        self.dbs.append(d)
        return d


class DbTest(Base):
    def test_put_get_extra_and_noop(self):
        a = self.db("A")
        a.put("links", "https://x/1", {"url": "https://x/1", "title": "T", "date": "2026-01-01", "foo": [1, 2]})
        s = a.seq()
        a.put("links", "https://x/1", {"url": "https://x/1", "title": "T", "date": "2026-01-01", "foo": [1, 2]})
        self.assertEqual(a.seq(), s, "bez zmian treści – bez nowej zmiany")
        r = a.get("links", "https://x/1")
        self.assertEqual((r["title"], r["foo"], r["_id"]), ("T", [1, 2], "https://x/1"))

    def test_delete_and_rows(self):
        a = self.db("A")
        a.put_many("archive", [("youtube a", {}), ("youtube b", {})])
        a.delete("archive", ["youtube a", "nie-ma"])
        self.assertEqual(a.ids("archive"), {"youtube b"})

    def test_lww_conflict(self):
        a, b = self.db("A"), self.db("B")
        a.put("links", "u", {"url": "u", "title": "z A"})
        time.sleep(0.01)
        b.put("links", "u", {"url": "u", "title": "z B"})          # nowsza
        ca, _, _ = a.changes_since(0)
        cb, _, _ = b.changes_since(0)
        a.apply(cb)
        b.apply(ca)
        self.assertEqual(a.get("links", "u")["title"], "z B")
        self.assertEqual(b.get("links", "u")["title"], "z B")

    def test_delete_wins_if_newer(self):
        a, b = self.db("A"), self.db("B")
        a.put("links", "u", {"url": "u"})
        b.apply(a.changes_since(0)[0])
        time.sleep(0.01)
        b.delete("links", ["u"])
        a.apply(b.changes_since(0)[0])
        self.assertIsNone(a.get("links", "u"))

    def test_batches(self):
        a = self.db("A")
        a.put_many("links", [(f"u{i}", {"url": f"u{i}"}) for i in range(2500)])
        seen, seq = [], 0
        while True:
            ch, seq, more = a.changes_since(seq, limit=1000)
            seen += ch
            if not more:
                break
        self.assertEqual(len({c["id"] for c in seen}), 2500)

    def test_big_watch_record_syncs(self):
        """Obserwowany kanał z długą listą znanych filmów (ok. 200 KB) też przechodzi."""
        a, b = self.db("A"), self.db("B")
        a.put("watch", "https://ch", {"kind": "audio", "known": [f"id{i:08d}" for i in range(15000)]})
        b.apply(json.loads(json.dumps(a.changes_since(0)[0])))
        self.assertEqual(len(b.get("watch", "https://ch")["known"]), 15000)

    def test_bad_changes_ignored(self):
        a = self.db("A")
        got = a.apply([{"t": "evil; DROP", "id": "x", "m": 1, "d": "z"}, {"t": "links"}, "zle",
                       {"t": "links", "id": "u", "m": "nie", "d": "z"},
                       {"t": "links", "id": "ok", "m": 5, "d": "z", "v": {"url": "ok"}}])
        self.assertEqual(got, {"links"})
        self.assertEqual(a.ids("links"), {"ok"})


class SyncTest(Base):
    def test_lan_round_both_ways_no_echo(self):
        pc, phone = self.db("PC"), self.db("PHONE")
        pc.put_many("links", [(f"p{i}", {"url": f"p{i}"}) for i in range(1500)])
        phone.put("links", "t1", {"url": "t1", "title": "z telefonu"})

        def post(req):
            req = json.loads(json.dumps(req))       # jak przez sieć
            r, _ = lgdb.serve_sync(pc, req)
            return json.loads(json.dumps(r))
        lgdb.sync_round(phone, post, "lan")
        self.assertEqual(len(phone.ids("links")), 1501)
        self.assertEqual(pc.get("links", "t1")["title"], "z telefonu")
        # druga runda – nic nowego w żadną stronę
        before = (pc.seq(), phone.seq())
        sent = []
        lgdb.sync_round(phone, lambda r: (sent.append(len(r["changes"])), post(r))[1], "lan")
        self.assertEqual((pc.seq(), phone.seq()), before)
        self.assertEqual(sum(sent), 0, "telefon nie odsyła tego, co dostał z programu")

    def test_relay_like_three_devices(self):
        """Serwer pośredniczący jako zwykła baza: PC1 → serwer → PC2, usunięcie wraca do PC1."""
        srv, pc1, pc2 = self.db("SRV"), self.db("PC1"), self.db("PC2")

        def post(req):
            return json.loads(json.dumps(lgdb.serve_sync(srv, json.loads(json.dumps(req)), "relay")[0]))
        pc1.put("history", "h1", {"title": "A", "url": "u"})
        lgdb.sync_round(pc1, post, "relay")
        lgdb.sync_round(pc2, post, "relay")
        self.assertEqual(pc2.get("history", "h1")["title"], "A")
        time.sleep(0.01)
        pc2.delete("history", ["h1"])
        lgdb.sync_round(pc2, post, "relay")
        lgdb.sync_round(pc1, post, "relay")
        self.assertIsNone(pc1.get("history", "h1"))

    def test_folder_sync(self):
        shared = os.path.join(self.tmp.name, "OneDrive")
        a, b = self.db("A"), self.db("B")
        fa, fb = lgdb.FolderSync(a, shared), lgdb.FolderSync(b, shared)
        a.put("links", "u1", {"url": "u1"})
        fa.run()
        self.assertEqual(fb.run(), {"links"})
        b.put("watch", "ch", {"kind": "audio", "known": ["x"]})
        fb.run()
        fa.run()
        self.assertEqual(a.get("watch", "ch")["known"], ["x"])
        self.assertEqual(sorted(os.listdir(os.path.join(shared, "sync"))), ["A.jsonl", "B.jsonl"])
        # zmiana przyniesiona z folderu nie wraca do własnego pliku
        with open(os.path.join(shared, "sync", "A.jsonl"), encoding="utf-8") as f:
            self.assertNotIn('"ch"', f.read())
        # skrócenie pliku przez autora – czytelnik czyta od nowa
        fb.compact(os.path.join(shared, "sync", "B.jsonl"))
        self.assertEqual(fa.run(), set())

    def test_forward_phone_change_to_folder(self):
        shared = os.path.join(self.tmp.name, "share")
        pc, pc2, phone = self.db("PC"), self.db("PC2"), self.db("PHONE")
        phone.put("archive", "youtube z", {})
        lgdb.sync_round(phone, lambda r: lgdb.serve_sync(pc, r)[0], "lan")
        lgdb.FolderSync(pc, shared).run()
        lgdb.FolderSync(pc2, shared).run()
        self.assertEqual(pc2.ids("archive"), {"youtube z"})


class MigrationTest(Base):
    def test_import_legacy(self):
        d = os.path.join(self.tmp.name, "dane")
        os.makedirs(d)
        with open(os.path.join(d, "linki.json"), "w", encoding="utf-8") as f:
            json.dump([{"url": "https://a", "title": "Ą", "type": "video", "date": "2026"}, {"bez": "url"}], f)
        with open(os.path.join(d, "historia.json"), "w", encoding="utf-8") as f:
            json.dump([{"title": "x", "url": "https://a", "path": "C:/x.mp3", "kind": "audio", "date": "d"}], f)
        with open(os.path.join(d, "pobrane.txt"), "w", encoding="utf-8") as f:
            f.write("youtube a\n\nyoutube b\nyoutube a\n")
        with open(os.path.join(d, "obserwowane.json"), "w", encoding="utf-8") as f:
            json.dump({"https://ch": {"kind": "audio", "known": None, "last": 0}}, f)
        a = self.db("A")
        done = lgdb.import_legacy(a, d)
        self.assertEqual(done, {"linki.json": 1, "historia.json": 1, "pobrane.txt": 2, "obserwowane.json": 1})
        self.assertEqual(a.get("links", "https://a")["title"], "Ą")
        self.assertTrue(os.path.exists(os.path.join(d, "linki.json.bak")))
        self.assertFalse(os.path.exists(os.path.join(d, "linki.json")))
        self.assertIsNone(a.get("watch", "https://ch")["known"])


if __name__ == "__main__":
    unittest.main()
