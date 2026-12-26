import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from radar import sources, store
from radar.extract import canonical, deadline, extract


class Parsing(unittest.TestCase):
    def test_multilingual(self):
        for text, cat, who in [
            ("Crédits cloud pour étudiants", "AI credits", "Students"),
            ("Hackatón para investigadores", "Hackathons", "Researchers"),
            ("免费GPU 学生", "GPU offers", "Students"),
            ("منحة للطلاب", "Business", "Students"),
            ("Free course for nonprofits", "Dev resources", "Nonprofits"),
            ("Código abierto para startups", "Open source", "Startups"),
        ]:
            row = extract(text, "https://example.org")
            self.assertEqual(row["category"], cat)
            self.assertIn(who, row["audience"])

    def test_deadlines(self):
        for text in ("Fecha límite 23/04/2027", "Date limite : 2027-04-23", "Apply by April 23, 2027"):
            self.assertEqual(deadline(text), "2027-04-23")
        for text in ("Published 2027-04-23", "Deadline 02/03/2027", "截止 2027-02-30"):
            self.assertIsNone(deadline(text))

    def test_url_validation(self):
        self.assertEqual(canonical("https://EXAMPLE.org:443/a/?b=2&utm_medium=z&a=1#info"),
                         "https://example.org/a?a=1&b=2")
        for url in ("javascript:alert(1)", "file:///foo", "https://a@github.com/x", "https://["):
            self.assertIsNone(canonical(url))

    @patch("radar.sources.fetch")
    def test_feed_boundaries(self, fetch):
        fetch.return_value = b"<rss><channel><item><title>Free API</title><link>https://github.blog.fake/x</link></item></channel></rss>"
        self.assertFalse(list(sources.feed("https://github.blog/feed/")))
        fetch.return_value = b"<!DOCTYPE rss><rss/>"
        with self.assertRaises(ValueError):
            list(sources.feed("https://github.blog/feed/"))

    @patch("radar.sources.fetch")
    def test_repository_proof(self, fetch):
        row = dict(full_name="test/project", html_url="https://github.com/test/project", license=dict(spdx_id="MIT"))
        fetch.return_value = json.dumps({"items": [row, dict(row, archived=True), dict(row, license=None)]})
        items = list(sources.repos("https://api.github.com"))
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["proof"])


class Database(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        p = patch.object(store, "DB", Path(folder.name) / "test.sqlite")
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(store, "now", return_value="2026-12-26T12:00:00+00:00")
        p.start()
        self.addCleanup(p.stop)
        store.init()

    def test_merge(self):
        original = store.state()["items"][0]
        store.edit(dict(id=original["id"], field="saved", value=True))
        fake = extract("Fake hackathon", original["url"]+"?utm_campaign=X", provider="HN", checked="2026-12-26")
        with patch.dict(store.SOURCES, {"community": (lambda: [fake], "")}):
            store.collect("community")
            store.init()
            result = store.state()["items"]
        self.assertEqual(len(result), 8)
        self.assertEqual(len(result[0]["sources"]), 2)
        self.assertEqual(result[0]["title"], original["title"])
        self.assertTrue(result[0]["saved"])

    def test_failed_refresh_preserves_data(self):
        with patch.dict(store.SOURCES, {"Provider directory": (lambda: 1/0, "")}):
            store.collect("Provider directory")
        self.assertEqual(len(store.state()["items"]), 8)
        self.assertTrue(store.state()["sources"][0]["error"])

    def test_stale_expired_and_ineligible(self):
        row = store.state()["items"][0]
        self.assertEqual(row["score"], 88)
        store.rank(row, date(2027, 2, 1))
        self.assertFalse(row["verified"])
        self.assertEqual(row["score"], 0)
        store.edit(dict(id=row["id"], field="fit", value="Ineligible"))
        self.assertEqual(store.state()["items"][-1]["score"], 0)

    def test_edit_rejects_invalid(self):
        for field, value in (("saved", "1"), ("score", 10), ("personal", "bad"), ("fit", "any")):
            with self.assertRaises(ValueError):
                store.edit(dict(id=1, field=field, value=value))

    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""})
    @patch("radar.store.fetch")
    def test_disabled(self, fetch):
        store.notify()
        fetch.assert_not_called()

    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "test", "TELEGRAM_CHAT_ID": "test"})
    @patch("radar.store.fetch")
    def test_alert_retry_and_dedup(self, fetch):
        fetch.side_effect = [OSError(), b'{"ok":true}', b'{"ok":true}', b'{"ok":true}']
        store.notify()
        self.assertEqual(store.alert_status, "Delivery failed")
        store.notify()
        store.notify()
        store.notify()
        self.assertEqual(fetch.call_count, 3)
        store.edit(dict(id=1, field="saved", value=True))
        store.edit(dict(id=1, field="personal", value="2026-12-29"))
        store.notify()
        store.notify()
        self.assertEqual(fetch.call_count, 4)
        self.assertIn(b"due+2026-12-29", fetch.call_args.args[1])
