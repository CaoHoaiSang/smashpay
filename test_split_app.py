"""tools/split_app.py: app.js parts for Botkeep's Files upload (AGENTS.md section 4)."""
import unittest
from pathlib import Path

from tools.split_app import (
    UPLOAD_LIMIT,
    add_part_tags,
    forward_calls,
    part_names,
    split_js,
)

ROOT = Path(__file__).resolve().parent


class SplitAppTests(unittest.TestCase):
    def test_parts_rebuild_app_js_and_fit_the_upload_limit(self):
        text = (ROOT / "static" / "app.js").read_bytes().decode("utf-8").replace("\r\n", "\n")
        # As many parts as the size needs (3 for v=5.23, 4 since Đợt 4: `--parts 4`), with room
        # left in each part because cuts only fall before top-level functions.
        size = len(text.encode("utf-8"))
        parts = max(3, -(-size // (UPLOAD_LIMIT - 30_000)))
        pieces = split_js(text, parts)
        self.assertEqual("".join(pieces), text)
        self.assertEqual(len(pieces), parts)
        for piece in pieces:
            self.assertLess(len(piece.encode("utf-8")), UPLOAD_LIMIT)
        self.assertEqual(forward_calls(pieces), [])

    def test_cuts_only_before_top_level_functions(self):
        text = "const A = 1;\n\nfunction a() {\n  return b();\n}\n\nfunction b() {\n  return A;\n}\n\nfunction c() {}\n"
        pieces = split_js(text, 2)
        self.assertEqual("".join(pieces), text)
        self.assertTrue(pieces[1].startswith("function "))

    def test_forward_calls_flag_only_code_that_runs_at_load(self):
        early = "setup();\n\nwindow.later = function () {\n  helper();\n};\n"
        late = "function setup() {}\n\nfunction helper() {}\n"
        self.assertEqual(forward_calls([early, late]), [(1, "setup", 2)])
        # a listener's callback runs on the event, not at load; its registration call is fine
        listen = 'document.addEventListener("click", async (e) => {\n  helper();\n});\nwindow.addEventListener("x", () => setup());\n'
        self.assertEqual(forward_calls([listen, late]), [])
        # but a call made while registering still counts
        eager = 'document.addEventListener("click", setup());\n'
        self.assertEqual(forward_calls([eager, late]), [(1, "setup", 2)])

    def test_index_loads_every_part_with_the_same_version(self):
        html = '<body>\n  <script src="/static/app.js?v=5.23"></script>\n</body>'
        out = add_part_tags(html, part_names(3))
        self.assertIn('<script src="/static/app.js?v=5.23"></script>', out)
        self.assertIn('<script src="/static/app-2.js?v=5.23"></script>', out)
        self.assertIn('<script src="/static/app-3.js?v=5.23"></script>', out)
        self.assertLess(out.index("app.js?"), out.index("app-2.js?"))
        self.assertLess(out.index("app-2.js?"), out.index("app-3.js?"))
        with self.assertRaises(ValueError):
            add_part_tags("<body></body>", part_names(2))


if __name__ == "__main__":
    unittest.main()
