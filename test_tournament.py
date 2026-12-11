"""Unit tests for tournament.py (mini tournament: teams, round-robin, standings, final)."""

import itertools
import unittest

from tournament import build_schedule, champion, make_teams, round_robin, standings, sync_final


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
    def _played(self, results):
        teams = [{"id": i} for i in (1, 2, 3)]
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
