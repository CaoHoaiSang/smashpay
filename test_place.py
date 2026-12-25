"""25/12/2026: a phone short of memory throws the page away; the app opens again at the same place."""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import monetization

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
ADVISOR = (ROOT / "static" / "advisor.js").read_text(encoding="utf-8")
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/143.0"


def js_function(name: str) -> str:
    start = APP.index(f"function {name}(")
    return APP[start : APP.index("\n}\n", start) + 3]


@unittest.skipUnless(shutil.which("node"), "needs node")
class TakePlaceTest(unittest.TestCase):
    def take(self, place, url="/", agent=IPHONE, kind="navigate", tried=0):
        """place: minutes ago + fields. Answers (the tab to come back to or None, what was counted)."""
        path, _, query = url.partition("?")
        path, _, anchor = path.partition("#")
        code = f"""
          const PLACE_KEY = "smashpay.place", PLACE_TRY_KEY = "smashpay.placeTry", PLACE_MINUTES = 20;
          const store = {{}}; const counted = [];
          globalThis.localStorage = {{ getItem: (k) => store[k] ?? null, setItem: (k, v) => (store[k] = String(v)), removeItem: (k) => delete store[k] }};
          globalThis.window = {{ location: {{ pathname: {json.dumps(path)}, search: {json.dumps("?" + query if query else "")}, hash: {json.dumps("#" + anchor if anchor else "")} }}, performance: {{ getEntriesByType: () => [{{ type: {json.dumps(kind)} }}] }} }};
          Object.defineProperty(globalThis, "navigator", {{ value: {{ userAgent: {json.dumps(agent)} }}, configurable: true }});
          const trackMonetizationEvent = (a, b) => counted.push(a + ":" + b);
          const p = {json.dumps(place)};
          if (p) store[PLACE_KEY] = JSON.stringify({{ here: "/", tab: "discover", ...p, at: Date.now() - (p.ago || 0) * 60000 }});
          if ({tried}) store[PLACE_TRY_KEY] = String(Date.now() - {tried} * 1000);
          {js_function("placeHere")}{js_function("placeIsApp")}{js_function("takePlace")}
          const got = takePlace();
          process.stdout.write(JSON.stringify([got && got.tab, counted]));"""
        done = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_back_from_tiktok(self):
        self.assertEqual(self.take({"away": 1, "ago": 5}), ["discover", ["reload:away_ios"]])

    def test_thrown_away_while_in_use_is_counted_apart(self):
        self.assertEqual(self.take({"ago": 0}), ["discover", ["reload:using_ios"]])

    def test_a_reload_on_purpose_is_not_counted(self):
        self.assertEqual(self.take({"bye": 1}), ["discover", []])

    def test_nothing_saved_or_too_long_ago(self):
        self.assertEqual(self.take(None), [None, []])
        self.assertEqual(self.take({"away": 1, "ago": 25}), [None, []])

    def test_a_link_wins(self):
        self.assertIsNone(self.take({"away": 1}, url="/?session=7")[0])
        self.assertIsNone(self.take({"away": 1}, url="/?tra=abc")[0])
        self.assertIsNone(self.take({"away": 1}, url="/#tu-van")[0])
        self.assertEqual(self.take({"away": 1, "here": "/?session=7"}, url="/?session=7")[0], "discover")

    def test_never_round_and_round(self):
        self.assertIsNone(self.take({"away": 1}, tried=9)[0])
        self.assertEqual(self.take({"away": 1}, tried=90)[0], "discover")

    def test_a_second_tab_on_a_computer_opens_the_home_page(self):
        self.assertIsNone(self.take({}, agent=WINDOWS)[0])
        self.assertEqual(self.take({"bye": 1}, agent=WINDOWS, kind="reload")[0], "discover")


class PlaceWiringTest(unittest.TestCase):
    def test_only_where_never_what_was_typed(self):
        body = js_function("placeNow")
        self.assertNotRegex(body, r"\.value|innerHTML|textContent|amount|account|name")

    def test_it_is_read_before_and_kept_after_the_start(self):
        start = js_function("initApp")
        self.assertLess(start.index("takePlace()"), start.index("enterGroup()"))
        self.assertLess(start.index("await enterGroup()"), start.index("await returnToPlace(place)"))
        self.assertIn("initApp().finally(keepPlace)", APP)

    def test_the_year_in_review_is_a_page_that_comes_back(self):
        """25/12/2026, mẫu TK1: a page with ‹ in Thành tích, not a popup."""
        index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('id="modal-recap"', index)
        self.assertIn('id="recap-page"', index)
        self.assertIn("at.recap = recapState.period", js_function("placeNow"))
        self.assertIn("openRecap(p.recap)", APP)
        self.assertIn("closeRecapPage(false, true)", js_function("switchTab"))

    def test_the_advisor_says_which_page_is_open(self):
        self.assertRegex(ADVISOR, r"window\.SmashAdvisor = \{ open, leave, place, openProduct,")

    def test_nothing_reloads_the_page_by_itself(self):
        """The owner asked why the app reloads itself: not because of us, and it stays that way."""
        for name in ("app.js", "advisor.js", "bong.js", "support.js", "mydata.js"):
            code = (ROOT / "static" / name).read_text(encoding="utf-8")
            self.assertFalse(re.findall(r"location\.reload\(", code), name)

    def test_the_count_is_allowed(self):
        self.assertIn("reload", monetization.ALLOWED_EVENT_TYPES)


if __name__ == "__main__":
    unittest.main()
