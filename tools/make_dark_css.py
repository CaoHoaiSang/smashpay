"""Build static/theme-dark.css from static/styles.css (17/12/2026).

styles.css has about 2.000 colours written as literals (#ecfdf5, rgba(…)), not variables, so
the "Đêm cực quang" dark theme cannot come from variables alone. This tool reads every rule
that sets a colour and writes the same rule for dark mode with the colour turned around:
light pastel backgrounds become see-through tints of the same hue, dark text becomes light
text of the same hue, light borders become faint white lines, shadows get deeper.

Every generated selector starts with :where(html[data-theme="dark"]), which adds no
specificity: a generated rule beats the styles.css rule it copies only because this file is
loaded later, and static/theme.css (loaded last, hand-written) still beats both. Run again
after every change to styles.css:

    python tools/make_dark_css.py            # writes static/theme-dark.css
    python tools/make_dark_css.py --check    # exit 1 when the file is out of date (test_theme.py)
"""
from __future__ import annotations

import colorsys
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "static" / "styles.css"
TARGET = ROOT / "static" / "theme-dark.css"
SCOPE = ':where(html[data-theme="dark"])'

FG = {"color", "fill", "stroke", "caret-color", "accent-color", "text-decoration", "text-decoration-color",
      "-webkit-text-fill-color", "-webkit-text-stroke", "-webkit-text-stroke-color"}
BG = {"background", "background-color", "background-image"}
SHADOW = {"box-shadow", "text-shadow"}
BORDER_PREFIXES = ("border", "outline", "column-rule")
SKIP_AT = ("@keyframes", "@-webkit-keyframes", "@font-face", "@page", "@import", "@charset", "@counter-style")

# QR codes must stay black on white for bank apps to read them: the frames around a code keep
# their light background (and the small yellow zoom badge on the thumbnail).
KEEP_LIGHT = re.compile(r"\.(?:checkin-qr|fundpub-qr|pay-qr-thumb|pay-qr-zoom|qr-image-wrap|signup-deposit-qr|pay-qr)(?![\w-])")

NAMED = {"white": (255, 255, 255, 1.0), "black": (0, 0, 0, 1.0)}
COLOR_RE = re.compile(
    r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b"
    r"|rgba?\([^()]*\)"
    r"|hsla?\([^()]*\)"
    r"|(?<![\w-])(?:white|black)(?![\w-])"
)


# ---------------------------------------------------------------- colour maths
def parse_color(text: str):
    t = text.strip().lower()
    if t in NAMED:
        return NAMED[t]
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return r, g, b, a
    m = re.match(r"(rgba?|hsla?)\((.*)\)$", t)
    if not m:
        return None
    kind, body = m.groups()
    parts = [p for p in re.split(r"[\s,/]+", body.strip()) if p]
    if len(parts) < 3 or any("var(" in p or "calc(" in p for p in parts):
        return None

    def num(p, scale=1.0):
        return float(p[:-1]) / 100 * scale if p.endswith("%") else float(p)

    try:
        a = num(parts[3]) if len(parts) > 3 else 1.0
        if kind.startswith("rgb"):
            r, g, b = (num(p, 255) for p in parts[:3])
        else:
            hue = float(parts[0].replace("deg", "")) / 360
            sat, light = num(parts[1]), num(parts[2])
            if sat > 1:
                sat /= 100
            if light > 1:
                light /= 100
            rr, gg, bb = colorsys.hls_to_rgb(hue % 1, light, sat)
            r, g, b = rr * 255, gg * 255, bb * 255
    except ValueError:
        return None
    return r, g, b, max(0.0, min(1.0, a))


def hls(c):
    r, g, b, a = c
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    chroma = (max(r, g, b) - min(r, g, b)) / 255
    # Slate greys (#0f172a, #64748b, #e2e8f0) count as grey; pale pastels (#ecfdf5) do not.
    if (chroma <= 0.11 and s <= 0.5) or s < 0.2:
        s = min(s, 0.14)
    return h, l, s, a


def rgba(h, l, s, a):
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    a = round(max(0.0, min(1.0, a)), 3)
    return f"rgba({round(r * 255)}, {round(g * 255)}, {round(b * 255)}, {a:g})"


def white(a):
    return f"rgba(255, 255, 255, {round(a, 3):g})"


def dark_fg(c):
    h, l, s, a = hls(c)
    if s < 0.15:
        if l < 0.55:
            return rgba(h, 0.93 - l * 0.55, s, a)
        return None
    if l < 0.62:
        return rgba(h, min(0.86, max(0.7, 0.78 + (0.45 - l) * 0.25)), min(s, 0.9), a)
    return None


def dark_bg(c):
    h, l, s, a = hls(c)
    if a == 0:
        return None
    if s < 0.15:
        if l >= 0.9:
            return white(0.06 * a)
        if l >= 0.6:
            return white(0.12 * a)
        if l <= 0.3 and a < 0.2:
            return white(min(0.16, a * 1.3))
        return None
    if l >= 0.94:
        return rgba(h, min(s, 0.85), 0.6, 0.12 * a)
    if l >= 0.85:
        return rgba(h, min(s, 0.85), 0.6, 0.18 * a)
    if l >= 0.7:
        return rgba(h, min(s, 0.85), 0.6, 0.28 * a)
    return None


def dark_border(c):
    h, l, s, a = hls(c)
    if s < 0.15:
        if l >= 0.7:
            return white(0.1 * a)
        if l <= 0.3 and a < 0.3:
            return white(min(0.16, a * 1.2))
        return None
    if l >= 0.75:
        return rgba(h, min(s, 0.8), 0.6, 0.35 * a)
    return None


def dark_shadow(c):
    h, l, s, a = hls(c)
    if s < 0.15:
        if l >= 0.9:
            return white(a * 0.15)
        return f"rgba(0, 0, 0, {round(min(0.85, a * 2.2), 3):g})"
    return rgba(h, l, s, a * 0.8)


def role_of(prop: str):
    if prop in FG:
        return dark_fg
    if prop in BG:
        return dark_bg
    if prop in SHADOW:
        return dark_shadow
    if prop.startswith(BORDER_PREFIXES):
        return dark_border
    return None


def convert_value(value: str, fn):
    changed = False

    def sub(m):
        nonlocal changed
        c = parse_color(m.group(0))
        if c is None:
            return m.group(0)
        out = fn(c)
        if out is None:
            return m.group(0)
        changed = True
        return out

    out = COLOR_RE.sub(sub, value)
    return out if changed else None


# ---------------------------------------------------------------- CSS reading
def strip_comments(css: str) -> str:
    out, i, n = [], 0, len(css)
    quote = ""
    while i < n:
        ch = css[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(css[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif css.startswith("/*", i):
            j = css.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def block_end(css: str, start: int) -> int:
    """Index of the } closing the { at css[start]."""
    depth, i, quote = 0, start, ""
    while i < len(css):
        ch = css[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced braces in styles.css")


def split_top(text: str, sep: str):
    parts, depth, quote, cur = [], 0, "", []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def scope_selector(sel: str) -> str:
    m = re.match(r"^(?::root|html)(?![\w-])(.*)$", sel)
    if m:
        rest = m.group(1)
        return f"{SCOPE}{rest}" if rest and not rest.startswith(" ") else f"{SCOPE}{rest}"
    return f"{SCOPE} {sel}"


def convert_rule(selector: str, body: str):
    lines = []
    keep_light = bool(KEEP_LIGHT.search(selector))
    # Gradient text (background-clip: text) is text: turn it around like a text colour.
    text_fill = re.search(r"background-clip\s*:\s*text", body, re.I) is not None
    for decl in split_top(body, ";"):
        if ":" not in decl:
            continue
        prop, value = decl.split(":", 1)
        prop = prop.strip().lower()
        if prop.startswith("--"):
            continue
        fn = role_of(prop)
        if not fn:
            continue
        if keep_light and prop in BG:
            continue
        if text_fill and prop in BG:
            fn = dark_fg
        out = convert_value(value.strip(), fn)
        if text_fill and prop == "background":
            # The shorthand would also put background-clip back to its default: the letters
            # disappeared and a coloured block stood in their place.
            prop = "background-image"
        if out:
            lines.append(f"  {prop}: {out};")
    if not lines:
        return ""
    sels = ",\n".join(scope_selector(s) for s in split_top(selector, ","))
    return f"{sels} {{\n" + "\n".join(lines) + "\n}\n"


def convert(css: str, indent: str = "") -> str:
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        head = css[i:j].strip()
        semi = head.rfind(";")
        if semi >= 0 and head.startswith("@"):  # @import …; before a rule
            head = head[semi + 1:].strip()
        end = block_end(css, j)
        inner = css[j + 1:end]
        if head.startswith("@"):
            low = head.lower()
            if low.startswith(SKIP_AT) or "print" in low:
                pass
            elif low.startswith(("@media", "@supports", "@layer", "@container")):
                body = convert(inner, indent + "  ")
                if body.strip():
                    out.append(f"{head} {{\n{body}}}\n")
        elif head:
            out.append(convert_rule(head, inner))
        i = end + 1
    return "".join(out)


def build() -> str:
    css = strip_comments(SOURCE.read_text(encoding="utf-8"))
    body = convert(css)
    return (
        "/* GENERATED by tools/make_dark_css.py from styles.css: do not edit by hand.\n"
        "   Dark mode (\"Đêm cực quang\") for the colours styles.css writes as literals.\n"
        "   Hand-tuned dark styles live in theme.css, which is loaded after this file. */\n" + body
    )


def main(argv):
    text = build()
    if "--check" in argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != text:
            print("static/theme-dark.css is out of date: run python tools/make_dark_css.py")
            return 1
        return 0
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(ROOT)} ({len(text) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
