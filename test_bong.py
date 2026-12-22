"""Bông dạo chơi (static/bong.js): the mascot playing on the Buổi chơi home.

What he does next is JavaScript, so test_bong.js runs that part with node. Here: the promises
around him — he never leaves the home screen, never talks to the network, never touches money,
and he is off until the owner turns the switch on.
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BONG = (ROOT / "static" / "bong.js").read_text(encoding="utf-8")
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
SOUND = (ROOT / "static" / "bong-sound.js").read_text(encoding="utf-8")
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")


def _function(name):
    start = APP.index(f"function {name}(")
    return APP[start : APP.index("\n}\n", start)]


class BongTest(unittest.TestCase):
    def test_what_comes_next(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        run = subprocess.run([node, "test_bong.js"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_every_trick_has_a_way_to_play_it(self):
        gags = re.findall(r"(\w+): \{ w: [\d.]+, rest: \d+ \}", BONG)
        self.assertGreaterEqual(len(gags), 30)
        tricks = BONG[BONG.index("const TRICKS = {") : BONG.index("// Is there room for it")]
        for name in gags:
            self.assertRegex(tricks, rf"\b{name}\b", name)

    def test_a_tap_on_something_in_the_air_is_not_lost(self):
        # settle() sends it home before the click arrives, so the click lands on nothing: bong.js presses it itself
        self.assertIn("lent = seen", BONG)
        self.assertIn("b.click()", BONG)

    def test_every_comic_word_has_its_sound(self):
        said = {w for call in re.findall(r"\bword\([^;]*", BONG) for w in re.findall(r'"([^"#]*)"', call)} - {", "}
        table = SOUND[SOUND.index("const SAY = {"):SOUND.index("const VOLUME")]
        known = set(re.findall(r'"([^"]+)": "', table))
        self.assertGreater(len(said), 50)
        self.assertEqual(sorted(said - known), [])
        made = set(re.findall(r"(\w+): (?:\[|key\()", SOUND[SOUND.index("const SOUNDS = {"):SOUND.index("const LEVEL")]))
        self.assertEqual(sorted(set(re.findall(r'": "(\w+)"', table)) - made), [])
        self.assertEqual(sorted(set(re.findall(r'\bhear\((?:n < 4 \? )?"(\w+)"', BONG)) - made - {"say"}), [])

    def test_he_makes_no_noise_before_someone_touches_him(self):
        self.assertIn("if (heard && voice && !opts.muted?.())", BONG)
        self.assertIn("if (document.hidden) heard = false;", BONG)
        self.assertNotRegex(SOUND, r"fetch\(|XMLHttpRequest|sendBeacon|localStorage|new Audio\(|https?://")
        self.assertIn("ctx.suspend()", SOUND)
        self.assertIn('session.type = "ambient"', SOUND)  # an iPhone on mute stays mute

    def test_no_two_movements_share_a_name(self):
        # a second `function* swing` silently replaced the racket's: every rally broke
        names = re.findall(r"^    (?:function\*? |const )(\w+)", BONG, re.M)
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])

    def test_he_stays_on_the_phone(self):
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "localStorage", "document.cookie", "navigator."):
            self.assertNotIn(word, BONG, word)

    def test_he_is_fetched_only_when_he_may_show_himself(self):
        self.assertNotIn("bong.js", INDEX)
        self.assertNotIn("bong-rig.js", INDEX)
        self.assertIn("if (petAllowed()) loadPet()", _function("syncPet"))

    def test_where_he_may_be(self):
        allowed = _function("petAllowed")
        for need in ('currentActiveTab !== "session"', 'navState.sessionView !== "home"', '"modal-open"', '"in-fullscreen"', '"group-locked"', "petStill()", "petPref().off", "document.hidden"):
            self.assertIn(need, allowed, need)

    def test_what_he_may_touch(self):
        # the +, the bell, one ring, the title, the tab icons and the cards as a whole: never an amount or a pay button
        things = _function("petThings")
        self.assertEqual(sorted(re.findall(r'el\("([\w-]+)"\)', things)), ["fab-new-session", "history-list", "signups-list", "tonight-card"])
        self.assertNotRegex(things, r"debt|pay|settle|amount|qr")

    def test_off_until_the_owner_says_so(self):
        import monetization

        self.assertIn("bong_pet", monetization.FEATURE_SWITCHES)
        self.assertIn("bong", monetization.ALLOWED_EVENT_TYPES)
        self.assertIn("features?.bong_pet === true", APP)
        self.assertEqual(sorted(set(re.findall(r'trackMonetizationEvent\("bong", ([^)]+)\)', APP))), ['sound.checked ? "sound_on" : "sound_off"', 'sw.checked ? "on" : "off"'])


if __name__ == "__main__":
    unittest.main()
