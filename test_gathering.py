"""gathering.py: cả nhóm chuyển hết cho một người (GM1–GM5)."""
import random
import unittest

import gathering
from calculator import simplify_debts


def people(**nets):
    ids = {name: i + 1 for i, name in enumerate(nets)}
    return [{"member_id": ids[n], "name": n, "net": v, "paid": max(v, 0)} for n, v in nets.items()], ids


class GatheringTest(unittest.TestCase):
    def setUp(self):
        # The evening of the mockups: Hoàng, Tú and Minh fronted, five people owe.
        self.sums, self.ids = people(Hoang=220000, Tu=80000, Minh=30000, Ha=-100000, Phuc=-95000, Trang=-90000, Dung=-40000, Lan=-5000)

    def test_one_transfer_each_then_back(self):
        g = self.ids["Hoang"]
        rows = gathering.transfers(self.sums, g)
        ins = [r for r in rows if r["to_member_id"] == g]
        outs = [r for r in rows if r["from_member_id"] == g]
        self.assertEqual(sum(r["amount"] for r in ins), 330000)
        self.assertEqual([(r["to_member_id"], r["amount"]) for r in outs], [(self.ids["Tu"], 80000), (self.ids["Minh"], 30000)])
        self.assertEqual(gathering.twice(ins), [])
        self.assertTrue(gathering.twice(simplify_debts(self.sums)))

    def test_when_it_applies(self):
        self.assertTrue(gathering.applies(self.sums, self.ids["Hoang"]))
        self.assertTrue(gathering.applies(self.sums, self.ids["Lan"]))  # someone who fronted nothing may do it
        self.assertFalse(gathering.applies(self.sums, 0))
        self.assertFalse(gathering.applies(self.sums, 99))  # not here this evening
        one, ids = people(Minh=100000, Hoang=-50000, Lan=-50000)
        self.assertFalse(gathering.applies(one, ids["Hoang"]))  # only Minh fronted: pay Minh directly
        only, ids = people(A=50000, B=50000, C=-100000)
        self.assertFalse(gathering.applies(only, ids["C"]))  # nobody else would send anything

    def test_money_never_appears_or_disappears(self):
        rnd = random.Random(7)
        for _ in range(400):
            n = rnd.randint(3, 12)
            nets = [rnd.randint(-200000, 200000) for _ in range(n - 1)]
            nets.append(-sum(nets))
            sums = [{"member_id": i + 1, "net": v, "name": str(i), "paid": max(v, 0)} for i, v in enumerate(nets)]
            g = rnd.randint(1, n)
            if not gathering.applies(sums, g):
                continue
            rows = gathering.transfers(sums, g)
            left = {m["member_id"]: m["net"] for m in sums}
            for r in rows:
                left[r["from_member_id"]] += r["amount"]
                left[r["to_member_id"]] -= r["amount"]
            self.assertEqual(set(left.values()), {0})
            senders = [r["from_member_id"] for r in rows if r["from_member_id"] != g]
            self.assertEqual(len(senders), len(set(senders)))
            # Rounded: nobody who fronted gets less, and helping never costs the gatherer.
            got = {m["member_id"]: 0 for m in sums}
            exact = gathering.round_up(rows, g, 1000)
            for r in rows:
                got[r["from_member_id"]] -= r["amount"]
                got[r["to_member_id"]] += r["amount"]
                if r["from_member_id"] != g:
                    self.assertEqual(r["amount"] % 1000, 0)
                self.assertGreaterEqual(r["amount"], exact.get((r["from_member_id"], r["to_member_id"]), r["amount"]))
            for m in sums:
                if m["member_id"] == g or m["net"] > 0:
                    self.assertGreaterEqual(got[m["member_id"]], m["net"])

    def test_candidates_best_first(self):
        sums = [
            {"member_id": 1, "name": "Khách", "net": -50000, "paid": 0, "is_guest": True},
            {"member_id": 2, "name": "Hoàng", "net": 200000, "paid": 250000},
            {"member_id": 3, "name": "Vợ Hoàng", "net": 0, "paid": 0, "paid_by_name": "Hoàng"},
            {"member_id": 4, "name": "Tú", "net": 80000, "paid": 130000},
            {"member_id": 5, "name": "Khách ứng cầu", "net": 10000, "paid": 60000, "is_guest": True},
        ]
        self.assertEqual([m["member_id"] for m in gathering.candidates(sums)], [2, 4, 5])

    def rows(self, paid=(), back=()):
        g = self.ids["Hoang"]
        names = {v: k for k, v in self.ids.items()}
        out = []
        for i, r in enumerate(gathering.transfers(self.sums, g)):
            who = r["to_member_id"] if r["from_member_id"] == g else r["from_member_id"]
            done = names[who] in (back if r["from_member_id"] == g else paid)
            out.append({**r, "id": i + 1, "to_name": names[r["to_member_id"]], "is_paid": int(done)})
        return out

    def test_progress_largest_first(self):
        p = gathering.progress(self.rows(paid=("Ha",)), self.ids["Hoang"])
        self.assertEqual((p["in_total"], p["in_paid"], p["people"], p["people_paid"], p["keep"]), (330000, 100000, 5, 1, 220000))
        self.assertEqual([(b["to_name"], b["amount"], b["missing"]) for b in p["back"]], [("Tu", 80000, 0), ("Minh", 30000, 10000)])
        p = gathering.progress(self.rows(paid=("Ha",), back=("Tu",)), self.ids["Hoang"])
        self.assertEqual([(b["to_name"], b["is_paid"], b["missing"]) for b in p["back"]], [("Minh", False, 10000), ("Tu", True, 0)])
        p = gathering.progress(self.rows(), self.ids["Hoang"])
        self.assertEqual([b["missing"] for b in p["back"]], [80000, 30000])

    def test_progress_when_the_gatherer_owes_too(self):
        sums, ids = people(A=60000, B=30000, G=-40000, C=-50000)
        rows = [{**r, "to_name": "", "is_paid": 0} for r in gathering.transfers(sums, ids["G"])]
        p = gathering.progress(rows, ids["G"])
        self.assertEqual(p["keep"], -40000)
        self.assertEqual([b["missing"] for b in p["back"]], [20000, 30000])  # G's own 40.000đ counts already


if __name__ == "__main__":
    unittest.main()
