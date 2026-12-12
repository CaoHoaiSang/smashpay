"""Giải mở có lệ phí: pure logic (open_tour.py). Runs with unittest or pytest."""

import random
import unittest

from open_tour import cap_state, draw_teams, entry_key, make_bracket, pay_cover, split_entries


def _entries(n, seeds=None):
    seeds = seeds or {}
    return [{"id": i, "created_at": f"2026-12-12 10:{i:02d}:00", "seed": seeds.get(i)} for i in range(1, n + 1)]


class OpenTourTest(unittest.TestCase):
    def test_entry_key_ignores_order_accents_and_case(self):
        self.assertEqual(entry_key("doubles", "Nguyễn Văn A", "trần b"), entry_key("doubles", " TRAN  B", "nguyen van a"))
        self.assertNotEqual(entry_key("doubles", "A", "B"), entry_key("doubles", "A", "C"))
        # Singles ignore a stray second name.
        self.assertEqual(entry_key("singles", "Lan", "x"), entry_key("singles", "lan", ""))

    def test_split_entries_keeps_registration_order(self):
        rows = [{"id": 3, "created_at": "2026-12-12 10:00:03"}, {"id": 1, "created_at": "2026-12-12 10:00:01"}, {"id": 2, "created_at": "2026-12-12 10:00:02"}]
        going, waiting = split_entries(rows, 2)
        self.assertEqual([e["id"] for e in going], [1, 2])
        self.assertEqual([e["id"] for e in waiting], [3])
        going, waiting = split_entries(rows, 0)
        self.assertEqual(len(going), 3)
        self.assertEqual(waiting, [])

    def test_cap_state(self):
        self.assertTrue(cap_state(24, 24, 199000, False)["blocked"])
        self.assertFalse(cap_state(23, 24, 199000, False)["blocked"])
        self.assertEqual(cap_state(20, 24, 199000, False)["left"], 4)
        self.assertTrue(cap_state(20, 24, 199000, False)["near"])
        # Unlocked, or the owner sells no unlock (price or free count 0): no limit.
        self.assertFalse(cap_state(300, 24, 199000, True)["blocked"])
        self.assertFalse(cap_state(300, 24, 0, False)["blocked"])
        self.assertFalse(cap_state(300, 0, 199000, False)["blocked"])
        self.assertFalse(cap_state(300, 0, 199000, False)["selling"])

    def test_seeds_first_then_a_random_draw(self):
        rows = _entries(8, seeds={5: 1, 7: 2})
        teams = draw_teams(rows, random.Random(1))
        self.assertEqual([t["id"] for t in teams[:2]], [5, 7])
        self.assertEqual(sorted(t["id"] for t in teams), list(range(1, 9)))
        orders = {tuple(t["id"] for t in draw_teams(rows, random.Random(seed))) for seed in range(6)}
        self.assertGreater(len(orders), 1)  # the unseeded part really is drawn by lot

    def test_top_seeds_get_the_byes_and_meet_only_in_the_final(self):
        rows = _entries(6, seeds={4: 1, 6: 2})
        bracket = make_bracket(rows, third_place=True, rng=random.Random(3))
        first = [m for m in bracket["matches"] if m["round"] == 1]
        in_first = {m["a"] for m in first} | {m["b"] for m in first}
        self.assertNotIn(4, in_first)
        self.assertNotIn(6, in_first)
        second = [m for m in bracket["matches"] if m["round"] == 2 and m["stage"] == "ko"]
        self.assertEqual(len(second), 2)
        sides = [{m["a"], m["b"]} for m in second]
        self.assertTrue(any(4 in s for s in sides) and any(6 in s for s in sides))
        self.assertFalse(any({4, 6} <= s for s in sides))
        self.assertTrue(any(m["stage"] == "third" for m in bracket["matches"]))

    def test_bracket_sizes(self):
        self.assertEqual(len(make_bracket(_entries(2), False)["matches"]), 1)
        self.assertEqual(len(make_bracket(_entries(64), False)["matches"]), 63)
        with self.assertRaises(ValueError):
            make_bracket(_entries(1), False)
        with self.assertRaises(ValueError):
            make_bracket(_entries(65), False)

    def test_pay_cover_whole_fees_in_order(self):
        rows = [{"id": 1, "fee": 200000}, {"id": 2, "fee": 150000}, {"id": 3, "fee": 200000}]
        self.assertEqual(pay_cover(rows, 350000), ([1, 2], 350000))
        self.assertEqual(pay_cover(rows, 199000), ([], 0))
        self.assertEqual(pay_cover(rows, 600000), ([1, 2, 3], 550000))


if __name__ == "__main__":
    unittest.main()
