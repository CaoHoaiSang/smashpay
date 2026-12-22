"""Draws Bông, the SmashPay mascot (owner's choice, 22/12/2026), into static/img/bong/.

    python tools/make_mascot.py          write the files
    python tools/make_mascot.py --check  fail when a file differs from the drawing

Whole figures for the moods, `mat-*` for the round face next to a chat bubble. A new mood is one
more line in MOODS: eyes, mouth, arms, props.
"""
import pathlib
import sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "static" / "img" / "bong"

INK = "#17473a"  # soft dark green outline, as in the app's icons
W = 'stroke-linecap="round" stroke-linejoin="round"'


def star(x, y, s=1.0, c="#facc15"):
    return f'<path transform="translate({x} {y}) scale({s})" d="M0 -10Q2 -2 10 0Q2 2 0 10Q-2 2 -10 0Q-2 -2 0 -10Z" fill="{c}"/>'


def eyes(kind, x, y, gap, r=7.5, ink="#2b2a33"):
    l, q = x - gap, x + gap
    if kind == "happy":
        return "".join(f'<path d="M{a-r-1} {y+2}q{r+1} -{r+4} {2*r+2} 0" fill="none" stroke="{ink}" stroke-width="4.6" {W}/>' for a in (l, q))
    if kind == "closed":
        return "".join(f'<path d="M{a-r-1} {y-1}q{r+1} {r+2} {2*r+2} 0" fill="none" stroke="{ink}" stroke-width="4.6" {W}/>' for a in (l, q))
    if kind == "sorry":
        brow = f'<path d="M{l-r-2} {y-13}l{r+5} -5M{q+r+2} {y-13}l-{r+5} -5" stroke="{ink}" stroke-width="4" {W}/>'
        return brow + "".join(f'<ellipse cx="{a}" cy="{y+1}" rx="{r}" ry="{r*1.12}" fill="{ink}"/><circle cx="{a+2.2}" cy="{y-2.4}" r="{r*.36}" fill="#fff"/><circle cx="{a-2.4}" cy="{y+4.4}" r="{r*.22}" fill="#fff"/>' for a in (l, q))
    dx, dy = {"up": (2.6, -3.4), "side": (3, 0)}.get(kind, (0, 0))
    out = ""
    for a in (l, q):
        out += f'<ellipse cx="{a+dx*.6}" cy="{y+dy*.6}" rx="{r}" ry="{r*1.2}" fill="{ink}"/>'
        out += f'<circle cx="{a+2.4+dx}" cy="{y-3.2+dy}" r="{r*.38}" fill="#fff"/><circle cx="{a-2.2+dx*.4}" cy="{y+4.2+dy*.4}" r="{r*.2}" fill="#fff"/>'
    if kind == "up":
        out += f'<path d="M{l-r} {y-16}q{r} -5 {2*r} -1M{q-r} {y-19}q{r} -5 {2*r} 0" fill="none" stroke="{ink}" stroke-width="3.6" {W}/>'
    return out


def mouth(kind, x, y, ink="#2b2a33"):
    if kind == "open":
        return f'<path d="M{x-10} {y-3}h20a10 11 0 0 1 -20 0z" fill="#b4394e" stroke="{ink}" stroke-width="3.4" {W}/><path d="M{x-5.5} {y+4.6}q5.500 -4.500 11 0a8 8 0 0 1 -11 0z" fill="#ff9db0"/>'
    if kind == "sad":
        return f'<path d="M{x-8} {y+4}q8 -8 16 0" fill="none" stroke="{ink}" stroke-width="4" {W}/>'
    if kind == "o":
        return f'<ellipse cx="{x}" cy="{y+1}" rx="4.600" ry="5.400" fill="#b4394e" stroke="{ink}" stroke-width="3"/>'
    if kind == "flat":
        return f'<path d="M{x-6} {y+1}q6 3 12 -1" fill="none" stroke="{ink}" stroke-width="4" {W}/>'
    return f'<path d="M{x-9} {y-2}q9 10 18 0" fill="none" stroke="{ink}" stroke-width="4.200" {W}/>'


def cheeks(x, y, gap, c="#ff8fa3", o=.55):
    return "".join(f'<ellipse cx="{a}" cy="{y}" rx="9.500" ry="6" fill="{c}" opacity="{o}"/>' for a in (x - gap, x + gap))


def limb(d, fill, w=15, ink=INK, o=4.6):
    return f'<path d="{d}" fill="none" stroke="{ink}" stroke-width="{w + 2*o}" {W}/><path d="{d}" fill="none" stroke="{fill}" stroke-width="{w}" {W}/>'


def headset(x, y, r, band="#7dd3fc", dark="#0c6a9b"):
    """Support headset around a head of radius r centred on x, y."""
    return (f'<rect x="{x-r-13}" y="{y-17}" width="19" height="33" rx="9.500" fill="{band}" stroke="{INK}" stroke-width="4.400"/>'
            f'<rect x="{x+r-6}" y="{y-17}" width="19" height="33" rx="9.500" fill="{band}" stroke="{INK}" stroke-width="4.400"/>'
            f'<path d="M{x-r-3} {y+17}q2 25 28 28" fill="none" stroke="{INK}" stroke-width="4.400" {W}/><circle cx="{x-r+27}" cy="{y+45}" r="6" fill="{band}" stroke="{INK}" stroke-width="4"/>')


ARMS = {  # left arm, right arm
    "wave": ("M66 176q-16 8 -17 24", "M174 168q21 -6 27 -31"),
    "down": ("M66 176q-15 8 -15 25", "M174 176q15 8 15 25"),
    "up": ("M66 168q-21 -6 -27 -30", "M174 168q21 -6 27 -30"),
    "chin": ("M66 176q-15 8 -15 25", "M179 182q6 25 -27 21"),
    "bow": ("M62 184q0 28 42 23", "M178 184q0 28 -42 23"),
    "point": ("M66 176q-15 8 -15 25", "M174 170q17 2 33 -4"),
}


def shuttle(eye="open", mo="smile", arms="wave", extra="", headphones=False, tilt=0):
    """The whole figure: cork = face, feathers = hair, headband and star from the app icon."""
    cork, corkd = "#ffe8cf", "#ffd3a6"
    left, right = ARMS.get(arms, ("", ""))
    legs = "".join(limb(f"M{x} 214v13", cork, 12) + f'<path d="M{x-15} 240a15 11 0 0 1 30 0q0 3 -3 3h-24q-3 0 -3 -3z" fill="#34d399" stroke="{INK}" stroke-width="4.600" {W}/><path d="M{x-14} 239h28" stroke="#fff" stroke-width="3" {W}/>' for x in (99, 141))
    if arms == "none":  # the round face next to a bubble: no feet at its edge
        legs = ""
    feathers = ""
    for i in (-2, 2, -1, 1, 0):
        bx, tx, ty = 120 + i * 17, 120 + i * 32, 28 + abs(i) * 8
        bw, tw = 9.5, 19
        skew = i * 3
        feathers += (f'<path d="M{bx-bw} 116 L{tx-tw} {ty+17+skew*.4} Q{tx-tw+1} {ty-3} {tx+skew*.6} {ty-5} Q{tx+tw-1} {ty-3} {tx+tw} {ty+17-skew*.4} L{bx+bw} 116Z" fill="{"#ffffff" if i % 2 == 0 else "#eefcf6"}" stroke="{INK}" stroke-width="4.600" {W}/>'
                     f'<path d="M{bx} 112 L{tx+skew*.2} {ty+13}" stroke="#a7ecd0" stroke-width="4" {W}/>')
    threads = f'<path d="M75 74q45 15 90 0" fill="none" stroke="#34d399" stroke-width="5" {W}/><path d="M85 95q35 11 70 0" fill="none" stroke="#34d399" stroke-width="5" {W}/>'
    body = (f'<path d="M61 140 Q61 118 82 118 H158 Q179 118 179 140 V160 C179 198 154 220 120 220 C86 220 61 198 61 160Z" fill="{cork}" stroke="{INK}" stroke-width="5" {W}/>'
            f'<path d="M66 172 C70 199 92 215 120 215 C148 215 170 199 174 172 C164 194 146 203 120 203 C94 203 76 194 66 172Z" fill="{corkd}" opacity=".75"/>')
    band = f'<rect x="67" y="108" width="106" height="21" rx="10.500" fill="#34d399" stroke="{INK}" stroke-width="5"/><path d="M80 115.500h52" stroke="#a7f3d0" stroke-width="4" {W}/>'
    pin = f'<path transform="translate(156 116) scale(1.05) rotate(10)" d="M0 -13l3.900 8.100 8.900 1.200 -6.500 6.200 1.600 8.800 -7.900 -4.300 -7.900 4.300 1.600 -8.800 -6.500 -6.200 8.900 -1.200z" fill="#facc15" stroke="{INK}" stroke-width="3.600" {W}/>'
    face = eyes(eye, 120, 160, 25) + mouth(mo, 120, 180) + cheeks(120, 177, 43)
    hs = headset(120, 160, 59) if headphones else ""
    back = {"none": "", "bow": "", "chin": limb(left, cork, 14)}.get(arms, limb(left, cork, 14) + limb(right, cork, 14))
    a = {"bow": limb(left, cork, 14) + limb(right, cork, 14), "chin": limb(right, cork, 14)}.get(arms, "")
    return f'<g transform="rotate({tilt} 120 220)">{legs}{back}{feathers}{threads}{body}{band}{pin}{hs}{face}{a}</g>{extra}'


SPARK = star(20, 34, 1.15) + star(212, 84, .75, "#f9a8d4") + star(24, 132, .6, "#7dd3fc")
GLASS = f'<g transform="translate(52 196) rotate(-38)"><path d="M0 20v26" stroke="{INK}" stroke-width="13" {W}/><path d="M0 22v24" stroke="#facc15" stroke-width="5" {W}/><circle r="20" fill="#e0f5ff" fill-opacity=".85" stroke="{INK}" stroke-width="5"/><path d="M-10 -6q4 -7 11 -7" fill="none" stroke="#fff" stroke-width="4" {W}/></g>'
DROP = f'<path d="M188 128q9 12 9 19a9 9 0 0 1 -18 0q0 -7 9 -19z" fill="#bae6fd" stroke="{INK}" stroke-width="3.600"/>'
SLEEP = "".join(f'<path transform="translate({x} {y}) scale({s})" d="M-7 -8h14l-14 16h14" fill="none" stroke="#8a7bff" stroke-width="4" {W}/>' for x, y, s in ((196, 112, .8), (212, 88, 1.15)))
PARTY = star(26, 96, 1) + star(214, 92, 1, "#f9a8d4") + star(16, 40, .7, "#7dd3fc") + star(226, 36, .7) + "".join(f'<circle cx="{x}" cy="{y}" r="4.500" fill="{c}"/>' for x, y, c in ((20, 150, "#34d399"), (222, 140, "#facc15"), (66, 8, "#f9a8d4")))
ASK = f'<path transform="translate(206 104)" d="M-9 -8q0 -11 10 -11t10 10q0 7 -8 10 -3 1.500 -3 6M0 15v.1" fill="none" stroke="#2f9be6" stroke-width="6" {W}/>'

MOODS = {
    "chao": shuttle("open", "smile", "wave", SPARK, headphones=True),
    "tim": shuttle("side", "smile", "down", GLASS),
    "hoi": shuttle("up", "flat", "chin", ASK),
    "xin-loi": shuttle("sorry", "sad", "bow", DROP),
    "vui": shuttle("happy", "open", "up", PARTY),
    "ngu": shuttle("closed", "o", "down", SLEEP),
}
FACES = {
    "mat-chao": ("open", "smile"),
    "mat-hoi": ("up", "flat"),
    "mat-xin-loi": ("sorry", "sad"),
    "mat-vui": ("happy", "open"),
}


def files():
    out = {name: (inner, "0 0 240 256") for name, inner in MOODS.items()}
    for name, (eye, mo) in FACES.items():
        disc = '<circle cx="120" cy="164" r="74" fill="#d3f5e8"/><clipPath id="f"><circle cx="120" cy="164" r="74"/></clipPath>'
        out[name] = (f'{disc}<g clip-path="url(#f)">{shuttle(eye, mo, "none")}</g>', "46 90 148 148")
    # the chat's own picture: the headset, a little of the hair
    out["mat-tai-nghe"] = (
        '<circle cx="120" cy="164" r="78" fill="#d3f5e8"/><clipPath id="f"><circle cx="120" cy="164" r="78"/></clipPath>'
        f'<g clip-path="url(#f)">{shuttle(arms="none", headphones=True)}</g>',
        "42 86 156 156",
    )
    return {f"{name}.svg": _svg(*v) for name, v in out.items()}


def _svg(inner, box):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" fill="none">{inner}</svg>\n'


def main():
    drawn = files()
    if "--check" in sys.argv:
        bad = [n for n, t in drawn.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != t]
        if bad:
            sys.exit("Chạy lại python tools/make_mascot.py: " + ", ".join(bad))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in drawn.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(name, len(text))


if __name__ == "__main__":
    main()
