"""W1–W5 (19/12/2026): the in-app scanner reads codes on the phone, nothing goes to a server."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class ScannerFilesTest(unittest.TestCase):
    def test_jsqr_is_the_plain_library_with_its_licence(self):
        js = (ROOT / "static" / "vendor" / "jsQR.js").read_text(encoding="utf-8")
        self.assertIn("Apache License 2.0", js.splitlines()[0])
        for bad in ("fetch(", "XMLHttpRequest", "sendBeacon", "eval(", "new Function", "WebSocket", "localStorage"):
            self.assertNotIn(bad, js)
        self.assertTrue((ROOT / "static" / "vendor" / "jsQR-LICENSE.txt").exists())

    def test_scanner_opens_only_smashpay_pages(self):
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        params = re.search(r"const SCAN_PARAMS = \[([^\]]*)\]", app).group(1)
        self.assertEqual(sorted(re.findall(r'"(\w+)"', params)), sorted(["diemdanh", "join", "tra", "giai", "quy", "dk", "trongtai", "ref"]))
        # a code of another site is never opened: the only navigation goes to this site's own address
        block = app[app.index("function scanResult(") : app.index("function showScanOdd(")]
        self.assertIn("location.assign(`${location.origin}/${hit.search}`)", block)
        self.assertEqual(block.count("location.assign"), 1)
        self.assertNotIn("window.open", block)
        self.assertNotIn("location.href =", block)

    def test_camera_is_asked_only_from_a_tap(self):
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        start = app.index("async function startScanCamera(")
        callers = [m.start() for m in re.finditer(r"startScanCamera\(\)", app) if m.start() != start + len("async function ")]
        for pos in callers:
            fn = app.rfind("\nfunction ", 0, pos)
            afn = app.rfind("\nasync function ", 0, pos)
            name = app[max(fn, afn) :].split("(", 1)[0].split()[-1]
            self.assertIn(name, ("openScanner", "bindScanner"))


if __name__ == "__main__":
    unittest.main()
