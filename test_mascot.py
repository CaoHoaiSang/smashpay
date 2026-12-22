"""Bông's files are drawn by tools/make_mascot.py: never edited by hand, nothing loaded from outside."""
import pathlib
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent


class MascotTest(unittest.TestCase):
    def test_the_files_match_the_drawing(self):
        done = subprocess.run([sys.executable, "tools/make_mascot.py", "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_each_file_is_small_plain_svg(self):
        files = sorted((ROOT / "static" / "img" / "bong").glob("*.svg"))
        self.assertEqual(len(files), 10)
        for f in files + [ROOT / "static" / "img" / "icons" / "bug.svg"]:
            text = f.read_text(encoding="utf-8")
            ET.fromstring(text)
            self.assertLess(len(text), 8000, f.name)
            for bad in ("<script", "href", "<image", "url(http"):
                self.assertNotIn(bad, text, f.name)


if __name__ == "__main__":
    unittest.main()
