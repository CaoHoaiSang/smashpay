// Rules of the pickleball scoreboard (static/pickleball.js). Run by test_pickleball.py: `node test_pickleball_rules.js`.
"use strict";

const assert = require("assert");
const PB = require("./static/pickleball.js");

let passed = 0;
let total = 0;
function check(name, fn) {
  total += 1;
  try {
    fn();
    passed += 1;
  } catch (err) {
    console.log(`FAIL ${name}: ${err.message}`);
  }
}

function play(winners, opts = {}, first = "A") {
  let s = PB.start(first, opts);
  for (const w of winners) s = PB.rally(s, w, opts).state;
  return s;
}

check("a doubles game starts 0-0-2 from the right", () => {
  const s = PB.start("A");
  assert.strictEqual(PB.call(s), "0-0-2");
  assert.strictEqual(s.court, "R");
});

check("the first service turn has one server: one fault is a side out", () => {
  const s = play(["B"]);
  assert.strictEqual(s.serving, "B");
  assert.strictEqual(s.server, 1);
  assert.strictEqual(PB.call(s), "0-0-1");
});

check("only the serving team scores; the server switches court after a point", () => {
  const s = play(["B", "B", "B"]);
  assert.deepStrictEqual([s.a, s.b, s.court], [0, 2, "R"]);
  assert.strictEqual(PB.call(s), "2-0-1");
});

check("first fault goes to server 2 on the other court, second fault is a side out", () => {
  let s = play(["B", "B"]); // B 1-0, server 1 on the left
  s = PB.rally(s, "A").state;
  assert.deepStrictEqual([s.serving, s.server, s.court, s.b], ["B", 2, "R", 1]);
  assert.strictEqual(PB.call(s), "1-0-2");
  s = PB.rally(s, "A").state;
  assert.deepStrictEqual([s.serving, s.server, s.court], ["A", 1, "R"]);
  assert.strictEqual(PB.call(s), "0-1-1");
});

check("the call of the mockup: 4 – 2 – 1", () => {
  const s = { a: 4, b: 2, serving: "A", server: 1, court: "R" };
  assert.strictEqual(PB.call(s), "4-2-1");
  assert.strictEqual(PB.call(s, { doubles: false }), "4-2");
});

check("rally scoring: every rally scores and the winner serves", () => {
  const s = play(["B", "A", "A"], { rally: true });
  assert.deepStrictEqual([s.a, s.b, s.serving], [2, 1, "A"]);
});

check("singles: one fault is a side out", () => {
  const s = play(["A", "B"], { doubles: false });
  assert.deepStrictEqual([s.a, s.serving, s.server], [1, "B", 1]);
});

check("singles and rally scoring serve from the court of the server's score", () => {
  const singles = play(["A", "B"], { doubles: false }); // A 1-0, side out to B on 0
  assert.strictEqual(singles.court, "R");
  const odd = play(["B", "B", "A"], { doubles: false }); // B 1-0... B serves 1, side out to A on 0
  assert.strictEqual(odd.court, "R");
  const back = play(["A", "B", "B", "A"], { doubles: false }); // A 1, B 1, side out to A on 1
  assert.deepStrictEqual([back.serving, back.court], ["A", "L"]);
  const rally = play(["B", "A"], { rally: true }); // 1-1, A serves on 1
  assert.deepStrictEqual([rally.serving, rally.court], ["A", "L"]);
});

check("games end at the target with a 2-point lead, no cap", () => {
  assert.strictEqual(PB.gameWinner(11, 9, 11), "A");
  assert.strictEqual(PB.gameWinner(11, 10, 11), "");
  assert.strictEqual(PB.gameWinner(14, 16, 11), "B");
  assert.strictEqual(PB.gameWinner(30, 29, 11), "");
});

check("game point only for the team that can score", () => {
  const s = { a: 10, b: 5, serving: "B", server: 1, court: "R" };
  assert.strictEqual(PB.gamePoint(s, "A", 11), false);
  assert.strictEqual(PB.gamePoint({ ...s, serving: "A" }, "A", 11), true);
  assert.strictEqual(PB.gamePoint(s, "A", 11, { rally: true }), true);
});

console.log(`${passed}/${total} passed`);
process.exit(passed === total ? 0 : 1);
