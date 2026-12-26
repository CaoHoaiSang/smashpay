"""Giao diện Liquid Glass sáng / tối (17/12/2026)."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
THEME = (ROOT / "static" / "theme.css").read_text(encoding="utf-8")

sys.path.insert(0, str(ROOT / "tools"))
import make_dark_css  # noqa: E402


class ThemeFilesTests(unittest.TestCase):
    def test_dark_css_matches_styles_css(self):
        # theme-dark.css is generated: after editing styles.css run python tools/make_dark_css.py
        out = subprocess.run([sys.executable, str(ROOT / "tools" / "make_dark_css.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_load_order_and_version(self):
        links = re.findall(r'<link rel="stylesheet" href="/static/([\w-]+\.css)\?v=([\d.]+)"', INDEX)
        names = [n for n, _ in links]
        # fonts.css (the app's own copy of the fonts, 16/12/2026) comes first.
        self.assertEqual(names[:4], ["fonts.css", "styles.css", "theme-dark.css", "theme.css"])
        self.assertEqual(len({v for _, v in links[:4]}), 1)
        app_v = re.search(r'/static/app\.js\?v=([\d.]+)', INDEX).group(1)
        self.assertEqual(links[0][1], app_v)

    def test_theme_is_set_before_the_page_paints(self):
        head = INDEX.split("</head>")[0]
        self.assertIn('setAttribute("data-theme"', head)
        self.assertLess(head.index('data-theme'), head.index("styles.css"))

    def test_both_palettes_and_fallbacks(self):
        for token in ("--glass:", "--btn-a:", "--money-red:", "--blob1:"):
            self.assertIn(token, THEME.split('html[data-theme="dark"]')[0])
            self.assertIn(token, THEME.split('html[data-theme="dark"] {', 1)[1])
        self.assertIn("prefers-reduced-transparency", THEME)
        self.assertIn("@supports not", THEME)
        self.assertIn("prefers-reduced-motion", THEME)

    def test_header_b_and_court_icon(self):
        # Đầu trang kiểu B (17/12/2026): SmashPay mirror text in the bar, a group chip beside every large title
        self.assertEqual(INDEX.count('<h1 class="large-title">'), INDEX.count("data-group-chip"))
        self.assertEqual(INDEX.count("data-group-chip"), 5)
        self.assertIn("<h1>SmashPay</h1>", INDEX)
        self.assertNotIn("body.has-group .topbar .brand h1", THEME)
        self.assertEqual(THEME.count(".topbar .brand {"), 1)
        # tab Trên sân: badminton court seen from above, not the old grid
        self.assertNotIn('M4 12h16M12 3v18M4 7h16M4 17h16', INDEX)
        self.assertEqual(INDEX.count('<rect x="2" y="6" width="20" height="12" rx="1.5"/><path d="M12 3.4v17.2"/>'), 2)

    def test_no_scroll_bars_like_an_app(self):
        # owner, 16/12/2026: no scroll bar anywhere; scrolling itself still works
        self.assertIn("scrollbar-width: none !important", THEME)
        self.assertIn("html *::-webkit-scrollbar", THEME)
        self.assertNotIn("bindScrollIndicators", (ROOT / "static" / "app.js").read_text(encoding="utf-8"))

    def test_mint_fills_carry_dark_text(self):
        # owner, 16/12/2026: white on mint was hard to read (1.9–2.7); dark green on mint is 4.9–7.0
        light = THEME[: THEME.index('html[data-theme="dark"]')]
        self.assertIn("--btn-on: #053d31", light)
        self.assertRegex(THEME, r"\.chip\.selected,\s*\.pick-chip\.active\s*\{[^}]*color: var\(--mint-text\)")

    def test_back_button_closes_popups_and_sessions(self):
        # Back / edge swipe closes the top layer; only pushLayer adds history entries
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertEqual(app.count("history.pushState("), 1)
        self.assertIn('window.addEventListener("popstate"', app)
        block = app[app.index("const NO_HISTORY_MODALS") : app.index("]);", app.index("const NO_HISTORY_MODALS"))]
        for page in ("modal-pay-public", "modal-signup-public", "modal-open-tour-public", "modal-open-tour-ref"):
            self.assertIn(f'"{page}"', block)
        self.assertIn('pushLayer({ kind: "session" })', app)

    def test_sheet_forms_keep_the_ids_the_code_reads(self):
        for i in ("input-session-title", "input-session-date", "input-session-start", "input-session-end", "input-session-parking",
                  "input-session-guest-fee", "input-session-guest-fee-female", "input-session-notes", "session-participants-chips",
                  "session-couple-pairs-list", "input-expense-title", "input-expense-payer", "input-expense-total",
                  "equal-participants-chips", "input-parking-unit", "parking-participants-chips", "itemized-rows",
                  "btn-add-item-row", "itemized-grand-total", "item-presets"):
            self.assertEqual(INDEX.count(f'id="{i}"'), 1, i)
        self.assertEqual(INDEX.count('name="parking_mode"'), 2)
        self.assertIn('class="modal-card sheet-form"', INDEX)

    def test_qr_frames_stay_white(self):
        dark = (ROOT / "static" / "theme-dark.css").read_text(encoding="utf-8")
        for frame in (".pay-qr-thumb", ".qr-image-wrap", ".checkin-qr", ".fundpub-qr", ".signup-deposit-qr"):
            for block in re.findall(re.escape(frame) + r"\s*\{([^}]*)\}", dark):
                self.assertNotIn("background", block, frame)


class ConverterTests(unittest.TestCase):
    def test_light_pastel_background_becomes_tint(self):
        css = ".a { background: #ecfdf5; color: #065f46; border: 1px solid #e2e8f0; }"
        out = make_dark_css.convert(css)
        self.assertIn(':where(html[data-theme="dark"]) .a', out)
        self.assertNotIn("#ecfdf5", out)
        self.assertNotIn("#065f46", out)

    def test_white_text_on_colour_is_left_alone(self):
        out = make_dark_css.convert(".b { background: #059669; color: #fff; }")
        self.assertEqual(out, "")

    def test_gradient_text_is_turned_like_text(self):
        out = make_dark_css.convert(".c { background: linear-gradient(#047857, #10b981); -webkit-background-clip: text; background-clip: text; }")
        rgba = re.findall(r"rgba\((\d+), (\d+), (\d+)", out)
        self.assertTrue(rgba)
        self.assertTrue(all(int(r) + int(g) + int(b) > 450 for r, g, b in rgba))
        # "background:" would reset the clip: a coloured block instead of the letters (26/12/2026)
        self.assertNotRegex(out, r"(?<![-\w])background\s*:")

    def test_the_group_entry_card_starts_below_the_top_bar(self):
        self.assertRegex(THEME, r"\.group-gate \{[^}]*padding-top: calc\(var\(--topbar-h")

    def test_media_queries_are_kept_and_keyframes_skipped(self):
        css = "@media (max-width: 768px) { .d { color: #0f172a; } } @keyframes k { from { color: #000; } }"
        out = make_dark_css.convert(css)
        self.assertTrue(out.startswith("@media (max-width: 768px)"))
        self.assertNotIn("@keyframes", out)


if __name__ == "__main__":
    unittest.main()
