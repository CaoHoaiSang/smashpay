/* SmashPay · Bánh, Nước từng món từng người (21/12/2026).
 *
 * Plain functions (test_treats.js runs them with node): who had what, and how that becomes the
 * items of one "itemized" expense, which the server already knows how to split.
 *   item = { name, amount, mode: "per_person" | "split_total", who: { memberId: count } }
 *   - per_person: everyone named pays `amount` for each cup. A second cup is a second line with
 *     only the people who had one ("Cà phê (ly thứ 2)"), because a line lists people, not counts.
 *   - split_total: one price shared by the people named (a plate of fruit).
 *   - payer (optional): who paid for this dish when it was not the usual payer (one friend went for
 *     the bread, another one for the bánh bao). One expense is written per payer.
 * Nothing here talks to the network or stores anything.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SmashTreats = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const MAX_EACH = 9;
  const EXTRA = /^(.+) \((?:ly|phần) thứ (\d+)\)$/;
  const OLD_COUNT = /^(.+?)\s*×\s*\d+$/; // "Cà phê × 3" written before 21/12/2026: shared by everybody

  const squash = (s) => String(s || "").trim().replace(/\s+/g, " ");
  const modeOf = (m) => (m === "split_total" ? "split_total" : "per_person");

  /** The same dish whatever its price. */
  function dishOf(it) {
    return `${squash(it.name).toLowerCase()}|${modeOf(it.mode)}`;
  }

  function keyOf(it) {
    return `${dishOf(it)}|${Number(it.amount) || 0}`;
  }

  function countOf(it, id) {
    return Math.max(0, Math.min(MAX_EACH, Math.floor(Number(it?.who?.[id]) || 0)));
  }

  /** Cups in all (per person), or how many people share it. Only people of the evening count. */
  function cups(it, ids) {
    return ids.reduce((a, id) => a + (modeOf(it.mode) === "split_total" ? Math.min(1, countOf(it, id)) : countOf(it, id)), 0);
  }

  function amountOf(it, ids) {
    const n = cups(it, ids);
    if (!n) return 0;
    return modeOf(it.mode) === "split_total" ? Number(it.amount) || 0 : (Number(it.amount) || 0) * n;
  }

  function total(items, ids) {
    return (items || []).reduce((a, it) => a + amountOf(it, ids), 0);
  }

  function has(items, id) {
    return (items || []).some((it) => countOf(it, id) > 0);
  }

  /** The items of the expense the server stores. Dishes nobody had are left out. */
  function toItems(items, ids, kind) {
    const word = kind === "snack" ? "phần" : "ly";
    const out = [];
    for (const it of items || []) {
      const name = squash(it.name) || "Món";
      const amount = Number(it.amount) || 0;
      const mode = modeOf(it.mode);
      if (amount <= 0) continue;
      const most = mode === "split_total" ? 1 : MAX_EACH;
      for (let k = 1; k <= most; k++) {
        const people = ids.filter((id) => countOf(it, id) >= k);
        if (!people.length) break;
        out.push({ item_name: k === 1 ? name : `${name} (${word} thứ ${k})`, amount, pricing_mode: mode, participant_ids: people });
      }
    }
    return out;
  }

  /** Who paid for this dish: its own payer when picked (and still known), else the usual one. */
  function payerOf(it, common, known) {
    const own = Number(it?.payer) || 0;
    return own && known.includes(own) ? own : common;
  }

  const usualFirst = (list, common) => (list.includes(common) ? [common, ...list.filter((id) => id !== common)] : list);

  /** Everyone who paid for something of this list, the usual payer first. */
  function payers(items, ids, common, known = ids) {
    const out = [];
    for (const it of items || []) {
      const payer = payerOf(it, common, known);
      if ((cups(it, ids) > 0 || payer !== common) && !out.includes(payer)) out.push(payer);
    }
    return out.length ? usualFirst(out, common) : [common];
  }

  /** One group per payer, the usual payer first: what each of them fronted. Dishes nobody had are left out. */
  function byPayer(items, ids, common, known = ids) {
    const had = (items || []).filter((it) => amountOf(it, ids) > 0);
    const order = usualFirst([...new Set(had.map((it) => payerOf(it, common, known)))], common);
    return order.map((payer) => {
      const mine = had.filter((it) => payerOf(it, common, known) === payer);
      return { payer, items: mine, amount: total(mine, ids), text: label(mine, ids) };
    });
  }

  /** Written expenses that read as one row: the same name, each with a payer of its own, no dish in
   *  common (a dish has one payer here). `list` = [{ title, payer, items }] → arrays of them. */
  function families(list) {
    const out = [];
    for (const e of list || []) {
      const keys = e.items.map(keyOf);
      const fits = (x) => x.payer && x.payer !== e.payer && squash(x.title).toLowerCase() === squash(e.title).toLowerCase() && !x.items.some((it) => keys.includes(keyOf(it)));
      const fam = e.payer ? out.find((g) => g.every(fits)) : null;
      if (fam) fam.push(e);
      else out.push([e]);
    }
    return out;
  }

  /** Back from the stored items: second cups fold into their dish. */
  function fromItems(stored) {
    const out = [];
    const find = (name, amount) => out.find((x) => x.mode === "per_person" && x.amount === amount && squash(x.name).toLowerCase() === name.toLowerCase());
    for (const s of stored || []) {
      const people = (s.participant_ids || []).map(Number);
      const amount = Number(s.amount) || 0;
      const mode = modeOf(s.pricing_mode);
      const extra = mode === "per_person" ? EXTRA.exec(squash(s.item_name)) : null;
      const base = extra ? find(extra[1], amount) : null;
      if (base) {
        for (const id of people) base.who[id] = Math.min(MAX_EACH, (base.who[id] || 0) + 1);
        continue;
      }
      out.push({ name: squash(s.item_name) || "Món", amount, mode, who: Object.fromEntries(people.map((id) => [id, 1])) });
    }
    return out;
  }

  /** What last time can tell about who had what: the old "× 3" lines were shared, so they can't. */
  function usable(items) {
    return (items || []).filter((it) => !(modeOf(it.mode) === "split_total" && OLD_COUNT.test(it.name)));
  }

  /** People of tonight who have nothing yet and had something in `prev`. */
  function fillable(items, prev, ids) {
    return ids.filter((id) => !has(items, id) && has(prev, id));
  }

  /** "Giống buổi trước": fills only the people with nothing yet, at today's prices when known. */
  function fill(items, prev, ids, priceOf = () => 0) {
    const out = (items || []).map((it) => ({ ...it, who: { ...it.who } }));
    const people = fillable(items, prev, ids);
    for (const p of prev || []) {
      const mine = people.filter((id) => countOf(p, id) > 0);
      if (!mine.length) continue;
      let it = out.find((x) => dishOf(x) === dishOf(p));
      if (!it) {
        it = { name: squash(p.name), amount: Number(priceOf(p)) || Number(p.amount) || 0, mode: modeOf(p.mode), who: {} };
        out.push(it);
      }
      for (const id of mine) it.who[id] = countOf(p, id);
    }
    return { items: out, people: people.length };
  }

  // "Cà phê" → "cà phê" in the middle of a line; "Red Bull", "C2" keep their capitals.
  function small(name) {
    const s = squash(name);
    return /[\p{Lu}\d]/u.test(s.slice(1)) ? s : s.charAt(0).toLowerCase() + s.slice(1);
  }

  /** "2 cà phê, 4 trà đá, đĩa trái cây" */
  function label(items, ids) {
    return (items || [])
      .map((it) => [it, cups(it, ids)])
      .filter(([, n]) => n > 0)
      .map(([it, n]) => (modeOf(it.mode) === "split_total" ? small(it.name) : `${n} ${small(it.name)}`))
      .join(", ");
  }

  return { MAX_EACH, dishOf, keyOf, countOf, cups, amountOf, total, has, payerOf, payers, byPayer, families, toItems, fromItems, usable, fillable, fill, small, label };
});
