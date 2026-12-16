"""Giải mở có lệ phí: pure logic (open_tour.py). Runs with unittest or pytest."""

import random
import unittest

from open_tour import (
    _meet_round,
    alert_message,
    cap_state,
    check_groups,
    deal_groups,
    draw_teams,
    entry_key,
    group_lock,
    group_tables,
    make_bracket,
    make_group_bracket,
    pay_cover,
    plan_schedule,
    player_alerts,
    qualifier_seeds,
    slot_time,
    split_entries,
    suggest_groups,
    sync_bracket,
)
from tournament import seed_order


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


class GroupStageTest(unittest.TestCase):
    def test_snake_deal_spreads_the_seeds(self):
        self.assertEqual(deal_groups(list(range(1, 9)), 2), [[1, 4, 5, 8], [2, 3, 6, 7]])
        self.assertEqual(deal_groups(list(range(1, 13)), 3), [[1, 6, 7, 12], [2, 5, 8, 11], [3, 4, 9, 10]])

    def test_group_counts(self):
        self.assertEqual(suggest_groups(16), 4)
        self.assertEqual(suggest_groups(8), 2)
        self.assertEqual(suggest_groups(2), 0)
        check_groups(12, 3, 2)
        for count, groups, advance in ((8, 3, 2), (40, 4, 2), (6, 1, 1), (12, 3, 3)):
            with self.assertRaises(ValueError):
                check_groups(count, groups, advance)

    def test_runner_up_never_meets_own_winner_early(self):
        for groups in range(2, 17):
            seeds = qualifier_seeds(groups, 2)
            self.assertEqual(sorted(seeds.values()), list(range(1, groups * 2 + 1)))
            size = 1
            while size < groups * 2:
                size *= 2
            pos = {s: i for i, s in enumerate(seed_order(size))}
            for g in range(groups):
                letter = chr(ord("A") + g)
                meet = _meet_round(pos, seeds[f"{letter}1"], seeds[f"{letter}2"])
                self.assertGreaterEqual(meet, 2, (groups, letter))
                if groups & (groups - 1) == 0:  # 2, 4, 8, 16 groups: only in the final
                    self.assertEqual(meet, size.bit_length() - 1, (groups, letter))

    def test_group_bracket_shape(self):
        data = make_group_bracket(_entries(12, {1: 1, 2: 2, 3: 3}), 3, 2, True, random.Random(3))
        self.assertEqual([len(g) for g in data["groups"]], [4, 4, 4])
        self.assertEqual([g[0] for g in data["groups"]], [1, 2, 3])  # seeds head different groups
        self.assertEqual(len(data["group_matches"]), 18)
        self.assertEqual([m["no"] for m in data["group_matches"]], list(range(1, 19)))
        self.assertEqual(min(m["no"] for m in data["matches"]), 19)
        first = [m for m in data["matches"] if m["round"] == 1]
        for m in first:
            codes = {m.get("a_src"), m.get("b_src")}
            self.assertEqual(len({c[0] for c in codes if c}), len([c for c in codes if c]))  # never X1 v X2
            self.assertIsNone(m["a"])
        # 6 qualifiers in an 8 bracket: the winners of A and B skip the first round.
        later = {m.get("a_src") for m in data["matches"] if m["round"] == 2} | {m.get("b_src") for m in data["matches"] if m["round"] == 2}
        self.assertTrue({"A1", "B1"} <= later)
        self.assertTrue(any(m["stage"] == "third" for m in data["matches"]))

    def test_sync_fills_a_place_only_when_its_group_is_done(self):
        data = make_group_bracket(_entries(8), 2, 2, False, random.Random(1))
        a_matches = [m for m in data["group_matches"] if m["group"] == 0]
        for m in a_matches:
            m["score_a"], m["score_b"] = 21, 10 + m["no"]
        sync_bracket(data)
        tables = group_tables(data)
        self.assertTrue(tables[0]["done"])
        self.assertFalse(tables[1]["done"])
        by_src = {m.get(side + "_src"): m.get(side) for m in data["matches"] for side in ("a", "b") if m.get(side + "_src")}
        self.assertEqual(by_src["A1"], tables[0]["rows"][0]["team_id"])
        self.assertEqual(by_src["A2"], tables[0]["rows"][1]["team_id"])
        self.assertIsNone(by_src["B1"])
        # Finish B, score a semi-final: both groups are then locked.
        for m in data["group_matches"]:
            if m["group"] == 1:
                m["score_a"], m["score_b"] = 15, 21
        sync_bracket(data)
        semi = next(m for m in data["matches"] if m["round"] == 1)
        semi["score_a"], semi["score_b"] = 21, 18
        sync_bracket(data)
        self.assertEqual(group_lock(data, 0), [semi["no"]])
        final = next(m for m in data["matches"] if m["stage"] == "final")
        self.assertIsNotNone(final["a" if semi["slot"] % 2 == 0 else "b"])


class ScheduleTest(unittest.TestCase):
    def test_nobody_plays_twice_at_once_and_order_holds(self):
        jobs = [
            {"key": 1, "deps": [], "people": frozenset("ab"), "prio": (1,), "lane": None},
            {"key": 2, "deps": [], "people": frozenset("cd"), "prio": (1,), "lane": None},
            {"key": 3, "deps": [], "people": frozenset("ac"), "prio": (2,), "lane": None},
            {"key": 4, "deps": [], "people": frozenset("ef"), "prio": (2,), "lane": None},
            {"key": 5, "deps": [1, 2], "people": frozenset("abcd"), "prio": (3,), "lane": None},
        ]
        placed = plan_schedule(jobs, 2)
        self.assertEqual(set(placed), {1, 2, 3, 4, 5})
        by_slot = {}
        for key, (slot, _court) in placed.items():
            by_slot.setdefault(slot, []).append(key)
        for keys in by_slot.values():
            people = [p for k in keys for p in jobs[k - 1]["people"]]
            self.assertEqual(len(people), len(set(people)))
            self.assertLessEqual(len(keys), 2)
        self.assertGreater(placed[5][0], max(placed[1][0], placed[2][0]))
        # "a" and "c" just played in slot 0: the rested pair (match 4) gets the first court.
        self.assertEqual(placed[4], (1, 0))
        self.assertEqual(placed[3], (1, 1))

    def test_same_round_knockout_runs_side_by_side(self):
        maybe = frozenset("abcdefgh")
        jobs = [{"key": k, "deps": [], "people": maybe, "prio": (1, k), "lane": ("ev", 1)} for k in (1, 2)]
        self.assertEqual({placed[0] for placed in plan_schedule(jobs, 2).values()}, {0})

    def test_slot_time(self):
        self.assertEqual(slot_time("07:30", 3, 20), "08:30")
        self.assertEqual(slot_time("", 3, 20), "")


def _row(no, order, a, b, **extra):
    return {
        "no": no, "order": order, "event_id": 7, "event_name": "Đôi nam", "round_name": "Bán kết",
        "a": a, "b": b, "a_name": f"Đội {a}", "b_name": f"Đội {b}", "score_a": None, "court": 1, "time": "08:00", **extra,
    }


class PlayerAlertTest(unittest.TestCase):
    """Báo VĐV khi đóng trang (12/2026)."""

    def test_call_alert_names_the_court_and_the_rival(self):
        rows = [_row(1, 1, 10, 11, called_court=2), _row(2, 2, 12, 13)]
        alerts = player_alerts(rows, [11], courts=2, minutes=20)
        self.assertEqual([a["key"] for a in alerts], ["call:7:1:2"])
        msg = alert_message(alerts[0], "Giải Mùa Đông", "/?giai=ABC")
        self.assertIn("Sân 2", msg["title"])
        self.assertIn("Đội 11 gặp Đội 10", msg["body"])
        self.assertEqual(msg["url"], "/?giai=ABC")
        # Moved to another court: a new alert.
        rows[0]["called_court"] = 3
        self.assertEqual(player_alerts(rows, [11], 2, 20)[0]["key"], "call:7:1:3")

    def test_soon_when_fewer_waiting_than_courts(self):
        rows = [_row(1, 1, 1, 2, called_court=1), _row(2, 2, 3, 4), _row(3, 3, 5, 6), _row(4, 4, 7, 8), _row(5, 5, 9, 10)]
        # Two courts: match 4 has 2 matches waiting before it -> not yet; match 3 has 1 -> soon.
        self.assertEqual(player_alerts(rows, [7], courts=2, minutes=20), [])
        soon = player_alerts(rows, [5], courts=2, minutes=20)
        self.assertEqual([a["key"] for a in soon], ["soon:7:3"])
        self.assertEqual(soon[0]["ahead"], 1)
        self.assertEqual(soon[0]["wait_minutes"], 20)
        self.assertIn("Còn 1 trận trước bạn", alert_message(soon[0], "Giải", "/")["body"])
        first = player_alerts(rows, [3], 2, 20)[0]
        self.assertEqual(first["ahead"], 0)
        self.assertIn("trận kế tiếp", alert_message(first, "Giải", "/")["body"])

    def test_no_soon_while_playing_or_after_the_score_or_without_a_schedule(self):
        rows = [_row(1, 1, 1, 2, called_court=1), _row(2, 2, 1, 3)]
        # Entry 1 is on court now: only the call, no "soon" for its next match.
        self.assertEqual([a["kind"] for a in player_alerts(rows, [1], 2, 20)], ["call"])
        rows[0]["score_a"], rows[0]["score_b"] = 21, 15
        self.assertEqual([a["key"] for a in player_alerts(rows, [1], 2, 20)], ["soon:7:2"])
        no_plan = [_row(1, None, 1, 2), _row(2, None, 3, 4)]
        self.assertEqual(player_alerts(no_plan, [3], 0, 20), [])

    def test_one_phone_with_two_entries_in_one_match_gets_one_alert(self):
        rows = [_row(1, 1, 1, 2, called_court=4)]
        self.assertEqual(len(player_alerts(rows, [1, 2], 2, 20)), 1)

    def test_unknown_rival_uses_the_hint(self):
        rows = [_row(1, 1, 1, 2), {**_row(2, 2, 3, None), "b_name": "", "b_hint": "Thắng trận 1"}]
        alert = player_alerts(rows, [3], 4, 20)[0]
        self.assertEqual(alert["rival"], "Thắng trận 1")


if __name__ == "__main__":
    unittest.main()
