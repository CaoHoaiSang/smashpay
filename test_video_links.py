"""Links that must lead somewhere (24/12/2026): ready TikTok searches per kind of machine, the
racket comparison in one tap, "Xem ảnh thật" where the app has no photo of its own."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-links-")

import recycle

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
ADVISOR = (ROOT / "static" / "advisor.js").read_text(encoding="utf-8")
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 Version/18.5 Mobile/15E148 Safari/604.1"
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/143.0 Mobile Safari/537.36"
DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0 Safari/537.36"


def js_function(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n}\n", start) + 3]


@unittest.skipUnless(shutil.which("node"), "needs node")
class TikTokLinkTest(unittest.TestCase):
    def link(self, agent: str, words: str) -> str:
        code = (
            f"Object.defineProperty(globalThis, 'navigator', {{ value: {{ userAgent: {agent!r} }}, configurable: true }});"
            + js_function(APP, "tiktokSearchUrl")
            + f"process.stdout.write(tiktokSearchUrl({words!r}));"
        )
        return subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout

    def test_a_phone_gets_the_form_that_lists_videos(self):
        for agent in (PHONE, ANDROID):
            self.assertEqual(self.link(agent, "bước chân cầu lông"), "https://www.tiktok.com/discover/b%C6%B0%E1%BB%9Bc-ch%C3%A2n-c%E1%BA%A7u-l%C3%B4ng")
            self.assertEqual(self.link(agent, " DIY & craft? "), "https://www.tiktok.com/discover/diy-craft")

    def test_a_computer_gets_the_video_tab(self):
        self.assertEqual(self.link(DESKTOP, "a b"), "https://www.tiktok.com/search/video?q=a%20b")


class LinkFormTest(unittest.TestCase):
    def test_the_form_that_shows_an_empty_box_is_gone(self):
        for name in ("static/app.js", "static/advisor.js", "training.py", "recycle.py"):
            self.assertNotIn("tiktok.com/search?q=", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_youtube_carries_the_main_buttons(self):
        links = js_function(APP, "coachDrillLinksHtml")
        self.assertIn("Tìm sẵn trên YouTube", links)
        self.assertIn("s.youtube || youtubeSearchUrl(s.query)", links)
        self.assertNotIn("tìm sẵn trên TikTok", APP + ADVISOR)

    def test_an_idea_may_have_its_own_words_for_youtube(self):
        by_id = {i["id"]: i for i in recycle.ideas(date(2026, 12, 24))}
        frame = by_id["frame"]["searches"][0]
        self.assertIn("display%20frame", frame["youtube"])
        self.assertNotIn("display%20frame", frame["tiktok"])
        self.assertEqual(frame["query"], "đóng khung vợt cầu lông treo tường")
        self.assertEqual(by_id["give"]["searches"], [])


class AdvisorButtonsTest(unittest.TestCase):
    def test_compare_asks_which_racket_right_there(self):
        self.assertIn("So với cây nào?", ADVISOR)
        self.assertIn("data-adv-with", ADVISOR)
        # The old way (one chosen, a hint hidden behind the tab bar) does not come back.
        self.assertNotIn("Đang so sánh", ADVISOR)
        self.assertNotIn("adv-compare-hint", ADVISOR)

    def test_no_photo_means_a_way_to_see_one(self):
        self.assertIn("Xem ảnh thật", ADVISOR)
        self.assertTrue(re.search(r"google\.com/search\?tbm=isch", ADVISOR))


class StartupTablesTest(unittest.TestCase):
    """Two phones opening right after an update used to add the same column twice (a 500)."""

    def test_late_tables_exist_before_the_first_request(self):
        from fastapi.testclient import TestClient

        from api import routes_stories
        from database import db_cursor
        from main import app

        with TestClient(app):
            self.assertTrue(routes_stories._tables_ready[0])
            with db_cursor() as cur:
                for table, column in (("group_stories", "kept_at"), ("advisor_tiktok_links", "misses"), ("advisor_tiktok_candidates", "decided_at")):
                    cur.execute(f"PRAGMA table_info({table})")
                    self.assertIn(column, {r["name"] for r in cur.fetchall()}, table)


if __name__ == "__main__":
    unittest.main()
