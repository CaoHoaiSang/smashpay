// Bông lives on the home screen (22/12/2026, owner approved the second trial and asked for more,
// "đừng cho người dùng đoán được"). No library: one SVG over the page, moved by a small rig
// (static/bong-rig.js). app.js loads this file only when he may show himself (petAllowed).
//
// He plays with real pieces of the page: they are moved with translate / rotate / scale only, keep
// their own click, and settle() puts every one of them back at once. Any touch of the page does that.
// Nothing here talks to the network, and he never touches amounts, debts or pay buttons.
(() => {
  const K = 0.31, FX = 120, FY = 243; // size on screen; the point between the feet
  const NS = "http://www.w3.org/2000/svg";
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const io = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
  const out = (t) => 1 - (1 - t) ** 3;
  const back = (t) => 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2;
  const inn = (t) => t * t;
  let rnd = Math.random; // a video or a test can ask for the same dice every time: BongPet.seed(7)

  // A real piece of the page that Bông may touch: it springs, squashes and always comes home.
  // Only translate / rotate / scale are set, so the element keeps its own transform and its click.
  function thing(el, o = {}) {
    const t = { el, x: 0, y: 0, vx: 0, vy: 0, r: 0, vr: 0, s: 0, vs: 0, z: 1, rest: 0, k: o.k || 210, c: o.c || 11, kr: o.kr || o.k || 210, cr: o.cr || o.c || 11, max: o.max || 99, hold: false, on: false };
    const rect = () => { const b = el.getBoundingClientRect(); return { x: b.x + b.width / 2 - t.x, y: b.y + b.height / 2 - t.y, w: b.width, h: b.height, l: b.x, t: b.y, b: b.bottom }; };
    t.home = () => { if (!t.on) t.at = rect(); return t.at; };
    t.snap = () => { t.on = t.hold = false; t.x = t.y = t.r = t.vx = t.vy = t.vr = t.s = t.vs = t.rest = 0; t.z = 1; el.style.translate = el.style.rotate = el.style.scale = el.style.transition = el.style.transformOrigin = ""; };
    t.wake = () => { t.home(); if (!t.on) { t.on = true; el.style.transition = "none"; if (o.origin) el.style.transformOrigin = o.origin; } };
    t.kick = (vx, vy, vr = 0, vs = 0) => { t.wake(); t.vx += vx; t.vy += vy; t.vr += vr; t.vs += vs; };
    t.step = (dt) => {
      if (!t.on) return;
      for (let i = 0; i < 4; i++) {
        const h = dt / 4;
        if (!t.hold) { t.vx += (-t.k * t.x - t.c * t.vx) * h; t.vy += (-t.k * t.y - t.c * t.vy) * h; t.vr += (-t.kr * (t.r - t.rest) - t.cr * t.vr) * h; t.x += t.vx * h; t.y += t.vy * h; t.r += t.vr * h; }
        t.vs += (-420 * t.s - 13 * t.vs) * h; t.s += t.vs * h;
      }
      t.s = clamp(t.s, -0.3, 0.3); if (!t.hold) t.r = clamp(t.r, -t.max, t.max);
      const still = !t.hold && !t.rest && Math.abs(t.x) + Math.abs(t.y) + Math.abs(t.r) < 0.06 && Math.abs(t.vx) + Math.abs(t.vy) + Math.abs(t.vr) < 1 && Math.abs(t.s) < 0.002 && t.z === 1;
      if (still) return t.snap();
      el.style.translate = `${t.x.toFixed(2)}px ${t.y.toFixed(2)}px`; el.style.rotate = `${t.r.toFixed(2)}deg`; el.style.scale = `${(t.z * (1 - t.s * 0.6)).toFixed(3)} ${(t.z * (1 + t.s)).toFixed(3)}`;
    };
    return t;
  }

  function create({ ground, right, things = () => ({}) }) {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("id", "bong-pet");
    svg.setAttribute("aria-hidden", "true");
    svg.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:99990;overflow:visible";
    svg.innerHTML = `<clipPath id="bong-cut"><rect x="-99" y="-999" width="9999" height="1"/></clipPath><g data-s="pins"></g><g data-s="hole"></g><ellipse data-s="shadow" fill="#0b3b30"/><g data-s="stage"><g data-s="pet">${BONG_RIG}</g></g><path data-s="trail"/><g data-s="fx"></g><g data-s="bird">${BONG_BIRD}</g><g data-s="zzz"></g><g data-s="coin">${BONG_PROPS.coin}</g><g data-s="cords"></g><g data-s="props"></g>`;
    document.body.appendChild(svg);
    const part = Object.fromEntries([...svg.querySelectorAll("[data-p]")].map((e) => [e.dataset.p, e]));
    const layer = Object.fromEntries([...svg.querySelectorAll("[data-s]")].map((e) => [e.dataset.s, e]));

    const P = { x: 74, up: -70, lean: 0, sq: 0, turn: 0, legL: 0, legR: 0, liftL: 0, liftR: 0, aL: 22, aR: 22, w: 0, rk: 0, gx: 0, gy: 0, eye: "open", mouth: "smile", blink: 0, fl: 0, z: 1, rot: 0, cut: null, off: false }; // fl: the floor he stands on, above the bar · z: how close to the glass · cut: hidden below this line
    const H = { s: 0, v: 0, st: 0, sv: 0, px: P.x, pu: P.up, vx: 0, vu: 0 }; // hair lags behind the body
    const bird = { on: false, x: 0, y: 0, r: 0, trail: [], hot: 0 };
    const coin = { on: false, x: 0, y: 0, r: 0, z: 1 }, known = new Map();
    const cardEls = () => (things().cards || []).filter((el) => el && el.offsetHeight > 40);
    const T = (name) => { const all = things(), nth = /^(tab|card)(\d)$/.exec(name), el = !nth ? all[name] : nth[1] === "tab" ? (all.tabs || [])[nth[2]] : cardEls()[nth[2]]; if (!el) return null; if (nth) name = nth[1]; for (const k of known.keys()) if (!k.isConnected) known.delete(k); if (!known.has(el)) known.set(el, thing(el, { fab: { k: 190, c: 9, max: 400 }, bell: { origin: "50% 8%", kr: 520, cr: 4.2, max: 34 }, card: { k: 260, c: 8, kr: 240, cr: 6, max: 2.4 }, ring: { max: 9999 }, tab: { k: 300, c: 14 }, title: { origin: "0% 60%", kr: 90, cr: 3.4, max: 40 } }[name] || {})); return known.get(el); };
    const cards = () => cardEls().map((el, i) => T("card" + i).home());
    let carry = null, blush = 0, gone = false, asked = 0; // gone: the + is away from its place
    let props = [], cords = [], pins = [], force = {}; const picked = {};
    let fx = [], time = 0, nextBlink = 1.2, breathe = 1, main = null, extra = [], sleep = 0;

    const gy = () => ground() - P.fl;
    // One of several endings; the one just seen is unlikely to come twice in a row.
    function pick(name, from) {
      const list = Array.isArray(from), bag = {}; if (force[name] !== undefined) return list ? from[force[name]] : force[name];
      for (const k in from) bag[k] = (list ? 1 : from[k]) * (k === picked[name] ? 0.15 : 1); const k = drawOne(bag, rnd); picked[name] = k; return list ? from[k] : k;
    }
    const chance = (name, p) => pick(name, { yes: p, no: 1 - p }) === "yes";
    // where a point of the drawing sits on screen, body lean and jump included
    function at(px, py) {
      const turn = (x, y, cy, deg) => { const a = (deg * Math.PI) / 180, dx = x - 120, dy = y - cy; return [120 + dx * Math.cos(a) - dy * Math.sin(a), cy + dx * Math.sin(a) + dy * Math.cos(a)]; };
      const [lx, ly] = turn(px, py, 220, P.lean), [rx, ry] = P.rot ? turn(lx, ly, 150, P.rot) : [lx, ly];
      return [P.x + (rx - FX) * K * P.z, gy() - P.up + (ry - FY) * K * P.z];
    }
    const rot = (x, y, deg) => { const a = (deg * Math.PI) / 180; return [x * Math.cos(a) + y * Math.sin(a), -x * Math.sin(a) + y * Math.cos(a)]; };
    function headAt(aR = P.aR, w = P.w) {
      const [hx, hy] = rot(8, 27, aR), [rx, ry] = rot(0, 80, aR + w);
      return at(174 + hx + rx, 170 + hy + ry);
    }
    const handL = () => { const [x, y] = rot(-8, 27, -P.aL); return at(66 + x, 170 + y); };

    // ---- small movements, written as generators; each yields once a frame ----
    function* tw(d, fn, e = io) { let t = 0; while (t < d) { fn(e(clamp(t / d, 0, 1))); t += yield; } fn(1); }
    function* to(d, goal, e = io) { const from = {}; for (const k in goal) from[k] = P[k]; yield* tw(d, (t) => { for (const k in goal) P[k] = mix(from[k], goal[k], t); }, e); }
    function* wait(s) { while (s > 0) s -= yield; }
    function* par(...gs) { let live = gs, dt = 0; live.forEach((g) => g.next()); while (live.length) { dt = yield; live = live.filter((g) => !g.next(dt).done); } }
    const bg = (g) => { g.next(); extra.push(g); };
    // what one hears of it (static/bong-sound.js); ear is set by whoever listens — nobody, until he is touched
    const hear = (name, x = P.x, o) => { api.ear?.(name, { pan: (x / innerWidth) * 1.4 - 0.7, ...o }); };
    const look = (x, y, d = 0.18) => to(d, { gx: x, gy: y });
    function* walk(x, speed = 62) {
      const dir = Math.sign(x - P.x) || 1, from = P.x, run = speed > 120;
      yield* to(0.12, { turn: dir, lean: dir * (run ? 9 : 4), gx: dir * 2 });
      let ph = 0, foot = 0;
      while ((x - P.x) * dir > 0) {
        const dt = yield, ease = clamp(Math.min(Math.abs(P.x - from), Math.abs(x - P.x)) / 14, 0.35, 1), v = speed * ease;
        P.x += dir * v * dt; ph += (v * dt) / (run ? 9.5 : 6.2);
        const s = Math.sin(ph), c = Math.cos(ph); if (run && Math.floor(ph / 3.142) > foot) { foot++; hear("step", P.x, { gain: 0.6, pitch: foot % 2 ? 1 : 1.12 }); }
        P.legL = s * (run ? 34 : 20) * dir; P.legR = -P.legL; P.liftL = Math.max(0, c) * (run ? 13 : 8); P.liftR = Math.max(0, -c) * (run ? 13 : 8);
        P.up = Math.abs(s) * (run ? 5 : 2.4); P.aL = 26 + s * (run ? 34 : 18); if (P.rk < 0.5) P.aR = 26 - s * (run ? 34 : 18);
      }
      P.x = x;
      yield* to(0.16, { legL: 0, legR: 0, liftL: 0, liftR: 0, up: 0, lean: 0, aL: 22, ...(P.rk < 0.5 ? { aR: 22 } : {}) });
    }
    function* hop(h = 26, d = 0.42, between) {
      yield* to(0.1, { sq: -0.16 }, out); hear("hop", P.x, { pitch: 0.9 + h / 90 });
      yield* par(tw(d, (t) => { P.up = 4 * h * t * (1 - t); }, (t) => t), to(d * 0.35, { sq: 0.12 }, out), ...(between ? [between] : []));
      P.sq = -0.17; yield* to(0.22, { sq: 0 }, back);
    }
    function* wave(n = 3) {
      P.mouth = "open"; yield* to(0.16, { aR: 140, lean: -3 }, back);
      for (let i = 0; i < n; i++) { yield* to(0.13, { aR: 112 }); yield* to(0.13, { aR: 148 }); }
      yield* to(0.2, { aR: 22, lean: 0 }); P.mouth = "smile";
    }

    // ---- shuttle: quick off the strings, then slows and drops, as a real one does ----
    function* fly(p0, p1, p2, d, e = (t) => 1 - (1 - t) ** 1.7, seen = true) {
      bird.on = true;
      yield* tw(d, (t) => {
        const u = 1 - t, x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1];
        const dx = 2 * u * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0]), dy = 2 * u * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1]);
        bird.x = x; bird.y = y; if (dx || dy) bird.r = (Math.atan2(dy, dx) * 180) / Math.PI;
        if (seen) P.gx = clamp((x - P.x) / 26, -4.5, 4.5); if (seen) { P.gy = clamp((y - gy() + 30) / 40, -5, 2); P.turn = mix(P.turn, clamp((x - P.x) / 90, -1, 1), 0.12); }
      }, e);
    }
    const pop = (x, y, n = 6, big = 1) => { for (let i = 0; i < n; i++) fx.push({ kind: "ray", x, y, a: (i / n) * 6.283 + 0.3, t: 0, d: 0.26, big }); };
    const stars = (x, y, n = 5, v = 70) => { for (let i = 0; i < n; i++) fx.push({ kind: "star", x, y, vx: (i - (n - 1) / 2) * v * 0.55 + (rnd() - 0.5) * 20, vy: -v * (1.1 + rnd() * 0.6), r: rnd() * 90, c: i % 3, t: 0, d: 0.95 }); };
    const word = (x, y, text, c = "#047857") => { hear("say", x, { text }); fx.push({ kind: "word", x: clamp(x, 34, innerWidth - 34), y, text, c, t: 0, d: 0.75, r: (rnd() - 0.5) * 16 }); };
    const sweat = (n = 3) => { for (let i = 0; i < n; i++) fx.push({ kind: "drop", x: P.x + (n === 1 ? 23 : (i - (n - 1) / 2) * 15), y: gy() - P.up - 62, vx: (i - (n - 1) / 2) * 46, vy: -58 - rnd() * 22, t: 0, d: 0.7 }); };
    let tune = 0;
    const note = (aloud = true) => { if (aloud) hear("whistle", P.x, { pitch: [1, 1.26, 1.125, 1.5, 1.335][tune++ % 5] }); fx.push({ kind: "note", x: P.x + 12, y: gy() - P.up - 26, t: 0, d: 1.1, c: ["#8a7bff", "#ec6aa9", "#2f9be6"][fx.length % 3], s: rnd() }); };
    const finger = (x, y) => fx.push({ kind: "tap", x, y, t: 0, d: 0.55 });
    const HIT = { over: [152, 2], up: [104, 40] };
    function* swing(kind, dur = 0.11) { // ends exactly at contact
      if (kind === "up") yield* to(dur, { aR: HIT.up[0], w: HIT.up[1], lean: -5, sq: 0.05 }, inn);
      else yield* to(dur, { aR: HIT.over[0], w: HIT.over[1], lean: 6, sq: 0.06 }, inn);
    }
    const follow = (kind) => { hear("racket", P.x, { pitch: kind === "up" ? 0.88 : 1 }); return (kind === "up" ? to(0.2, { aR: 168, w: 48, lean: -8 }, out) : to(0.17, { aR: 48, w: -46, lean: 13 }, out)); };
    const cock = (kind, d = 0.2) => (kind === "up" ? to(d, { aR: 26, w: -74, lean: 7 }) : to(d, { aR: 158, w: 86, lean: -9 }));

    function* takeRacket() {
      P.eye = "happy"; bg(tw(0.34, (t) => { P.rk = t; }, back)); yield* to(0.26, { aR: 132, w: 30, turn: 0.4 }, back); const [x, y] = headAt(); pop(x, y, 7, 0.8);
      yield* wait(0.28); P.eye = "open"; yield* to(0.2, { aR: 58, w: 62 });
    }
    function* serve() {
      bird.on = true; bird.trail = []; const [a, b] = ((P.aL = 60), handL()); bird.x = a; bird.y = b - 6; bird.r = 90;
      yield* par(to(0.34, { aL: 74, gx: -2, gy: 1, turn: 0.2 }), cock("up", 0.34));
      // drop the shuttle in front, swing up through it
      const save = { ...P }; P.lean = -5; const c = headAt(...HIT.up); Object.assign(P, save);
      const from = handL();
      yield* par(fly([from[0], from[1] - 6], [(from[0] + c[0]) / 2, from[1] - 78], c, 0.5, (t) => t), (function* () { yield* wait(0.39); yield* swing("up"); })());
      return c;
    }
    function* rally() {
      const W = innerWidth, off = W + 46;
      yield* takeRacket();
      const c = yield* serve(); pop(c[0], c[1], 7); stars(c[0], c[1], 3, 46); P.mouth = "open"; bird.hot = 0.4;
      yield* par(fly(c, [c[0] + 120, 70], [off, 250], 0.95), follow("up"), (function* () { yield* wait(0.1); yield* hop(12, 0.3); })());
      bird.on = false; P.mouth = "smile"; yield* to(0.24, { aR: 62, w: 60, lean: 0, aL: 30, gx: 4, gy: -2, turn: 1 });
      yield* wait(0.35);
      // it comes back: run under it, jump, smash
      const goal = Math.min(P.x + 74, right() - 26), save = { ...P }; Object.assign(P, { x: goal, up: 40, lean: 6 }); const hit = headAt(...HIT.over); Object.assign(P, save);
      P.eye = "open"; P.mouth = "o";
      const T0 = time, dur = 1.75;
      yield* par(fly([off, 210], [W * 0.78, 96], hit, dur, (t) => t ** 0.92), (function* () {
        yield* wait(0.26); yield* walk(goal, 150); P.mouth = "flat"; yield* cock("over", 0.16);
        while (time - T0 < dur - 0.36) yield;
        yield* to(0.1, { sq: -0.18 }, out); bg(tw(0.52, (t) => { P.up = 160 * t * (1 - t); }, (t) => t));
        yield* to(0.13, { sq: 0.13 }, out); yield* swing("over", 0.12);
      })());
      pop(bird.x, bird.y, 9, 1.5); stars(bird.x, bird.y, 4, 60); P.mouth = "open"; P.eye = "happy"; bird.hot = 1;
      yield* par(fly([bird.x, bird.y], [(bird.x + off) / 2, bird.y + 50], [off, gy() - 170], 0.36, (t) => t), follow("over"));
      bird.on = false; bird.hot = 0; yield* wait(0.1); P.sq = -0.16; yield* to(0.24, { sq: 0, lean: 0, aR: 60, w: 60 }, back);
      yield* wait(0.45); P.eye = "open"; P.mouth = "smile";
      yield* par(putAway(), wait(0.3));
    }
    function* putAway() { bg(tw(0.2, (t) => { P.rk = Math.min(P.rk, 1 - t); })); yield* to(0.2, { aR: 22, w: 0, aL: 22, lean: 0, sq: 0, turn: 0, gx: 0, gy: 0 }); bird.on = false; bird.trail = []; P.eye = "open"; P.mouth = "smile"; }
    function* bonk(from, mid, seen) {
      yield* fly(from, mid, [P.x, gy() - 218 * K], 0.72, (t) => t ** 1.25, seen);
      pop(bird.x, bird.y, 6); word(P.x + 26, gy() - 84, "cộc!", "#b45309"); stars(P.x, gy() - 74, 6, 86); P.eye = "ouch"; P.mouth = "flat"; P.sq = -0.26; const b = [bird.x, bird.y];
      yield* par(to(0.36, { sq: 0 }, back), to(0.2, { aR: 66, w: 66, aL: 40, gy: 0, lean: 0 }), fly(b, [b[0] - 18, b[1] - 74], [b[0] - 40, gy() - 7], 0.62, (t) => t));
      bird.r = 160; P.gx = 0; P.gy = 0; yield* wait(0.3); P.eye = "happy"; P.mouth = "open"; for (let i = 0; i < 3; i++) { yield* to(0.1, { sq: 0.05, lean: 3 }); yield* to(0.1, { sq: -0.05, lean: -3 }); }
      yield* to(0.14, { lean: 0, sq: 0 }); yield* wait(0.2); pop(bird.x, bird.y, 5, 0.6);
    }
    // Smash into the +, off it to the bell, down on a ring, and back on his own head.
    function* pinball() {
      const fab = T("fab"), bell = T("bell"), ring = T("ring"), f = fab.home(), R = f.w / 2;
      yield* par(to(0.2, { turn: 0.6, gx: 4, gy: 1, lean: -4 }), cock("over", 0.24)); P.mouth = "flat"; yield* wait(0.12);
      bird.on = true; bird.trail = []; const save = { ...P }; Object.assign(P, { up: 26, lean: 6 }); const c = headAt(...HIT.over); Object.assign(P, save);
      const from = handL(); P.aL = 70;
      yield* par(fly([from[0], from[1] - 6], [mix(from[0], c[0], 0.6), c[1] - 92], c, 0.72, (t) => t), (function* () { yield* wait(0.34); yield* to(0.08, { sq: -0.16 }, out); bg(tw(0.52, (t) => { P.up = 104 * t * (1 - t); }, (t) => t)); yield* to(0.12, { sq: 0.12 }, out); yield* swing("over", 0.12); })());
      pop(bird.x, bird.y, 9, 1.4); P.eye = "happy"; P.mouth = "open"; bird.hot = 1;
      const hit = [f.x - R * 0.86, f.y - R * 0.52];
      yield* par(fly([bird.x, bird.y], [mix(bird.x, hit[0], 0.5), mix(bird.y, hit[1], 0.5) + 4], hit, 0.2, (t) => t), follow("over"));
      fab.kick(330, 150, 260, -6.5); pop(hit[0], hit[1], 9, 1.6); word(hit[0] - 20, hit[1] - 22, "bốp!"); bird.hot = 0.4;
      // he already thinks he won
      bg((function* () { P.sq = -0.16; yield* to(0.22, { sq: 0, lean: 0, aR: 150, w: 10, aL: 150, turn: 0, gx: 0, gy: 0 }, back); while (bird.on && P.eye === "happy") { yield* to(0.13, { up: 7 }, out); yield* to(0.13, { up: 0 }, inn); } P.up = 0; })());
      const b = bell && bell.home(), g = ring && ring.home(); let at = hit;
      if (b) {
        const p = [b.x - 2, b.y + b.h / 2 + 6]; yield* fly(at, [hit[0] - 8, mix(hit[1], p[1], 0.62)], p, 0.6, (t) => 1 - (1 - t) ** 1.35, false);
        bell.kick(0, -30, 1150, 0); pop(p[0], p[1], 8, 1.3); word(p[0] - 34, p[1] + 22, "keng!", "#b45309"); at = p;
      }
      if (g) {
        const p = [g.x - 3, g.y - g.h / 2 - 5]; yield* fly(at, [mix(at[0], p[0], 0.75), at[1] + 26], p, 0.62, (t) => t ** 1.5, false);
        ring.wake(); ring.hold = true; bg((function* () { yield* tw(1.5, (t) => { ring.r = -1080 * t; }, (t) => 1 - (1 - t) ** 3); ring.r = 0; ring.hold = false; })()); pop(p[0], p[1], 6); word(p[0] - 32, p[1] - 12, "xoẹt!", "#2563eb"); at = p;
      }
      yield* wait(0.02); P.up = 0; yield* bonk(at, [mix(at[0], P.x, 0.45), at[1] - 74], false); yield* putAway();
    }

    // ---- the + is his favourite toy. It never stops working: a tap on it, or on its empty place, still opens it. ----
    const above = (R) => { const [x, y] = at(120, 26); return [x, y - R + 3]; };
    const holdUp = (t, gap = 0) => { const f = t.home(); return (dt) => { const [x, y] = above(f.h / 2 * t.z), q = Math.min(1, dt * 20); t.x += (x - f.x - t.x) * q; t.y += (y - gap - f.y - t.y) * q; t.r += (P.lean * 1.4 + Math.sin(time * 9) * 3 - t.r) * q; }; };
    const behind = (t) => { const f = t.home(); return (dt) => { const q = Math.min(1, dt * 16); t.x += (P.x + 1 - f.x - t.x) * q; t.y += (gy() - f.h / 2 - 1 - f.y - t.y) * q; t.r += (Math.sin(time * 3) * 4 - t.r) * q; }; };
    function* sneak(x) { P.eye = "sly"; const dir = Math.sign(x - P.x); yield* walk(P.x + (x - P.x) * 0.45, 74); yield* to(0.1, { turn: 0, gx: 0 }); P.eye = "wow"; P.mouth = "flat"; yield* wait(0.5); P.eye = "innocent"; P.mouth = "whistle"; note(); yield* wait(0.55); P.eye = "sly"; P.mouth = "smile"; yield* walk(x, 74); yield* to(0.12, { turn: dir * 0.4 }); }
    function* steal(to_ = 108) {
      asked = 0;
      const t = T("fab"), f = t.home(); yield* sneak(f.x - f.w * 0.78); yield* wait(0.1); t.wake();
      // takes hold, tugs, it pops out
      yield* to(0.16, { aR: 96, aL: 30, lean: 8, turn: 0.8 }); for (let i = 0; i < 2; i++) { yield* to(0.11, { lean: -4, sq: 0.05 }, out); t.kick(-150, 0, -120, 1.2); yield* to(0.12, { lean: 8, sq: 0 }); }
      t.hold = true; gone = true; pop(f.x, f.y, 8, 2.2); word(f.x, f.y + 8, "póc!"); carry = holdUp(t); P.eye = "happy"; P.mouth = "open"; yield* to(0.2, { aL: 150, aR: 150, lean: 0, sq: -0.12, turn: 0 }, out); yield* to(0.16, { sq: 0 }, back); yield* wait(0.12);
      P.eye = "sly"; const w = walkHeld(to_); yield* w; yield* wait(0.12);
      carry = behind(t); P.eye = "innocent"; P.mouth = "whistle"; yield* to(0.22, { aL: 74, aR: 74, turn: 0, gx: 0, gy: 0, lean: 0 }, back);
    }
    function* walkHeld(x) { const keep = { aL: 150, aR: 150 }, dir = Math.sign(x - P.x); let ph = 0; yield* to(0.1, { turn: dir * 0.8, lean: dir * 6 }); while ((x - P.x) * dir > 0) { const dt = yield; P.x += dir * 128 * dt; ph += (128 * dt) / 7.4; const s = Math.sin(ph), c = Math.cos(ph); P.legL = s * 30 * dir; P.legR = -P.legL; P.liftL = Math.max(0, c) * 12; P.liftR = Math.max(0, -c) * 12; P.up = Math.abs(s) * 5; P.aL = keep.aL + s * 5; P.aR = keep.aR - s * 5; P.lean = dir * 5 + Math.sin(ph * 0.5) * 5; } P.x = x; yield* to(0.14, { legL: 0, legR: 0, liftL: 0, liftR: 0, up: 0, lean: 0, ...keep }); }
    function* whistle(s = 3) { let k = 0; while (s > 0) { note(); yield* to(0.26, { lean: k % 2 ? -4 : 4, gx: 0 }); yield* to(0.24, { lean: 0 }); if (k === 1) sweat(1); if (k === 2) { P.eye = "sly"; yield* wait(0.3); P.eye = "innocent"; s -= 0.3; } k++; s -= 0.5; } }
    // Caught. He may try something first; asked a second time he gives it back at once.
    function* giveBack() {
      const t = T("fab"), f = t.home(), how = asked++ ? "back" : pick("give", { back: 3, wrong: 3, no: 3 }); carry = carry || behind(t);
      if (how === "wrong") { P.eye = "innocent"; P.mouth = "smile"; const w = prop(pick("instead", ["sock", "fish", "coin"]), ...handR(), { z: 0.4 }); yield* par(to(0.18, { aR: 104, turn: 0.4 }, back), move(w, 0.2, { x: P.x + 34, y: gy() - 40, z: 1.3 }, back)); word(P.x + 34, gy() - 74, "nè!"); yield* wait(0.55); P.eye = "sly"; yield* wait(0.3); bg((function* () { yield* arc(w, 0.5, w.x + 60, gy() + 40, 60, 500); drop(w); })()); }
      if (how === "no") { P.eye = "closed"; P.mouth = "flat"; word(P.x, gy() - 90, "hông!", "#d6335b"); for (let i = 0; i < 5; i++) yield* to(0.09, { turn: i % 2 ? 1 : -1, lean: i % 2 ? 4 : -4 }); P.turn = 0; P.eye = "sly"; yield* wait(0.25); } P.eye = "wow"; P.mouth = "wavy"; blush = 1; sweat(3); word(P.x, gy() - 92, "á!", "#d6335b"); yield* hop(20, 0.3, to(0.1, { aL: 140, aR: 140 }, out));
      carry = holdUp(t); yield* to(0.14, { aL: 152, aR: 152, turn: 0.5, lean: -8, sq: -0.08 }); yield* wait(0.05); carry = null; const x0 = t.x, y0 = t.y, r0 = t.r;
      yield* par(to(0.16, { lean: 12, sq: 0.06, aL: 120, aR: 96 }, out), tw(0.46, (k) => { t.x = mix(x0, 0, k); t.y = mix(y0, 0, k) - 4 * 78 * k * (1 - k); t.r = mix(r0, 360, k); }, (k) => k));
      t.x = t.y = t.r = 0; t.hold = false; gone = false; t.kick(0, 190, 0, -7); pop(f.x, f.y + f.h / 2, 7, 1.8); word(f.x - 8, f.y - f.h / 2 - 12, "bụp!");
      P.eye = "sorry"; P.mouth = "smile"; yield* to(0.2, { aL: 22, aR: 150, lean: 0, sq: 0, turn: 0.2, gx: 0, gy: 0 }); for (let i = 0; i < 3; i++) { yield* to(0.1, { aR: 138 }); yield* to(0.1, { aR: 154 }); }
      yield* to(0.2, { lean: 14, aR: 40 }); yield* wait(0.25); yield* to(0.2, { lean: 0, aR: 22, turn: 0 }); blush = 0; P.eye = "open";
    }
    function* rollBack() { // nobody noticed: rolls it home like a wheel, then dusts his hands
      const t = T("fab"), f = t.home(); P.eye = "open"; P.mouth = "o"; yield* to(0.3, { sq: -0.08, aL: 16, aR: 16, gx: 0, gy: 3 }); yield* wait(0.25); yield* to(0.2, { sq: 0, gy: 0 }); P.mouth = "smile"; carry = null; const x0 = P.x; yield* walk(x0 - 34, 90); P.eye = "happy"; yield* to(0.16, { aR: 84, aL: 70, lean: 10, turn: 0.9 });
      const gap = f.x + t.x - P.x, goal = f.x - gap, start = t.x, ty = t.y; let ph = 0; while (P.x < goal) { const dt = yield; P.x = Math.min(goal, P.x + 105 * dt); t.x = P.x + gap - f.x; t.y = ty; t.r = ((t.x - start) / (f.w / 2)) * 57.3; ph += (105 * dt) / 7.4; P.legL = Math.sin(ph) * 28; P.legR = -P.legL; P.liftL = Math.max(0, Math.cos(ph)) * 9; P.liftR = Math.max(0, -Math.cos(ph)) * 9; }
      const r0 = t.r, r1 = Math.round(r0 / 90) * 90; yield* par(to(0.14, { legL: 0, legR: 0, liftL: 0, liftR: 0, lean: 0 }), tw(0.2, (k) => { t.x = mix(t.x, 0, k); t.y = mix(ty, 0, k); t.r = mix(r0, r1, k); })); t.x = t.y = t.r = 0; t.hold = false; gone = false; t.kick(0, 60, 0, -4); word(f.x, f.y - f.h / 2 - 12, "xong!");
      for (let i = 0; i < 3; i++) { yield* to(0.08, { aL: 60, aR: 60 }); yield* to(0.08, { aL: 40, aR: 40 }); } yield* to(0.16, { aL: 22, aR: 22, turn: 0 }); P.eye = "open"; yield* walk(P.x - 74, 80); yield* to(0.12, { turn: 0, gx: 0 });
    }
    // chin-ups on the edge of a card, which really bends under him
    function* gym(x) {
      const t = T("card" + (cards().length - 1)), c = t.home(), h = gy() - c.b; if (h < 62 || h > 150) return; yield* walk(x, 110); yield* look(0, -5); yield* wait(0.2); yield* to(0.12, { sq: -0.2, aL: 40, aR: 40 }, out);
      const top = h - 30; yield* par(to(0.24, { up: top, sq: 0.1 }, out), to(0.2, { aL: 152, aR: 152 }, out)); t.wake(); t.hold = false; t.kick(0, 120, 9, 0);
      const side = clamp((x - c.x) / (c.w / 2), -1, 1); let sag = 1, live = true; const pull = (dt) => { if (sag) { t.vy += 720 * sag * dt; t.vr += 170 * side * sag * dt; } }; carry = pull;
      yield* to(0.2, { sq: 0 }); P.eye = "ouch"; P.mouth = "flat"; blush = 0.7;
      for (let i = 0; i < 3; i++) { sag = 1.5; yield* par(to(0.34, { up: top + 13, aL: 118, aR: 118 }, out), to(0.3, { legL: 26, legR: -26 })); if (i) sweat(2); word(P.x + 34, gy() - P.up - 50, String(i + 1), "#8a7bff"); sag = 0.8; yield* par(to(0.26, { up: top, aL: 152, aR: 152 }), to(0.24, { legL: -14, legR: 14 })); }
      // arms give up
      P.eye = "wow"; P.mouth = "wavy"; yield* to(0.16, { aL: 70, lean: -12 }); yield* wait(0.2); sag = 0; carry = null; t.kick(0, -150, -side * 16, 0);
      yield* to(0.22, { up: 0, aL: 130, aR: 130, legL: 0, legR: 0, lean: 0 }, inn); P.sq = -0.3; word(P.x + 30, gy() - 60, "phịch!", "#b45309"); pop(P.x, gy() - 4, 6, 1.3); P.eye = "ouch"; yield* to(0.34, { sq: 0, aL: 22, aR: 22 }, back); yield* wait(0.2); blush = 0; P.eye = "happy"; P.mouth = "open"; yield* wait(0.35); P.eye = "open"; P.mouth = "smile"; P.gy = 0;
    }
    // borrows the cup out of the tab bar
    function* cup() {
      const t = T("tab3"), f = t.home(); yield* walk(f.x, 110); yield* look(0, 4); yield* wait(0.2); t.wake(); t.hold = true; yield* to(0.2, { sq: -0.24, aL: 10, aR: 10 }); let k = 0; const y0 = gy();
      carry = (dt) => { k = Math.min(1, k + dt / 0.42); const e = out(k), [x, y] = at(120, 22), z = mix(1, 1.5, e); t.z = z; t.x = mix(0, x - f.x, e) + P.lean * 0.5; t.y = mix(0, y - f.h * 0.5 * z - f.y, e); t.r = P.lean; };
      yield* to(0.34, { sq: 0.06, aL: 152, aR: 152, gy: -3 }, back); P.eye = "happy"; P.mouth = "open"; const [x, y] = at(120, 0); stars(x, y - 20, 7, 92); pop(x, y - 14, 9, 1.8); word(x - 44, y - 6, "vô địch!", "#b45309");
      for (let i = 0; i < 3; i++) yield* hop(i ? 15 : 24, 0.34, to(0.2, { lean: i % 2 ? -7 : 7 })); yield* to(0.12, { lean: 0 }); yield* wait(0.2); P.eye = "open"; P.mouth = "smile"; yield* look(0, 4, 0.1); carry = null; const s = { x: t.x, y: t.y, z: t.z };
      yield* par(to(0.26, { sq: -0.22, aL: 12, aR: 12 }), tw(0.3, (q) => { t.x = mix(s.x, 0, q); t.y = mix(s.y, 0, q); t.z = mix(s.z, 1, q); t.r = 0; }, inn)); t.x = t.y = t.r = 0; t.z = 1; t.hold = false; t.kick(0, 40, 0, -4); yield* to(0.24, { sq: 0, aL: 22, aR: 22, gy: 0 }, back);
    }
    // the coin really comes out of the "Tiền đã về!" message; he bites it to see if it is gold
    function* treasure(from) {
      yield* look(0, -5, 0.12); P.mouth = "o"; yield* wait(0.25); Object.assign(coin, { on: true, x: from[0], y: from[1], r: 0, z: 0.7 }); const spot = clamp(from[0] - 10, 40, right() - 30), end = [spot, gy() - 96];
      yield* par(tw(1.05, (t) => { coin.x = mix(from[0], end[0], t) + Math.sin(t * 6) * 10 * (1 - t); coin.y = mix(from[1], end[1], t * t); coin.r = t * 1500; coin.z = mix(0.7, 1.15, t); P.gx = clamp((coin.x - P.x) / 26, -4.5, 4.5); P.gy = -5; }, (t) => t), (function* () { yield* wait(0.1); yield* walk(spot, 170); yield* to(0.14, { aL: 152, aR: 152, turn: 0 }, out); })());
      pop(coin.x, coin.y, 8, 1.4); word(coin.x + 32, coin.y, "keng!", "#b45309"); P.eye = "happy"; P.mouth = "open"; P.sq = -0.14; carry = () => { const [x, y] = at(120, 14); coin.x = x; coin.y = y - 13; coin.r += 5; }; yield* to(0.22, { sq: 0 }, back); yield* hop(24, 0.36);
      carry = null; P.eye = "open"; const m = at(133, 184); yield* par(to(0.2, { aL: 22, aR: 118 }), tw(0.24, (t) => { coin.x = mix(coin.x, m[0] + 9, t); coin.y = mix(coin.y, m[1], t); coin.r = 0; })); P.eye = "ouch"; pop(m[0] + 8, m[1], 6, 0.8); word(m[0] + 34, m[1] - 8, "cạp!", "#d6335b"); yield* to(0.1, { lean: 5 }); yield* wait(0.4); P.eye = "wow"; yield* to(0.1, { lean: 0 }); yield* wait(0.25); P.eye = "happy"; P.mouth = "open"; stars(P.x, gy() - 74, 6, 86);
      const c0 = [coin.x, coin.y]; yield* par(to(0.2, { aR: 150 }), tw(0.44, (t) => { coin.x = mix(c0[0], P.x, t); coin.y = mix(c0[1], gy() - 62, t) - 4 * 56 * t * (1 - t); coin.r = t * 900; coin.z = mix(1.15, 0.5, t * t); }, (t) => t)); coin.on = false; P.sq = -0.1; yield* to(0.2, { sq: 0, aR: 150 }, back); yield* to(0.1, { aR: 134 }); yield* to(0.1, { aR: 152 }); yield* to(0.2, { aR: 22, turn: 0, gx: 0, gy: 0 }); P.eye = "open"; P.mouth = "smile";
    }
    function* pillow() { const t = T("fab"), f = t.home(); yield* walk(f.x - f.w / 2 - 13, 60); P.eye = "closed"; P.mouth = "o"; yield* to(0.2, { sq: 0.06 }); P.mouth = "open"; yield* wait(0.4); P.mouth = "o"; t.wake(); yield* to(0.5, { lean: 15, sq: -0.05, turn: 0.4, aL: 12, aR: 30, gx: 0, gy: 0 }); t.kick(40, 10, 40, -1.6); sleep = 1; carry = () => { t.on = true; t.vs = 0; t.s = Math.sin(time * 1.7) * 0.018; }; }
    function* appear(x = 74) {
      Object.assign(P, { x, up: -76, sq: 0 }); yield* to(0.4, { up: -14 }, back); yield* wait(0.45); yield* look(3.6, 0); yield* wait(0.3); yield* look(-3.6, 0); yield* wait(0.3); yield* look(0, -1, 0.1);
      yield* to(0.1, { up: -24 }); yield* tw(0.44, (t) => { P.up = mix(-24, 0, t) + 4 * 34 * t * (1 - t); P.sq = 0.1 * (1 - t); }, (t) => t); P.sq = -0.2; yield* to(0.26, { sq: 0 }, back);
    }
    function* duck() { yield* to(0.16, { up: -14, sq: 0.03, aR: 22, aL: 22, lean: 0, legL: 0, legR: 0, liftL: 0, liftR: 0 }, out); }
    function* rise() { yield* tw(0.42, (t) => { P.up = mix(-14, 0, t) + 4 * 24 * t * (1 - t); }, (t) => t); P.sq = -0.16; yield* to(0.24, { sq: 0 }, back); }
    function* nap() { P.eye = "closed"; P.mouth = "o"; sleep = 1; yield* to(0.5, { lean: -7, up: -3.5, sq: -0.07, aL: 12, aR: 12, gx: 0, gy: 0 }); }

    // ---- props and strings: things that are not on the page and leave with the trick ----
    const prop = (name, x, y, o = {}) => { const p = { g: BONG_PROPS[name] || name, x, y, r: 0, z: 1, o: 1, ...o }; props.push(p); return p; };
    const drop = (p) => { props = props.filter((x) => x !== p); };
    const handR = () => { const [x, y] = rot(8, 27, P.aR); return at(174 + x, 170 + y); };
    const move = (p, d, goal, e = io) => { const from = {}; for (const k in goal) from[k] = p[k]; return tw(d, (t) => { for (const k in goal) p[k] = mix(from[k], goal[k], t); }, e); };
    const arc = (p, d, x, y, h, spin = 0, e = (t) => t) => { const x0 = p.x, y0 = p.y, r0 = p.r; return tw(d, (t) => { p.x = mix(x0, x, t); p.y = mix(y0, y, t) - 4 * h * t * (1 - t); p.r = r0 + spin * t; }, e); };
    const puff = (x, y, n = 3, c = "#fff") => { for (let i = 0; i < n; i++) fx.push({ kind: "puff", x: x + (rnd() - 0.5) * 14, y: y + (rnd() - 0.5) * 8, vx: (rnd() - 0.5) * 60, vy: -14 - rnd() * 22, c, t: 0, d: 0.55 + rnd() * 0.25, s: 4 + rnd() * 4 }); };
    const hearts = (n = 3) => { hear("heart"); for (let i = 0; i < n; i++) fx.push({ kind: "heart", x: P.x + (i - (n - 1) / 2) * 17, y: gy() - P.up - 58, t: -i * 0.13, d: 1.1, s: rnd() }); };
    const land = (text = "phịch!") => { P.sq = -0.3; word(P.x + 30, gy() - 60, text, "#b45309"); pop(P.x, gy() - 4, 6, 1.3); };
    const quake = (v) => { ["fab", "bell", "ring", "title", "tab0", "tab1", "tab2", "tab3", "tab4", ...cards().map((_, i) => "card" + i)].forEach((n) => T(n)?.kick((rnd() - 0.5) * v * 2, -v * (0.5 + rnd()), (rnd() - 0.5) * v * (n.startsWith("card") ? 0.4 : 3), 0)); };
    const smile = () => { P.eye = "open"; P.mouth = "smile"; };
    const rest = (d = 0.2) => to(d, { aL: 22, aR: 22, lean: 0, sq: 0, turn: 0, gx: 0, gy: 0, legL: 0, legR: 0, liftL: 0, liftR: 0, w: 0 });
    // leaves the floor and comes down somewhere else, turning in the air when spin is not 0
    function* leap(x, h, d, spin = 0, e = (t) => t) { const x0 = P.x, u0 = P.up; hear("hop", x0, { pitch: 0.9 + h / 90 }); P.turn = Math.sign(x - x0) * 0.6; yield* tw(d, (t) => { P.x = mix(x0, x, t); P.up = mix(u0, 0, t) + 4 * h * t * (1 - t); P.rot = spin * t; }, e); P.rot = 0; P.up = 0; }
    function* fallTo(d = 0.4, spin = 0) { const f0 = P.fl, u0 = P.up, r0 = P.rot; yield* tw(d, (t) => { P.fl = f0 * (1 - t); P.up = u0 * (1 - t); P.rot = r0 + spin * t; }, inn); P.fl = P.up = 0; P.rot = 0; }

    // The tab icons are piano keys.
    function* piano() {
      const tune = pick("tune", [[0, 1, 2, 3], [3, 2, 1, 0], [0, 2, 1, 3, 2], [1, 1, 2, 3, 3, 2, 1], [0, 0, 2, 2, 3, 3, 2]]);
      yield* walk(T("tab" + tune[0]).home().x, 100); yield* look(0, 4); yield* wait(0.15); P.gy = 0; P.eye = "happy"; P.mouth = "open";
      for (const i of tune) {
        const k = T("tab" + i), f = k.home(); yield* leap(f.x, 24, 0.27); P.sq = -0.16; bg(to(0.16, { sq: 0 }, back));
        k.kick(0, 130, 0, -7); word(f.x + 5, gy() - 86, ["đô", "rê", "mi", "pha", "son"][i], ["#d6478d", "#b45309", "#047857", "#2563eb", "#6d5ef0"][i]); note(false); yield* wait(0.05);
      }
      const end = pick("piano", { boing: 3, bow: 2, slip: 2 });
      if (end === "boing") return yield* boing();
      if (end === "slip") { // the last key was not there
        yield* leap(P.x + (P.x > 150 ? -34 : 34), 30, 0.3); P.eye = "wow"; P.mouth = "wavy"; word(P.x + 24, gy() - 70, "ủa?", "#d6335b"); yield* to(0.2, { up: -72, aL: 150, aR: 150 }, inn); yield* wait(0.45); P.eye = "sorry"; yield* to(0.3, { up: -14 }, out); yield* wait(0.35); yield* rise(); return smile();
      }
      yield* to(0.2, { lean: 16, aL: 60, aR: 60 }); yield* wait(0.3); yield* rest(); smile();
    }
    // The + is a trampoline.
    function* boing() {
      const t = T("fab"), f = t.home(), top = gy() - (f.y - f.h / 2) - 4; smile(); yield* walk(f.x - f.w / 2 - 44, 130); yield* to(0.1, { sq: -0.2 }, out);
      const x0 = P.x; yield* tw(0.36, (k) => { P.x = mix(x0, f.x, k); P.up = top * k + 4 * 36 * k * (1 - k); P.sq = 0.08; P.aL = P.aR = 22 + 110 * k; }, (k) => k); P.eye = "happy"; P.mouth = "open";
      for (const h of pick("jumps", [[46, 120], [34, 70, 170], [150]])) { t.kick(0, 170, 0, -8); word(f.x - 40, f.y - f.h, "boing!", "#047857"); P.sq = -0.26; bg(to(0.2, { sq: 0.1 }, back)); yield* tw(0.26 + h / 300, (k) => { P.up = top + 4 * h * k * (1 - k); P.legL = 24 * Math.sin(k * 6.3); P.legR = -P.legL; }, (k) => k); }
      t.kick(0, 190, 0, -9); P.sq = -0.2; bg(to(0.2, { sq: 0 }, back)); const turns = pick("turns", [-360, -720, 360]); yield* leap(f.x - 130 - rnd() * 50, 150, 0.8, turns);
      if (chance("tada", 0.6)) { P.sq = -0.18; yield* to(0.24, { sq: 0, aL: 150, aR: 150 }, back); stars(P.x, gy() - 74, 5, 80); yield* wait(0.4); } else { land(); P.eye = "ouch"; P.mouth = "flat"; yield* wait(0.5); }
      yield* rest(); smile();
    }
    // Pumps the + up like a balloon. It never ends well.
    function* pump() {
      const t = T("fab"), f = t.home(); let size = 1; yield* walk(f.x - f.w / 2 - 22, 110); yield* to(0.14, { turn: 0.9, gx: 3 }); t.wake(); t.hold = true;
      const swell = (dt) => { t.z += (size - t.z) * Math.min(1, dt * 15); t.x = (1 - t.z) * f.w * 0.42; t.y = (1 - t.z) * f.h * 0.48; t.r = Math.sin(time * 24) * (t.z - 1) * 6; }; carry = swell;
      P.eye = "ouch"; P.mouth = "flat";
      for (let i = 0; i < 5; i++) { yield* to(0.14, { aR: 118, aL: 62, sq: 0.07, lean: -3 }); yield* to(0.1, { aR: 58, aL: 18, sq: -0.15, lean: 5 }, out); size += 0.13; t.vs -= 3; word(P.x - 4, gy() - 88, "phù!", "#2563eb"); blush = 0.2 * i; if (i > 2) sweat(2); }
      P.eye = "wow"; P.mouth = "wavy"; yield* rest(0.16); yield* wait(0.45); const end = pick("pump", { away: 3, bang: 2, float: 3 });
      if (end === "float") {
        carry = holdUp(t); gone = true; yield* to(0.16, { aL: 152, aR: 152 }); word(P.x - 40, gy() - 90, "ơ ơ ơ", "#d6335b"); const h = clamp(gy() - 300, 90, 210), x0 = P.x;
        yield* tw(1.9, (k) => { P.up = h * k; P.x = x0 - 96 * k + Math.sin(k * 9) * 12; P.legL = Math.sin(time * 11) * 28; P.legR = -P.legL; P.lean = Math.sin(k * 9) * 9; }); yield* look(0, 5); yield* wait(0.3); word(P.x + 44, gy() - P.up - 88, "xììì…", "#2563eb"); const z0 = t.z;
        yield* tw(1.1, (k) => { P.up = h * (1 - k); t.z = mix(z0, 1, k); P.x += Math.sin(time * 26) * 1.6; if (rnd() < 0.3) puff(P.x + 16, gy() - P.up - 110, 1, "#a7f3d0"); }); t.z = 1; land(); yield* rest(); carry = behind(t); blush = 0; P.eye = "innocent"; P.mouth = "whistle"; note(); yield* wait(0.5); return yield* rollBack();
      }
      carry = null; gone = true;
      if (end === "bang") {
        word(f.x - 46, f.y - 44, "ĐÙNG!", "#d6335b"); pop(f.x - 14, f.y - 14, 14, 3.4); stars(f.x - 20, f.y - 30, 7, 110); puff(f.x - 14, f.y - 10, 7); t.z = 0.001; quake(60); P.eye = "ouch"; blush = 0;
        yield* leap(P.x - 96, 52, 0.5, -360); land(); yield* wait(0.6); P.eye = "sorry"; P.mouth = "wavy"; yield* rest(0.16); yield* look(4, 0); yield* wait(0.5); P.eye = "wow"; word(f.x - 6, f.y - 20, "ú òa!"); // a new one sprouts
        yield* tw(0.5, (k) => { t.z = Math.max(0.001, k); t.x = 0; t.r = 0; t.y = (1 - k) * f.h * 0.5; }, back); t.z = 1; t.y = 0; t.hold = false; gone = false; t.kick(0, 60, 0, -4); P.eye = "happy"; P.mouth = "open"; hearts(2); yield* hop(20); return smile();
      }
      word(f.x - 40, f.y - 50, "xìììì!", "#2563eb"); P.eye = "wow"; blush = 0; const z0 = t.z, path = [[t.x, t.y]]; let r0 = t.r;
      for (let i = 0; i < 5; i++) path.push([(i % 2 ? 0.62 : 0.14) * innerWidth + rnd() * 70 - f.x, mix(gy() * 0.24, gy() - 130, rnd()) - f.y]); path.push([0, 0]);
      for (let i = 1; i < path.length; i++) yield* tw(0.25, (k) => { t.x = mix(path[i - 1][0], path[i][0], k); t.y = mix(path[i - 1][1], path[i][1], k) - Math.sin(k * 3.14) * 24; t.r = r0 + 250 * k; t.z = mix(z0, 0.8, (i - 1 + k) / (path.length - 1)); P.gx = clamp((f.x + t.x - P.x) / 26, -4.5, 4.5); P.gy = clamp((f.y + t.y - gy()) / 60, -5, 2); P.turn = clamp((f.x + t.x - P.x) / 90, -1, 1); if (k === 1) r0 += 250; else if (rnd() < 0.3) puff(f.x + t.x, f.y + t.y, 1, "#a7f3d0"); }, (k) => k);
      t.x = t.y = t.r = 0; t.z = 1; t.hold = false; gone = false; t.kick(0, 210, 0, -8); word(f.x - 8, f.y - f.h / 2 - 12, "bụp!"); pop(f.x, f.y + f.h / 2, 7, 1.8); yield* wait(0.35); P.eye = "innocent"; P.mouth = "whistle"; yield* rest(); note(); yield* wait(0.6); smile();
    }
    // Fishes in the tab bar. What bites is anybody's guess.
    function* fish() {
      const t = T("tab" + pick("where", [1, 2, 3])), f = t.home(); yield* walk(f.x - 52, 100); yield* to(0.14, { turn: 0.7 }); const rod = { a: -20 }, hook = { x: 0, y: 0 };
      const tip = () => { const [x, y] = handR(), a = (rod.a * Math.PI) / 180; return [x + 44 * Math.sin(a), y - 44 * Math.cos(a)]; }; [hook.x, hook.y] = tip();
      cords.push({ a: handR, b: tip, c: "#c2710c", w: 3.6 }, { a: tip, b: () => [hook.x, hook.y], c: "#64748b", w: 1.4, sag: 7 }); const free = (dt) => { const [x, y] = tip(); hook.x += (x - hook.x) * Math.min(1, dt * 14); hook.y += (y + 10 - hook.y) * Math.min(1, dt * 14); }; carry = free;
      yield* par(to(0.3, { aR: 128, lean: -7 }), move(rod, 0.3, { a: -62 })); carry = null; const deep = gy() + 14;
      yield* par(to(0.16, { aR: 92, lean: 7 }, out), move(rod, 0.18, { a: 48 }, out), arc(hook, 0.42, f.x, deep, 46)); word(f.x + 14, gy() - 14, "tõm!", "#2563eb"); splash(f.x);
      yield* to(0.2, { lean: 0, gx: 3, gy: 4 }); P.mouth = "whistle"; for (let i = 0, n = 2 + Math.floor(rnd() * 3); i < n; i++) { yield* move(hook, 0.3, { y: deep + 4 }); yield* move(hook, 0.3, { y: deep }); if (i === 1) note(); }
      P.eye = "wow"; P.mouth = "o"; t.kick(0, 120, 90, -5); for (let i = 0; i < 3; i++) { yield* move(rod, 0.09, { a: 66 }); yield* move(rod, 0.09, { a: 50 }); } const got = pick("fish", { icon: 3, fish: 3, sock: 2, monster: 2 });
      if (got === "monster") { // too strong: it pulls him in
        P.eye = "ouch"; P.mouth = "flat"; bg(move(hook, 0.9, { y: deep + 12 })); yield* par(to(0.9, { lean: -13, aR: 78 }), (function* () { const x0 = P.x; yield* tw(0.9, (k) => { P.x = x0 + 24 * k + Math.sin(k * 60) * 1.6; }, (k) => k); })()); sweat(3);
        P.eye = "wow"; cords = []; yield* par(leap(f.x, 40, 0.34, 60), wait(0)); word(f.x + 20, gy() - 26, "tõm!", "#2563eb"); splash(f.x, 7); P.up = -90; yield* wait(0.9); P.eye = "sorry"; P.mouth = "wavy"; yield* rest(0.05); yield* to(0.3, { up: -14 }, out); sweat(3); yield* wait(0.4); yield* rise(); yield* shake(); return smile();
      }
      P.eye = "ouch"; P.mouth = "flat"; const thingUp = got === "icon" ? null : prop(got, f.x, deep, { z: 1.25 }), y1 = gy() - 46; if (!thingUp) { t.wake(); t.hold = true; }
      const hang = () => { if (thingUp) { thingUp.x = hook.x; thingUp.y = hook.y + 12; thingUp.r = got === "fish" ? -90 + Math.sin(time * 26) * 24 : Math.sin(time * 5) * 12; } else { t.x = hook.x - f.x; t.y = hook.y + 12 - f.y; t.z = 1.3; t.r = Math.sin(time * 7) * 14; } }; carry = hang;
      yield* par(to(0.42, { lean: -9, aR: 122 }, back), move(rod, 0.4, { a: 26 }, back), move(hook, 0.42, { y: y1 }, back)); splash(f.x); smile(); yield* look(4, -1); yield* wait(0.35);
      if (got === "icon") { P.eye = "innocent"; P.mouth = "flat"; word(P.x + 4, gy() - 88, "?", "#6d5ef0"); yield* to(0.2, { lean: 7 }); yield* wait(0.5); yield* par(to(0.4, { lean: 0, aR: 92 }), move(hook, 0.4, { y: f.y - 12 })); carry = null; t.x = t.y = t.r = 0; t.z = 1; t.hold = false; t.kick(0, 60, 0, -4); word(f.x, gy() - 14, "cạch!"); cords = []; yield* rest(); return smile(); }
      cords = []; carry = null;
      if (got === "fish") { P.eye = "happy"; P.mouth = "open"; thingUp.r = 0; yield* par(arc(thingUp, 0.3, P.x + 21, gy() - 34, 20), to(0.2, { aR: 92, aL: 60, lean: 0 })); hearts(3); yield* wait(0.75); yield* par(to(0.2, { aR: 140 }, out), arc(thingUp, 0.55, f.x + 6, gy() + 26, 74, 420)); splash(f.x, 5); word(f.x + 14, gy() - 14, "tõm!", "#2563eb"); P.eye = "open"; P.mouth = "open"; yield* wave(2); }
      else { P.eye = "ouch"; P.mouth = "wavy"; word(P.x + 40, gy() - 84, "eo ơi!", "#d6335b"); yield* to(0.2, { lean: -12, turn: -0.4 }); yield* wait(0.5); yield* par(to(0.2, { aR: 150, lean: -4 }, out), arc(thingUp, 0.75, -60, gy() - 150, 110, -800)); yield* wait(0.2); }
      props = []; yield* rest(); smile();
    }
    const splash = (x, n = 4) => { hear(n < 4 ? "drip" : "splash", x); for (let i = 0; i < n; i++) fx.push({ kind: "drop", x, y: gy() - 2, vx: (i - (n - 1) / 2) * 30, vy: -70 - rnd() * 40, t: 0, d: 0.65 }); };
    function* shake() { P.eye = "closed"; for (let i = 0; i < 6; i++) { if (i % 2) sweat(3); yield* to(0.06, { lean: i % 2 ? 9 : -9, sq: 0.04 }); } yield* to(0.1, { lean: 0, sq: 0 }); P.eye = "open"; }
    // Hide and seek: into the bar, and up again wherever he likes — or down from the top, head first.
    function* hide() {
      yield* to(0.12, { sq: -0.2 }, out); yield* to(0.16, { up: -90, sq: 0 }, inn); const spots = cards().map((c) => [c.l + 46 + rnd() * (Math.min(c.w, right() - c.l) - 92), c.t]).filter(([, y]) => y > 120 && y < ground() - 90).sort(() => rnd() - 0.5).slice(0, 2); if (!spots.length || chance("low", 0.4)) spots.push([50 + rnd() * (right() - 100), ground()]);
      for (const [x, y] of spots) {
        yield* wait(0.3 + rnd() * 0.7); Object.assign(P, { x, fl: ground() - y, cut: y, up: -84, turn: 0, eye: pick("peek", ["open", "sly", "innocent"]) }); yield* to(0.18, { up: -20 }, back); const d = rnd() < 0.5 ? 3.8 : -3.8;
        yield* look(d, 0, 0.12); yield* wait(0.25); yield* look(-d, 0, 0.12); yield* wait(0.3); if (rnd() < 0.35) { P.eye = "happy"; yield* to(0.12, { up: -8 }); yield* to(0.12, { up: -20 }); } P.gx = 0; yield* to(0.12, { up: -84 }, inn);
      }
      const end = pick("hide", { top: 3, boo: 3 }); yield* wait(0.35);
      if (end === "top") { Object.assign(P, { x: clamp(innerWidth * 0.5, 60, right() - 40), cut: null, fl: ground() - 58, up: 74, rot: 180, aL: 150, aR: 150, eye: "innocent", mouth: "smile" }); yield* to(0.3, { up: 0 }, back); yield* look(-3.6, 0); yield* wait(0.35); yield* look(3.6, 0); yield* wait(0.35); P.eye = "wow"; P.mouth = "wavy"; P.gx = 0; yield* fallTo(0.5, 180); land(); P.eye = "ouch"; yield* rest(0.3); yield* wait(0.25); return smile(); }
      Object.assign(P, { x: 60 + rnd() * (right() - 120), fl: 0, cut: null, up: -84, eye: "happy", mouth: "open" }); yield* tw(0.46, (t) => { P.up = mix(-84, 0, t) + 4 * 46 * t * (1 - t); P.aL = P.aR = 22 + 130 * Math.sin(t * 3.14); }, (t) => t); word(P.x + 34, gy() - 84, "ú òa!", "#d6478d"); P.sq = -0.18; yield* to(0.24, { sq: 0 }, back); yield* rest(); smile();
    }
    // Knocks the title off one of its nails, and has to put it straight again.
    function* sign() {
      const t = T("title"), f = t.home(), end = () => { const a = (t.r * Math.PI) / 180; return [f.l + f.w * 0.82 * Math.cos(a), f.y + f.w * 0.82 * Math.sin(a) + f.h * 0.34]; };
      const shot = function* () { P.eye = "open"; const c = yield* serve(); pop(c[0], c[1], 6); const g = end(); yield* par(fly(c, [mix(c[0], g[0], 0.4), g[1] + 90], g, 0.62), follow("up")); pop(g[0], g[1], 8, 1.3); const b = [bird.x, bird.y]; bg((function* () { yield* fly(b, [b[0] + 40, b[1] - 20], [b[0] + 90, gy() + 30], 0.8, (k) => k * k, false); bird.on = false; bird.trail = []; })()); };
      yield* takeRacket(); yield* shot(); t.wake(); t.rest = 12; t.kick(0, 0, 60, 0); word(f.l + f.w * 0.5, f.b + 24, "cạch!", "#b45309"); P.eye = "wow"; P.mouth = "wavy"; yield* to(0.2, { aR: 62, w: 60, lean: 0, gy: -5 }); yield* wait(0.8);
      P.eye = "innocent"; P.mouth = "whistle"; P.gy = 0; note(); yield* wait(0.5); note(); yield* wait(0.4); P.eye = "sly"; yield* wait(0.3); P.mouth = "flat"; yield* shot();
      if (chance("crooked", 0.45)) { t.rest = -7; t.kick(0, 0, -150, 0); word(f.l + f.w * 0.5, f.b + 26, "cạch!", "#b45309"); P.eye = "open"; P.mouth = "flat"; yield* to(0.2, { aR: 62, w: 60 }); yield* wait(0.4); yield* to(0.3, { lean: -9 }); P.eye = "happy"; P.mouth = "smile"; yield* wait(0.8); t.rest = 0; t.kick(0, 0, 90, 0); word(f.l + f.w * 0.5, f.b + 22, "cộp!"); P.eye = "wow"; yield* hop(12, 0.28); P.lean = 0; }
      else { t.rest = 0; t.kick(0, -40, -190, 0); word(f.l + f.w * 0.5, f.b + 22, "cộp!"); P.eye = "happy"; P.mouth = "open"; yield* to(0.2, { aR: 62, w: 60, lean: 0 }); yield* hop(18); }
      yield* putAway();
    }
    // Walks right up to the glass of the phone.
    function* glass() {
      yield* walk(clamp(innerWidth * 0.43, 90, 220), 90); yield* wait(0.2); P.eye = "open"; yield* look(0, -2);
      for (let i = 1; i <= 4; i++) yield* par(to(0.2, { z: 1 + i * 0.42 }), (function* () { yield* to(0.1, { liftL: i % 2 ? 12 : 0, liftR: i % 2 ? 0 : 12, lean: i % 2 ? 3 : -3 }); yield* to(0.1, { liftL: 0, liftR: 0, lean: 0 }); })());
      const knock = function* (n) { for (let i = 0; i < n; i++) { yield* to(0.09, { aR: 128 }); yield* to(0.07, { aR: 146 }, inn); const [x, y] = handR(); pop(x + 4, y - 8, 5, 1); word(x + 26, y - 24, "cộc!", "#b45309"); } };
      yield* to(0.16, { aR: 140 }); yield* knock(2 + (rnd() < 0.5)); yield* to(0.2, { aR: 22 }); const end = pick("glass", { press: 3, heart: 3, hush: 2, seek: 2 }), fogAt = at(120, 186), beside = [P.x + 82, at(120, 150)[1]];
      const fog = (rx, ry, [x, y] = fogAt) => prop(`<ellipse rx="${rx}" ry="${ry}" fill="#fff" stroke="#9fd8c8" stroke-width="1.5"/>`, x, y, { o: 0 });
      if (end === "press") { P.eye = "closed"; yield* to(0.2, { z: 3, sq: -0.17, aL: 96, aR: 96 }, out); const f = fog(30, 13); yield* move(f, 0.3, { o: 0.62 }); blush = 1; yield* wait(0.8); P.eye = "wow"; yield* wait(0.2); blush = 0; yield* to(0.24, { z: 2.6, sq: 0, aL: 22, aR: 22 }, back); P.eye = "happy"; P.mouth = "open"; bg(move(f, 1.1, { o: 0 })); yield* wait(0.5); }
      else if (end === "heart") { P.mouth = "o"; yield* to(0.2, { lean: 6, turn: 0.8, gx: 4 }); const f = fog(40, 36, beside); yield* move(f, 0.5, { o: 0.9 }); const [hx, hy] = beside, pen = { t: 0 }, len = 150, h = prop("", hx, hy); P.mouth = "smile"; yield* to(0.16, { aR: 104 }); yield* tw(1.1, (k) => { pen.t = k; h.g = `<path d="M0 26C-40 4 -28 -28 0 -10C28 -28 40 4 0 26" fill="none" stroke="#fb7185" stroke-width="6" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${len * (1 - k)}"/>`; P.aR = 104 + Math.sin(k * 9) * 12; }); P.eye = "happy"; P.mouth = "open"; hearts(3); yield* wait(0.8); yield* par(move(f, 0.5, { o: 0 }), move(h, 0.5, { o: 0 }), to(0.3, { aR: 22, lean: 0, turn: 0, gx: 0 })); }
      else if (end === "hush") { P.eye = "sly"; yield* look(-5, 0); yield* wait(0.3); P.turn = -0.6; yield* wait(0.25); P.turn = 0.6; yield* wait(0.35); P.turn = 0; P.mouth = "whistle"; word(P.x + 76, at(120, 100)[1], "suỵt…", "#6d5ef0"); yield* to(0.2, { aR: 116 }); yield* wait(0.9); }
      else { for (const [gx, gyy] of [[-5, -3], [5, -3], [4, 3], [-4, 3]]) { yield* look(gx, gyy, 0.14); P.turn = gx / 8; yield* wait(0.24); } P.turn = P.gx = P.gy = 0; P.eye = "wow"; P.mouth = "o"; word(P.x + 84, at(120, 80)[1], "a!", "#d6335b"); yield* wait(0.4); P.eye = "happy"; yield* wave(2); }
      props = []; yield* par(to(0.34, { z: 1 }), rest(0.3)); P.sq = -0.12; yield* to(0.2, { sq: 0 }, back); smile();
    }
    // Throws a cloth over the +. He is not a very good magician.
    function* magic() {
      const t = T("fab"), f = t.home(), big = (f.w / 62) * 1.06; yield* walk(f.x - f.w / 2 - 34, 100); yield* to(0.14, { turn: 0.5 }); smile(); const cloth = prop("cloth", ...handR(), { z: 0.2 });
      const cover = function* () { yield* par(to(0.2, { aR: 140 }, out), arc(cloth, 0.42, f.x, f.y - 1, 46, 0), move(cloth, 0.42, { z: big, o: 1 })); cloth.r = 0; yield* move(cloth, 0.12, { z: big * 1.05 }); };
      const spell = function* (s) { P.eye = "closed"; P.mouth = "o"; word(P.x, gy() - 88, s, "#6d5ef0"); for (let i = 0; i < 3; i++) { yield* to(0.13, { aR: 92, aL: 70 }); yield* to(0.13, { aR: 126, aL: 40 }); stars(f.x - 24 + i * 22, f.y - 30, 1, 60); } };
      const pull = function* () { P.eye = "open"; yield* to(0.1, { aR: 96, lean: 6 }); yield* par(to(0.18, { aR: 60, lean: -10 }, out), arc(cloth, 0.4, P.x + 8, gy() - 30, 54, -40), move(cloth, 0.4, { z: 0.2, o: 0 })); };
      cloth.z = 0.3; yield* cover(); yield* spell("úm ba la…"); t.wake(); t.hold = true; t.z = 0.001; gone = true; const got = pick("magic", { bird: 3, fish: 2, lost: 4 }), extraOne = got === "lost" ? null : prop(got === "bird" ? BONG_BIRD : got, f.x, f.y, { z: 1.2, r: got === "bird" ? 90 : 0 }); props.reverse(); // the cloth stays in front
      yield* pull();
      if (extraOne) { pop(f.x, f.y, 10, 2); P.eye = "happy"; P.mouth = "open"; yield* par(to(0.2, { aL: 150, aR: 150, lean: 0 }, back), move(extraOne, 0.4, { z: 1.6 }, back)); word(P.x, gy() - 92, "ta đa!"); yield* wait(0.8); yield* to(0.16, { aR: 100, aL: 30 }); yield* look(4, 0, 0.1); P.eye = "wow"; P.mouth = "wavy"; word(P.x, gy() - 90, "ủa, nút +?", "#d6335b"); yield* wait(0.7); smile(); yield* cover(); yield* spell("la ba úm…"); drop(extraOne); t.z = 1; gone = false; t.hold = false; yield* pull(); t.kick(0, 60, 0, -5); pop(f.x, f.y, 9, 2); P.eye = "happy"; props = []; yield* rest(); return smile(); }
      P.eye = "wow"; P.mouth = "wavy"; yield* rest(0.12); word(P.x, gy() - 88, "mất rồi!", "#d6335b"); yield* wait(0.4); for (const d of [-1, 1, -1]) { yield* to(0.12, { turn: d, gx: d * 4, gy: 3 }); yield* wait(0.22); } P.turn = P.gx = P.gy = 0; // it was in his hair all along
      t.x = P.x - f.x; carry = () => { const [x, y] = at(134, 34); t.x = x - f.x; t.y = y - f.y; }; yield* tw(0.3, (k) => { t.z = 0.4 * k; }, back); word(P.x + 30, gy() - 92, "póc!"); P.eye = "open"; yield* look(0, -5); yield* wait(0.4); yield* to(0.16, { aR: 158 }); P.eye = "happy"; P.mouth = "open"; carry = null; const x0 = t.x, y0 = t.y;
      yield* par(to(0.2, { aR: 96, lean: 9 }, out), tw(0.46, (k) => { t.x = mix(x0, 0, k); t.y = mix(y0, 0, k) - 4 * 66 * k * (1 - k); t.z = mix(0.4, 1, k); t.r = 360 * k; }, (k) => k)); t.x = t.y = t.r = 0; t.z = 1; t.hold = false; gone = false; t.kick(0, 190, 0, -7); word(f.x - 8, f.y - f.h / 2 - 12, "bụp!"); props = []; yield* wait(0.2); yield* rest(); smile();
    }
    // Bubble gum lifts him off; a shuttle knows how to fall.
    function* bubble() {
      yield* walk(clamp(P.x, 70, right() - 80), 90); P.mouth = "o"; P.eye = "closed"; const gum = prop("gum", ...at(120, 184), { z: 0.05 }); let size = 0.05; carry = (dt) => { gum.z += (size - gum.z) * Math.min(1, dt * 12); const [x, y] = at(126, 184); gum.x = x + gum.z * 19; gum.y = y - gum.z * 9; gum.r = P.lean; };
      for (let i = 0; i < 4; i++) { yield* to(0.18, { sq: 0.05 }); size += 0.3; blush = 0.25 * i; yield* to(0.16, { sq: -0.05 }); } P.eye = "wow"; blush = 0; word(P.x - 34, gy() - 70, "ơ?", "#d6335b"); const h = clamp((gy() - 170) * (0.35 + rnd() * 0.3), 80, 260), x0 = P.x, side = (P.x < innerWidth * 0.4 ? 1 : -1) * (20 + rnd() * 50);
      yield* tw(2, (k) => { P.up = h * k; P.x = x0 + side * k + Math.sin(k * 8) * 9; P.lean = Math.sin(k * 8 + 1) * 8; P.legL = Math.sin(time * 9) * 20; P.legR = -P.legL; P.aL = P.aR = 50 + Math.sin(time * 9) * 20; }); yield* look(0, 5); yield* wait(0.35);
      carry = null; pop(gum.x, gum.y, 9, 2); word(gum.x + 20, gum.y - 24, "bóc!", "#d6478d"); puff(gum.x, gum.y, 5, "#f9a8d4"); drop(gum); const end = pick("bubble", { shuttle: 3, cartoon: 3 });
      if (end === "shuttle") { P.eye = "happy"; P.mouth = "open"; const x1 = P.x; yield* to(0.14, { aL: 78, aR: 78, legL: 0, legR: 0 }); yield* tw(1.5, (k) => { P.up = h * (1 - k); H.st = 0.14; const s = Math.sin(k * 11) * (1 - k * 0.5); P.x = clamp(x1 + s * 30, 34, right() - 24); P.rot = Math.cos(k * 11) * 18 * (1 - k); }, (k) => k ** 1.15); P.rot = 0; P.sq = -0.14; yield* to(0.22, { sq: 0 }, back); }
      else { yield* to(0.1, { legL: 0, legR: 0, lean: 0, aL: 22, aR: 22 }); P.eye = "open"; P.mouth = "flat"; yield* wait(0.45); yield* look(0, 0); P.eye = "sorry"; yield* to(0.14, { aR: 146 }); yield* to(0.12, { aR: 120 }); yield* to(0.12, { aR: 146 }); yield* to(0.2 + h / 900, { up: 0, sq: 0.16 }, inn); land(); P.eye = "ouch"; yield* wait(0.45); }
      yield* rest(); smile();
    }
    // A small cloud picks on him.
    function* cloud() {
      const c = prop("cloud", -50, gy() - 150, { z: 1.1 }); let wet = 0, drum = 0, rain = false; yield* tw(1, (k) => { c.x = mix(-50, P.x - 8, k); P.gx = clamp((c.x - P.x) / 26, -4.5, 0); P.gy = -4; }); P.gx = 0; yield* wait(0.25);
      carry = (dt) => { c.x += (P.x - c.x) * Math.min(1, dt * 2.6); c.y = gy() - 150 + Math.sin(time * 3) * 3; if (rain && (drum -= dt) < 0) { drum = 2.1; hear("rain", c.x); } if (rain && (wet += dt) > 0.035) { wet = 0; fx.push({ kind: "rain", x: c.x + (rnd() - 0.5) * 46, y: c.y + 12, t: 0, d: 0.42, far: 126 }); } }; rain = true; P.eye = "ouch"; P.mouth = "wavy"; yield* wait(0.6);
      for (const x of [P.x < innerWidth * 0.4 ? right() - 40 : 50, innerWidth * (0.3 + rnd() * 0.2)]) { P.eye = "wow"; yield* walk(x, 190); P.eye = "ouch"; yield* wait(0.75); } const end = pick("cloud", { racket: 3, bow: 3, bolt: 2 });
      if (end === "racket") { P.eye = "sly"; bg(tw(0.3, (k) => { P.rk = k; }, back)); yield* to(0.26, { aR: 164, w: -4 }, back); P.eye = "happy"; P.mouth = "smile"; yield* wait(0.8); yield* look(0, -5); P.eye = "sorry"; P.mouth = "flat"; yield* wait(0.8); rain = false; }
      if (end === "bolt") { rain = false; P.eye = "sly"; word(P.x + 30, gy() - 70, "lêu lêu", "#6d5ef0"); yield* wait(0.5); c.r = 6; fx.push({ kind: "bolt", x: c.x, y: c.y + 14, h: gy() - c.y - 70, t: 0, d: 0.3 }); word(P.x + 40, gy() - 86, "xẹt!", "#b45309"); quake(26); H.st = 0.2; H.sv = 6; P.eye = "wow"; P.mouth = "o"; for (let i = 0; i < 5; i++) { yield* to(0.05, { lean: i % 2 ? 6 : -6 }); H.st = 0.2; } puff(P.x, gy() - 66, 5, "#94a3b8"); yield* to(0.1, { lean: 0 }); yield* wait(0.6); }
      rain = false; carry = null; P.gy = 0; yield* par(move(c, 1.1, { x: innerWidth + 60, y: c.y - 30 }), (function* () { if (end === "racket") yield* putAway(); yield* wait(0.2); yield* shake(); })());
      if (end === "bow") { const b = prop("bow", P.x, gy() - 34, { z: 0.2, o: 0 }); props.reverse(); P.eye = "happy"; P.mouth = "open"; yield* par(move(b, 0.6, { z: 1.25, o: 0.9 }, back), to(0.3, { aL: 120, aR: 120 }, back)); hearts(2); yield* wait(1); yield* par(move(b, 0.5, { o: 0 }), rest(0.3)); }
      props = []; yield* rest(); smile();
    }
    // The top edge of a card is a tightrope.
    function* tightrope() {
      const i = pick("rope", cards().map((c, n) => [c, n]).filter(([c]) => c.t > 150 && c.t < ground() - 90).map(([, n]) => n)), t = T("card" + i), c = t.home(), h = ground() - c.t, dir = P.x < innerWidth / 2 ? 1 : -1, a = dir > 0 ? c.l + 40 : Math.min(c.l + c.w, right() + 20) - 40, b = dir > 0 ? Math.min(c.l + c.w - 40, 300) : c.l + 40;
      yield* walk(clamp(a, 40, right() - 30), 130); yield* look(0, -5); yield* to(0.14, { sq: -0.24 }, out); const x0 = P.x; yield* tw(0.55, (k) => { P.x = mix(x0, a, k); P.up = h * k + 4 * 40 * k * (1 - k); P.sq = 0.1; P.aL = P.aR = 150; }, (k) => k); P.fl = h; P.up = 0; t.kick(0, 90, 0, 0); P.sq = -0.16; P.gy = 0;
      const weigh = (dt) => { t.wake(); t.vr += ((P.x - c.x) / (c.w / 2)) * 90 * dt; }; carry = weigh; yield* to(0.2, { sq: 0, aL: 92, aR: 92 }, back); P.mouth = "flat"; let ph = 0, scare = 0.3 + rnd() * 0.35;
      while ((b - P.x) * dir > 0) { const dt = yield; P.x += dir * 58 * dt; ph += dt * 10; P.legL = Math.sin(ph) * 20 * dir; P.legR = -P.legL; P.liftL = Math.max(0, Math.cos(ph)) * 7; P.liftR = Math.max(0, -Math.cos(ph)) * 7; P.lean = Math.sin(ph * 0.42) * 8; P.aL = 92 + P.lean * 2.4; P.aR = 92 - P.lean * 2.4; P.turn = dir * 0.6; if (scare > 0 && Math.abs(P.x - a) > Math.abs(b - a) * scare) { scare = 0; P.eye = "wow"; word(P.x + 34, gy() - 74, "á á!", "#d6335b"); for (let k = 0; k < 6; k++) yield* to(0.09, { lean: k % 2 ? 17 : -17, aL: k % 2 ? 140 : 50, aR: k % 2 ? 50 : 140 }); smile(); P.mouth = "flat"; } }
      carry = null; const end = pick("tightrope", { flip: 3, slide: 3 }); yield* to(0.14, { legL: 0, legR: 0, liftL: 0, liftR: 0, lean: 0 });
      if (end === "flip") { P.eye = "happy"; P.mouth = "open"; yield* to(0.1, { sq: -0.2 }); t.kick(0, -120, 0, 0); P.up = P.fl; P.fl = 0; const h0 = P.up, x1 = P.x, x2 = clamp(P.x - dir * 40, 50, right() - 30); yield* tw(0.7, (k) => { P.up = h0 * (1 - k * k) + 4 * 34 * k * (1 - k); P.x = mix(x1, x2, k); P.rot = -dir * 360 * k; }, (k) => k); P.rot = P.up = 0; P.sq = -0.2; yield* to(0.24, { sq: 0, aL: 150, aR: 150 }, back); word(P.x, gy() - 92, "ta đa!"); stars(P.x, gy() - 74, 6, 86); yield* wait(0.5); }
      else { P.eye = "wow"; P.mouth = "wavy"; yield* to(0.16, { lean: 16 }); yield* to(0.12, { aL: 152, aR: 152, lean: 0 }); t.kick(0, 130, 0, 0); word(P.x + 40, gy() - 40, "kéééét", "#64748b"); P.eye = "ouch"; const f0 = P.fl; yield* tw(1.3, (k) => { P.fl = f0 * (1 - k); P.x += Math.sin(time * 40) * 0.5; }, (k) => k ** 1.4); P.fl = 0; land(); yield* wait(0.4); }
      yield* rest(); smile();
    }
    // Sweeps the bar, and the dust gets him.
    function* sweep() {
      yield* walk(56, 120); const broom = prop("broom", 0, 0, { z: 0.9 }), dust = prop("", 0, 0); let heap = 0; carry = () => { const [x, y] = handR(); broom.x = x + 3; broom.y = y + 6; broom.r = -16 + (P.aR - 60) * 0.7; dust.x = P.x + 48; dust.y = gy() - 2; dust.g = heap ? `<path d="M${-heap} 0q${heap * 0.4} ${-heap * 0.9} ${heap} ${-heap * 0.8}t${heap} ${heap * 0.8}z" fill="#cbd5e1" stroke="#17473a" stroke-width="1.800" stroke-linejoin="round"/>` : ""; }; P.mouth = "whistle"; P.turn = 0.7;
      for (let i = 0; i < 5; i++) { yield* to(0.14, { aR: 44, lean: -3 }); hear("broom"); const x0 = P.x; yield* par(to(0.2, { aR: 84, lean: 5 }, out), tw(0.2, (k) => { P.x = x0 + 26 * k; P.legL = Math.sin(k * 3.14) * 18; P.legR = -P.legL; })); heap += 3; puff(P.x + 44, gy() - 5, 2, "#e2e8f0"); if (i % 2) note(); }
      P.eye = "wow"; P.mouth = "o"; yield* wait(0.3); for (const s of ["hắt…", "hắt…"]) { P.eye = "closed"; word(P.x + 8, gy() - 88, s, "#64748b"); yield* to(0.26, { lean: -12, sq: 0.08 }); yield* to(0.16, { lean: -4 }); }
      P.eye = "ouch"; P.mouth = "open"; yield* to(0.07, { lean: 18, sq: -0.12 }, out); word(P.x + 52, gy() - 78, "HẮT XÌ!", "#d6335b"); quake(120); puff(P.x + 50, gy() - 10, 9, "#e2e8f0"); heap = 0; carry = null; drop(dust); bg(arc(broom, 0.7, innerWidth + 40, gy() - 190, 60, 700)); const end = pick("sweep", { away: 3, stay: 2 });
      if (end === "away") { const x0 = P.x; yield* tw(0.6, (k) => { P.x = mix(x0, -70, k); P.up = 4 * 24 * k * (1 - k); P.rot = -260 * k; }, (k) => k); P.rot = P.up = 0; yield* wait(0.9); props = []; if (chance("round", 0.5)) { P.x = innerWidth + 50; P.eye = "innocent"; P.mouth = "smile"; yield* walk(innerWidth * 0.4, 120); word(P.x + 20, gy() - 84, "?", "#6d5ef0"); yield* wait(0.4); } else { P.eye = "sorry"; P.turn = 1; yield* to(0.3, { x: 14 }); yield* wait(0.5); yield* walk(84, 70); } }
      else { yield* to(0.2, { lean: 0, sq: 0 }, back); P.eye = "sorry"; P.mouth = "flat"; yield* to(0.16, { aR: 118 }); yield* wait(0.5); }
      props = []; yield* rest(); smile();
    }
    // A mosquito. It always wins.
    function* mosquito() {
      const m = prop("fly", -12, gy() - 100, { z: 1.25 }), t = T("fab"), f = t.home(), follow_ = () => { P.gx = clamp((m.x - P.x) / 16, -4.5, 4.5); P.gy = clamp((m.y - gy() + 34) / 20, -5, 4); P.turn = clamp((m.x - P.x) / 60, -0.8, 0.8); };
      const buzz = (x, y, d) => { const x0 = m.x, y0 = m.y; return tw(d, (k) => { m.x = mix(x0, x, k) + Math.sin(k * 21) * 13 * Math.sin(k * 3.14); m.y = mix(y0, y, k) + Math.cos(k * 17) * 15 * Math.sin(k * 3.14); m.r = Math.sin(time * 60) * 9; follow_(); }, (k) => k); };
      yield* buzz(P.x + 34, gy() - 66, 1.1); word(m.x + 20, m.y - 10, "vo ve", "#64748b"); yield* buzz(P.x - 32, gy() - 60, 0.8); P.eye = "sly"; yield* buzz(f.x - f.w * 0.36, f.y - f.h * 0.42, 0.8); m.r = 0; yield* walk(f.x - f.w / 2 - 26, 80); yield* to(0.2, { aR: 158, lean: -8, turn: 0.7 }); yield* wait(0.35);
      bg(buzz(P.x + 6, gy() - 128, 0.35)); yield* to(0.08, { aR: 88, lean: 12 }, inn); t.kick(120, 90, 160, -7); pop(f.x - 24, f.y - 20, 9, 1.5); word(f.x - 26, f.y - 40, "bép!"); P.eye = "wow"; yield* wait(0.4); yield* to(0.14, { aR: 60, lean: 0 }); yield* buzz(P.x + 36, gy() - 90, 0.5);
      if (chance("nose", 0.6)) { const [nx, ny] = at(120, 168); yield* buzz(nx, ny - 2, 0.5); m.r = 0; P.eye = "ouch"; P.gx = P.gy = P.turn = 0; P.mouth = "flat"; yield* to(0.2, { aR: 150 }); yield* wait(0.4); bg(buzz(P.x + 60, gy() - 150, 0.6)); yield* to(0.07, { aR: 116 }, inn); word(P.x + 38, gy() - 80, "bốp!", "#d6335b"); stars(P.x, gy() - 72, 6, 86); blush = 1; P.sq = -0.2; yield* to(0.3, { sq: 0, aR: 22 }, back); }
      word(m.x + 6, m.y - 16, "hi hi", "#6d5ef0"); P.eye = "sorry"; yield* buzz(innerWidth + 30, gy() * 0.4, 0.8); props = []; blush = 0; yield* rest(); smile();
    }
    // Takes a picture and sticks it on your card.
    function* selfie() {
      const ph = prop("phone", 0, 0); carry = () => { const [x, y] = handR(); ph.x = x + 2; ph.y = y - 9; ph.r = 8; }; yield* to(0.24, { aR: 128, turn: 0.3 }, back);
      for (const [eye, mouth, aL, lean] of pick("poses", [[["happy", "open", 150, -6], ["sly", "smile", 60, 7], ["wow", "o", 96, 0]], [["innocent", "whistle", 22, 6], ["ouch", "wavy", 110, -8], ["happy", "smile", 150, 0]], [["closed", "o", 60, -4], ["happy", "open", 150, 9]]])) { P.eye = eye; P.mouth = mouth; yield* to(0.16, { aL, lean }, back); yield* wait(0.24); fx.push({ kind: "flash", x: ph.x, y: ph.y, t: 0, d: 0.3 }); word(ph.x + 18, ph.y - 24, "tách!", "#2563eb"); yield* wait(0.3); }
      smile(); const pic = prop("photo", ph.x, ph.y, { z: 0.2 }); yield* par(to(0.2, { aL: 22, lean: 0 }), arc(pic, 0.4, P.x + 24, gy() - 36, 24, 0), move(pic, 0.4, { z: 1.15 })); drop(ph); carry = null; yield* look(4, 0); P.eye = "happy"; hearts(2); yield* wait(0.5); const c = cards().filter((r) => r.b < ground() - 6 && r.b > ground() - 170).pop();
      if (c) { const y = c.b - 22; yield* to(0.1, { sq: -0.2 }); bg((function* () { yield* arc(pic, 0.28, clamp(P.x + 24, c.l + 24, right() - 20), y, 10, -8); })()); yield* hop(clamp(ground() - y - 66, 10, 90), 0.5, to(0.2, { aR: 156 }, out)); T("card" + cards().findIndex((r) => r.t === c.t))?.kick(0, -40, 0, 0); word(pic.x + 34, pic.y - 10, "bộp!"); }
      else yield* arc(pic, 0.3, P.x + 30, gy() - 14, 10); pins.push({ ...pic, left: 9 }); props = []; yield* rest(); smile();
    }
    // Very rare.
    function* ufo() {
      const u = prop("ufo", innerWidth + 50, gy() - 250, { z: 1.15 }), hover = () => { u.y = gy() - 190 + Math.sin(time * 4) * 4; u.r = Math.sin(time * 3) * 5; }; yield* look(3.5, -5); P.eye = "wow"; yield* tw(1.3, (k) => { u.x = mix(innerWidth + 50, P.x, k); u.y = gy() - 250 + 60 * k + Math.sin(k * 12) * 10; }); carry = hover; P.mouth = "o"; yield* wait(0.3);
      const beam = { a: () => [u.x, u.y + 8], b: () => [P.x, gy()], beam: 1, o: 0 }; cords.push(beam); yield* move(beam, 0.25, { o: 0.5 }); word(P.x + 48, gy() - 90, "ù ù ù", "#6d5ef0"); yield* tw(1.3, (k) => { P.up = 150 * k; P.z = 1 - 0.68 * k; P.rot = 300 * k; P.aL = P.aR = 22 + 100 * k; }); P.off = true; P.rot = 0; cords = []; carry = null;
      yield* tw(0.9, (k) => { u.x = P.x + Math.sin(k * 7) * 60 * k; u.y -= 5 * k; u.r = Math.sin(k * 14) * 16; }); yield* arc(u, 0.5, -90, gy() * 0.12, 0); yield* wait(0.8); const x = clamp(80 + rnd() * 120, 60, right() - 60); u.x = innerWidth + 60; u.y = gy() * 0.3; yield* move(u, 0.7, { x }, out);
      Object.assign(P, { x, z: 1, up: 0, fl: ground() - u.y - 60, off: false, eye: "ouch", mouth: "wavy", aL: 130, aR: 130 }); bg(arc(u, 0.8, -90, 20, 40)); yield* fallTo(0.55, 360); land(); for (let i = 0; i < 3; i++) stars(P.x, gy() - 72, 2, 60 + i * 20); yield* rest(0.3); P.eye = "wow"; P.mouth = "flat"; yield* wait(0.8); props = []; yield* shake(); smile();
    }
    function* dance(beats = 8) {
      const moves = [{ aL: 150, aR: 40, lean: -9 }, { aL: 40, aR: 150, lean: 9 }, { aL: 150, aR: 150, lean: 0 }, { aL: 96, aR: 96, lean: -12 }, { aL: 22, aR: 128, lean: 7 }, { aL: 128, aR: 22, lean: -7 }], n = cards().length; P.eye = "happy"; P.mouth = "open";
      for (let i = 0; i < beats; i++) { const m = moves[Math.floor(rnd() * moves.length)]; note(); if (n && i % 2) T("card" + Math.floor(rnd() * n))?.kick(0, -46, 0, 0); if (i % 4 === 3) T("fab")?.kick(0, -90, 60, 3); yield* par(to(0.2, { ...m, turn: m.lean / 12 }, back), (function* () { yield* to(0.1, { up: 9, legL: 16, legR: -16 }, out); yield* to(0.1, { up: 0, legL: 0, legR: 0 }, inn); })()); yield* wait(0.05); }
      if (chance("spin", 0.5)) { yield* leap(P.x, 44, 0.5, 360); P.sq = -0.18; } yield* rest(); smile();
    }
    // Wants the +, then thinks better of it.
    function* tease() {
      const t = T("fab"), f = t.home(); yield* sneak(f.x - f.w * 0.78); yield* to(0.2, { aR: 96, turn: 0.8 }); yield* wait(0.2); P.eye = "wow"; P.turn = 0; yield* wait(0.5);
      if (pick("tease", { hug: 2, polish: 2 }) === "hug") { P.eye = "closed"; P.mouth = "smile"; yield* to(0.2, { lean: 12, aR: 84, aL: 60, turn: 0.6 }); t.kick(60, 0, 40, 2); hearts(3); yield* wait(1); }
      else { P.eye = "open"; P.mouth = "whistle"; P.turn = 0.7; for (let i = 0; i < 6; i++) { yield* to(0.09, { aR: 112, lean: 7 }); yield* to(0.09, { aR: 80, lean: 4 }); if (i % 2) t.kick(0, 0, 40, 1); } pop(f.x + 14, f.y - 18, 5, 1.2); word(f.x - 20, f.y - 44, "bóng loáng!"); P.eye = "happy"; P.mouth = "open"; yield* wait(0.5); }
      yield* rest(); smile(); yield* walk(P.x - 80, 80); yield* rest(0.1);
    }
    // The + as a gym ball, a ball to head, or just hidden; then rolled home, unless someone taps him first.
    function* prank() {
      yield* steal(80 + rnd() * 90); const t = T("fab"), f = t.home(), how = pick("prank", { stand: 3, sit: 2, head: 2 }), s = 4 + rnd() * 3;
      if (how === "stand") yield* whistle(s);
      if (how === "sit") { smile(); yield* to(0.14, { sq: -0.16 }); let live = s; carry = (dt) => { t.x += (P.x - f.x - t.x) * Math.min(1, dt * 20); t.y += (ground() - f.h / 2 - f.y - t.y) * Math.min(1, dt * 20); t.r = P.lean * 1.5; }; yield* to(0.26, { fl: f.h - 7, up: 26, sq: 0 }, out); P.legL = 34; P.legR = -34; P.eye = "happy"; while (live > 0) { yield* to(0.12, { up: 0, sq: -0.12 }, inn); t.vs -= 5; yield* to(0.15, { up: 15, sq: 0.05, lean: (rnd() - 0.5) * 14 }, out); live -= 0.27; } yield* to(0.3, { fl: 0, up: 0, legL: 0, legR: 0, lean: 0 }, inn); carry = behind(t); yield* wait(0.2); }
      if (how === "head") { smile(); P.eye = "happy"; let live = s, k = 1; const top = () => at(120, 26)[1] - f.h / 2 + 2; carry = (dt) => { if (k < 1) { k = Math.min(1, k + dt / 0.5); t.x = P.x - f.x; t.y = top() - 4 * 46 * k * (1 - k) - f.y; t.r += dt * 260; } }; while (live > 0) { k = 0; P.sq = -0.12; yield* to(0.2, { sq: 0.05, lean: (rnd() - 0.5) * 8, aL: 70, aR: 70 }, out); yield* wait(0.3); t.vs -= 4; live -= 0.5; } carry = behind(t); yield* rest(); yield* wait(0.3); }
      yield* rollBack();
    }
    // ---- mischief (owner, 22/12/2026: "Nghịch nhiều hơn") ----
    // his body as a point to carry around: the middle of him at (x, y), turned by deg
    const pose = (x, y, deg) => { P.x = x; P.rot = deg; P.up = gy() - 28.8 - y; };
    const steps = (ph, a = 24) => { P.legL = Math.sin(ph) * a; P.legR = -P.legL; P.liftL = Math.max(0, Math.cos(ph)) * 9; P.liftR = Math.max(0, -Math.cos(ph)) * 9; };
    const still = () => Object.assign(P, { legL: 0, legR: 0, liftL: 0, liftR: 0 });
    const letGo = (t) => { t.hold = false; t.r = ((((t.r + 180) % 360) + 360) % 360) - 180; };
    // Three icons of the tab bar in the air. The labels stay, and a tap still opens the right tab.
    function* juggle() {
      const from = pick("three", [0, 1]), balls = [0, 1, 2].map((i) => T("tab" + (from + i))), home = balls.map((t) => t.home()); yield* walk(home[1].x, 120); yield* look(0, 4); P.eye = "sly"; yield* wait(0.25); P.gy = 0; P.eye = "happy"; P.mouth = "open";
      const t0 = time; balls.forEach((t) => { t.wake(); t.hold = true; });
      const spin = (t, i) => { const late = time - t0 - i * 0.28; if (late < 0) return; const j = io(clamp(late / 0.34, 0, 1)), a = (time - t0) * 5.4 - i * 2.094, s = Math.sin(a); t.x = mix(0, P.x + Math.cos(a) * 27 - home[i].x, j); t.y = mix(0, gy() - 58 - (s > 0 ? s * 66 : s * 12) - home[i].y, j); t.z = mix(1, 1.2, j); t.r = j * late * 260; }; carry = () => balls.forEach(spin);
      for (let k = 0; k < 9; k++) { hear("toss", P.x, { pitch: [1, 1.26, 1.5][k % 3] }); yield* par(to(0.17, { aL: k % 2 ? 128 : 92, aR: k % 2 ? 92 : 128, lean: k % 2 ? 3 : -3 }), wait(0.17)); if (k % 3 === 0) note(); }
      carry = null; const end = pick("juggle", { heads: 3, neat: 2 });
      if (end === "neat") { for (const [i, t] of balls.entries()) { const [x, y] = [t.x, t.y]; bg((function* () { yield* wait(i * 0.16); yield* tw(0.42, (k) => { t.x = mix(x, 0, k); t.y = mix(y, 0, k) - 4 * 90 * k * (1 - k); t.z = mix(1.2, 1, k); t.r *= 0.96; }, (k) => k); t.x = t.y = 0; t.z = 1; letGo(t); t.kick(0, 60, 0, -4); if (i !== 1) word(home[i].x, gy() - 14, "cạch!"); })()); } yield* to(0.2, { aL: 150, aR: 150, lean: 0 }, back); yield* wait(0.9); }
      else { P.eye = "wow"; P.mouth = "wavy"; for (const [i, t] of balls.entries()) { const [x, y] = [t.x, t.y], hit = [P.x - home[i].x, gy() - 74 - home[i].y]; yield* tw(0.24, (k) => { t.x = mix(x, hit[0], k); t.y = mix(y, hit[1], k); }, inn); word(P.x + 26 - i * 24, gy() - 92 - i * 8, "cộc!", "#b45309"); P.eye = "ouch"; P.sq = -0.2; bg(to(0.16, { sq: 0 }, back)); t.z = 1; letGo(t); t.kick((i - 1) * 160, -140, 0, 0); } stars(P.x, gy() - 74, 5, 80); yield* rest(); yield* wait(0.5); }
      yield* rest(); smile();
    }
    // A rope on the bell, and off he goes.
    function* tarzan() {
      const b = T("bell"), f = b.home(), py = f.y + 9, long = ground() - py - 90, side = Math.max(-0.5, (52 - f.x) / long), far = Math.min(0.34, (innerWidth - 30 - f.x) / long), end = { x: f.x, y: py }; cords.push({ a: () => [f.x, py], b: () => [end.x, end.y], c: "#c2710c", w: 2.6 });
      yield* look(3, -5); bg((function* () { yield* move(end, 0.4, { x: f.x + long * Math.sin(side), y: py + long * Math.cos(side) }, inn); b.kick(0, 0, 500, 0); })()); yield* walk(clamp(f.x + long * Math.sin(side), 40, right() - 40), 190); yield* wait(0.1); yield* to(0.1, { sq: -0.2 }); P.eye = "happy"; P.mouth = "open"; let a = side, t0 = 0, hits = 0;
      const ride = () => { end.x = f.x + long * Math.sin(a); end.y = py + long * Math.cos(a); P.x = end.x; P.up = gy() - end.y - 62; P.lean = (-a * 180) / Math.PI * 1.1; }; yield* to(0.16, { up: gy() - end.y - 62, sq: 0.1, aL: 152, aR: 152 }, out); word(clamp(P.x + 40, 60, 300), gy() - P.up - 96, "a á à á a!", "#d6478d"); const mid = (side + far) / 2, amp = (far - side) / 2, w = 3.5;
      const n = pick("tarzan", { fly: 3, snap: 3 }), stop = n === "fly" ? (3 * Math.PI) / w - 0.02 : (2.6 * Math.PI) / w;
      while (t0 < stop) { const dt = yield; t0 += dt; const v = Math.sin(w * t0); a = mid - amp * Math.cos(w * t0); ride(); P.legL = v * 26; P.legR = v * 18; P.turn = v * 0.8; if (Math.floor((w * t0) / Math.PI) > hits) { hits++; b.kick(0, 0, 420 * (hits % 2 ? 1 : -1), 0); word(f.x - 30, f.y + 26, "reng!", "#b45309"); } if (Math.abs(P.x - right() - 20) < 8 && P.up < 90) T("fab")?.kick(v * 60, 20, v * 60, -1); }
      still();
      if (n === "snap") { const top = { y: end.y }; cords = [{ a: () => [f.x, py], b: () => [f.x + Math.sin(time * 9) * 8, py + long * 0.3 * Math.max(0.05, 1 - (time - cut) * 1.6)], c: "#c2710c", w: 2.6 }]; const cut = time; word(end.x, top.y - 80, "phựt!", "#d6335b"); P.eye = "wow"; P.mouth = "wavy"; yield* to(0.14, { lean: 0, turn: 0 }); yield* wait(0.28); yield* to(0.3, { up: 0 }, inn); land(); P.eye = "ouch"; yield* wait(0.5); cords = []; b.kick(0, 0, 300, 0); }
      else { P.eye = "happy"; const x0 = P.x, u0 = P.up; bg(move(end, 0.5, { x: f.x, y: py + 4 }, inn)); yield* tw(0.6, (k) => { P.x = mix(x0, x0 + 150, k); P.up = u0 * (1 - k) + 4 * 60 * k * (1 - k); P.rot = 420 * k; }, (k) => k); cords = []; P.rot = P.up = 0; P.lean = 0; P.off = true; quake(70); word(innerWidth - 50, gy() - 60, "rầm!", "#b45309"); yield* wait(0.9); Object.assign(P, { off: false, x: -40, eye: "ouch", mouth: "wavy" }); yield* walk(70, 60); yield* shake(); }
      yield* rest(); smile();
    }
    // Draws a face on the +. Sometimes the + likes it.
    function* doodle() {
      const t = T("fab"), f = t.home(), R = f.w / 2; yield* walk(f.x - R - 26, 110); yield* to(0.16, { turn: 0.9, gx: 3, aR: 84 }); P.eye = "sly"; const pen = prop("marker", 0, 0), face = prop("", f.x, f.y), ink = `fill="none" stroke="#0b3b30" stroke-linecap="round" stroke-linejoin="round"`;
      const dot = (x, y) => `M${x} ${y}h.01`, lines = pick("face", [[dot(-15, -8), dot(15, -8), "M-13 13q13 11 26 0"], ["M-22 -3a7 7 0 1 0 14 0a7 7 0 1 0 -14 0", "M22 -3a7 7 0 1 1 -14 0a7 7 0 1 1 14 0", "M-13 17q7 -8 13 -1q6 -7 13 1"], [dot(-14, -9), dot(14, -9), "M-26 4l9 2M-25 12l9 -2M26 4l-9 2M25 12l-9 -2", "M-7 14q3.500 5 7 0q3.500 5 7 0"]]), pen_ = (d) => (d.includes("h.01") ? 7.5 : 3.4);
      let done = "", up = 0;
      carry = () => { const [x, y] = handR(); pen.x = x + 5; pen.y = y - 3; pen.r = 35; face.x = f.x + t.x; face.y = f.y + t.y; face.r = t.r; };
      for (const d of lines) { hear("marker", f.x, { pitch: 0.9 + rnd() * 0.3 }); yield* tw(0.34, (k) => { face.g = done + `<path d="${d}" ${ink} stroke-width="${pen_(d)}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="${100 * (1 - k)}"/>`; P.aR = 86 + Math.sin(k * 14) * 11; P.lean = 5 + Math.sin(k * 11) * 3; }, (k) => k); done += `<path d="${d}" ${ink} stroke-width="${pen_(d)}"/>`; t.kick(0, 0, 40, 0.6); }
      drop(pen); yield* rest(); P.eye = "happy"; P.mouth = "open"; word(P.x, gy() - 88, "hí hí", "#d6478d"); yield* wait(0.5);
      if (pick("doodle", { alive: 3, wipe: 2 }) === "alive") { // the + hops after him
        P.eye = "wow"; P.mouth = "wavy"; t.wake(); t.hold = true; gone = true; const hopOn = (x, h) => { const x0 = t.x; hear("plop", f.x + x, { gain: 0.7, pitch: 1.25 }); return tw(0.34, (k) => { t.x = mix(x0, x, k); t.y = -4 * h * k * (1 - k); t.r = Math.sin(k * 6.3) * 12; if (k === 1) t.vs -= 5; }, (k) => k); }; yield* hopOn(0, 22); word(f.x - 20, f.y - 46, "grừ!"); yield* wait(0.2); const run = clamp(f.x - 250, 50, 200);
        yield* par(walk(run, 190), (function* () { yield* wait(0.1); for (let i = 1; i <= 3; i++) yield* hopOn(-46 * i, 30); })()); yield* to(0.1, { turn: 0.8 }); sweat(3); yield* hopOn(run + 62 - f.x, 26); yield* wait(0.35); hearts(1); P.eye = "innocent"; yield* wait(0.5); for (let i = 3; i >= 0; i--) yield* hopOn((run + 62 - f.x) * (i / 4), 24); t.x = t.y = t.r = 0; t.hold = false; gone = false; t.kick(0, 60, 0, -4); P.eye = "open"; yield* wait(0.3); }
      else { yield* wait(0.5); P.eye = "open"; P.mouth = "whistle"; P.turn = 0.7; for (let i = 0; i < 6; i++) { if (i % 2 === 0) hear("broom", f.x); yield* to(0.08, { aR: 112, lean: 7 }); yield* to(0.08, { aR: 80, lean: 4 }); up += 0.17; face.o = 1 - up; if (i % 2) t.kick(0, 0, 40, 1); } }
      yield* move(face, 0.3, { o: 0 }); props = []; yield* rest(); smile();
    }
    // Lifts a whole card. It is heavier than it looks.
    function* lift() {
      const t = T("card" + (cards().length - 1)), c = t.home(), gap = gy() - c.b; yield* walk(clamp(innerWidth * 0.42, 80, right() - 60), 110); yield* look(0, -5); yield* wait(0.2); const reach = Math.max(0, gap - 70); yield* to(0.2, { aL: 158, aR: 158, up: reach * 0.5, gy: 0 }, back); P.eye = "ouch"; P.mouth = "flat"; t.wake(); t.hold = true; let h = 0; carry = () => { t.y = -h + Math.sin(time * 38) * (h > 6 ? 0.9 : 0); t.r = Math.sin(time * 5) * Math.min(1.2, h / 14); };
      const heave = (to_, d) => { const h0 = h; return par(tw(d, (k) => { h = mix(h0, to_, k); }, out), to(d, { up: reach * 0.5 + to_ * 0.55, sq: 0.05 }, out)); }; for (const [i, y] of [9, 18, 28].entries()) { yield* to(0.16, { sq: -0.09, lean: i % 2 ? -4 : 4 }); yield* heave(y, 0.24); word(P.x + 44, gy() - 64, ["hây", "dzô", "tá!"][i], "#2563eb"); blush = 0.3 * (i + 1); sweat(2); yield* wait(0.12); }
      P.eye = "happy"; P.mouth = "open"; yield* wait(0.5); P.eye = "wow"; P.mouth = "wavy"; for (let i = 0; i < 6; i++) yield* to(0.06, { lean: i % 2 ? 5 : -5 }); yield* par(tw(0.13, (k) => { h = mix(28, -14, k); }, inn), to(0.13, { up: 0, sq: -0.62, lean: 0, aL: 96, aR: 96 }, inn)); word(P.x + 54, gy() - 34, "BẸP!", "#d6335b"); pop(P.x, gy() - 20, 9, 2); blush = 0; P.eye = "ouch"; P.mouth = "flat"; carry = null; t.hold = false; t.kick(0, 40, 0, 0); yield* wait(0.9);
      P.eye = "wow"; word(P.x - 30, gy() - 72, "póc!"); yield* to(0.4, { sq: 0.12 }, back); yield* to(0.14, { sq: 0 }); yield* rest(); smile();
    }
    // The + is a circus ball.
    function* ride() {
      const t = T("fab"), f = t.home(), R = f.h / 2, y0 = ground() - R - 1 - f.y; yield* walk(f.x - R - 34, 140); yield* to(0.1, { sq: -0.2 }, out); t.wake(); t.hold = true; gone = true; let bx = 0; const roll = (dt) => { t.x = bx; t.y += (y0 - t.y) * Math.min(1, dt * 16); t.r = (bx / R) * 57.3; }; carry = roll;
      const x0 = P.x; yield* tw(0.42, (k) => { P.x = mix(x0, f.x, k); P.up = (f.h - 3) * k + 4 * 44 * k * (1 - k); P.aL = P.aR = 22 + 100 * k; }, (k) => k); P.fl = f.h - 3; P.up = 0; P.eye = "happy"; P.mouth = "open"; t.vs -= 5; let v = 0, ph = 0; const goal = 74 - f.x; word(f.x - 54, f.y - 90, "dzô!", "#2563eb"); const go = function* (x) { const d = Math.sign(x - bx); while ((x - bx) * d > 0) { const dt = yield; v += (d * 170 - v) * Math.min(1, dt * 3); bx += v * dt; P.x = f.x + bx; ph -= (v * dt) / 7; steps(ph, 28); P.turn = -d * 0.5; P.lean = Math.sin(time * 6) * 9 + d * 4; P.aL = 96 + P.lean * 3; P.aR = 96 - P.lean * 3; } };
      yield* go(goal); yield* go(-40); const end = pick("ride", { slip: 3, bow: 2 });
      if (end === "bow") { yield* go(0); still(); bx = 0; t.x = t.y = t.r = 0; carry = null; t.hold = false; gone = false; t.kick(0, 60, 0, -4); P.up = P.fl; P.fl = 0; yield* leap(f.x - R - 50, 40, 0.45, -360); P.sq = -0.18; yield* to(0.24, { sq: 0, aL: 150, aR: 150, lean: 0 }, back); word(P.x, gy() - 92, "ta đa!"); stars(P.x, gy() - 74, 5, 84); yield* wait(0.5); }
      else { still(); P.eye = "wow"; P.mouth = "wavy"; bg((function* () { const b0 = bx; yield* tw(0.7, (k) => { bx = mix(b0, 0, k); }, out); carry = null; t.x = t.y = t.r = 0; t.hold = false; gone = false; t.kick(0, 60, 0, -4); word(f.x - 8, f.y - R - 12, "bụp!"); })()); P.up = P.fl; P.fl = 0; yield* leap(P.x - 60, 34, 0.5, -270); P.rot = 0; land(); P.eye = "ouch"; yield* wait(0.8); }
      yield* rest(); smile();
    }
    // Rings the bell and runs.
    function* doorbell() {
      const b = T("bell"), f = b.home(); yield* look(4, -5); P.eye = "sly"; yield* wait(0.3); yield* to(0.12, { sq: -0.2 }, out); yield* to(0.16, { up: -90, sq: 0, gx: 0, gy: 0 }, inn); yield* wait(0.45); Object.assign(P, { x: f.x - 32, fl: ground() - 58, up: 74, rot: 180, aL: 150, aR: 22, eye: "sly", mouth: "smile", turn: 0 }); yield* to(0.26, { up: 4 }, back); yield* wait(0.25);
      for (let i = 0; i < 3; i++) { yield* to(0.08, { aL: 100, lean: 6 }); b.kick(0, 0, i % 2 ? -900 : 900, 0); pop(f.x, f.y, 7, 1.2); word(f.x - 14 + i * 26, f.y + 46 - i * 6, "reng!", "#b45309"); yield* to(0.1, { aL: 150, lean: 0 }); } P.eye = "wow"; yield* wait(0.18); yield* to(0.14, { up: 78 }, inn); yield* wait(0.3); Object.assign(P, { rot: 0, fl: 0, up: -84, x: 50 + rnd() * 60, eye: "innocent", mouth: "whistle", aL: 22, aR: 22 });
      yield* to(0.22, { up: -14 }, back); note(); yield* look(3.8, -3); yield* wait(0.5); note(); yield* look(-3.8, 0); yield* wait(0.5); yield* look(0, 0); yield* rise(); if (chance("again", 0.35)) { P.eye = "sly"; yield* wait(0.3); word(P.x + 34, gy() - 80, "hí hí", "#d6478d"); } yield* wait(0.3); yield* rest(); smile();
    }
    // Spins until the whole screen wobbles.
    function* tornado() {
      yield* to(0.2, { sq: -0.14, aL: 60, aR: 60 }); P.eye = "sly"; yield* wait(0.2); const wind = prop("", P.x, gy()); let force_ = 0, due = 0; carry = (dt) => { wind.x = P.x; wind.y = gy() - P.up; wind.o = force_ * 0.8; wind.g = [0, 1, 2, 3].map((i) => `<ellipse cx="${Math.sin(time * 17 + i) * 5}" cy="${-8 - i * 20}" rx="${20 + i * 7}" ry="${5 + i * 1.5}" fill="none" stroke="${i % 2 ? "#34d399" : "#60a5fa"}" stroke-width="3.6" stroke-dasharray="${26 + i * 9} ${14 + i * 4}" stroke-dashoffset="${-time * 330}"/>`).join(""); P.turn = Math.sin(time * 31) * force_ * 1.6; if ((due -= dt) < 0 && force_ > 0.5) { due = 0.13; quake(58 * force_); } };
      const x = [right() - 60, 70, clamp(innerWidth * 0.4, 80, 200)]; if (P.x > innerWidth * 0.5) x.shift(); yield* tw(0.5, (k) => { force_ = k; P.aL = P.aR = 60 + 34 * k; P.sq = -0.14 + 0.2 * k; }); word(P.x, gy() - 100, "vù ù ù", "#2563eb"); P.eye = "ouch"; P.mouth = "open";
      for (const g of x) { const x0 = P.x; yield* tw(Math.abs(g - x0) / 230 + 0.1, (k) => { P.x = mix(x0, g, k); P.up = 4 + Math.sin(time * 14) * 4; if (rnd() < 0.2) puff(P.x, gy() - 4, 1, "#e2e8f0"); }); } yield* tw(0.4, (k) => { force_ = 1 - k; P.up *= 0.8; }); P.turn = P.up = P.sq = 0; carry = null; props = []; yield* dizzy();
    }
    // A water pistol, and the glass of the phone is right there.
    function* squirt() {
      const gun = prop("gun", 0, 0); carry = () => { const [x, y] = handR(); gun.x = x + 5; gun.y = y - 3; gun.r = 82 - P.aR; }; P.eye = "sly"; yield* to(0.24, { aR: 112, turn: 0.6 }, back); yield* wait(0.2); P.eye = "happy"; P.mouth = "open";
      for (let i = 0, n = 4 + Math.floor(rnd() * 3); i < n; i++) { const x = 36 + rnd() * innerWidth * 0.46, y = gy() * (0.25 + rnd() * 0.5); // the amounts stand on the right: leave them dry
        yield* to(0.1, { aR: clamp(150 - ((x - P.x) / innerWidth) * 70, 80, 158), turn: Math.sign(x - P.x) * 0.5 }); const [gx, g] = handR(); for (let k = 0; k < 4; k++) fx.push({ kind: "jet", x: gx + 12, y: g - 10, u: x, v: y, t: -k * 0.03, d: 0.2 }); word(gx + 34, g - 24, "chíu!", "#2563eb"); yield* to(0.06, { lean: -4 }, out); yield* to(0.08, { lean: 0 }); splat(x, y); yield* wait(0.12); }
      if (pick("squirt", { self: 3, plus: 2 }) === "plus" && T("fab")) { const t = T("fab"), f = t.home(); yield* to(0.14, { aR: 84, turn: 0.9 }); const [gx, g] = handR(); for (let k = 0; k < 12; k++) { fx.push({ kind: "jet", x: gx + 14, y: g - 4, u: f.x - f.w * 0.4, v: f.y, t: 0, d: 0.16 }); if (k % 3 === 0) { t.kick(26, 0, 50, 0); splash(f.x - 20, 2); } yield* wait(0.05); } yield* wait(0.2); for (let i = 0; i < 6; i++) { t.kick(0, 0, i % 2 ? 260 : -260, 0); if (i % 2) for (let k = 0; k < 3; k++) fx.push({ kind: "drop", x: f.x, y: f.y - 24, vx: (k - 1) * 90, vy: -70, t: 0, d: 0.6 }); yield* wait(0.07); } word(f.x - 44, f.y - 46, "phẹt phẹt"); P.eye = "wow"; P.mouth = "wavy"; yield* wait(0.5); }
      else { P.eye = "wow"; P.mouth = "flat"; word(P.x + 40, gy() - 70, "ơ, hết?", "#6d5ef0"); yield* to(0.2, { aR: 126, turn: 0, lean: 5 }); P.eye = "open"; yield* look(4, -1); yield* wait(0.45); word(P.x + 38, gy() - 84, "chíu!", "#2563eb"); P.eye = "ouch"; sweat(3); splash(P.x, 6); yield* to(0.08, { lean: -14 }, out); yield* wait(0.4); drop(gun); carry = null; yield* shake(); }
      props = []; yield* rest(); smile();
    }
    const splat = (x, y) => { hear("drip", x, { pitch: 0.8 + rnd() * 0.5 }); fx.push({ kind: "splat", x, y, t: 0, d: 1.7, s: 7 + rnd() * 6, far: 46 + rnd() * 60 }); pop(x, y, 5, 0.9); };
    // Up the side of the screen, along the top, as if it were the floor.
    function* wall() {
      const inset = 30, floor = gy() - 28.8, topY = 34, foot = '<ellipse rx="4.6" ry="2.4" fill="#34d399"/>'; let ph = 0, left = 0; P.eye = "sly"; yield* walk(inset + 6, 130); P.mouth = "whistle"; P.gx = 0; P.turn = 0;
      const mark = (dx, dy, r) => { if ((left -= 1) < 0) { left = 8; hear("step", P.x, { pitch: 0.8 + (gy() - P.up) / -2600 + 0.3 }); pins.push({ g: foot, x: P.x + dx, y: gy() - P.up - 28.8 + dy, r, z: 1, o: 1, left: 1.3 }); } };
      const crawl = function* (x0, y0, x1, y1, deg, dx, dy, speed = 215) { const d = Math.hypot(x1 - x0, y1 - y0); yield* tw(d / speed, (k) => { pose(mix(x0, x1, k), mix(y0, y1, k), deg); ph += speed / 60 / 7; steps(ph); mark(dx, dy, deg); }, (k) => k); };
      const corner = (x0, y0, x1, y1, r0, r1) => tw(0.22, (k) => pose(mix(x0, x1, k), mix(y0, y1, k), mix(r0, r1, k)));
      yield* corner(inset + 6, floor, inset, floor - 34, 0, 90); note(); yield* crawl(inset, floor - 34, inset, topY + 34, 90, -26, 0); yield* corner(inset, topY + 34, inset + 34, topY, 90, 180); const end = pick("wall", { fall: 3, round: 2 }), stopX = end === "fall" ? innerWidth * (0.42 + rnd() * 0.2) : innerWidth - inset - 34; yield* crawl(inset + 34, topY, stopX, topY, 180, 0, -26);
      if (end === "fall") { still(); P.mouth = "flat"; P.eye = "open"; yield* look(0, -4); yield* wait(0.4); P.eye = "wow"; P.mouth = "o"; word(P.x, topY + 66, "ơ…", "#d6335b"); yield* wait(0.55); P.gy = 0; const u = P.up; yield* tw(0.55, (k) => { P.up = u * (1 - k); P.rot = 180 + 180 * k; }, inn); P.rot = P.up = 0; land(); P.eye = "ouch"; stars(P.x, gy() - 72, 5, 80); yield* wait(0.6); }
      else { yield* corner(stopX, topY, innerWidth - inset, topY + 34, 180, 270); const fab = T("fab"), low = fab ? fab.home().y - fab.home().h / 2 - 40 : floor - 34; yield* crawl(innerWidth - inset, topY + 34, innerWidth - inset, low, 270, 26, 0, 260); still(); fab?.kick(0, 170, 0, -8); word(innerWidth - 70, low - 20, "boing!", "#047857"); const x0 = P.x, u0 = P.up; yield* tw(0.7, (k) => { P.x = mix(x0, right() - 80, k); P.up = u0 * (1 - k) + 4 * 70 * k * (1 - k); P.rot = 270 + 450 * k; }, (k) => k); P.rot = P.up = 0; P.sq = -0.18; yield* to(0.24, { sq: 0, aL: 150, aR: 150 }, back); yield* wait(0.4); }
      yield* rest(); smile();
    }
    // He has a class of little ones.
    function* chicks() {
      const n = 4, kids = [], gap = 25, dir = P.x < innerWidth * 0.5 ? 1 : -1, x1 = dir > 0 ? right() - 40 : 44 + n * gap, enter = dir > 0 ? -20 : innerWidth + 20; if (dir > 0 && P.x < 44 + n * gap) yield* walk(44 + n * gap, 110); yield* to(0.14, { turn: -dir }); P.mouth = "whistle"; note(); word(P.x, gy() - 88, "tập hợp!", "#6d5ef0"); yield* to(0.2, { aR: 140 }); yield* wait(0.3); yield* rest(0.16);
      for (let i = 0; i < n; i++) kids.push(prop("chick", enter - dir * i * 22, gy() - 8, { z: 1, jump: 0, ph: i * 1.7 })); carry = (dt) => kids.forEach((c, i) => { const goal = P.x - dir * (34 + i * gap), d = goal - c.x; const v = clamp(d * 6, -190, 190); c.x += v * dt; c.ph += Math.abs(v) * dt * 0.16; c.y = gy() - 8 - Math.abs(Math.sin(c.ph)) * Math.min(8, Math.abs(v) * 0.1) - (c.jump || 0); c.r = Math.sin(c.ph) * 7; }); P.turn = -dir; yield* wait(1.1); P.eye = "happy"; yield* walk(x1, 74); yield* to(0.14, { turn: -dir });
      const wave_ = (i) => bg((function* () { yield* wait(0.1 + i * 0.12); hear("peep", kids[i].x, { pitch: 1 + i * 0.09 }); yield* tw(0.36, (k) => { kids[i].jump = 4 * 26 * k * (1 - k); }, (k) => k); })()); yield* par(hop(24, 0.38), (function* () { kids.forEach((_, i) => wave_(i)); yield* wait(0.9); })()); hearts(2); yield* wait(0.3);
      if (pick("chicks", { hair: 3, dive: 2 }) === "hair") { carry = null; P.mouth = "open"; yield* to(0.16, { aL: 96, aR: 96 }); for (const c of kids) { yield* par(arc(c, 0.26, P.x, gy() - 58, 40, 360), move(c, 0.26, { z: 0.5 })); drop(c); P.sq = -0.1; H.v += 60; bg(to(0.14, { sq: 0 }, back)); word(P.x + 24, gy() - 86, "póc!"); } yield* wait(0.3); }
      else { carry = null; P.eye = "wow"; for (const c of kids) { yield* arc(c, 0.3, c.x + 6, gy() + 20, 34, 180); splash(c.x, 3); drop(c); } P.eye = "sorry"; yield* wait(0.4); P.eye = "wow"; word(P.x + 30, gy() - 84, "đợi với!", "#d6335b"); yield* to(0.1, { sq: -0.2 }); yield* leap(P.x - dir * 34, 40, 0.34); P.up = -90; splash(P.x, 6); yield* wait(0.8); yield* to(0.3, { up: -14 }, out); yield* rise(); yield* shake(); }
      props = []; yield* rest(); smile();
    }
    const TRICKS = { juggle, tarzan, doodle, lift, ride, doorbell, tornado, squirt, wall, chicks, rally, piano, pump, fish, hide, sign, glass, magic, bubble, cloud, tightrope, sweep, mosquito, selfie, ufo, dance, tease, gym: () => gym(clamp(innerWidth * 0.55, 90, right() - 40)), cup, steal: prank, pinball: function* () { yield* takeRacket(); yield* pinball(); } };
    // Is there room for it on this screen right now?
    function can(name) {
      const W = innerWidth, t = T("title")?.home(), rows = cards(), fab = T("fab"), low = rows[rows.length - 1], gap = low ? ground() - low.b : 0;
      if (["pump", "magic", "steal", "tease", "mosquito", "pinball", "sweep", "doodle", "ride"].includes(name) && !fab) return false;
      if (["tarzan", "doorbell"].includes(name) && !T("bell")) return false;
      if (name === "lift") return gap >= 60 && gap <= 104;
      if (["piano", "fish", "cup", "juggle"].includes(name) && !T("tab3")) return false;
      if (name === "sign") return Boolean(t && t.t > 40 && t.b < ground() * 0.4);
      if (name === "gym") return gap >= 62 && gap <= 150;
      if (name === "tightrope") return rows.some((c) => c.t > 150 && c.t < ground() - 90 && c.w > 200);
      return W >= 300;
    }

    // ---- between tricks ----
    const SMALL = {
      stroll: { w: 5, *run() { yield* walk(44 + rnd() * (right() - 100), 48 + rnd() * 26); yield* look(0, 0); } },
      peek: { w: 4, *run() { yield* look(3.6, -3); yield* wait(0.5); yield* look(-3.6, 0); yield* wait(0.45); yield* look(0, 0); } },
      yawn: { w: 2, *run() { P.eye = "closed"; P.mouth = "open"; yield* to(0.4, { aL: 140, aR: 140, sq: 0.08 }); yield* wait(0.5); yield* rest(0.3); smile(); } },
      scratch: { w: 2, *run() { yield* to(0.16, { aR: 150, lean: -4 }); for (let i = 0; i < 4; i++) { yield* to(0.08, { aR: 138 }); yield* to(0.08, { aR: 154 }); } yield* rest(); } },
      bell: { w: 2, *run() { yield* look(4, -5); yield* wait(0.4); yield* to(0.1, { up: 5 }); yield* to(0.1, { up: 0 }); yield* wait(0.5); yield* look(0, 0); } },
      tumble: { w: 2, *run() { yield* walk(clamp(P.x + (P.x > 150 ? -60 : 60), 44, right() - 50), 90); P.eye = "wow"; yield* leap(P.x + (P.x > 150 ? -30 : 30), 14, 0.34, P.x > 150 ? -360 : 360); land("bịch!"); P.eye = "ouch"; yield* wait(0.3); P.eye = "innocent"; P.mouth = "whistle"; note(); yield* rest(0.2); yield* wait(0.5); smile(); } },
      pebble: { w: 2, *run() { const d = P.x > innerWidth * 0.45 ? -1 : 1, s = prop(`<path d="M-4 0q0 -6 4 -6t4.500 6z" fill="#cbd5e1" stroke="#17473a" stroke-width="1.600"/>`, P.x + d * 26, gy()); yield* to(0.14, { turn: d * 0.7, gx: d * 2, gy: 4 }); yield* wait(0.25); const leg = d > 0 ? "legR" : "legL"; yield* to(0.14, { [leg]: -26 * d }); yield* to(0.08, { [leg]: 34 * d }, inn); pop(s.x, s.y - 3, 4, 0.7); bg(arc(s, 0.7, d > 0 ? innerWidth + 20 : -20, gy() - 60, 40, d * 900)); yield* rest(); yield* wait(0.6); props = []; } },
      stretch: { w: 2, *run() { for (let i = 0; i < 2; i++) { yield* to(0.3, { lean: -13, aR: 156 }); yield* to(0.3, { lean: 13, aL: 156, aR: 22 }); P.aL = 156; yield* to(0.16, { aL: 22 }); } yield* rest(); } },
      skip: { w: 3, *run() { const d = P.x > 150 ? -1 : 1; P.eye = "happy"; for (let i = 0; i < 3; i++) yield* leap(clamp(P.x + d * 28, 40, right() - 44), 14, 0.24); yield* rest(); smile(); } },
    };
    // ---- when someone touches him ----
    const TOUCH = {
      wave: function* () { yield* hop(20); yield* wave(); },
      tickle: function* () { P.eye = "ouch"; P.mouth = "open"; blush = 0.8; word(P.x + 38, gy() - 82, "hí hí", "#d6478d"); for (let i = 0; i < 7; i++) yield* to(0.07, { lean: i % 2 ? 9 : -9, aL: 60, aR: 60, sq: i % 2 ? 0.04 : -0.04 }); blush = 0; yield* rest(); smile(); },
      five: function* () { P.eye = "happy"; P.mouth = "open"; yield* to(0.1, { sq: -0.16 }); bg(to(0.16, { sq: 0 }, back)); yield* to(0.2, { z: 1.5, aR: 150, up: 16 }, back); const [x, y] = handR(); pop(x, y - 4, 9, 1.8); word(x + 22, y - 26, "bép!"); yield* wait(0.25); yield* par(to(0.24, { z: 1, up: 0 }), rest(0.24)); smile(); },
      tongue: function* () { P.eye = "ouch"; P.mouth = "tongue"; word(P.x + 40, gy() - 82, "lêu lêu", "#d6478d"); yield* to(0.14, { aL: 146, aR: 146, sq: 0.05 }, back); for (let i = 0; i < 5; i++) yield* to(0.09, { lean: i % 2 ? 7 : -7, aL: i % 2 ? 134 : 150, aR: i % 2 ? 150 : 134 }); yield* rest(); smile(); },
      dodge: function* () { const d = P.x > (right() + 20) / 2 ? -1 : 1; P.eye = "sly"; yield* leap(clamp(P.x + d * 74, 44, right() - 44), 30, 0.26); word(P.x, gy() - 84, "hụt rồi!", "#6d5ef0"); P.sq = -0.14; yield* to(0.18, { sq: 0 }, back); P.mouth = "tongue"; yield* wait(0.55); yield* rest(); smile(); },
      shy: function* () { P.eye = "closed"; blush = 1; yield* to(0.2, { aL: 118, aR: 118, lean: 7, sq: -0.06 }); yield* wait(0.6); P.eye = "innocent"; yield* wait(0.5); hearts(1); yield* rest(); blush = 0; smile(); },
      flip: function* () { P.eye = "happy"; P.mouth = "open"; yield* to(0.1, { sq: -0.2 }); yield* leap(P.x, 56, 0.52, rnd() < 0.5 ? 360 : -360); P.sq = -0.2; yield* to(0.24, { sq: 0 }, back); smile(); },
      love: function* () { P.eye = "happy"; P.mouth = "smile"; hearts(4); yield* to(0.2, { aL: 96, aR: 96 }, back); yield* wait(0.6); yield* rest(); smile(); },
      startle: function* () { P.eye = "wow"; P.mouth = "o"; word(P.x, gy() - 92, "á!", "#d6335b"); yield* hop(34, 0.4, to(0.1, { aL: 150, aR: 150 })); sweat(3); yield* rest(); yield* wait(0.3); P.eye = "happy"; P.mouth = "smile"; yield* wait(0.4); smile(); },
    };
    function* dizzy() { P.eye = "ouch"; P.mouth = "wavy"; const ring = [0, 1, 2].map((i) => prop(BONG_STARS[i], 0, 0, { z: 0.6 })); const turnRound = () => ring.forEach((s, i) => { const a = time * 5 + i * 2.1; [s.x, s.y] = [P.x + Math.cos(a) * 26, gy() - P.up - 70 + Math.sin(a) * 6]; }); carry = turnRound; for (let i = 0; i < 4; i++) yield* to(0.28, { lean: i % 2 ? 14 : -14 }); yield* to(0.3, { rot: 84, lean: 0, up: -6 }, inn); land("bịch!"); yield* wait(0.9); carry = null; props = []; P.eye = "sorry"; yield* to(0.24, { rot: 0, up: 0 }, back); yield* shake(); smile(); }
    // ---- ways to turn up, so the first second is not always the same ----
    const ENTER = {
      bar: { w: 4, run: () => appear(56 + rnd() * 90) },
      walk: { w: 2, *run() { Object.assign(P, { x: -40, up: 0 }); yield* walk(70 + rnd() * 80, 70); } },
      roll: { w: 2, *run() { Object.assign(P, { x: -40, up: 0 }); const x1 = 90 + rnd() * 70; yield* tw(0.8, (k) => { P.x = mix(-40, x1, k); P.rot = 720 * k; }, out); P.rot = 0; P.sq = -0.16; yield* to(0.3, { sq: 0, aL: 150, aR: 150 }, back); yield* wait(0.2); yield* rest(); } },
      sky: { w: 2, *run() { const x1 = 80 + rnd() * 110; Object.assign(P, { x: x1, up: 0, fl: ground() + 60, aL: 78, aR: 78, eye: "happy", mouth: "open" }); const f0 = P.fl; yield* tw(1.7, (k) => { P.fl = f0 * (1 - k); H.st = 0.14; P.x = x1 + Math.sin(k * 12) * 26 * (1 - k); P.rot = Math.cos(k * 12) * 18 * (1 - k); }, (k) => k); P.fl = P.rot = 0; P.sq = -0.14; yield* rest(0.24); smile(); } },
      plus: { w: 2, *run() { const f = T("fab")?.home(); if (!f) return yield* appear(74); Object.assign(P, { x: f.x - 8, up: 0, z: 0.2 }); bg(to(0.3, { z: 1 }, back)); T("fab").kick(-60, 0, 60, 2); yield* leap(f.x - 110, 60, 0.5); P.sq = -0.16; yield* to(0.24, { sq: 0 }, back); } },
      caught: { w: 2, *run() { Object.assign(P, { x: 80 + rnd() * 80, up: 0 }); yield* dance(4); P.eye = "wow"; P.mouth = "flat"; yield* to(0.06, { aL: 150, aR: 40, lean: -9 }); yield* wait(0.9); P.eye = "innocent"; P.mouth = "whistle"; yield* rest(0.3); note(); yield* wait(0.6); smile(); } },
    };

    const shown = {}; // what the drawing shows now: only a change is written to the page
    const paint = (name, html) => { if (html || shown[name]) { shown[name] = Boolean(html); layer[name].innerHTML = html; } };
    function advance(dt) {
      time += dt;
      // blink goes on under everything
      if (P.eye === "open" && time > nextBlink) { const t = (time - nextBlink) / 0.15; P.blink = t >= 1 ? 0 : 1 - Math.abs(t * 2 - 1); if (t >= 1) nextBlink = time + 1.6 + rnd() * 2.8; }
      // hair: a spring pulled by how the body moves
      if (dt > 0) {
        const vx = (P.x - H.px) / dt, vu = (P.up - H.pu) / dt, ax = clamp(vx - H.vx, -260, 260), au = clamp(vu - H.vu, -300, 300);
        H.px = P.x; H.pu = P.up; H.vx = vx; H.vu = vu;
        for (let i = 0; i < 2; i++) { const h = dt / 2; H.v += (-150 * H.s - 11 * H.v) * h + ax * 0.32 + vx * 0.5 * h * 3; H.s += H.v * h; H.sv += (-210 * H.st - 12 * H.sv) * h - au * 0.0022; H.st += H.sv * h; }
        H.s = clamp(H.s, -17, 17); H.st = clamp(H.st, -0.16, 0.2);
      }
      if (bird.on) bird.trail.push([bird.x, bird.y]); else bird.trail.shift(); while (bird.trail.length > (bird.hot > 0.5 ? 11 : 8)) bird.trail.shift();
      fx = fx.filter((f) => (f.t += dt) < f.d); pins = pins.filter((p) => (p.left -= dt) > 0);
      if (carry) carry(dt); known.forEach((t) => t.step(dt));
    }
    function draw() {
      const br = Math.sin(time * (sleep ? 1.7 : 2.7)) * (sleep ? 0.032 : 0.014), g = gy(), sy = (1 + P.sq + br) * P.z, sx = (1 - (P.sq + br) * 0.75) * P.z;
      layer.pet.setAttribute("transform", `translate(${P.x} ${g - P.up}) scale(${K * sx} ${K * sy}) translate(${-FX} ${-FY})${P.rot ? ` rotate(${P.rot} 120 150)` : ""}`);
      if (P.off !== shown.off) { shown.off = P.off; layer.stage.style.display = P.off ? "none" : ""; }
      const cut = P.cut !== null ? P.cut : P.up < -2 ? ground() + 7 : null; // below the bar: his feet must not show in the gap under it
      if (cut !== shown.cut) { shown.cut = cut; if (cut === null) layer.stage.removeAttribute("clip-path"); else { layer.stage.setAttribute("clip-path", "url(#bong-cut)"); svg.querySelector("#bong-cut rect").setAttribute("height", Math.max(1, cut + 999)); } }
      layer.shadow.setAttribute("cx", P.x); layer.shadow.setAttribute("cy", g + 1); const far = clamp(1 - Math.max(0, P.up) / 80, 0.35, 1);
      layer.shadow.setAttribute("rx", 19 * far * P.z); layer.shadow.setAttribute("ry", 3.2 * far); layer.shadow.setAttribute("opacity", P.up < -6 || P.off || P.cut !== null || P.fl + P.up > 130 ? 0 : 0.17 * far);
      part.legL.setAttribute("transform", `translate(0 ${-P.liftL}) rotate(${-P.legL} 99 210)`); part.legR.setAttribute("transform", `translate(0 ${-P.liftR}) rotate(${-P.legR} 141 210)`);
      part.torso.setAttribute("transform", `rotate(${P.lean} 120 220)`);
      part.hair.setAttribute("transform", `translate(${120 + P.turn * 1.5} 118) skewX(${H.s}) scale(1 ${1 + H.st}) translate(-120 -118)`);
      part.armL.setAttribute("transform", `translate(66 170) rotate(${P.aL})`); part.armR.setAttribute("transform", `translate(174 170) rotate(${-P.aR})`);
      part.racket.setAttribute("transform", `translate(8 27) rotate(${-P.w}) scale(${Math.max(0.001, P.rk)})`); part.racket.style.display = P.rk > 0.02 ? "" : "none";
      part.face.setAttribute("transform", `translate(${P.turn * 9} 0)`); part.pin.setAttribute("transform", `translate(${P.turn * 5} 0)`);
      part.eyes.setAttribute("transform", P.eye === "open" ? `translate(${P.gx} ${P.gy + 160 * P.blink * 0.92}) scale(1 ${1 - P.blink * 0.92})` : "");
      if (P.eye !== shown.eye) { shown.eye = P.eye; svg.querySelectorAll("[data-e]").forEach((e) => (e.style.display = e.dataset.e === P.eye ? "" : "none")); }
      if (P.mouth !== shown.mouth) { shown.mouth = P.mouth; svg.querySelectorAll("[data-m]").forEach((e) => (e.style.display = e.dataset.m === P.mouth ? "" : "none")); }
      // shuttle and its wake
      layer.bird.style.display = bird.on ? "" : "none"; layer.bird.setAttribute("transform", `translate(${bird.x} ${bird.y}) rotate(${bird.r}) scale(.72)`);
      const t = bird.trail; let d = "";
      if (t.length > 2) { const L = [], R = []; t.forEach(([x, y], i) => { const a = t[Math.max(0, i - 1)], b = t[Math.min(t.length - 1, i + 1)], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, w = (i / (t.length - 1)) * (bird.hot > 0.5 ? 8.5 : 5.5); L.push([x - ((b[1] - a[1]) / n) * w, y + ((b[0] - a[0]) / n) * w]); R.unshift([x + ((b[1] - a[1]) / n) * w, y - ((b[0] - a[0]) / n) * w]); }); d = "M" + [...L, ...R].map((p) => p.map((v) => v.toFixed(1)).join(" ")).join("L") + "Z"; }
      layer.trail.setAttribute("d", d); layer.trail.setAttribute("fill", bird.hot > 0.5 ? "#ffb3d6" : "#7ee8c8"); layer.trail.setAttribute("opacity", bird.hot > 0.5 ? 0.75 : 0.5);
      paint("fx", fx.map((f) => { if (f.t < 0) return ""; const k = f.t / f.d;
        if (f.kind === "puff") return `<circle cx="${f.x + f.vx * f.t}" cy="${f.y + f.vy * f.t}" r="${f.s * (0.6 + out(k))}" fill="${f.c}" stroke="#17473a" stroke-opacity=".25" opacity="${1 - k}"/>`;
        if (f.kind === "jet") return `<circle cx="${mix(f.x, f.u, k)}" cy="${mix(f.y, f.v, k) - 40 * k * (1 - k)}" r="${3.4 - k}" fill="#7dd3fc" stroke="#2f9be6" stroke-width="1"/>`;
        if (f.kind === "splat") { const run = f.far * clamp((k - 0.15) / 0.75, 0, 1) ** 1.6, o = clamp((1 - k) * 4, 0, 1); return `<g opacity="${o}"><path d="M${f.x} ${f.y}v${run}" stroke="#bae6fd" stroke-width="${f.s * 0.7}" stroke-linecap="round" opacity=".55"/><ellipse cx="${f.x}" cy="${f.y}" rx="${f.s * (k < 0.08 ? 1.7 : 1)}" ry="${f.s * 0.9}" fill="#bae6fd" fill-opacity=".85" stroke="#2f9be6" stroke-width="1.6"/><ellipse cx="${f.x}" cy="${f.y + run}" rx="${f.s * 0.62}" ry="${f.s * 0.8}" fill="#bae6fd" stroke="#2f9be6" stroke-width="1.6"/><circle cx="${f.x - f.s * 0.3}" cy="${f.y - f.s * 0.3}" r="${f.s * 0.22}" fill="#fff"/></g>`; }
        if (f.kind === "heart") return `<g transform="translate(${f.x + Math.sin(k * 7 + f.s * 6) * 5} ${f.y - k * 44}) scale(${0.55 + 0.35 * back(Math.min(1, k * 4))})" opacity="${clamp((1 - k) * 2.5, 0, 1)}">${BONG_PROPS.heart}</g>`;
        if (f.kind === "rain") return `<path d="M${f.x} ${f.y + f.far * k * k}v7" stroke="#60a5fa" stroke-width="2.4" stroke-linecap="round" opacity="${k > 0.85 ? 0.4 : 0.9}"/>`;
        if (f.kind === "bolt") return `<path d="M${f.x} ${f.y}l-9 ${f.h * 0.42}h10l-7 ${f.h * 0.58}l19 ${-f.h * 0.66}h-10l6 ${-f.h * 0.34}z" fill="#fde047" stroke="#17473a" stroke-width="2.4" stroke-linejoin="round" opacity="${k < 0.3 || k > 0.5 ? 1 : 0.2}"/>`;
        if (f.kind === "flash") return `<circle cx="${f.x}" cy="${f.y}" r="${10 + out(k) * 46}" fill="#fff" opacity="${0.85 * (1 - k)}"/>`; if (f.kind === "ray") { const a = (6 + out(k) * 13) * f.big, b = (6 + out(Math.max(0, k - 0.25)) * 13) * f.big - 2; return `<path d="M${f.x + Math.cos(f.a) * a} ${f.y + Math.sin(f.a) * a}L${f.x + Math.cos(f.a) * b} ${f.y + Math.sin(f.a) * b}" stroke="#facc15" stroke-width="${3 * (1 - k) + 0.6}" stroke-linecap="round"/>`; }
        if (f.kind === "word") return `<text transform="translate(${f.x} ${f.y - out(k) * 13}) rotate(${f.r}) scale(${k < 0.18 ? back(k / 0.18) : 1})" opacity="${clamp((1 - k) * 3, 0, 1)}" text-anchor="middle" font-family="'Plus Jakarta Sans',Inter,sans-serif" font-weight="800" font-size="17" fill="${f.c}" stroke="#fff" stroke-width="4.500" paint-order="stroke" stroke-linejoin="round">${f.text}</text>`;
        if (f.kind === "drop") return `<path transform="translate(${f.x + f.vx * f.t} ${f.y + f.vy * f.t + 150 * f.t * f.t}) rotate(${f.vx * 0.5}) scale(.62)" opacity="${clamp((1 - k) * 3, 0, 1)}" d="M0 -9q8 10 8 15a8 8 0 0 1 -16 0q0 -5 8 -15z" fill="#bae6fd" stroke="#17473a" stroke-width="3"/>`;
        if (f.kind === "note") return `<g transform="translate(${f.x + k * 22 + Math.sin(k * 8) * 4} ${f.y - k * 46}) scale(${0.6 + k * 0.4}) rotate(${-10 + Math.sin(k * 9) * 12})" opacity="${Math.sin(Math.min(1, k * 1.05) * 3.14)}"><ellipse cx="-3" cy="6" rx="5" ry="4" fill="${f.c}"/><path d="M1.500 6V-9q2 5 8 5" fill="none" stroke="${f.c}" stroke-width="3" stroke-linecap="round"/></g>`;
        if (f.kind === "tap") return `<circle cx="${f.x}" cy="${f.y}" r="${mix(30, 19, out(Math.min(1, k * 2.4)))}" fill="#0f8f73" fill-opacity="${0.3 * Math.min(1, (1 - k) * 2)}" stroke="#fff" stroke-width="3" stroke-opacity="${Math.min(1, (1 - k) * 2)}"/>`;
        return `<g opacity="${clamp((1 - k) * 2.4, 0, 1)}" transform="translate(${f.x + f.vx * f.t} ${f.y + f.vy * f.t + 130 * f.t * f.t}) rotate(${f.r + f.t * 160}) scale(.72)">${BONG_STARS[f.c]}</g>`; }).join(""));
      part.blush.style.opacity = blush;
      layer.coin.style.display = coin.on ? "" : "none"; layer.coin.setAttribute("transform", `translate(${coin.x} ${coin.y}) scale(${coin.z * Math.max(0.12, Math.abs(Math.cos((coin.r * Math.PI) / 360)))} ${coin.z})`);
      const hole = gone && T("fab"); paint("hole", hole ? `<circle cx="${hole.home().x}" cy="${hole.home().y}" r="${hole.home().w / 2 - 2}" fill="none" stroke="#0f8f73" stroke-opacity=".38" stroke-width="2" stroke-dasharray="6 7" stroke-linecap="round" transform="rotate(${time * 14} ${hole.home().x} ${hole.home().y})"/>` : "");
      paint("zzz", sleep ? [0, 1, 2].map((i) => { const k = (time * 0.42 + i / 3) % 1; return `<path transform="translate(${P.x + 20 + k * 18 + Math.sin(k * 7) * 4} ${g - 50 - k * 42}) scale(${0.35 + k * 0.6})" opacity="${Math.sin(k * 3.14)}" d="M-7 -8h14l-14 16h14" fill="none" stroke="#a99cff" stroke-width="4.400" stroke-linecap="round" stroke-linejoin="round"/>`; }).join("") : "");
      const put = (p, o = p.o) => `<g transform="translate(${p.x} ${p.y}) rotate(${p.r}) scale(${Math.max(0.01, p.z)})" opacity="${clamp(o, 0, 1)}">${p.g}</g>`;
      paint("props", props.map((p) => put(p)).join("")); paint("pins", pins.map((p) => put(p, p.left)).join(""));
      paint("cords", cords.map((c) => { const [x, y] = c.a(), [u, v] = c.b(); return c.beam ? `<path d="M${x - 12} ${y}L${u - 34} ${v}H${u + 34}L${x + 12} ${y}z" fill="#fef08a" opacity="${c.o}"/>` : `<path d="M${x} ${y}Q${(x + u) / 2 + (c.sag || 0)} ${(y + v) / 2 + (c.sag || 0)} ${u} ${v}" fill="none" stroke="${c.c}" stroke-width="${c.w}" stroke-linecap="round"/>`; }).join(""));
    }
    const HOME = { up: 0, lean: 0, sq: 0, turn: 0, legL: 0, legR: 0, liftL: 0, liftR: 0, aL: 22, aR: 22, w: 0, rk: 0, gx: 0, gy: 0, eye: "open", mouth: "smile", fl: 0, z: 1, rot: 0, cut: null, off: false };
    const oneOf = (set, name, box) => { const bag = {}; for (const k in set) bag[k] = set[k].w || 1; return set[pick(box, bag)]; };
    const api = {
      P, thing: T, can, force, busy: () => Boolean(main), hidden: () => P.up < -60,
      // is anything on screen more than breathing?
      moving: () => Boolean(main || extra.length || fx.length || props.length || pins.length || [...known.values()].some((t) => t.on && !sleep)) || Math.abs(H.v) + Math.abs(H.sv) > 1,
      ear: null, play(g) { if (main) { Object.assign(P, { legL: 0, legR: 0, liftL: 0, liftR: 0, fl: 0, z: 1, rot: 0, cut: null, off: false }); bird.on = false; bird.hot = 0; extra = []; props = []; cords = []; } main = g; g.next(); },
      step(dt, show = true) { extra = extra.filter((g) => !g.next(dt).done); if (main && main.next(dt).done) main = null; advance(dt); if (show) draw(); },
      // Every borrowed thing home at once, no gliding: the finger that is already down must hit the real button.
      // True when he was up in the air (or off the screen): then he is gone with a puff and comes back from the bar.
      settle() {
        const far = P.off || P.fl + P.up > 34 || P.up < -30 || P.z > 1.3 || P.x < 20 || P.x > right() + 4, x = P.x, y = gy() - P.up - 36; if (main && far && !P.off && y > 0) puff(x, y, 6);
        main = null; extra = []; carry = null; sleep = 0; blush = 0; gone = false; coin.on = bird.on = false; bird.trail = []; bird.hot = 0; props = []; cords = []; pins = []; known.forEach((t) => t.snap());
        Object.assign(P, HOME, { x: clamp(P.x, 44, right() - 44) }); if (far) P.up = -90; draw(); return far;
      },
      away: () => gone, holding: () => gone && T("fab")?.hold && carry !== null && T("fab").z > 0.9 && T("fab").z < 1.1,
      show(on) { svg.style.display = on ? "" : "none"; }, box: () => ({ x: P.x - 24, y: gy() - P.up - 72, w: 48, h: 72 }),
      trick: (name) => TRICKS[name](), small: () => oneOf(SMALL, "", "small").run(), touch: (name) => (name ? TOUCH[name] : oneOf(TOUCH, "", "touch"))(), enter: () => oneOf(ENTER, "", "enter").run(), dizzy,
      *asleepAlready() { const f = T("fab").home(); P.x = f.x - f.w / 2 - 13; yield* pillow(); },
      *comeBack() { const how = pick("back", { rise: 3, peek: 3, other: 2 }); if (how === "other" || P.up < -60) return yield* appear(50 + rnd() * (right() - 110)); if (how === "peek") { yield* look(-3.6, 0); yield* wait(0.2); yield* look(3.6, 0); yield* wait(0.2); yield* look(0, 0); } yield* rise(); },
      acts: { giveBack, treasure, pillow, duck, rise, nap, look, wait, walk, appear, putAway, steal, whistle, rollBack, takeRacket, hop, wave },
    };
    draw();
    return api;
  }
  // ---- a life of his own: what he does next and when. Pure, so test_bong.js runs it with node. ----
  // w: how often it comes up · rest: hours before this phone sees the same trick again
  const GAGS = {
    steal: { w: 9, rest: 5 }, // the owner's favourite: two or three times a day
    juggle: { w: 4, rest: 8 }, tarzan: { w: 4, rest: 8 }, doodle: { w: 4, rest: 8 }, lift: { w: 4, rest: 8 }, ride: { w: 4, rest: 8 }, doorbell: { w: 4, rest: 6 }, tornado: { w: 3, rest: 10 }, squirt: { w: 4, rest: 8 }, wall: { w: 4, rest: 8 }, chicks: { w: 3, rest: 12 },
    piano: { w: 4, rest: 10 }, fish: { w: 4, rest: 8 }, hide: { w: 4, rest: 8 }, bubble: { w: 4, rest: 10 }, rally: { w: 3, rest: 10 }, dance: { w: 3, rest: 10 }, tease: { w: 3, rest: 14 },
    pinball: { w: 3, rest: 14 }, gym: { w: 3, rest: 14 }, tightrope: { w: 3, rest: 14 }, pump: { w: 4, rest: 14 }, magic: { w: 4, rest: 14 }, glass: { w: 3, rest: 14 }, cloud: { w: 4, rest: 14 },
    sweep: { w: 3, rest: 14 }, mosquito: { w: 3, rest: 14 }, selfie: { w: 3, rest: 14 }, cup: { w: 2, rest: 20 }, sign: { w: 3, rest: 30 }, ufo: { w: 0.4, rest: 96 },
  };
  function drawOne(bag, rnd) {
    let sum = 0; for (const k in bag) sum += bag[k];
    let at = rnd() * sum; for (const k in bag) if ((at -= bag[k]) < 0) return k;
    return null;
  }
  // Something this phone has not seen lately; new ones first. Null: everything is still resting.
  function choose(able, seen, now, rnd) {
    const bag = {};
    for (const n of able) { const last = seen[n] || 0; if (GAGS[n] && now - last >= GAGS[n].rest * 36e5) bag[n] = GAGS[n].w * (last ? 1 : 2.2); }
    const name = drawOne(bag, rnd); if (name) return name;
    // someone is watching for a long time: the one seen longest ago, if that is not just now
    return able.filter((n) => GAGS[n] && GAGS[n].rest < 20 && now - (seen[n] || 0) > 20 * 6e4).sort((a, b) => (seen[a] || 0) - (seen[b] || 0))[0] || null;
  }
  // Seconds of quiet before the next trick ("Nghịch nhiều hơn", 22/12/2026): uneven on purpose, one time
  // in four straight on to the next one, and a little longer the longer someone stays.
  const pause = (done, rnd) => (!done ? 2 + 5 * rnd() : rnd() < 0.27 ? 2 + 2 * rnd() : 7 + 28 * rnd() ** 2 + Math.min(done, 8) * 2);
  const isNight = (d) => { const h = d.getHours() + d.getMinutes() / 60; return h >= 22.5 || h < 5; };

  // sound() → BongSound.create(), or null · muted(): the switch on this phone
  // opts: ground, right, things (see create) · allowed() · load() / save(o): this phone's memory · ask(): opens Hỏi Bông, or null
  function live(opts) {
    const pet = create(opts), voice = opts.sound?.() || null, later = (a, b) => a + (b - a) * rnd();
    let raf = 0, last = 0, on = false, checked = 0, hid = false, quiet = 0, down = null, idle = 2, next = 5, done = 0, asleep = false, alone = 0, swallow = false, opens = false, lent = null, lentTimer = 0, pokes = [], faults = 0, pill = null, pillTimer = 0;
    // He is heard only by someone who has touched him, and only until they leave the app.
    let heard = false; pet.ear = (name, o) => { if (heard && voice && !opts.muted?.()) voice.play(name, isNight(new Date()) ? { ...o, gain: 0.5 * (o.gain || 1) } : o); };
    const listen = () => { if (voice && !opts.muted?.()) { heard = true; voice.wake(); } };
    const remember = (name) => { const o = opts.load(); o.seen = { ...(o.seen || {}), [name]: Date.now() }; opts.save(o); };
    const noPill = () => { clearTimeout(pillTimer); pill?.remove(); pill = null; };
    function askPill() {
      noPill(); if (!opts.ask?.()) return; const b = pet.box(); pill = document.createElement("button"); pill.type = "button"; pill.className = "bong-ask"; pill.textContent = "Hỏi Bông"; pill.style.left = `${clamp(b.x + b.w / 2, 60, innerWidth - 60)}px`; pill.style.top = `${Math.max(60, b.y - 62)}px`;
      pill.addEventListener("click", () => { noPill(); opts.ask()(); }); document.body.append(pill); pillTimer = setTimeout(noPill, 4500);
    }
    // Everything back in its place at once; if he was up in the air he is gone, and comes back from the bar.
    function settle() { asleep = false; alone = 0; voice?.hush(); if (pet.settle()) { hid = true; quiet = 0.9; } }
    function touched(x, y) {
      const now = Date.now(); pokes = pokes.filter((t) => now - t < 3500); pokes.push(now); next = Math.max(next, 5); idle = 2;
      if (pet.holding()) return pet.play(pet.acts.giveBack());
      const was = asleep; settle(); if (hid) return; if (pokes.length > 4) { pokes = []; return pet.play(pet.dizzy()); }
      pet.play(was ? pet.touch("startle") : pet.touch()); askPill();
    }
    const near = (x, y) => { const f = pet.thing("fab")?.home(); return f && Math.hypot(x - f.x, y - f.y) < f.w / 2 + 4; };
    const mine = (e) => { // his, unless a small button of the page lies under the finger
      const b = pet.box(); if (hid || e.clientX < b.x || e.clientX > b.x + b.w || e.clientY < b.y || e.clientY > b.y + b.h) return false;
      const c = e.target.closest?.("button, a, input, select, label"); return !c || c.getBoundingClientRect().width > 220 || pet.holding();
    };
    function press(e) {
      swallow = opens = false; lent = null; if (pill && e.target === pill) return; noPill(); alone = 0; down = { x: e.clientX, y: e.clientY, moved: false, own: mine(e) };
      if (down.own) return;
      opens = pet.away() && near(e.clientX, e.clientY); // the empty place of the + still opens it
      const free = !pet.busy() && !asleep && !hid, seen = e.target.closest?.("button, a"); settle(); quiet = 0.9;
      // what the finger touched has just gone home from under it (an icon in the air, the + rolling by): it still opens
      if (seen && !opens) { const r = seen.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) lent = seen; }
      if (free) pet.play(pet.acts.look(clamp((e.clientX - pet.P.x) / 26, -4.5, 4.5), clamp((e.clientY - pet.box().y) / 60, -5, 3))); next = Math.max(next, 4); idle = 1.2;
    }
    function shy() { if (hid) { quiet = 0.9; return; } settle(); hid = true; quiet = 0.9; if (!pet.hidden()) pet.play(pet.acts.duck()); }
    function drag(e) { if (down && !down.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 9) { down.moved = true; shy(); } }
    function openLent() { clearTimeout(lentTimer); const b = lent; lent = null; if (b?.isConnected) b.click(); }
    function release(e) { if (!down) return; const d = down; down = null; if (lent) { clearTimeout(lentTimer); if (d.moved || e.type !== "pointerup") lent = null; else lentTimer = setTimeout(openLent, 350); } if (d.own && !d.moved && e.type === "pointerup") { swallow = true; listen(); touched(d.x, d.y); } }
    function click(e) {
      if (swallow) { swallow = false; listen(); e.preventDefault(); e.stopImmediatePropagation(); return; }
      if (lent) { e.preventDefault(); e.stopImmediatePropagation(); return openLent(); }
      if (opens) { opens = false; const fab = opts.things().fab; if (fab && !fab.contains(e.target)) { e.preventDefault(); e.stopImmediatePropagation(); fab.click(); } }
    }
    const scrolled = () => { if (down || Math.abs(window.scrollY - (scrolled.y || 0)) > 3) shy(); scrolled.y = window.scrollY; };
    const EVENTS = [["pointerdown", press], ["pointermove", drag], ["pointerup", release], ["pointercancel", release], ["click", click], ["scroll", scrolled]];

    function think(dt) {
      if (hid) { if (!down && (quiet -= dt) <= 0 && !pet.busy()) { hid = false; pet.play(pet.comeBack()); } return; }
      if (pet.busy() || asleep) return; alone += dt; next -= dt; idle -= dt;
      if (isNight(new Date()) && next <= 0 && pet.can("tease")) { asleep = true; return pet.play(pet.acts.pillow()); }
      if (alone > 240) { asleep = true; return pet.play(pet.acts.nap()); }
      if (next <= 0) { const name = choose(Object.keys(GAGS).filter(pet.can), opts.load().seen || {}, Date.now(), rnd); if (name) { remember(name); done++; pet.play(pet.trick(name)); } next = pause(done, rnd); idle = later(1.2, 3); return; }
      if (idle <= 0) { idle = later(0.8, 4.5); pet.play(pet.small()); }
    }
    function loop(t) {
      raf = requestAnimationFrame(loop); if (t - checked > 250) { checked = t; if (!opts.allowed()) return stop(); }
      const wait = pet.moving() ? 0 : asleep ? 100 : 42; if (t - last < wait) return; // breathing alone needs few frames: easier on the battery
      let dt = Math.min(0.12, (t - last) / 1000 || 0); last = t;
      try { think(dt); while (dt > 0) { pet.step(Math.min(dt, 0.0175), dt <= 0.0175); dt -= 0.0175; } } catch (err) { pet.settle(); faults++; console.warn("Bông:", err); if (faults > 2) stop(true); }
    }
    function start() {
      if (on || faults > 2) return; on = true; last = checked = 0; hid = asleep = false; down = null; idle = later(1, 3); next = pause(0, rnd); scrolled.y = window.scrollY; EVENTS.forEach(([n, f]) => window.addEventListener(n, f, { capture: true, passive: n !== "click" })); pet.show(true); pet.play(isNight(new Date()) && pet.can("tease") ? ((asleep = true), pet.asleepAlready()) : pet.enter()); raf = requestAnimationFrame(loop);
    }
    function stop() { if (!on) return; on = false; lent = null; cancelAnimationFrame(raf); noPill(); EVENTS.forEach(([n, f]) => window.removeEventListener(n, f, { capture: true })); voice?.sleep(); if (document.hidden) heard = false; pet.settle(); pet.show(false); }
    // "Tiền đã về!" on screen: the coin falls out of that very message
    function payday(icon) { if (!on || hid || pet.holding()) return; setTimeout(() => { if (!on || hid || !icon.isConnected) return; settle(); if (hid) return; const q = icon.getBoundingClientRect(); if (q.width) pet.play(pet.acts.treasure([q.x + q.width / 2, q.y + q.height / 2])); }, 550); }
    return { start, stop, coin: payday, pet, running: () => on };
  }

  const api = { create, live, choose, pause, isNight, GAGS, seed: (n) => { let s = n; rnd = () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646; } };
  if (typeof window !== "undefined") window.BongPet = api;
  if (typeof module !== "undefined") module.exports = api;
})();
