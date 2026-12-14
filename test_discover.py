"""Khám phá → Bản tin: news.json lines, dated in Vietnam time, internal actions only."""

import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="smashpay-test-"))

from fastapi.testclient import TestClient  # noqa: E402

import notices  # noqa: E402
from api import routes_discover  # noqa: E402
from main import app  # noqa: E402


def row(**kw):
    base = {"id": "x", "date": "2026-12-13", "kind": "feature", "title": "Tin", "body": "Nội dung"}
    base.update(kw)
    return base


class NewsTests(unittest.TestCase):
    def test_repo_file_parses_and_every_line_is_valid(self):
        rows = routes_discover.load_news()
        self.assertTrue(rows, "news.json should have at least one line")
        shown = routes_discover.news_for("2099-12-31")
        self.assertEqual(len(shown), min(len(rows), routes_discover.MAX_ITEMS), "a line in news.json is malformed")
        ids = [r["id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)), "news ids must be unique")
        for r in rows:
            if r.get("cta"):
                self.assertIsNotNone(routes_discover._clean_cta(r["cta"]), r["id"])

    def test_future_lines_wait_for_their_date(self):
        rows = [row(id="a", date="2026-12-13"), row(id="b", date="2026-12-20")]
        self.assertEqual([r["id"] for r in routes_discover.news_for("2026-12-19", rows)], ["a"])
        self.assertEqual([r["id"] for r in routes_discover.news_for("2026-12-20", rows)], ["b", "a"])

    def test_malformed_lines_and_outside_links_are_dropped(self):
        rows = [
            row(id="bad-date", date="13/12/2026"),
            row(id="bad-kind", kind="ad"),
            row(id="no-title", title=" "),
            "not a dict",
            row(id="link", cta={"label": "Mua", "action": "url", "arg": "https://example.com"}),
            row(id="ok", cta={"label": "Đọc luật", "action": "advisor", "arg": "rules"}),
        ]
        out = {r["id"]: r for r in routes_discover.news_for("2026-12-31", rows)}
        self.assertEqual(set(out), {"link", "ok"})
        self.assertIsNone(out["link"]["cta"], "outside links never reach a news card")
        self.assertEqual(out["ok"]["cta"], {"label": "Đọc luật", "action": "advisor", "arg": "rules"})

    def test_endpoint_uses_vietnam_date_and_needs_no_group(self):
        original_today = notices.vn_today
        original_file = routes_discover.NEWS_FILE
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "news.json"
            path.write_text(
                json.dumps({"items": [row(id="today", date="2027-01-01"), row(id="tomorrow", date="2027-01-02")]}),
                encoding="utf-8",
            )
            try:
                notices.vn_today = lambda: dt.date(2027, 1, 1)
                routes_discover.NEWS_FILE = path
                res = TestClient(app).get("/api/news")
            finally:
                notices.vn_today = original_today
                routes_discover.NEWS_FILE = original_file
        self.assertEqual(res.status_code, 200)
        self.assertEqual([r["id"] for r in res.json()["items"]], ["today"])


if __name__ == "__main__":
    unittest.main()
