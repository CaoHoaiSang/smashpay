// Bông's small noises (22/12/2026, chủ web: "có thêm hiệu ứng âm thanh nhẹ nữa thì hay quá").
// Every sound is made on the phone out of a few tones and a little noise: no audio files, no network.
// He is silent until someone touches him: this app is opened to look at money, often among other people.
// SOUNDS says how each one is made, SAY which one goes with a comic word ("bụp!"). The same render()
// plays them live and mixes the demo videos.
(() => {
  // [wave, starts at s, lasts s, loudness, pitch from, pitch to, extra]
  // extra: hold = stays up instead of dying away · a = attack · via = pitches in between · vib = [times a second, share of the pitch]
  // · am = trembles so many times a second · q = how narrow the noise is · lp = cuts what is above · at = a filter that moves from–to
  const sing = (t, d, g, ...p) => ["triangle", t, d, g, p[0], p[p.length - 1], { hold: 1, a: 0.018, via: p, lp: 2400, vib: [7, 0.012] }]; // his own voice
  const key = (f) => [["sine", 0, 0.5, 1, f, f], ["sine", 0, 0.12, 0.35, f * 4, f * 4], ["triangle", 0, 0.05, 0.3, f * 2, f * 2]];
  const SOUNDS = {
    // things touching things
    racket: [["noise", 0, 0.05, 1, 2600, 1500, { q: 1.2 }], ["sine", 0, 0.09, 0.9, 620, 380], ["triangle", 0, 0.12, 0.25, 1240, 1180]],
    knock: [["sine", 0, 0.07, 1, 980, 820], ["sine", 0, 0.05, 0.5, 1720, 1600], ["noise", 0, 0.015, 0.5, 3000, 2000, { q: 1 }]],
    tock: [["sine", 0, 0.05, 1, 640, 520], ["noise", 0, 0.02, 0.6, 3600, 2600, { q: 1 }]],
    smack: [["noise", 0, 0.07, 1, 1900, 700, { q: 0.8 }], ["sine", 0, 0.1, 0.8, 420, 190]],
    thud: [["sine", 0, 0.15, 1, 520, 230], ["triangle", 0, 0.08, 0.5, 820, 380], ["noise", 0, 0.07, 0.6, 1100, 520, { q: 0.7 }]],
    squash: [["noise", 0, 0.16, 1, 1900, 560, { q: 0.9 }], ["sine", 0, 0.2, 0.8, 640, 250], ["sine", 0.12, 0.1, 0.5, 460, 760]],
    crash: [["sine", 0, 0.22, 1, 500, 200], ["noise", 0, 0.2, 0.9, 1400, 480, { q: 0.6 }], ["tri", 0.16, 0.07, 0.4, 940, 700], ["tri", 0.24, 0.07, 0.28, 1120, 840]],
    pop: [["sine", 0, 0.075, 1, 380, 1150], ["noise", 0, 0.012, 0.35, 2400, 2400, { q: 1 }]],
    plop: [["sine", 0, 0.1, 1, 520, 230], ["sine", 0.05, 0.07, 0.35, 300, 480]],
    hop: [["sine", 0, 0.06, 1, 500, 720]],
    step: [["sine", 0, 0.03, 1, 760, 560], ["noise", 0, 0.012, 0.4, 2600, 2000, { q: 1 }]],
    toss: [["sine", 0, 0.08, 1, 560, 900]],
    boing: [["triangle", 0, 0.42, 1, 380, 560, { via: [380, 900, 560], vib: [17, 0.16], lp: 2600 }], ["sine", 0, 0.3, 0.4, 760, 1100, { vib: [17, 0.16] }]],
    snap: [["noise", 0, 0.03, 1, 4200, 2200, { q: 0.8 }], ["sine", 0, 0.05, 0.6, 1500, 500]],
    zip: [["noise", 0, 0.2, 1, 900, 5200, { q: 2.2, a: 0.03 }]],
    skid: [["triangle", 0, 0.4, 0.7, 1250, 980, { hold: 1, a: 0.02, vib: [31, 0.05] }], ["noise", 0, 0.4, 0.5, 2600, 1500, { q: 3, hold: 1, a: 0.02 }]],
    marker: [["noise", 0, 0.26, 0.5, 3100, 3700, { q: 5, hold: 1, a: 0.02, am: 13 }], ["sine", 0, 0.24, 0.16, 1900, 2250, { hold: 1, a: 0.02, vib: [13, 0.05] }]],
    broom: [["noise", 0, 0.19, 1, 2200, 3600, { q: 0.9, a: 0.07 }]],
    shutter: [["noise", 0, 0.022, 1, 4200, 3200, { q: 1 }], ["noise", 0.075, 0.03, 0.8, 2800, 2000, { q: 1 }], ["sine", 0.075, 0.03, 0.4, 900, 700]],
    // bells and little tunes
    ring: [["sine", 0, 0.5, 1, 1865, 1865, { am: 21 }], ["sine", 0, 0.42, 0.5, 2794, 2794, { am: 21 }], ["sine", 0, 0.1, 0.25, 4699, 4699]],
    ting: [["sine", 0, 0.6, 1, 1568, 1568], ["sine", 0, 0.42, 0.45, 3140, 3140], ["sine", 0, 0.16, 0.25, 4710, 4710]],
    coin: [["sine", 0, 0.09, 0.8, 1319, 1319], ["sine", 0.075, 0.5, 1, 1760, 1760], ["sine", 0.075, 0.3, 0.3, 3520, 3520]],
    tada: [["triangle", 0, 0.11, 0.8, 523, 523], ["triangle", 0.11, 0.11, 0.8, 659, 659], ["triangle", 0.22, 0.45, 0.9, 784, 784], ["sine", 0.22, 0.5, 0.7, 1047, 1047]],
    heart: [["sine", 0, 0.3, 0.8, 1047, 1047], ["sine", 0.09, 0.42, 1, 1319, 1319]],
    do: key(523.25), re: key(587.33), mi: key(659.25), fa: key(698.46), sol: key(783.99),
    whistle: [["sine", 0, 0.17, 1, 1420, 1580, { hold: 1, a: 0.03, vib: [6, 0.01] }], ["noise", 0, 0.17, 0.12, 1500, 1600, { q: 6, hold: 1, a: 0.03 }]],
    // water, air, weather
    splash: [["noise", 0, 0.3, 1, 1700, 520, { q: 0.8, a: 0.012 }], ["sine", 0.02, 0.1, 0.6, 360, 760], ["sine", 0.13, 0.07, 0.35, 620, 1050]],
    drip: [["sine", 0, 0.06, 1, 720, 1500], ["noise", 0, 0.05, 0.35, 2600, 1500, { q: 1 }]],
    squirt: [["noise", 0, 0.17, 1, 5200, 2100, { q: 1.6, a: 0.01 }], ["sine", 0, 0.13, 0.4, 1700, 620]],
    breath: [["noise", 0, 0.24, 1, 700, 1500, { q: 1.1, a: 0.07 }]],
    fizz: [["noise", 0, 0.9, 1, 4600, 2300, { q: 1.4, hold: 1, a: 0.05 }], ["sine", 0, 0.9, 0.12, 1500, 520, { hold: 1, a: 0.05, vib: [19, 0.09] }]],
    wind: [["noise", 0, 3.6, 1, 420, 460, { q: 2.4, hold: 1, a: 0.5, via: [420, 900, 620, 1100, 460] }], ["sine", 0, 3.6, 0.16, 300, 330, { hold: 1, a: 0.5, via: [300, 520, 420, 600, 330], vib: [9, 0.06] }]],
    rain: [["noise", 0, 2.4, 1, 5200, 4600, { q: 0.7, hold: 1, a: 0.5 }]],
    boom: [["sine", 0, 0.4, 1, 560, 150], ["noise", 0, 0.36, 0.9, 1500, 360, { q: 0.6 }], ["triangle", 0, 0.12, 0.5, 980, 330]],
    zap: [["sawtooth", 0, 0.2, 0.7, 1500, 240, { lp: 3200, vib: [58, 0.25] }], ["noise", 0, 0.12, 0.7, 4200, 1300, { q: 1 }]],
    beam: [["sine", 0, 1.7, 1, 330, 470, { hold: 1, a: 0.25, vib: [6, 0.09] }], ["sine", 0, 1.7, 0.5, 497, 708, { hold: 1, a: 0.25, vib: [6, 0.09] }]],
    buzz: [["sawtooth", 0, 0.9, 1, 560, 600, { hold: 1, a: 0.12, via: [560, 690, 520, 650, 600], lp: 1700, vib: [24, 0.03] }]],
    raspberry: [["sawtooth", 0, 0.13, 1, 270, 215, { hold: 1, am: 34, lp: 1700 }], ["sawtooth", 0.2, 0.2, 1, 285, 200, { hold: 1, am: 30, lp: 1700 }]],
    // his voice, and his friends'
    giggle: [sing(0, 0.09, 1, 760, 1010), sing(0.13, 0.1, 0.9, 860, 1120)],
    yelp: [sing(0, 0.15, 1, 720, 1230, 1060)],
    huh: [sing(0, 0.2, 1, 520, 500, 800)],
    uhoh: [sing(0, 0.13, 1, 700, 680), sing(0.18, 0.26, 1, 540, 420)],
    nope: [sing(0, 0.24, 1, 560, 600, 390)],
    tease: [sing(0, 0.13, 1, 780, 760), sing(0.15, 0.13, 1, 590, 580), sing(0.3, 0.13, 1, 780, 760), sing(0.45, 0.2, 1, 590, 540)],
    call: [sing(0, 0.12, 1, 620, 640), sing(0.15, 0.22, 1, 820, 900, 780)],
    heave: [sing(0, 0.17, 1, 430, 610, 470)],
    yodel: [["triangle", 0, 1.05, 1, 520, 560, { hold: 1, a: 0.03, via: [520, 780, 560, 790, 550, 760, 560], lp: 2600, vib: [8, 0.02] }]],
    growl: [["sawtooth", 0, 0.32, 1, 330, 270, { hold: 1, a: 0.04, am: 27, lp: 1700 }]],
    gasp: [["noise", 0, 0.2, 0.8, 1400, 2600, { q: 2, a: 0.12 }], sing(0.02, 0.16, 0.5, 560, 760)],
    sneeze: [["noise", 0, 0.28, 1, 3600, 1300, { q: 0.8, a: 0.01 }], sing(0, 0.2, 0.7, 980, 420)],
    shush: [["noise", 0, 0.42, 1, 5000, 4300, { q: 1.6, hold: 1, a: 0.06 }]],
    peep: [["sine", 0, 0.07, 1, 1900, 2500], ["sine", 0.09, 0.06, 0.8, 2100, 2650]],
    tiny: [["sine", 0, 0.07, 1, 1500, 1900], ["sine", 0.1, 0.08, 0.9, 1600, 2050]],
  };
  // Makes them equally soft to the ear. Measured, not guessed: each one rendered alone, A-weighted, loudest 50 ms at
  // -32 dB (small things), -27 dB (most) or -24 dB (bells, bangs), peak never above -14 dB. New sound: measure it too.
  const LEVEL = { racket: 0.2697, knock: 0.1964, tock: 0.2334, smack: 0.2844, thud: 0.2064, squash: 0.3001, crash: 0.2239, pop: 0.2699, plop: 0.2948, hop: 0.2435, step: 0.2859, toss: 0.1927, boing: 0.2025, snap: 0.3269, zip: 1.3403, skid: 0.082, marker: 0.2611, broom: 0.4198, shutter: 0.5435, ring: 0.1799, ting: 0.094, coin: 0.1458, tada: 0.1763, heart: 0.1175, do: 0.1607, re: 0.1493, mi: 0.1399, fa: 0.1359, sol: 0.1287, whistle: 0.0452, splash: 0.3916, drip: 0.1899, squirt: 0.3777, breath: 0.7058, fizz: 0.1833, wind: 0.3037, rain: 0.1595, boom: 0.188, zap: 0.2961, beam: 0.0626, buzz: 0.0773, raspberry: 0.1515, giggle: 0.112, yelp: 0.0932, huh: 0.1483, uhoh: 0.1211, nope: 0.1354, tease: 0.1135, call: 0.1063, heave: 0.137, yodel: 0.1145, growl: 0.2463, gasp: 0.1403, sneeze: 0.1528, shush: 0.2088, peep: 0.1386, tiny: 0.1426 };
  const SAY = {
    "póc!": "pop", "bóc!": "pop", "bụp!": "plop", "cạch!": "tock", "cộp!": "tock", "cộc!": "knock", "bốp!": "smack", "bép!": "smack", "bộp!": "smack", "phịch!": "thud", "bịch!": "thud", "rầm!": "crash", "BẸP!": "squash", "ĐÙNG!": "boom",
    "boing!": "boing", "phựt!": "snap", "tách!": "shutter", "cạp!": "snap", "xoẹt!": "zip", "kéééét": "skid", "xẹt!": "zap", "reng!": "ring", "keng!": "coin", "xong!": "ting", "bóng loáng!": "ting", "ta đa!": "tada", "vô địch!": "tada",
    "đô": "do", "rê": "re", "mi": "mi", "pha": "fa", "son": "sol", "tõm!": "splash", "chíu!": "squirt", "phù!": "breath", "xììì…": "fizz", "xìììì!": "fizz", "vù ù ù": "wind", "ù ù ù": "beam", "vo ve": "buzz", "phẹt phẹt": "raspberry",
    "hí hí": "giggle", "hi hi": "tiny", "á!": "yelp", "a!": "yelp", "á á!": "yelp", "eo ơi!": "yelp", "ơ?": "huh", "ủa?": "huh", "?": "huh", "ủa, nút +?": "huh", "ơ…": "uhoh", "ơ ơ ơ": "uhoh", "ơ, hết?": "huh", "mất rồi!": "uhoh", "hông!": "nope",
    "lêu lêu": "tease", "hụt rồi!": "tease", "nè!": "call", "ú òa!": "call", "tập hợp!": "call", "đợi với!": "call", "hây": "heave", "dzô": "heave", "tá!": "heave", "dzô!": "heave", 1: "heave", 2: "heave", 3: "heave",
    "a á à á a!": "yodel", "grừ!": "growl", "hắt…": "gasp", "HẮT XÌ!": "sneeze", "suỵt…": "shush",
  };
  const VOLUME = 1.6; // the one knob: about 10 dB softer than an ordinary phone video

  let hiss = null; // two seconds of noise, shared
  function noise(ctx) {
    if (hiss && hiss.sampleRate === ctx.sampleRate) return hiss;
    hiss = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate); const d = hiss.getChannelData(0); let s = 7;
    for (let i = 0; i < d.length; i++) { s = (s * 16807) % 2147483647; d[i] = (s / 1073741823.5 - 1) * 0.7; }
    return hiss;
  }
  // Puts one sound on the clock of ctx (live or offline); returns when it ends.
  function render(ctx, out, name, when, { pitch = 1, gain = 1, pan = 0 } = {}) {
    const rows = SOUNDS[name]; if (!rows) return when;
    const to = ctx.createGain(); to.gain.value = gain * (LEVEL[name] || 0.05) * VOLUME; let end = when, exit = to;
    if (ctx.createStereoPanner) { exit = ctx.createStereoPanner(); exit.pan.value = Math.max(-0.7, Math.min(0.7, pan)); to.connect(exit); }
    exit.connect(out);
    for (const [wave, t, d, g, f0, f1, o = {}] of rows) {
      const at = when + t, stop = at + d, a = Math.min(o.a || 0.004, d / 2), env = ctx.createGain(), isNoise = wave === "noise", path = (o.via || [f0, f1]).map((f) => f * pitch);
      const src = isNoise ? ctx.createBufferSource() : ctx.createOscillator(); let last = src, tune;
      if (isNoise) { src.buffer = noise(ctx); src.loop = true; last = ctx.createBiquadFilter(); last.type = "bandpass"; last.Q.value = o.q || 1; src.connect(last); tune = last.frequency; }
      else { src.type = wave === "tri" ? "triangle" : wave; tune = src.frequency; }
      tune.setValueAtTime(path[0], at); path.slice(1).forEach((f, i) => tune.exponentialRampToValueAtTime(Math.max(20, f), at + (d * (i + 1)) / (path.length - 1)));
      const wobble = (rate, depth, target) => { const l = ctx.createOscillator(), m = ctx.createGain(); l.frequency.value = rate; m.gain.value = depth; l.connect(m); m.connect(target); l.start(at); l.stop(stop + 0.05); };
      if (o.vib) wobble(o.vib[0], path[0] * o.vib[1], tune);
      if (o.lp) { const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = o.lp; last.connect(f); last = f; }
      if (o.am) { const m = ctx.createGain(); m.gain.value = 0.6; wobble(o.am, 0.4, m.gain); last.connect(m); last = m; }
      env.gain.setValueAtTime(0.0001, at); env.gain.exponentialRampToValueAtTime(g, at + a);
      if (o.hold) { env.gain.setValueAtTime(g, Math.max(at + a, stop - Math.min(0.12, d * 0.4))); env.gain.linearRampToValueAtTime(0.0001, stop); } else env.gain.exponentialRampToValueAtTime(0.001, stop);
      last.connect(env); env.connect(to); src.start(at, isNoise ? (t * 7.3 + f0 * 0.0007) % 1.5 : undefined); src.stop(stop + 0.03); end = Math.max(end, stop);
    }
    return end;
  }

  // One per page. wake() must run inside a tap: phones allow no sound before one.
  function create() {
    const Ctx = window.AudioContext || window.webkitAudioContext; let ctx = null, bus = null, until = 0, timer = 0, before = null; const last = {};
    // iPhones: the scoreboard's voice must sound even on a muted phone ("playback", app.js). Bông must not:
    // while he is heard the page is "ambient" — silent with the ring switch off, and music goes on playing.
    const session = typeof navigator !== "undefined" ? navigator.audioSession : null;
    const polite = () => { try { if (session && session.type !== "ambient") { before = session.type; session.type = "ambient"; } } catch (_) {} };
    const handBack = () => { try { if (session && before !== null && session.type === "ambient") session.type = before; } catch (_) {} before = null; };
    const rest = () => { clearTimeout(timer); timer = setTimeout(() => { if (ctx?.state === "running" && ctx.currentTime > until) ctx.suspend().catch(() => {}); else if (ctx?.state === "running") rest(); }, 3000); }; // an idle audio clock still costs battery
    function open() { bus = ctx.createGain(); bus.connect(ctx.destination); }
    function now(name, o) { polite(); until = Math.max(until, render(ctx, bus, name, ctx.currentTime + 0.012, o)); rest(); }
    return {
      wake() { try { if (!Ctx) return; polite(); if (!ctx) { ctx = new Ctx({ latencyHint: "interactive" }); open(); } if (ctx.state !== "running") ctx.resume().catch(() => {}); rest(); } catch (_) { ctx = null; } },
      play(name, o = {}) {
        if (name === "say") name = SAY[o.text]; if (!ctx || !SOUNDS[name] || document.hidden) return;
        const t = performance.now(); if (t - (last[name] || -999) < 45) return; last[name] = t; // never two of the same on top of each other
        if (ctx.state === "running") return now(name, o);
        const mine = bus; ctx.resume().then(() => { if (performance.now() - t < 220 && mine === bus && ctx.state === "running") now(name, o); }).catch(() => {});
      },
      hush() { if (!ctx || !bus || until < ctx.currentTime) return; const b = bus; b.gain.setTargetAtTime(0, ctx.currentTime, 0.02); setTimeout(() => b.disconnect(), 250); until = 0; open(); },
      sleep() { clearTimeout(timer); this.hush(); handBack(); if (ctx?.state === "running") ctx.suspend().catch(() => {}); },
    };
  }
  const BongSound = { create, render, SOUNDS, SAY, LEVEL };
  if (typeof window !== "undefined") window.BongSound = BongSound;
  if (typeof module !== "undefined") module.exports = BongSound;
})();
