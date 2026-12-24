"""Links that must lead somewhere (25/12/2026): chosen TikTok videos first, the
racket comparison in one tap, "Xem ảnh thật" where the app has no photo of its own."""

import json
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
import training

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
ADVISOR = (ROOT / "static" / "advisor.js").read_text(encoding="utf-8")
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 Version/18.5 Mobile/15E148 Safari/604.1"
DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0 Safari/537.36"
ONE_VIDEO = re.compile(r"https://www\.tiktok\.com/@[\w.]+/video/\d{19}")


def js_function(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n}\n", start) + 3]


@unittest.skipUnless(shutil.which("node"), "needs node")
class VideoButtonsTest(unittest.TestCase):
    def html(self, agent: str, drill: dict) -> str:
        code = (
            f"Object.defineProperty(globalThis, 'navigator', {{ value: {{ userAgent: {json.dumps(agent)} }}, configurable: true }});"
            "const escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/\"/g, '&quot;').replace(/</g, '&lt;');"
            + js_function(APP, "coachDrillLinksHtml")
            + f"process.stdout.write(coachDrillLinksHtml({json.dumps(drill, ensure_ascii=False)}));"
        )
        return subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout

    def drill(self, **more) -> dict:
        return {**training.catalog()[0]["drills"][0], **more}

    def test_tiktok_comes_first_one_real_video_per_button(self):
        for agent in (PHONE, DESKTOP):
            links = re.findall(r'href="([^"]+)"', self.html(agent, self.drill()))
            self.assertTrue(all(ONE_VIDEO.fullmatch(u) for u in links[:3]), links[:3])

    def test_more_is_searched_where_searching_works(self):
        phone, desktop = self.html(PHONE, self.drill()), self.html(DESKTOP, self.drill())
        self.assertIn("Tìm thêm trên YouTube", phone)
        self.assertNotIn("tiktok.com/search", phone)
        self.assertIn("Tìm thêm trên TikTok", desktop)
        self.assertIn("tiktok.com/search/video?q=", desktop)

    def test_the_owners_pin_is_the_main_button(self):
        page = self.html(PHONE, self.drill(tiktok_chosen=True, tiktok="https://vt.tiktok.com/ZSpin/"))
        self.assertIn("vt.tiktok.com/ZSpin", re.search(r'class="btn btn-xs coach-tiktok" href="([^"]+)"', page).group(1))


class ChosenVideosTest(unittest.TestCase):
    def test_every_drill_and_idea_has_three(self):
        wanted = [d["id"] for f in training.FOCUS for d in f["drills"]] + [i["id"] for i in recycle.IDEAS if i["searches"]]
        self.assertEqual(sorted(training.TIKTOK_VIDEOS), sorted(wanted))
        numbers = []
        for item in wanted:
            videos = training.videos_for(item)
            self.assertEqual(len(videos), 3, item)
            for v in videos:
                self.assertTrue(ONE_VIDEO.fullmatch(v["url"]), v)
                self.assertLessEqual(len(v["label"]), 28, v)
                numbers.append(v["url"])
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_the_pages_get_them(self):
        self.assertEqual(len(training.catalog()[0]["drills"][0]["videos"]), 3)
        ideas = {i["id"]: i for i in recycle.ideas(date(2026, 12, 24))}
        self.assertEqual(len(ideas["tree"]["videos"]), 3)
        self.assertEqual(ideas["give"]["videos"], [])

    def test_pain_tips_open_one_video_each(self):
        self.assertEqual(len(re.findall(r'bodyVideo\("[\w.]+/video/\d{19}"\)', APP)), 11)


class LinkFormTest(unittest.TestCase):
    def test_the_form_that_shows_an_empty_box_is_gone(self):
        for name in ("static/app.js", "static/advisor.js", "training.py", "recycle.py"):
            self.assertNotIn("tiktok.com/search?q=", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_an_idea_may_have_its_own_words_for_youtube(self):
        frame = {i["id"]: i for i in recycle.ideas(date(2026, 12, 24))}["frame"]["searches"][0]
        self.assertIn("display%20frame", frame["youtube"])
        self.assertNotIn("display%20frame", frame["tiktok"])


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
