// Rules of "Hồ sơ cầu lông của tôi" (static/taste.js). Run by test_taste.py: `node test_taste.js`.
// The question every case asks: does the phone tell a real answer from a slip or from someone
// trying the buttons, and does it stay quiet until it is sure?
"use strict";

const assert = require("assert");
const T = require("./static/taste.js");

const DAY = 86400000;
const BASE = Date.parse("2026-12-01T05:00:00Z"); // 12:00 in Vietnam
const at = (day, seconds = 0) => BASE + day * DAY + seconds * 1000;
const dayIso = (day) => T.dateOf(at(day));

const RACKET = { level: "casual", style: "allround", format: "doubles", strength: "normal", budget: "700_1500", brand: "any", pain: false };

/** One visit to a form: taps = [[secondsFromStart, key, value]], then leave after `leave` seconds. */
function visit(store, day, taps, { topic = "racket", leave = 60, engaged = false, answers = RACKET } = {}) {
  const current = { ...answers };
  const live = T.newLive(topic, current, at(day));
  taps.forEach(([sec, key, value]) => {
    current[key] = value;
    T.applyTouch(live, store.touched, key, current, at(day, sec));
  });
  if (engaged) live.engaged = true;
  const last = taps.length ? taps[taps.length - 1][0] : 0;
  const v = T.closeVisit(live, store.touched, at(day, last + leave));
  T.addVisit(store, v);
  return { v, answers: current };
}

const cases = [];
const test = (name, fn) => cases.push([name, fn]);

test("an answer nobody touched is never evidence", () => {
  const store = T.emptyStore();
  const { v } = visit(store, 0, [], { leave: 300 });
  assert.strictEqual(v, null);
  assert.strictEqual(store.visits.length, 0);
  assert.strictEqual(T.prompt(store, dayIso(0)), null);
});

test("one careful visit is not enough: the same answer must come back another day", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [9, "level", "intermediate"]], { engaged: true });
  assert.deepStrictEqual(first.v.a, { style: "attack", level: "intermediate" });
  assert.strictEqual(T.infer(store.visits, dayIso(0)).ready, false);
  assert.strictEqual(T.prompt(store, dayIso(0)), null);
  // Three days later: opens the advisor, changes nothing, reads the result for a while.
  const second = visit(store, 3, [], { leave: 25, answers: first.answers });
  assert.deepStrictEqual(second.v.a, { style: "attack", level: "intermediate" });
  const got = T.infer(store.visits, dayIso(3));
  assert.strictEqual(got.ready, true);
  assert.deepStrictEqual(got.sure, { style: "attack", level: "intermediate" });
  const q = T.prompt(store, dayIso(3));
  assert.strictEqual(q.kind, "confirm");
  assert.deepStrictEqual(q.values, { style: "attack", level: "intermediate" });
  assert.deepStrictEqual(q.dates, [dayIso(0), dayIso(3)]);
});

test("ten visits in one afternoon are still one day", () => {
  const store = T.emptyStore();
  let answers = RACKET;
  for (let i = 0; i < 10; i += 1) {
    answers = visit(store, 0, i === 0 ? [[2, "style", "attack"], [6, "level", "new"]] : [], { leave: 40, answers, engaged: true }).answers;
  }
  const got = T.infer(store.visits, dayIso(0));
  assert.strictEqual(got.attrs.style.days, 1);
  assert.ok(got.attrs.style.score <= T.DAY_CAP + 1e-9);
  assert.strictEqual(got.ready, false);
});

test("opened and left at once says nothing", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [5, "level", "casual"]]);
  const peek = visit(store, 2, [], { leave: 4, answers: first.answers });
  assert.strictEqual(peek.v, null);
  assert.strictEqual(T.infer(store.visits, dayIso(2)).ready, false);
});

test("a slip corrected within a few seconds is one choice, not two", () => {
  const store = T.emptyStore();
  const live = T.newLive("racket", RACKET, at(0));
  T.applyTouch(live, store.touched, "style", { ...RACKET, style: "defense" }, at(0, 5));
  T.applyTouch(live, store.touched, "style", { ...RACKET, style: "attack" }, at(0, 6));
  assert.strictEqual(live.changes.style, 1);
  const v = T.closeVisit(live, store.touched, at(0, 60));
  assert.strictEqual(v.a.style, "attack");
  assert.strictEqual(T.visitWeight(v, "style"), 1);
});

test("trying every option does not make the phone sure", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [8, "level", "casual"]]);
  // Another day: goes through the styles to see what changes, ends on "attack" again.
  const tried = visit(store, 4, [[5, "style", "defense"], [15, "style", "control"], [25, "style", "allround"], [35, "style", "attack"]], { answers: first.answers });
  assert.strictEqual(tried.v.n.style, 4);
  assert.strictEqual(T.visitWeight(tried.v, "style"), 0.25);
  const got = T.infer(store.visits, dayIso(4));
  assert.strictEqual(got.attrs.style.days, 1, "the trying day is not a second day");
  assert.strictEqual(got.attrs.style.sure, false);
  // "level" was left alone and looked at: that one did come back.
  assert.strictEqual(got.attrs.level.sure, true);
  assert.strictEqual(got.ready, false);
});

test("a change and a quick exit is a peek, unless a shop link was opened", () => {
  const peek = T.emptyStore();
  const a = visit(peek, 0, [[2, "style", "control"], [6, "level", "advanced"]]);
  visit(peek, 5, [[1, "style", "control"]], { leave: 3, answers: { ...a.answers, style: "attack" } });
  assert.strictEqual(T.infer(peek.visits, dayIso(5)).attrs.style.sure, false);

  const buyer = T.emptyStore();
  const b = visit(buyer, 0, [[2, "style", "control"], [6, "level", "advanced"]]);
  visit(buyer, 5, [[1, "strength", "strong"]], { leave: 3, engaged: true, answers: b.answers });
  const got = T.infer(buyer.visits, dayIso(5));
  assert.strictEqual(got.attrs.style.sure, true);
  assert.strictEqual(got.ready, true);
});

test("two answers that keep taking turns: not sure about either", () => {
  const store = T.emptyStore();
  let answers = visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]).answers;
  answers = visit(store, 2, [[2, "style", "defense"]], { answers }).answers;
  answers = visit(store, 4, [[2, "style", "attack"]], { answers }).answers;
  visit(store, 6, [[2, "style", "defense"]], { answers });
  const got = T.infer(store.visits, dayIso(6));
  assert.ok(got.attrs.style.share < 0.7);
  assert.strictEqual(got.attrs.style.sure, false);
  assert.strictEqual(got.attrs.level.sure, true);
  assert.strictEqual(T.prompt(store, dayIso(6)), null);
});

test("old visits fade, and after a year they are gone", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]);
  visit(store, 3, [], { leave: 30, answers: first.answers });
  assert.strictEqual(T.infer(store.visits, dayIso(3)).ready, true);
  assert.strictEqual(T.infer(store.visits, dayIso(300)).ready, false, "10 months on, ask again only on new visits");
  assert.deepStrictEqual(T.infer(store.visits, dayIso(400)).attrs, {});
});

test("'Mình chỉ xem thử' stops the question and starts counting afresh", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]);
  visit(store, 3, [], { leave: 30, answers: first.answers });
  assert.ok(T.prompt(store, dayIso(3)));
  T.decline(store, dayIso(3));
  assert.strictEqual(T.prompt(store, dayIso(4)), null);
  assert.strictEqual(T.prompt(store, dayIso(3 + T.ASK_AGAIN_DAYS + 1)), null, "the visits from before the no do not count");
  visit(store, 40, [], { leave: 30, answers: first.answers });
  assert.strictEqual(T.prompt(store, dayIso(40)), null, "one new day is not two");
  visit(store, 44, [], { leave: 30, answers: first.answers });
  assert.strictEqual(T.prompt(store, dayIso(44)).kind, "confirm");
});

test("after a yes: quiet, until the visits since then say something else", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]);
  visit(store, 3, [], { leave: 30, answers: first.answers });
  T.confirm(store, T.prompt(store, dayIso(3)).values, "ask", dayIso(3));
  assert.deepStrictEqual(store.profile.values, { style: "attack", level: "casual" });
  assert.strictEqual(T.prompt(store, dayIso(3)), null);
  // Still attack on later days: nothing to ask.
  visit(store, 10, [], { leave: 30, answers: first.answers });
  visit(store, 12, [], { leave: 30, answers: first.answers });
  assert.strictEqual(T.prompt(store, dayIso(12)), null);
  // Now defense on two later days, and the old answer no longer shows up.
  const moved = visit(store, 20, [[3, "style", "defense"]], { answers: first.answers });
  assert.strictEqual(T.prompt(store, dayIso(20)), null, "one day of something else is not a change of mind");
  visit(store, 23, [], { leave: 30, answers: moved.answers });
  visit(store, 26, [], { leave: 30, answers: moved.answers });
  visit(store, 29, [], { leave: 30, answers: moved.answers });
  visit(store, 32, [], { leave: 30, answers: moved.answers });
  visit(store, 35, [], { leave: 30, answers: moved.answers });
  const q = T.prompt(store, dayIso(35));
  assert.strictEqual(q.kind, "update");
  assert.deepStrictEqual(q.changes, { style: { from: "attack", to: "defense" } });
  T.decline(store, dayIso(35));
  assert.strictEqual(T.prompt(store, dayIso(36)), null);
  assert.strictEqual(store.profile.values.style, "attack", "a no keeps the profile as it was");
});

test("something new learnt later (shoes) is offered, never added silently", () => {
  const store = T.emptyStore();
  T.confirm(store, { style: "control", level: "new" }, "save", dayIso(0));
  const shoes = { foot: "normal", priority: "cushion", budget: "1000_2000" };
  const first = visit(store, 5, [[3, "foot", "wide"]], { topic: "shoes", answers: shoes });
  visit(store, 9, [], { topic: "shoes", leave: 40, answers: first.answers });
  assert.strictEqual(store.profile.values.foot, undefined);
  const q = T.prompt(store, dayIso(9));
  assert.strictEqual(q.kind, "update");
  assert.deepStrictEqual(q.changes, { foot: { from: "", to: "wide" } });
  T.confirm(store, { foot: "wide" }, "ask", dayIso(9));
  assert.deepStrictEqual(store.profile.values, { style: "control", level: "new", foot: "wide" });
});

test("switched off: nothing is kept and nothing is asked", () => {
  const store = T.emptyStore();
  store.off = true;
  visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]);
  visit(store, 3, [[2, "style", "attack"]]);
  assert.strictEqual(store.visits.length, 0);
  assert.strictEqual(T.prompt(store, dayIso(3)), null);
});

test("forgetting the profile wipes the visits too", () => {
  const store = T.emptyStore();
  const first = visit(store, 0, [[2, "style", "attack"], [6, "level", "casual"]]);
  visit(store, 3, [], { leave: 30, answers: first.answers });
  T.confirm(store, { style: "attack", level: "casual" }, "ask", dayIso(3));
  T.forgetProfile(store, dayIso(5));
  assert.strictEqual(store.profile, null);
  assert.strictEqual(store.visits.length, 0);
  assert.strictEqual(T.prompt(store, dayIso(6)), null);
});

test("answers and profile values convert both ways, yes/no included", () => {
  const values = T.valuesFrom("racket", { ...RACKET, style: "attack", pain: true });
  assert.deepStrictEqual(values, { level: "casual", style: "attack", format: "doubles", strength: "normal", racket_budget: "700_1500", brand: "any", pain: "1" });
  assert.deepStrictEqual(T.answersFor("racket", values), { ...RACKET, style: "attack", pain: true });
  assert.deepStrictEqual(T.answersFor("strings", { level: "new", pain: "0", string_feel: "control" }), { feel: "control", level: "new", pain: false });
  assert.deepStrictEqual(T.answersFor("shoes", { style: "attack" }), {});
});

test("a damaged or foreign store is read as an empty one", () => {
  [null, 7, "x", [], { visits: "no", profile: { values: 3 }, touched: 9, ask: 1, hidden: [] }].forEach((raw) => {
    const s = T.clean(raw);
    assert.deepStrictEqual(s.visits, []);
    assert.strictEqual(s.profile, null);
  });
  const kept = T.clean({ profile: { at: "2026-12-01", values: { style: "attack", nonsense: "x", pain: true } }, visits: [{ d: "2026-12-01", a: { style: "attack" } }, { nope: 1 }] });
  assert.deepStrictEqual(kept.profile.values, { style: "attack", pain: "1" });
  assert.strictEqual(kept.visits.length, 1);
});

let failed = 0;
cases.forEach(([name, fn]) => {
  try {
    fn();
    console.log(`ok   ${name}`);
  } catch (err) {
    failed += 1;
    console.log(`FAIL ${name}\n     ${String(err && err.message).split("\n").join("\n     ")}`);
  }
});
console.log(`${cases.length - failed}/${cases.length} passed`);
process.exit(failed ? 1 : 0);
