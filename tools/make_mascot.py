"""Draws Bông, the SmashPay mascot (owner's choice, 22/12/2026), into static/img/bong/.

    python tools/make_mascot.py          write the files
    python tools/make_mascot.py --check  fail when a file differs from the drawing

Whole figures for the moods, `mat-*` for the round face next to a chat bubble. A new mood is one
more line in MOODS: eyes, mouth, arms, props. static/bong-rig.js is the same Bông in moving parts.
"""
import json
import pathlib
import sys

STATIC = pathlib.Path(__file__).resolve().parent.parent / "static"
OUT = STATIC / "img" / "bong"
RIG = STATIC / "bong-rig.js"  # the same Bông cut into parts that move, for static/bong.js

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


def rig_js():
    """Bông with joints: every part around its own pivot, plus the things he plays with."""
    cork, corkd = "#ffe8cf", "#ffd3a6"
    def leg(x):
        return limb(f"M{x} 212v15", cork, 12) + f'<path d="M{x-15} 240a15 11 0 0 1 30 0q0 3 -3 3h-24q-3 0 -3 -3z" fill="#34d399" stroke="{INK}" stroke-width="4.600" {W}/><path d="M{x-14} 239h28" stroke="#fff" stroke-width="3" {W}/>'
    hair = ""
    for i in (-2, 2, -1, 1, 0):
        bx, tx, ty = 120 + i * 17, 120 + i * 32, 28 + abs(i) * 8; bw, tw = 9.5, 19; sk = i * 3
        hair += (f'<path d="M{bx-bw} 116 L{tx-tw} {ty+17+sk*.4} Q{tx-tw+1} {ty-3} {tx+sk*.6} {ty-5} Q{tx+tw-1} {ty-3} {tx+tw} {ty+17-sk*.4} L{bx+bw} 116Z" fill="{"#ffffff" if i % 2 == 0 else "#eefcf6"}" stroke="{INK}" stroke-width="4.600" {W}/>'
                 f'<path d="M{bx} 112 L{tx+sk*.2} {ty+13}" stroke="#a7ecd0" stroke-width="4" {W}/>')
    hair += f'<path d="M75 74q45 15 90 0" fill="none" stroke="#34d399" stroke-width="5" {W}/><path d="M85 95q35 11 70 0" fill="none" stroke="#34d399" stroke-width="5" {W}/>'
    body = (f'<path d="M61 140 Q61 118 82 118 H158 Q179 118 179 140 V160 C179 198 154 220 120 220 C86 220 61 198 61 160Z" fill="{cork}" stroke="{INK}" stroke-width="5" {W}/>'
            f'<path d="M66 172 C70 199 92 215 120 215 C148 215 170 199 174 172 C164 194 146 203 120 203 C94 203 76 194 66 172Z" fill="{corkd}" opacity=".75"/>')
    band = f'<rect x="67" y="108" width="106" height="21" rx="10.500" fill="#34d399" stroke="{INK}" stroke-width="5"/><path d="M80 115.500h52" stroke="#a7f3d0" stroke-width="4" {W}/>'
    pin = f'<path transform="translate(156 116) scale(1.05) rotate(10)" d="M0 -13l3.900 8.100 8.900 1.200 -6.500 6.200 1.600 8.800 -7.900 -4.300 -7.900 4.300 1.600 -8.800 -6.500 -6.200 8.900 -1.200z" fill="#facc15" stroke="{INK}" stroke-width="3.600" {W}/>'
    ouch = f'<path d="M86 153l15 7 -15 7M154 153l-15 7 15 7" fill="none" stroke="#2b2a33" stroke-width="4.600" {W}/>'
    E = {"open": eyes("open", 120, 160, 25), "happy": eyes("happy", 120, 160, 25), "closed": eyes("closed", 120, 160, 25), "ouch": ouch, "sorry": eyes("sorry", 120, 160, 25),
         "innocent": "".join(f'<ellipse cx="{a}" cy="160" rx="9" ry="11" fill="#2b2a33"/><circle cx="{a-3}" cy="154" r="4.600" fill="#fff"/><circle cx="{a+3.5}" cy="164.500" r="2.200" fill="#fff"/>' for a in (95, 145)) + f'<path d="M84 141q10 -8 20 -3M136 138q10 -5 20 3" fill="none" stroke="#2b2a33" stroke-width="3.800" {W}/>',
         "wow": "".join(f'<circle cx="{a}" cy="158" r="13" fill="#fff" stroke="#2b2a33" stroke-width="4"/><circle cx="{a}" cy="158" r="4.600" fill="#2b2a33"/>' for a in (95, 145)),
         "sly": f'<path d="M83 156q12 -9 24 0M133 156q12 -9 24 0" fill="none" stroke="#2b2a33" stroke-width="4.200" {W}/><circle cx="99" cy="161" r="5.400" fill="#2b2a33"/><circle cx="149" cy="161" r="5.400" fill="#2b2a33"/>'}
    M = {"smile": mouth("smile", 120, 180), "open": mouth("open", 120, 180), "o": mouth("o", 120, 180), "flat": mouth("flat", 120, 180),
         "whistle": f'<ellipse cx="124" cy="182" rx="5" ry="5.500" fill="#b4394e" stroke="#2b2a33" stroke-width="3.400"/>', "wavy": f'<path d="M106 183q5 -6 9.500 0t9.500 0 9.500 0" fill="none" stroke="#2b2a33" stroke-width="4" {W}/>',
         "tongue": f'<path d="M113 181v8a7 7 0 0 0 14 0v-8z" fill="#fb7185" stroke="#2b2a33" stroke-width="3" {W}/><path d="M104 178q16 9 32 0" fill="none" stroke="#2b2a33" stroke-width="4.600" {W}/>'}
    grp = lambda k, d: "".join(f'<g data-{k}="{n}">{v}</g>' for n, v in d.items())
    armR = limb("M0 0C8 5 11 15 8 27", cork, 14); armL = limb("M0 0C-8 5 -11 15 -8 27", cork, 14)
    strings = "".join(f"M{x} {80-dy}V{80+dy}" for x, dy in ((-13, 21), (-4.5, 27), (4.5, 27), (13, 21))) + "".join(f"M{-dx} {y}H{dx}" for y, dx in ((62, 15), (71, 20), (80, 21.5), (89, 20), (98, 15)))
    racket = (f'<path d="M0 0V54" stroke="{INK}" stroke-width="10" {W}/><path d="M0 24V54" stroke="#e5e7eb" stroke-width="3.400" {W}/>'
              f'<path d="M0 -6V20" stroke="{INK}" stroke-width="15" {W}/><path d="M0 -6V20" stroke="#ff9ecb" stroke-width="7" {W}/>'
              f'<ellipse cx="0" cy="80" rx="23" ry="29" fill="#ffffff" fill-opacity=".72"/><path d="{strings}" stroke="#9adfc6" stroke-width="2"/><ellipse cx="0" cy="80" rx="23" ry="29" fill="none" stroke="{INK}" stroke-width="10"/><ellipse cx="0" cy="80" rx="23" ry="29" fill="none" stroke="#7dd3fc" stroke-width="4.600"/>')
    rig = (f'<g data-p="legL">{leg(99)}</g><g data-p="legR">{leg(141)}</g><g data-p="torso"><g data-p="armL">{armL}</g><g data-p="hair">{hair}</g>{body}'
           f'<g data-p="face"><g data-p="eyes">{grp("e", E)}</g>{grp("m", M)}{cheeks(120, 177, 43)}<g data-p="blush">{cheeks(120, 177, 43, "#ff5d7e", .5)}</g></g>{band}<g data-p="pin">{pin}</g>'
           f'<g data-p="armR"><g data-p="racket">{racket}</g>{armR}</g></g>')
    # the little shuttle flies cork first, to the right
    bird = (f'<path d="M4 -6L-19 -13Q-23 -7 -20 0Q-23 7 -19 13L4 6Z" fill="#fff" stroke="{INK}" stroke-width="2.600" {W}/><path d="M2 -2L-19 -5M2 2L-19 5M-8 -9.500V9.500" stroke="#a7ecd0" stroke-width="1.800" {W}/>'
            f'<path d="M4 -6.500V6.500" stroke="#34d399" stroke-width="3.400"/><path d="M5 -6.500h2a6.500 6.500 0 0 1 0 13h-2z" fill="{cork}" stroke="{INK}" stroke-width="2.600" {W}/>')
    star5 = lambda c: f'<path d="M0 -9l2.700 5.600 6.200 .8 -4.500 4.300 1.100 6.100 -5.500 -3 -5.500 3 1.100 -6.100 -4.500 -4.300 6.200 -.8z" fill="{c}" stroke="{INK}" stroke-width="2" {W}/>'

    # things he plays with, each drawn around the point that holds it
    o = lambda w=2.6: f'stroke="{INK}" stroke-width="{w}" {W}'
    props = {
        "coin": f'<circle r="11" fill="#fde047" {o(2.8)}/><circle r="6.800" fill="#facc15"/><path d="M0 -4.800l1.400 3 3.300 .4 -2.400 2.300 .6 3.200 -2.900 -1.600 -2.900 1.600 .6 -3.200 -2.400 -2.300 3.300 -.4z" fill="#d97706"/>',
        "fish": f'<path d="M-10 0l-9 -7q3 7 0 14z" fill="#f9a8d4" {o(1.8)}/><path d="M-12 0q11 -12 24 0q-13 12 -24 0z" fill="#fbcfe8" {o(1.8)}/><circle cx="5" cy="-2" r="1.900" fill="#2b2a33"/><path d="M-3 -4q3 4 0 8" fill="none" stroke="#f472b6" stroke-width="1.800" {W}/>',
        "sock": f'<path d="M-6 -12h11v12q0 3 3 4l5 3q4 6 -3 7h-9q-7 -1 -7 -8z" fill="#bae6fd" {o(2)}/><path d="M-6 -7.500H5M-6 -3H5" stroke="#38bdf8" stroke-width="2.200" {W}/><circle cx="8" cy="9" r="2.600" fill="#ffe8cf" stroke="{INK}" stroke-width="1.600"/>',
        "cloud": f'<path d="M-24 9q-10 -1 -8 -10q2 -7 10 -6q3 -12 15 -10q6 -9 17 -3q6 4 5 10q12 -1 13 9q0 9 -10 10z" fill="#f1f5f9" {o()}/><path d="M-8 -1l6 1M12 -1l-6 1" stroke="#2b2a33" stroke-width="2.400" {W}/><path d="M-3 5q5 -4 9 0" fill="none" stroke="#2b2a33" stroke-width="2" {W}/>',
        "broom": f'<path d="M0 -34V10" stroke="{INK}" stroke-width="6.400" {W}/><path d="M0 -34V10" stroke="#fdba74" stroke-width="2.600" {W}/><path d="M-6 8h12l5 16h-22z" fill="#fde68a" {o()}/><path d="M-4 13l-2 8M0 13v8M4 13l2 8" stroke="#d97706" stroke-width="1.500" {W}/><path d="M-6.500 10.500h13" stroke="#f472b6" stroke-width="3.200" {W}/>',
        "fly": f'<ellipse cx="-3" cy="-5" rx="3" ry="5" transform="rotate(-28 -3 -5)" fill="#e0f2fe" stroke="{INK}" stroke-width="1.200"/><ellipse cx="3" cy="-5" rx="3" ry="5" transform="rotate(28 3 -5)" fill="#e0f2fe" stroke="{INK}" stroke-width="1.200"/><ellipse rx="4.600" ry="3.600" fill="#475569" stroke="{INK}" stroke-width="1.400"/><path d="M4 1l5 3" stroke="{INK}" stroke-width="1.400" {W}/><circle cx="2.400" cy="-1" r="1.100" fill="#fff"/>',
        "ufo": f'<path d="M-15 -4q1 -17 15 -17t15 17z" fill="#e0f2fe" {o()}/><ellipse rx="33" ry="9.500" fill="#c4b5fd" {o()}/><path d="M-25 -1q25 9 50 0" fill="none" stroke="#ede9fe" stroke-width="2.600" {W}/><g fill="#fde047" stroke="{INK}" stroke-width="1.400"><circle cx="-17" cy="4" r="2.800"/><circle cy="6" r="2.800"/><circle cx="17" cy="4" r="2.800"/></g>',
        "cloth": f'<path d="M-36 -26q36 -24 72 0q-1 34 6 62q-9 -8 -14 -1q-8 -7 -14 0q-7 -6 -14 0q-7 -6 -14 0q-6 -7 -14 0q-5 -7 -14 1q7 -28 6 -62z" fill="#8a7bff" {o(3)}/><path d="M-20 -16q-2 20 -6 38M2 -20v42M22 -16q2 20 6 38" fill="none" stroke="#6d5ef0" stroke-width="2.600" {W}/><g fill="#fde047"><path d="M-8 -6l1.500 3.500 3.700 .4 -2.800 2.500 .8 3.700 -3.200 -1.900 -3.200 1.900 .8 -3.700 -2.800 -2.500 3.700 -.4z"/><path d="M14 8l1.200 2.900 3.100 .3 -2.300 2.100 .7 3.100 -2.700 -1.600 -2.700 1.600 .7 -3.100 -2.300 -2.100 3.100 -.3z"/></g>',
        "photo": f'<rect x="-13" y="-16" width="26" height="31" rx="3" fill="#fff" {o(2.200)}/><rect x="-9.500" y="-12.500" width="19" height="18" rx="2" fill="#d3f5e8"/><path d="M-6 -3l-2 -8h16l-2 8z" fill="#fff" stroke="{INK}" stroke-width="1.300"/><path d="M-6.500 -3h13" stroke="#34d399" stroke-width="2"/><path d="M-6 -2h12q1 7.500 -6 7.500t-6 -7.500z" fill="{cork}" stroke="{INK}" stroke-width="1.300"/><path d="M-3.500 1q1 -1.500 2 0M1.500 1q1 -1.500 2 0" fill="none" stroke="#2b2a33" stroke-width="1.100" {W}/>',
        "marker": f'<path d="M-3 0l3 -7 3 7v15h-6z" fill="#8a7bff" {o(2)}/><path d="M-3 0h6" stroke="{INK}" stroke-width="1.800"/><path d="M-1.200 -5l1.200 -3 1.200 3z" fill="{INK}"/>',
        "gun": f'<path d="M-6 -4h20v7h-9l-2 9h-7z" fill="#fb923c" {o(2.200)}/><rect x="-3" y="-11" width="11" height="7" rx="2.500" fill="#7dd3fc" {o(2)}/><path d="M14 -2.500h5v4h-5z" fill="#fde047" {o(1.800)}/>',
        "chick": f'<path d="M-6 -1l-3 -11q9 -5 18 0l-3 11z" fill="#fff" {o(1.700)}/><path d="M-2.500 -1.500l-1 -11M2.500 -1.500l1 -11" stroke="#a7ecd0" stroke-width="1.300"/><path d="M-6 -1h12q1.500 9.500 -6 9.500t-6 -9.500z" fill="{cork}" {o(1.700)}/><path d="M-6.500 -1.200h13" stroke="#34d399" stroke-width="2.600" {W}/><circle cx="-2.400" cy="3.400" r="1.100" fill="#2b2a33"/><circle cx="2.400" cy="3.400" r="1.100" fill="#2b2a33"/>',
        "phone": f'<rect x="-7" y="-13" width="14" height="25" rx="3.400" fill="#475569" {o()}/><circle cx="-2.600" cy="-8.500" r="2" fill="#bae6fd"/>',
        "gum": '<circle r="20" fill="#f9a8d4" fill-opacity=".72" stroke="#ec4899" stroke-width="2"/><path d="M-12 -8q3 -7 10 -8" fill="none" stroke="#fff" stroke-width="3.600" stroke-linecap="round"/>',
        "heart": f'<path d="M0 8C-14 -1 -9 -12 0 -5C9 -12 14 -1 0 8z" fill="#fb7185" {o(2.200)}/>',
        "bow": '<g fill="none" stroke-width="5" stroke-linecap="round"><path d="M-46 0a46 46 0 0 1 92 0" stroke="#fb7185"/><path d="M-41 0a41 41 0 0 1 82 0" stroke="#fbbf24"/><path d="M-36 0a36 36 0 0 1 72 0" stroke="#34d399"/><path d="M-31 0a31 31 0 0 1 62 0" stroke="#60a5fa"/></g>',
    }
    stars = [star5(c) for c in ("#facc15", "#f9a8d4", "#7dd3fc")]
    parts = {"BONG_RIG": rig, "BONG_BIRD": bird, "BONG_STARS": stars, "BONG_PROPS": props}
    return "// Drawn by tools/make_mascot.py — do not edit by hand.\n" + "".join(f"const {k} = {json.dumps(v)};\n" for k, v in parts.items())


def _svg(inner, box):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" fill="none">{inner}</svg>\n'


def main():
    drawn = files()
    if "--check" in sys.argv:
        bad = [n for n, t in drawn.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != t]
        if not RIG.exists() or RIG.read_text(encoding="utf-8") != rig_js():
            bad.append(RIG.name)
        if bad:
            sys.exit("Chạy lại python tools/make_mascot.py: " + ", ".join(bad))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in drawn.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(name, len(text))
    RIG.write_text(rig_js(), encoding="utf-8", newline="\n")
    print(RIG.name, RIG.stat().st_size)


if __name__ == "__main__":
    main()
