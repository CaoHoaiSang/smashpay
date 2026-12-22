// Run by test_treats.py: node test_treats.js
const assert = require("assert");
const T = require("./static/treats.js");

const ids = [1, 2, 3, 4, 5, 6, 7, 8];
const item = (name, amount, who, mode = "per_person") => ({ name, amount, mode, who: Object.fromEntries(Object.entries(who)) });

// The owner's morning: 2 cà phê, 4 trà đá, 2 nước mía.
const drinks = [item("Cà phê", 25000, { 7: 1, 8: 1 }), item("Trà đá", 5000, { 1: 1, 3: 1, 5: 1, 6: 1 }), item("Nước mía", 15000, { 2: 1, 4: 1 })];
assert.strictEqual(T.total(drinks, ids), 100000);
assert.strictEqual(T.label(drinks, ids), "2 cà phê, 4 trà đá, 2 nước mía");
let out = T.toItems(drinks, ids, "drink");
assert.deepStrictEqual(out[0], { item_name: "Cà phê", amount: 25000, pricing_mode: "per_person", participant_ids: [7, 8] });
assert.strictEqual(out.length, 3);

// A second cup is a line of its own, and folds back when the expense is opened again.
const two = [item("Cà phê", 25000, { 1: 2, 2: 1, 3: 3 })];
out = T.toItems(two, ids, "drink");
assert.deepStrictEqual(out.map((x) => [x.item_name, x.participant_ids]), [["Cà phê", [1, 2, 3]], ["Cà phê (ly thứ 2)", [1, 3]], ["Cà phê (ly thứ 3)", [3]]]);
assert.strictEqual(out.reduce((a, x) => a + x.amount * x.participant_ids.length, 0), T.total(two, ids));
assert.deepStrictEqual(T.fromItems(out)[0].who, { 1: 2, 2: 1, 3: 3 });
assert.strictEqual(T.fromItems(out).length, 1);
assert.strictEqual(T.toItems([item("Bánh mì", 20000, { 1: 2 })], ids, "snack")[1].item_name, "Bánh mì (phần thứ 2)");

// Somebody taken off the evening is not charged and does not count.
assert.strictEqual(T.total(drinks, [1, 2, 3]), 25000);
assert.deepStrictEqual(T.toItems(drinks, [1, 2, 3], "drink").map((x) => x.participant_ids), [[1, 3], [2]]);

// One plate for some people: the price once, whoever shares it.
const plate = [item("Đĩa trái cây", 60000, { 1: 1, 2: 1, 3: 5 }, "split_total")];
assert.strictEqual(T.total(plate, ids), 60000);
assert.deepStrictEqual(T.toItems(plate, ids, "snack"), [{ item_name: "Đĩa trái cây", amount: 60000, pricing_mode: "split_total", participant_ids: [1, 2, 3] }]);
assert.strictEqual(T.label(plate, ids), "đĩa trái cây");

// The same dish at two prices stays two dishes.
const same = T.fromItems([
  { item_name: "Cà phê", amount: 25000, pricing_mode: "per_person", participant_ids: [1] },
  { item_name: "Cà phê", amount: 30000, pricing_mode: "per_person", participant_ids: [2] },
  { item_name: "Cà phê (ly thứ 2)", amount: 30000, pricing_mode: "per_person", participant_ids: [2] },
]);
assert.deepStrictEqual(same.map((x) => x.who), [{ 1: 1 }, { 2: 2 }]);
assert.notStrictEqual(T.keyOf(same[0]), T.keyOf(same[1]));
assert.strictEqual(T.dishOf(same[0]), T.dishOf({ name: " cà  PHÊ ", amount: 1, mode: "" }));

// "Giống buổi trước": only the people with nothing yet, at today's price.
const fill = T.fill([item("Trà đá", 5000, { 1: 1 })], [item("Cà phê", 20000, { 1: 1, 7: 2, 99: 1 }), item("Trà đá", 4000, { 3: 1 })], ids, (p) => (p.name === "Cà phê" ? 25000 : 0));
assert.strictEqual(fill.people, 2);
assert.deepStrictEqual(fill.items.map((x) => [x.name, x.amount, x.who]), [["Trà đá", 5000, { 1: 1, 3: 1 }], ["Cà phê", 25000, { 7: 2 }]]);
assert.deepStrictEqual(T.fillable(fill.items, [item("Cà phê", 20000, { 1: 1, 7: 2 })], ids), []);

// Lines written before this ("Cà phê × 3", shared) say nothing about who had what.
assert.deepStrictEqual(T.usable([item("Cà phê × 3", 75000, { 1: 1 }, "split_total"), item("Trà", 5000, { 1: 1 })]).map((x) => x.name), ["Trà"]);

// Two friends each went to buy something (BM1-BM5): one group per payer, the usual one first.
const bread = [{ ...item("Bánh bao", 15000, { 6: 1, 8: 1 }), payer: 6 }, item("Bánh mì", 20000, { 1: 1, 2: 1, 4: 1 }), { ...item("Xôi", 10000, {}), payer: 9 }];
let by = T.byPayer(bread, ids, 2);
assert.deepStrictEqual(by.map((g) => [g.payer, g.amount, g.text]), [[2, 60000, "3 bánh mì"], [6, 30000, "2 bánh bao"]]);
assert.strictEqual(by.reduce((a, g) => a + g.amount, 0), T.total(bread, ids));
assert.deepStrictEqual(T.payers(bread.slice(0, 2), ids, 2), [2, 6]);
// Nobody else named: one group, and a list with nothing yet still shows the usual payer.
assert.deepStrictEqual(T.byPayer(drinks, ids, 4).map((g) => [g.payer, g.amount]), [[4, 100000]]);
assert.deepStrictEqual(T.payers([], ids, 4), [4]);
assert.deepStrictEqual(T.byPayer([], ids, 4), []);
// Somebody taken off the evening no longer pays for a dish of the draft, but stays on a written one.
assert.deepStrictEqual(T.byPayer(bread, [1, 2, 4, 8], 2).map((g) => [g.payer, g.amount]), [[2, 75000]]);
assert.deepStrictEqual(T.byPayer(bread, [1, 2, 4, 8], 2, [1, 2, 4, 8, 6]).map((g) => g.payer), [2, 6]);
// All of it by the other one: the usual payer is not shown.
assert.deepStrictEqual(T.payers([bread[0]], ids, 2), [6]);
// "Giống buổi trước" keeps who paid for a dish already picked tonight.
assert.strictEqual(T.fill([{ ...item("Bánh bao", 15000, { 1: 1 }), payer: 6 }], [item("Bánh bao", 15000, { 2: 1 })], ids).items[0].payer, 6);

// Written expenses read as one row only when nothing is mixed up by it.
const wrote = (title, payer, ...items) => ({ title, payer, items });
const fams = (...list) => T.families(list).map((g) => g.map((e) => list.indexOf(e)));
assert.deepStrictEqual(fams(wrote("Bánh", 2, bread[1]), wrote(" bánh", 6, bread[0])), [[0, 1]]);
assert.deepStrictEqual(fams(wrote("Bánh", 2, bread[1]), wrote("Bánh", 2, bread[0])), [[0], [1]]); // the same payer twice
assert.deepStrictEqual(fams(wrote("Bánh", 2, bread[1]), wrote("Bánh", 6, bread[1])), [[0], [1]]); // the same dish twice
assert.deepStrictEqual(fams(wrote("Bánh", 2, bread[1]), wrote("Bia", 6, bread[0])), [[0], [1]]);
assert.deepStrictEqual(fams(wrote("Bánh", 0, bread[1]), wrote("Bánh", 6, bread[0])), [[0], [1]]); // nobody named as the payer

assert.strictEqual(T.small("Red Bull"), "Red Bull");
assert.strictEqual(T.small("C2"), "C2");
assert.strictEqual(T.toItems([item("Nước", 0, { 1: 1 })], ids, "drink").length, 0);
console.log("treats ok");
