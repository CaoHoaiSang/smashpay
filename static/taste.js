/* SmashPay · "Hồ sơ cầu lông của tôi".
 *
 * What this phone learns about its owner from the gear advisor (Tư vấn): play style, level,
 * singles or doubles, arm strength, budgets, foot shape… It all stays in localStorage on this
 * phone ("smashpay.taste"): nothing in this file talks to the server, and the app only uses
 * the result after the owner said "Đúng, nhớ giúp mình" (or saved it themselves).
 *
 * The hard part is telling a real answer from a slip, or from someone trying the buttons, so
 * the rules are plain functions (test_taste.py runs them with node):
 *   - an answer nobody touched (the form's default) is never evidence;
 *   - a visit counts once per question, with the answer it ended on;
 *   - a tap corrected within SLIP_SECONDS is a slip, not a second choice;
 *   - trying several options of one question in a visit makes that visit count little;
 *   - leaving within a few seconds without opening anything counts little (a peek);
 *   - opening a shop link, copying or sharing the result counts double;
 *   - one day never counts more than DAY_CAP, and old visits fade (HALF_LIFE_DAYS);
 *   - "sure" = the same answer on two different days, clearly ahead of any other answer.
 * Being sure only earns the right to ASK. Nothing is tailored before the owner agrees.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SmashTaste = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const STORE_KEY = "smashpay.taste";
  const SLIP_SECONDS = 3; // a second tap this soon replaces the first one
  const QUICK_EXIT_SECONDS = 8; // changed something, then left this fast: a peek
  const LOOK_SECONDS = 20; // changed nothing: only counts after looking this long
  const MAX_DWELL_SECONDS = 600;
  const HALF_LIFE_DAYS = 120;
  const MAX_AGE_DAYS = 365;
  const DAY_CAP = 2; // ten visits in one afternoon are still one afternoon
  const SOLID_DAY = 0.5; // a day only counts as "another day" from this weight
  const MIN_SCORE = 1.5;
  const MIN_SHARE = 0.7;
  const MIN_DAYS = 2;
  const MAX_VISITS = 40;
  const ASK_AGAIN_DAYS = 30;

  // Advisor form -> its questions -> the profile attribute each one feeds.
  const ATTRS = {
    racket: { level: "level", style: "style", format: "format", strength: "strength", budget: "racket_budget", brand: "brand", pain: "pain" },
    shoes: { foot: "foot", priority: "shoe_priority", budget: "shoe_budget" },
    strings: { feel: "string_feel", level: "level", breaks: "breaks", pain: "pain" },
  };
  const ALL_ATTRS = ["style", "level", "format", "strength", "racket_budget", "brand", "pain", "foot", "shoe_priority", "shoe_budget", "string_feel", "breaks"];
  // "Lối đánh" is known once these are; the rest are extras.
  const CORE = ["style", "level"];

  // ---------- dates ----------

  function dateOf(ms) {
    // Days are Vietnamese days (UTC+7), like everywhere else in the app.
    return new Date(ms + 7 * 3600000).toISOString().slice(0, 10);
  }

  function dayNumber(iso) {
    const t = Date.parse(`${iso}T00:00:00Z`);
    return Number.isFinite(t) ? Math.round(t / 86400000) : NaN;
  }

  function dayGap(fromIso, toIso) {
    return dayNumber(toIso) - dayNumber(fromIso);
  }

  function addDays(iso, days) {
    return new Date((dayNumber(iso) + days) * 86400000).toISOString().slice(0, 10);
  }

  function asValue(v) {
    if (v === true) return "1";
    if (v === false) return "0";
    return String(v == null ? "" : v);
  }

  // ---------- one visit ----------

  function newLive(topic, answers, nowMs) {
    return { topic, startedAt: nowMs, lastChangeAt: 0, changes: {}, lastTap: {}, engaged: false, answers: { ...(answers || {}) } };
  }

  /** A chip was tapped. Returns nothing; `live` and `touched` are updated in place. */
  function applyTouch(live, touched, key, answers, nowMs) {
    if (!ATTRS[live.topic] || !ATTRS[live.topic][key]) return;
    const soon = live.lastTap[key] && nowMs - live.lastTap[key] < SLIP_SECONDS * 1000;
    // A tap right after another on the same question corrects a slip: still one choice.
    if (!soon || !live.changes[key]) live.changes[key] = (live.changes[key] || 0) + 1;
    live.lastTap[key] = nowMs;
    live.lastChangeAt = nowMs;
    live.answers = { ...(answers || {}) };
    touched[live.topic] = { ...(touched[live.topic] || {}), [key]: 1 };
  }

  /** What a visit leaves behind, or null when it says nothing about the person. */
  function closeVisit(live, touched, nowMs) {
    const map = live && ATTRS[live.topic];
    if (!map) return null;
    const mine = Object.keys((touched && touched[live.topic]) || {}).filter((k) => map[k] && live.answers[k] !== undefined);
    if (!mine.length) return null; // every answer is still the form's default
    const changed = Object.keys(live.changes).length > 0;
    const from = live.lastChangeAt || live.startedAt;
    const dwell = Math.min(MAX_DWELL_SECONDS, Math.max(0, Math.round((nowMs - from) / 1000)));
    if (!changed && !live.engaged && dwell < LOOK_SECONDS) return null; // opened and left
    const a = {};
    const n = {};
    mine.forEach((k) => {
      a[map[k]] = asValue(live.answers[k]);
      if (live.changes[k]) n[map[k]] = live.changes[k];
    });
    return { d: dateOf(nowMs), t: live.topic, a, n, s: dwell, c: live.engaged ? 1 : 0 };
  }

  /** How much one visit says about one attribute, before fading with age. */
  function visitWeight(visit, attr) {
    const changes = (visit.n && visit.n[attr]) || 0;
    let w = 1;
    if (changes >= 3) w = 0.25; // went through the options: trying, not choosing
    else if (changes === 2) w = 0.6;
    if (!visit.c && (visit.s || 0) < QUICK_EXIT_SECONDS) w *= 0.4;
    if (visit.c) w *= 2;
    return w;
  }

  // ---------- what the visits add up to ----------

  /** { attr: { value: { score, days } } } from the visits of days after `since`. */
  function tally(visits, today, since) {
    const perDay = {}; // attr -> value -> day -> raw weight
    (visits || []).forEach((v) => {
      if (!v || !v.a || !v.d) return;
      const age = dayGap(v.d, today);
      if (!(age >= 0) || age > MAX_AGE_DAYS) return;
      if (since && !(v.d > since)) return;
      Object.keys(v.a).forEach((attr) => {
        if (!ALL_ATTRS.includes(attr)) return;
        const value = v.a[attr];
        const days = ((perDay[attr] = perDay[attr] || {})[value] = perDay[attr][value] || {});
        days[v.d] = (days[v.d] || 0) + visitWeight(v, attr);
      });
    });
    const out = {};
    Object.keys(perDay).forEach((attr) => {
      out[attr] = {};
      Object.keys(perDay[attr]).forEach((value) => {
        let score = 0;
        let days = 0;
        const dates = [];
        Object.keys(perDay[attr][value]).forEach((d) => {
          const raw = Math.min(DAY_CAP, perDay[attr][value][d]);
          score += raw * Math.pow(0.5, dayGap(d, today) / HALF_LIFE_DAYS);
          if (raw >= SOLID_DAY) {
            days += 1;
            dates.push(d);
          }
        });
        out[attr][value] = { score, days, dates: dates.sort() };
      });
    });
    return out;
  }

  function judge(values) {
    let total = 0;
    let top = null;
    Object.keys(values || {}).forEach((value) => {
      total += values[value].score;
      if (!top || values[value].score > values[top].score) top = value;
    });
    if (top === null) return { value: "", score: 0, share: 0, days: 0, dates: [], sure: false };
    const { score, days, dates } = values[top];
    const share = total > 0 ? score / total : 0;
    return { value: top, score, share, days, dates, sure: score >= MIN_SCORE && share >= MIN_SHARE && days >= MIN_DAYS };
  }

  /** What the visits say: every attribute judged, the sure ones, and whether to ask. */
  function infer(visits, today, since) {
    const counted = tally(visits, today, since || "");
    const attrs = {};
    const sure = {};
    Object.keys(counted).forEach((attr) => {
      attrs[attr] = judge(counted[attr]);
      if (attrs[attr].sure) sure[attr] = attrs[attr].value;
    });
    return { attrs, sure, ready: CORE.every((attr) => sure[attr] !== undefined) };
  }

  /**
   * The one question worth asking now, or null:
   *   { kind: "confirm", values, dates }  no profile yet and the visits agree;
   *   { kind: "update", changes, dates }  the visits since the profile was saved disagree with it,
   *                                       or add something it does not have.
   */
  function prompt(store, today, extraVisit) {
    if (!store || store.off) return null;
    const ask = store.ask || {};
    if (ask.until && today < ask.until) return null;
    const visits = extraVisit ? [...(store.visits || []), extraVisit] : store.visits || [];
    const profile = store.profile;
    if (!profile) {
      const got = infer(visits, today, ask.after || "");
      if (!got.ready) return null;
      return { kind: "confirm", values: got.sure, dates: got.attrs.style.dates };
    }
    const since = [profile.at || "", ask.after || ""].sort().pop();
    const got = infer(visits, today, since);
    const changes = {};
    let dates = [];
    Object.keys(got.sure).forEach((attr) => {
      const now = got.sure[attr];
      const before = (profile.values || {})[attr];
      if (before === now) return;
      changes[attr] = { from: before === undefined ? "" : before, to: now };
      dates = got.attrs[attr].dates;
    });
    return Object.keys(changes).length ? { kind: "update", changes, dates } : null;
  }

  // ---------- the store ----------

  function emptyStore() {
    return { v: 1, off: false, touched: {}, visits: [], profile: null, ask: null, hidden: {} };
  }

  function clean(raw) {
    const s = emptyStore();
    if (!raw || typeof raw !== "object") return s;
    s.off = Boolean(raw.off);
    if (raw.touched && typeof raw.touched === "object") {
      Object.keys(ATTRS).forEach((topic) => {
        if (raw.touched[topic] && typeof raw.touched[topic] === "object") s.touched[topic] = { ...raw.touched[topic] };
      });
    }
    if (Array.isArray(raw.visits)) {
      s.visits = raw.visits.filter((v) => v && typeof v === "object" && typeof v.d === "string" && v.a && typeof v.a === "object").slice(-MAX_VISITS);
    }
    if (raw.profile && typeof raw.profile === "object" && raw.profile.values && typeof raw.profile.values === "object") {
      const values = {};
      ALL_ATTRS.forEach((attr) => {
        if (raw.profile.values[attr] !== undefined) values[attr] = asValue(raw.profile.values[attr]);
      });
      if (Object.keys(values).length) s.profile = { at: String(raw.profile.at || ""), via: String(raw.profile.via || ""), values };
    }
    if (raw.ask && typeof raw.ask === "object") s.ask = { until: String(raw.ask.until || ""), after: String(raw.ask.after || "") };
    if (raw.hidden && typeof raw.hidden === "object") s.hidden = { ...raw.hidden };
    return s;
  }

  function addVisit(store, visit) {
    if (!visit || store.off) return store;
    store.visits = [...(store.visits || []), visit].slice(-MAX_VISITS);
    return store;
  }

  /** The owner agreed (or saved, or edited): these values are the profile from today. */
  function confirm(store, values, via, today) {
    const merged = { ...((store.profile && store.profile.values) || {}) };
    Object.keys(values || {}).forEach((attr) => {
      if (!ALL_ATTRS.includes(attr)) return;
      const v = asValue(values[attr]);
      if (v === "") delete merged[attr];
      else merged[attr] = v;
    });
    store.profile = Object.keys(merged).length ? { at: today, via: via || "ask", values: merged } : null;
    store.ask = null;
    return store;
  }

  /** "Mình chỉ xem thử" / "Giữ nguyên": stop asking for a while, and start counting afresh. */
  function decline(store, today) {
    store.ask = { until: addDays(today, ASK_AGAIN_DAYS), after: today };
    return store;
  }

  function forgetProfile(store, today) {
    store.profile = null;
    store.visits = [];
    store.hidden = {};
    store.ask = { until: addDays(today, ASK_AGAIN_DAYS), after: today };
    return store;
  }

  /** Advisor answers for one form, from the profile (only what the profile knows). */
  function answersFor(topic, values) {
    const out = {};
    const map = ATTRS[topic] || {};
    Object.keys(map).forEach((key) => {
      const v = (values || {})[map[key]];
      if (v === undefined) return;
      out[key] = key === "pain" || key === "breaks" ? v === "1" : v;
    });
    return out;
  }

  /** Profile values from one advisor form's answers (every question, for an explicit save). */
  function valuesFrom(topic, answers) {
    const out = {};
    const map = ATTRS[topic] || {};
    Object.keys(map).forEach((key) => {
      if ((answers || {})[key] !== undefined) out[map[key]] = asValue(answers[key]);
    });
    return out;
  }

  // ---------- in the browser ----------

  let live = null;

  function storage() {
    try {
      return typeof localStorage !== "undefined" ? localStorage : null;
    } catch (_) {
      return null;
    }
  }

  function load() {
    const box = storage();
    if (!box) return emptyStore();
    try {
      return clean(JSON.parse(box.getItem(STORE_KEY) || "null"));
    } catch (_) {
      return emptyStore();
    }
  }

  function save(store) {
    const box = storage();
    if (!box) return;
    try {
      box.setItem(STORE_KEY, JSON.stringify(store));
    } catch (_) {}
  }

  function today() {
    return dateOf(Date.now());
  }

  /** A form of the advisor is now on screen. Ends the visit to the previous one. */
  function begin(topic, answers) {
    end();
    live = ATTRS[topic] ? newLive(topic, answers, Date.now()) : null;
  }

  function touch(topic, key, answers) {
    const store = load();
    if (store.off) return;
    if (!live || live.topic !== topic) live = ATTRS[topic] ? newLive(topic, answers, Date.now()) : null;
    if (!live) return;
    applyTouch(live, store.touched, key, answers, Date.now());
    save(store);
  }

  function engage() {
    if (live) live.engaged = true;
  }

  function end() {
    if (!live) return;
    const store = load();
    const visit = closeVisit(live, store.touched, Date.now());
    live = null;
    if (visit && !store.off) save(addVisit(store, visit));
  }

  /** The question to ask now, counting the visit in progress as if it ended this second. */
  function ask() {
    const store = load();
    const visit = live ? closeVisit(live, store.touched, Date.now()) : null;
    return prompt(store, today(), visit);
  }

  function profile() {
    return load().profile;
  }

  /** The profile kept with the account (app.js asks the server) replaces this phone's own.
      "Hay đau tay" is about health and never goes up, so the phone keeps its own answer. */
  function adopt(kept) {
    const store = load();
    const pain = store.profile && store.profile.values.pain;
    store.profile = clean({ profile: kept }).profile;
    if (store.profile && pain !== undefined) store.profile.values.pain = pain;
    save(store);
  }

  function agree(values, via) {
    save(confirm(load(), values, via, today()));
  }

  function notNow() {
    save(decline(load(), today()));
  }

  function forget() {
    save(forgetProfile(load(), today()));
  }

  function setOff(off) {
    const store = off ? emptyStore() : load();
    store.off = Boolean(off);
    live = off ? null : live;
    save(store);
  }

  function isOff() {
    return load().off;
  }

  function hide(id, days) {
    const store = load();
    store.hidden[String(id)] = addDays(today(), days || 60);
    save(store);
  }

  function isHidden(id) {
    const until = load().hidden[String(id)];
    return Boolean(until && today() < until);
  }

  function showAll() {
    const store = load();
    store.hidden = {};
    save(store);
  }

  return {
    // rules (tested)
    ATTRS,
    ALL_ATTRS,
    CORE,
    SLIP_SECONDS,
    QUICK_EXIT_SECONDS,
    LOOK_SECONDS,
    DAY_CAP,
    MIN_DAYS,
    ASK_AGAIN_DAYS,
    dateOf,
    addDays,
    newLive,
    applyTouch,
    closeVisit,
    visitWeight,
    tally,
    judge,
    infer,
    prompt,
    emptyStore,
    clean,
    addVisit,
    confirm,
    decline,
    forgetProfile,
    answersFor,
    valuesFrom,
    // browser
    load,
    begin,
    touch,
    engage,
    end,
    ask,
    profile,
    adopt,
    agree,
    notNow,
    forget,
    setOff,
    isOff,
    hide,
    isHidden,
    showAll,
  };
});
