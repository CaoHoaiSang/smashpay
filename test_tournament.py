"""Unit tests for tournament.py (mini tournament: teams, round-robin, standings, final)."""

import itertools
import unittest

from tournament import (
    KNOCKOUT,
    blocking_matches,
    build_knockout,
    build_schedule,
    champion,
    knockout_champion,
    knockout_placements,
    knockout_sources,
    make_teams,
    round_name,
    round_robin,
    seed_order,
    standings,
    sync_final,
    sync_knockout,
)


def _players(*ratings):
    return [{"id": i + 1, "rating": r} for i, r in enumerate(ratings)]


class TeamTests(unittest.TestCase):
    def test_doubles_pairs_strongest_with_weakest(self):
        teams = make_teams(_players(1200, 1100, 1000, 950, 900, 800), "doubles")
        self.assertEqual([t["members"] for t in teams], [[1, 6], [2, 5], [3, 4]])
        self.assertEqual([t["rating"] for t in teams], [1000, 1000, 975])

    def test_doubles_needs_even_count_and_three_teams(self):
        with self.assertRaises(ValueError):
            make_teams(_players(1000, 1000, 1000, 1000, 1000), "doubles")
        with self.assertRaises(ValueError):
            make_teams(_players(1000, 1000, 1000, 1000), "doubles")  # only 2 teams
        with self.assertRaises(ValueError):
            make_teams(_players(*([1000] * 11)), "singles")

    def test_singles_one_team_each(self):
        teams = make_teams(_players(900, 1100, 1000), "singles")
        self.assertEqual([t["members"] for t in teams], [[2], [3], [1]])


class ScheduleTests(unittest.TestCase):
    def test_every_pair_meets_once_and_nobody_plays_twice_a_round(self):
        for count in range(3, 11):
            rounds = round_robin(count)
            seen = set()
            for pairs in rounds:
                teams_in_round = [t for pair in pairs for t in pair]
                self.assertEqual(len(teams_in_round), len(set(teams_in_round)))
                for a, b in pairs:
                    seen.add(frozenset((a, b)))
            self.assertEqual(seen, {frozenset(p) for p in itertools.combinations(range(count), 2)})
            self.assertEqual(len(rounds), count - 1 if count % 2 == 0 else count)

    def test_schedule_numbers_matches(self):
        teams = [{"id": i} for i in (1, 2, 3, 4)]
        matches = build_schedule(teams)
        self.assertEqual([m["no"] for m in matches], list(range(1, 7)))
        self.assertTrue(all(m["stage"] == "group" and m["score_a"] is None for m in matches))


class StandingsTests(unittest.TestCase):
    def _played(self, results, ids=(1, 2, 3)):
        teams = [{"id": i} for i in ids]
        matches = build_schedule(teams)
        for m in matches:
            key = (m["a"], m["b"])
            if key in results:
                m["score_a"], m["score_b"] = results[key]
            elif key[::-1] in results:
                m["score_b"], m["score_a"] = results[key[::-1]]
        return teams, matches

    def test_wins_then_point_difference(self):
        teams, matches = self._played({(1, 2): (21, 10), (2, 3): (21, 19), (3, 1): (21, 15)})
        table = standings(teams, matches)
        # Everyone won once: team 1 has +5, team 2 has -9, team 3 has +4.
        self.assertEqual([r["team_id"] for r in table], [1, 3, 2])
        self.assertEqual([r["won"] for r in table], [1, 1, 1])
        self.assertEqual(table[0]["diff"], 5)

    def test_two_level_on_wins_go_by_the_match_between_them(self):
        # BWF 16.2.2: 1 and 2 both won twice, 1 beat 2, so 1 is above 2 although 2 has the
        # far better point difference. Same for 4 above 3 (4 beat 3).
        teams, matches = self._played(
            {(1, 2): (21, 19), (1, 4): (21, 19), (3, 1): (21, 10), (2, 3): (21, 5), (2, 4): (21, 5), (4, 3): (21, 19)},
            ids=(1, 2, 3, 4),
        )
        table = standings(teams, matches)
        self.assertEqual([r["team_id"] for r in table], [1, 2, 4, 3])
        self.assertLess(table[0]["diff"], table[1]["diff"])
        self.assertEqual([r["ahead_by"] for r in table], ["h2h", None, "h2h", None])
        final = next(m for m in sync_final(teams, matches, True) if m["stage"] == "final")
        self.assertEqual((final["a"], final["b"]), (1, 2))

    def test_three_level_go_by_point_difference_then_the_match_between_the_last_two(self):
        # 1, 2, 3 beat 4 and beat each other in a circle: 1 has +15, 2 and 3 have +9, 2 beat 3.
        teams, matches = self._played(
            {(1, 4): (21, 10), (2, 4): (21, 10), (3, 4): (21, 10), (1, 2): (21, 15), (2, 3): (21, 17), (3, 1): (21, 19)},
            ids=(1, 2, 3, 4),
        )
        table = standings(teams, matches)
        self.assertEqual([r["team_id"] for r in table], [1, 2, 3, 4])
        self.assertEqual([r["diff"] for r in table[:3]], [15, 9, 9])
        self.assertEqual([r["ahead_by"] for r in table], ["points", "h2h", None, None])

    def test_full_tie_is_a_fixed_drawing_of_lots(self):
        # Circle with identical scores: same wins, games, points. Lots, not team order.
        teams, matches = self._played({(1, 2): (21, 19), (2, 3): (21, 19), (3, 1): (21, 19)})
        orders = set()
        for key in ("giai-mini-1", "giai-mini-2", "giai-mini-3", "giai-mini-4", "giai-mini-5", "giai-mini-6"):
            first = [r["team_id"] for r in standings(teams, matches, key)]
            again = standings(teams, matches, key)
            self.assertEqual(first, [r["team_id"] for r in again])
            self.assertEqual([r["ahead_by"] for r in again], ["lots", "lots", None])
            orders.add(tuple(first))
        self.assertGreater(len(orders), 1)

    def test_running_group_is_provisional_without_lots(self):
        teams = [{"id": i} for i in (1, 2, 3, 4)]
        matches = build_schedule(teams)
        table = standings(teams, matches)
        self.assertEqual([r["team_id"] for r in table], [1, 2, 3, 4])
        self.assertTrue(all(r["ahead_by"] is None for r in table))
        # 1 and 2 won once and have not met yet: point difference decides for now.
        for m in matches:
            if {m["a"], m["b"]} == {1, 3}:
                m["score_a"], m["score_b"] = (21, 10) if m["a"] == 1 else (10, 21)
            if {m["a"], m["b"]} == {2, 4}:
                m["score_a"], m["score_b"] = (21, 18) if m["a"] == 2 else (18, 21)
        table = standings(teams, matches)
        self.assertEqual([r["team_id"] for r in table[:2]], [1, 2])
        self.assertEqual(table[0]["ahead_by"], "points")
        self.assertNotIn("lots", [r["ahead_by"] for r in table])

    def test_final_appears_when_group_done_and_follows_changes(self):
        teams, matches = self._played({(1, 2): (21, 10), (2, 3): (21, 19)})
        matches = sync_final(teams, matches, True)
        self.assertFalse(any(m["stage"] == "final" for m in matches))
        self.assertIsNone(champion(teams, matches, True))

        third = next(m for m in matches if {m["a"], m["b"]} == {1, 3})
        third["score_a"], third["score_b"] = (21, 15) if third["a"] == 3 else (15, 21)
        matches = sync_final(teams, matches, True)
        final = next(m for m in matches if m["stage"] == "final")
        self.assertEqual((final["a"], final["b"]), (1, 3))
        self.assertEqual(final["no"], 4)

        # Clearing a group result removes the unplayed final again.
        third["score_a"] = third["score_b"] = None
        matches = sync_final(teams, matches, True)
        self.assertFalse(any(m["stage"] == "final" for m in matches))

    def test_champion_with_and_without_final(self):
        teams, matches = self._played({(1, 2): (21, 10), (2, 3): (21, 19), (3, 1): (10, 21)})
        self.assertEqual(champion(teams, matches, False), 1)
        matches = sync_final(teams, matches, True)
        final = next(m for m in matches if m["stage"] == "final")
        final["score_a"], final["score_b"] = 18, 21
        self.assertEqual(champion(teams, matches, True), final["b"])
        # A played final keeps its teams even if the table changes.
        before = (final["a"], final["b"])
        matches = sync_final(teams, matches, True)
        self.assertEqual((final["a"], final["b"]), before)


if __name__ == "__main__":
    unittest.main()


def _teams(count):
    # Team 1 is the strongest.
    return [{"id": i, "members": [i], "rating": 1200 - i * 10} for i in range(1, count + 1)]


def _score(matches, no, a, b):
    m = next(x for x in matches if x["no"] == no)
    m["score_a"], m["score_b"] = a, b
    return sync_knockout(matches)


class KnockoutTests(unittest.TestCase):
    def test_seed_order_keeps_top_seeds_apart(self):
        self.assertEqual(seed_order(4), [1, 4, 2, 3])
        self.assertEqual(seed_order(8), [1, 8, 4, 5, 2, 7, 3, 6])
        order = seed_order(16)
        self.assertEqual(sorted(order), list(range(1, 17)))
        # 1 and 2 are in different halves; 1-4 in different quarters.
        self.assertLess(order.index(1), 8)
        self.assertGreaterEqual(order.index(2), 8)
        self.assertEqual(len({order.index(s) // 4 for s in (1, 2, 3, 4)}), 4)

    def test_power_of_two_bracket(self):
        matches = build_knockout(_teams(8))
        self.assertEqual(len(matches), 7)
        first = [(m["a"], m["b"]) for m in matches if m["round"] == 1]
        self.assertEqual(first, [(1, 8), (4, 5), (2, 7), (3, 6)])
        self.assertEqual([m["stage"] for m in matches].count("final"), 1)
        self.assertEqual([m["no"] for m in matches], list(range(1, 8)))
        self.assertEqual(round_name(1, 3), "Tứ kết")
        self.assertEqual(round_name(2, 3), "Bán kết")
        self.assertEqual(round_name(3, 3), "Chung kết")
        self.assertEqual(round_name(1, 4), "Vòng 1/8")
        self.assertEqual(round_name(3, 3, "third"), "Tranh hạng ba")

    def test_byes_go_to_top_seeds(self):
        matches = build_knockout(_teams(6))
        # 6 teams in an 8 bracket: seeds 1 and 2 skip round 1.
        first = [(m["a"], m["b"]) for m in matches if m["round"] == 1]
        self.assertEqual(first, [(4, 5), (3, 6)])
        semis = [(m["a"], m["b"]) for m in matches if m["round"] == 2]
        self.assertEqual(semis, [(1, None), (2, None)])
        self.assertEqual(len(matches), 5)  # n - 1 matches
        three = build_knockout(_teams(3), third_place=True)
        self.assertEqual([(m["stage"], m["a"], m["b"]) for m in three], [("ko", 2, 3), ("final", 1, None)])

    def test_winners_move_on_and_edits_follow(self):
        matches = build_knockout(_teams(4), third_place=True)
        self.assertEqual([m["stage"] for m in matches], ["ko", "ko", "third", "final"])
        sources = knockout_sources(matches)
        self.assertEqual(sources[(4, "a")], (1, "winner"))
        self.assertEqual(sources[(3, "b")], (2, "loser"))
        _score(matches, 1, 21, 15)  # 1 beats 4
        _score(matches, 2, 18, 21)  # 3 beats 2
        final = matches[3]
        third = matches[2]
        self.assertEqual((final["a"], final["b"]), (1, 3))
        self.assertEqual((third["a"], third["b"]), (4, 2))
        # Changing a semi-final before the final is played moves the other team up.
        _score(matches, 1, 10, 21)
        self.assertEqual((final["a"], third["a"]), (4, 1))
        # Once the final has a score, the semi-final is locked behind it.
        _score(matches, 4, 21, 19)
        self.assertEqual(blocking_matches(matches, matches[0]), [final])
        self.assertEqual(blocking_matches(matches, final), [])
        _score(matches, 3, 21, 9)  # third place played too: both block the semi-final
        self.assertEqual({m["no"] for m in blocking_matches(matches, matches[0])}, {3, 4})
        _score(matches, 3, None, None)
        self.assertEqual(knockout_champion(matches), 4)
        # Clearing a feeding result empties the side it filled.
        matches[3]["score_a"] = matches[3]["score_b"] = None
        _score(matches, 1, None, None)
        self.assertIsNone(final["a"])
        self.assertIsNone(third["a"])
        self.assertIsNone(knockout_champion(matches))

    def test_placements(self):
        matches = build_knockout(_teams(8))
        for no, (a, b) in zip(range(1, 8), [(21, 5)] * 7):
            _score(matches, no, a, b)
        places = knockout_placements(_teams(8), matches)
        self.assertEqual(places[0], {"team_id": 1, "place": 1, "label": "Vô địch"})
        self.assertEqual(places[1]["place"], 2)
        self.assertEqual([p["label"] for p in places[2:4]], ["Đồng hạng ba", "Đồng hạng ba"])
        self.assertTrue(all(p["place"] == 5 and p["label"] == "Dừng ở Tứ kết" for p in places[4:]))
        self.assertEqual(len(places), 8)

        with_third = build_knockout(_teams(4), third_place=True)
        for no in (1, 2, 3, 4):
            _score(with_third, no, 21, 12)
        labels = [(p["place"], p["label"]) for p in knockout_placements(_teams(4), with_third)]
        self.assertEqual(labels, [(1, "Vô địch"), (2, "Á quân"), (3, "Hạng ba"), (4, "Hạng tư")])

    def test_knockout_allows_up_to_16_teams(self):
        teams = make_teams(_players(*([1000] * 16)), "singles", KNOCKOUT)
        self.assertEqual(len(build_knockout(teams)), 15)
        with self.assertRaises(ValueError):
            make_teams(_players(*([1000] * 17)), "singles", KNOCKOUT)

