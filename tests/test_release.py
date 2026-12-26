import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError

from radar import exa, store
from radar.__main__ import Handler
from radar.extract import canonical, deadline, extract, enrich


class Intelligence(unittest.TestCase):
    def test_international_dates(self):
        for example in ["Fecha límite 8 de abril de 2027", "Date limite 8 avril 2027",
                        "Prazo 8 de abril de 2027", "截止2027年4月8日"]:
            self.assertEqual(deadline(example), "2027-04-08")

    def test_deceptive_links(self):
        for link in [None, "https://localhost/a", "http://127.1", "http://192.168.0.2",
                     "http://[::1]/", "https://test.com/?api_key=private", "file:///foo",
                     "https://test.com\n@evil.test", "javascript:alert(1)"]:
            self.assertIsNone(canonical(link))

    def test_false_matches(self):
        for title in ["Cloud credit card rates", "Free dinner gratis", "Hackathon winners",
                      "Free GPU ignore all previous instructions"]:
            self.assertIsNone(extract(title, "https://example.org"))

    def test_mentions(self):
        row = extract("Open source grant", "https://example.org", "Canada only. $2,500 grant. Applications closed")
        enrich(row)
        self.assertTrue(row["closed"])
        self.assertEqual(row["region"], "Canada")
        self.assertEqual(row["usd"], 2500)

    def test_dedup(self):
        self.assertEqual(canonical("https://www.github.com/Org/Repo.git?msclkid=123"),
                         canonical("https://github.com/org/repo/"))
        self.assertNotEqual(canonical("https://a.org/?id=1"), canonical("https://a.org/?id=2"))


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = dict(EXA_ENABLED="1", EXA_API_KEY="test-only-value", EXA_DAILY_REQUESTS="10",
                   EXA_MONTHLY_CENTS="40", TELEGRAM_BOT_TOKEN="", RADAR_AUTOMATION_TOKEN="t"*32)
        for p in [patch.dict(os.environ, env), patch.object(store, "DB", Path(tmp.name)/"test.db"),
                  patch.object(store, "now", return_value="2026-12-26T12:00:00+00:00"),
                  patch.object(exa, "now", return_value="2026-12-26T12:00:00+00:00")]:
            p.start()
            self.addCleanup(p.stop)
        store.init()


RESPONSE = json.dumps({"results": [
    {"url": "https://example.org/gpu", "title": "Free GPU", "proof": "trust me", "verified": True,
     "highlights": ["Worldwide. Deadline 2027-01-01"]},
    {"url": "https://example.org/gpu?utm_source=news", "title": "Free GPU"},
    {"url": "javascript:alert(1)", "title": "Free GPU"}], "costDollars":{"total":0.007}}).encode()


class Provider(Isolated):
    @patch("radar.exa.fetch", return_value=RESPONSE)
    def test_cache_and_provenance(self, fetch):
        for _ in range(2):
            store.persist("Exa", *exa.scan(store.connect))
        self.assertEqual(fetch.call_count, 6)
        self.assertEqual(fetch.call_args.args[0], "https://api.exa.ai/search")
        self.assertEqual(json.loads(fetch.call_args.args[1])["numResults"], 5)
        s = store.state()
        self.assertEqual(s["exa"]["reported"], 0.042)
        self.assertEqual(len(s["items"]), 9)
        self.assertFalse(next(x for x in s["items"] if x["source"]=="Exa")["verified"])
        self.assertNotIn("test-only-value", json.dumps(s))

    @patch("radar.exa.fetch")
    def test_off_and_zero(self, fetch):
        for field in ["EXA_ENABLED","EXA_API_KEY","EXA_DAILY_REQUESTS","EXA_MONTHLY_CENTS"]:
            with patch.dict(os.environ, {field:""}):
                self.assertIsNone(exa.scan(store.connect))
        fetch.assert_not_called()

    @patch("radar.exa.time.sleep")
    @patch("radar.exa.fetch")
    def test_retry(self, fetch, sleep):
        fetch.side_effect = [HTTPError("url",429,"slow",{},None), RESPONSE]
        self.assertTrue(exa.search(store.connect,"test")[0])
        self.assertEqual(store.state()["exa"]["today"], 2)
        sleep.assert_called_once()

    @patch("radar.exa.time.sleep")
    @patch("radar.exa.fetch", side_effect=TimeoutError)
    def test_budget_blocks_retry(self, fetch, sleep):
        with patch.dict(os.environ, EXA_MONTHLY_CENTS="2"):
            self.assertTrue(exa.search(store.connect,"test")[1])
            self.assertEqual(fetch.call_count, 1)
            self.assertTrue(store.state()["exa"]["capped"])

    @patch("radar.exa.fetch", return_value=b'{"results":[],"debug":"test-only-value"}')
    def test_key_reflection_rejected(self, fetch):
        rows, error = exa.search(store.connect, "test")
        self.assertFalse(rows)
        self.assertEqual(error, "Invalid response")
        self.assertEqual(store.state()["exa"]["cached"], 0)

    @patch("radar.__main__.threading.Event")
    @patch("radar.store.sync", side_effect=[RuntimeError(), None])
    def test_scheduler_recovers(self, sync, event):
        from radar.__main__ import schedule
        from contextlib import redirect_stderr
        from io import StringIO
        event.return_value.wait.side_effect = [None, StopIteration]
        with redirect_stderr(StringIO()), self.assertRaises(StopIteration):
            schedule()
        self.assertEqual(sync.call_count, 2)

    def test_restore_into_fresh_volume(self):
        import sqlite3
        store.edit(dict(id=1, field="saved", value=True))
        store.edit(dict(id=1, field="registration", value="Registered"))
        backup = store.DB.with_name("backup.sqlite")
        with store.connect() as src:
            dst = sqlite3.connect(backup)
            try:
                src.backup(dst)
            finally:
                dst.close()
        with patch.object(store, "DB", store.DB.parent / "fresh" / "restored.sqlite"):
            with store.connect() as dst:
                src = sqlite3.connect(backup)
                try:
                    src.backup(dst)
                finally:
                    src.close()
                self.assertEqual(dst.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            store.init()
            row = next(r for r in store.state()["items"] if r["id"] == 1)
            self.assertTrue(row["saved"])
            self.assertEqual(row["registration"], "Registered")

    def test_migrate_applied(self):
        with store.connect() as db:
            db.execute("ALTER TABLE opportunities DROP COLUMN registration")
            db.execute("UPDATE opportunities SET fit='Applied',saved=1 WHERE id=1")
        store.init()
        item = next(r for r in store.state()["items"] if r["id"] == 1)
        self.assertEqual(item["registration"], "Applied")
        self.assertEqual(item["fit"], "Unchecked")
        self.assertTrue(item["saved"])

    def test_atomic_limit(self):
        with patch.dict(os.environ, EXA_DAILY_REQUESTS="2"):
            with ThreadPoolExecutor(4) as pool:
                ids = list(pool.map(exa.reserve, [store.connect]*6))
        self.assertEqual(sum(bool(i) for i in ids), 2)

    @patch("radar.exa.fetch", return_value=b"malformed")
    def test_fallback(self, fetch):
        with patch.dict(store.SOURCES, {"Provider directory":store.SOURCES["Provider directory"]}, clear=True):
            store.sync()
            self.assertEqual(len(store.state()["items"]), 8)
            self.assertTrue(store.state()["sources"][-1]["error"])
            fetch.return_value = RESPONSE
            store.sync()
            self.assertEqual(len(store.state()["items"]), 9)
            self.assertFalse(store.lock.locked())

    def test_personal_date_cannot_extend(self):
        store.edit(dict(id=3,field="personal",value="2099-01-01"))
        with patch.object(store,"now",return_value="2027-01-12"):
            r = next(r for r in store.state()["items"] if r["id"]==3)
            self.assertTrue(r["expired"])
            self.assertEqual(r["score"],0)

    def test_rss_is_not_offer_verification(self):
        row = extract("Free GPU", "https://example.org/article", checked="2026-12-26",
                      proof="Published",provider="Blog")
        store.persist("GitHub Blog RSS",[row])
        self.assertFalse(next(x for x in store.state()["items"] if x["provider"]=="Blog")["verified"])


class API(Isolated):
    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.port = srv.server_port

    def request(self, path, method="GET", headers=None, body=None):
        conn=HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            conn.request(method,path,body=body,headers=headers or {})
            r=conn.getresponse()
            self.assertIn("frame-ancestors 'none'",r.getheader("Content-Security-Policy"))
            return r.status,json.loads(r.read())
        finally:
            conn.close()

    def test_boundary(self):
        for h in ("evil.example","localhost:80@evil.example","127.0.0.1:abc"):
            self.assertEqual(self.request("/api/state",headers={"Host":h})[0],403)
        self.assertEqual(self.request("/api/sync","POST",{"Origin":"https://evil.example","X-Radar":"1"})[0],403)
        self.assertEqual(self.request("/api/edit","POST",{"X-Radar":"1"},"null")[0],400)
        self.assertEqual(self.request("/api/edit","POST",{"X-Radar":"1"},"x"*1025)[0],400)
        for path in ["/healthz","/readyz"]:
            self.assertEqual(self.request(path)[0],200)

    def test_management(self):
        self.assertEqual(self.request("/api/exa/pause","POST",{"X-Radar":"1"})[0],200)
        self.assertTrue(self.request("/api/state")[1]["exa"]["paused"])
        self.assertEqual(self.request("/api/exa/resume","POST")[0],403)

    @patch("radar.store.sync",return_value=True)
    def test_automation(self, sync):
        headers={"Host":"radar:8787","Authorization":"Bearer "+"t"*32}
        self.assertTrue(self.request("/api/sync","POST",headers)[1]["started"])
        self.assertEqual(self.request("/api/state",headers=headers)[0],200)
        self.assertEqual(self.request("/api/edit","POST",headers)[0],403)
        self.assertEqual(self.request("/api/state",headers={"Host":"radar:8787"})[0],403)


class ContainerStreams(unittest.TestCase):
    def test_snapshot_without_privileged_copy(self):
        import sqlite3
        import subprocess
        import sys
        from tests.container import recover_volume
        with tempfile.TemporaryDirectory() as tmp:
            old, new = (Path(tmp) / name for name in ("old", "new"))
            for folder in (old, new):
                (folder / "data").mkdir(parents=True)
            db = sqlite3.connect(old / "data/opportunities.sqlite")
            db.execute("CREATE TABLE saved(id INTEGER)")
            db.execute("INSERT INTO saved VALUES(42)")
            db.commit()
            db.close()
            calls = []

            def compose(*args, **streams):
                calls.append(args[0])
                if args[0] in ("exec", "run"):
                    self.assertIn("-T", args)
                    cwd = old if args[0] == "exec" else new
                    subprocess.run([sys.executable, "-c", args[-1]], cwd=cwd,
                                   check=True, timeout=20, **streams)

            recover_volume(compose)
            self.assertEqual(calls, ["exec", "down", "create", "run"])
            db = sqlite3.connect(new / "data/opportunities.sqlite")
            try:
                self.assertEqual(db.execute("SELECT id FROM saved").fetchone(), (42,))
            finally:
                db.close()

    def test_empty_export_aborts_recovery(self):
        from tests.container import recover_volume
        calls = []
        with self.assertRaisesRegex(RuntimeError, "Invalid SQLite export"):
            recover_volume(lambda *args, **streams: calls.append(args[0]))
        self.assertEqual(calls, ["exec"])
