"""Hồ sơ cầu lông của tôi (static/taste.js): what a phone learns from the advisor stays on it.

The rules themselves are JavaScript, so test_taste.js runs them with node; here we run that
file and check the promises that hold the feature together: taste.js never talks to the
network, the page loads it before app.js, and the events the app sends carry no answers.
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASTE = (ROOT / "static" / "taste.js").read_text(encoding="utf-8")
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
ADVISOR = (ROOT / "static" / "advisor.js").read_text(encoding="utf-8")
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")


class TasteRulesTest(unittest.TestCase):
    def test_rules_pass_under_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        run = subprocess.run([node, "test_taste.js"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertRegex(run.stdout, r"(\d+)/\1 passed")

    def test_the_profile_never_leaves_the_phone(self):
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "navigator.", "document.cookie"):
            self.assertNotIn(word, TASTE, word)
        self.assertIn('"smashpay.taste"', TASTE)

    def test_events_carry_the_action_only(self):
        events = re.findall(r'trackMonetizationEvent\("taste",\s*([^)]+)\)', APP)
        self.assertGreaterEqual(len(events), 8)
        for arg in events:
            # A fixed word, or a fixed word chosen by a condition; never a value from the profile.
            self.assertNotRegex(arg, r"values|draft|profile|answers", arg)
        import monetization

        self.assertIn("taste", monetization.ALLOWED_EVENT_TYPES)

    def test_page_loads_taste_before_the_app_with_the_same_version(self):
        tags = re.findall(r'<script src="/static/(taste|app)\.js\?v=([^"]+)"></script>', INDEX)
        self.assertEqual([name for name, _ in tags], ["taste", "app"])
        self.assertEqual(tags[0][1], tags[1][1])

    def test_nothing_is_tailored_before_a_yes(self):
        # The card only builds suggestions from a saved profile; the question alone shows chips.
        card = APP[APP.index("function renderTasteCard()") : APP.index("function renderAdvisorTaste()")]
        self.assertLess(card.index("if (!profile) {"), card.index("loadTasteRec(values)"))
        ask = APP[APP.index("function tasteAskHtml(q)") : APP.index("function tasteEditHtml()")]
        self.assertNotIn("loadTasteRec", ask)
        self.assertIn("Mình chỉ xem thử", ask)
        self.assertIn("Chỉ lưu trên máy này", APP)

    def test_every_suggestion_says_why_and_can_be_hidden(self):
        row = APP[APP.index("function tasteRowHtml(") : APP.index("function tasteRowsHtml(")]
        self.assertIn("<em>Vì ", row)
        self.assertIn('data-taste="hide"', row)
        self.assertIn("Vì sao tôi thấy các gợi ý này?", APP)
        for action in ('data-taste="forget"', 'data-taste="off"', 'data-taste="edit"'):
            self.assertIn(action, APP)

    def test_advisor_reports_real_choices_not_defaults(self):
        # A chip the person tapped is a touch; rendering the form with its defaults is not.
        tap = ADVISOR[ADVISOR.index("function onYouClick(e)") : ADVISOR.index("const percent =")]
        self.assertIn("if (same) return true;", tap[: tap.index("touchTaste(")])  # the same answer again is not a choice
        self.assertEqual(ADVISOR.count("touchTaste("), 2)  # the function and that one tap
        render = ADVISOR[ADVISOR.index("function renderRacketPanel(panel)") : ADVISOR.index("function requestRacket()")]
        self.assertNotIn("touchTaste", render)
        self.assertIn("taste()?.engage()", ADVISOR)
        self.assertIn("leave", ADVISOR[ADVISOR.rindex("window.SmashAdvisor") :])


if __name__ == "__main__":
    unittest.main()
