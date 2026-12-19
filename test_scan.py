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


class ScanUrlTest(unittest.TestCase):
    """19/12/2026 review: only the page's own value and its known companions travel."""

    def run_node(self, codes):
        import json
        import shutil
        import subprocess

        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        import re

        consts = "\n".join(re.findall(r"^const SCAN_\w+ = [^\n]*;$", app, re.M))
        fn_start = app.index("function smashpayScanUrl(")
        fn_end = app.index("\nfunction ", fn_start + 10)
        script = (
            'const location = { host: "localhost:8765" };\n'
            + consts
            + "\n"
            + app[fn_start:fn_end]
            + f"\nconsole.log(JSON.stringify({json.dumps(codes)}.map(smashpayScanUrl)));"
        )
        out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_only_known_parameters_are_kept(self):
        got = self.run_node(
            [
                "https://smashpay.bot-keep.xyz/?diemdanh=TOK123&k=ab12cd34&mo=EVIL",
                "https://smashpay.bot-keep.xyz/?tra=PAY1&mo=EVIL&luot=1",
                "https://smashpay.bot-keep.xyz/?dk=SIGN1&src=tuyen&xn=1",
                "https://evil.example/?diemdanh=TOK123",
                "https://smashpay.bot-keep.xyz/?mo=EVIL",
                "https://smashpay.bot-keep.xyz/?tra=%22%3E%3Cimg",
            ]
        )
        self.assertEqual(got[0], {"key": "diemdanh", "search": "?diemdanh=TOK123&k=ab12cd34"})
        self.assertEqual(got[1], {"key": "tra", "search": "?tra=PAY1"})
        self.assertEqual(got[2], {"key": "dk", "search": "?dk=SIGN1&src=tuyen&xn=1"})
        self.assertEqual(got[3:], [None, None, None])
