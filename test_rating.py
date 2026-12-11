import unittest

from rating import (
    BASE_RATING,
    K_FACTOR,
    compute_ratings,
    expected_score,
    leaderboard,
    match_points,
    summarize_sets,
)


def m(match_id, side_a, side_b, winner):
    return {"id": match_id, "side_a": side_a, "side_b": side_b, "winner": winner}


class RatingMathTests(unittest.TestCase):
    def test_expected_score_is_symmetric(self):
        self.assertAlmostEqual(expected_score(1000, 1000), 0.5)
        self.assertAlmostEqual(expected_score(1200, 1000) + expected_score(1000, 1200), 1.0)
        self.assertAlmostEqual(expected_score(1400, 1000), 1 / (1 + 10 ** -1))

    def test_even_singles_moves_half_k(self):
        self.assertEqual(K_FACTOR, 24)
        self.assertEqual(match_points([1000], [1000], "A"), 12)
        self.assertEqual(match_points([1000], [1000], "B"), -12)

    def test_upset_earns_more_than_expected_win(self):
        # 1000 beats 1200: 24 * (1 - 0.2403) = 18.2 ; 1200 beats 1000: 24 * 0.2403 = 5.8
        self.assertEqual(match_points([1000], [1200], "A"), 18)
        self.assertEqual(match_points([1200], [1000], "A"), 6)
        # A huge favourite gains (and the underdog loses) nothing.
        self.assertEqual(match_points([1800], [1000], "A"), 0)

    def test_doubles_use_team_average(self):
        self.assertEqual(match_points([1100, 900], [1000, 1000], "A"), 12)
        self.assertEqual(match_points([1200, 1200], [1000, 1000], "B"), -18)

    def test_rejects_bad_winner_and_empty_side(self):
        with self.assertRaises(ValueError):
            match_points([1000], [1000], "draw")
        with self.assertRaises(ValueError):
            match_points([], [1000], "A")


class ComputeRatingsTests(unittest.TestCase):
    def test_replay_is_zero_sum_and_tracks_stats(self):
        matches = [
            m(1, [1], [2], "A"),
            m(2, [1, 3], [2, 4], "A"),
            m(3, [2], [3], "B"),
            m(4, [1, 2], [3, 4], "B"),
        ]
        result = compute_ratings(matches)
        players = result["players"]
        self.assertEqual(sum(p["rating"] for p in players.values()), 4 * BASE_RATING)

        self.assertEqual(result["deltas"][1], {"a": 12, "b": -12, "rating_a": 1000, "rating_b": 1000})
        # Match 2: (1012 + 1000) / 2 = 1006 vs (988 + 1000) / 2 = 994
        self.assertEqual(result["deltas"][2]["rating_a"], 1006)
        self.assertEqual(result["deltas"][2]["rating_b"], 994)
        self.assertEqual(result["deltas"][2]["a"], 12)

        one = players[1]
        self.assertEqual((one["matches"], one["wins"], one["losses"]), (3, 2, 1))
        self.assertEqual(one["form"], ["W", "W", "L"])
        self.assertEqual(one["win_rate"], 67)
        self.assertTrue(one["provisional"])
        self.assertGreaterEqual(one["peak"], one["rating"])
        self.assertEqual(players[2]["form"], ["L", "L", "L", "L"])
        self.assertEqual(players[3]["form"], ["W", "W", "W"])

    def test_form_keeps_last_five_and_provisional_ends(self):
        matches = [m(i, [1], [2], "A" if i != 6 else "B") for i in range(1, 8)]
        players = compute_ratings(matches)["players"]
        self.assertEqual(players[1]["form"], ["W", "W", "W", "L", "W"])
        self.assertEqual(players[1]["matches"], 7)
        self.assertFalse(players[1]["provisional"])
        self.assertEqual(players[1]["rating"] + players[2]["rating"], 2 * BASE_RATING)

    def test_order_matters_and_dropping_a_match_replays_from_scratch(self):
        full = compute_ratings([m(1, [1], [2], "A"), m(2, [1], [2], "B")])["players"]
        without_first = compute_ratings([m(2, [1], [2], "B")])["players"]
        self.assertEqual(full[1]["rating"], 1000 + 12 - 13)
        self.assertEqual(without_first[1]["rating"], 988)
        self.assertEqual(without_first[1]["matches"], 1)

    def test_leaderboard_sorts_and_ranks_players_who_played(self):
        players = compute_ratings([m(1, [1], [2], "B"), m(2, [3], [2], "A")])["players"]
        players[9] = {**players[1], "matches": 0}
        rows = leaderboard(players, {1: "An", 2: "Bình", 3: "Chi"})
        self.assertEqual([r["name"] for r in rows], ["Chi", "Bình", "An"])
        self.assertEqual([r["rank"] for r in rows], [1, 2, 3])
        self.assertNotIn(9, [r["member_id"] for r in rows])


class SetScoreTests(unittest.TestCase):
    def test_counts_games_and_winner(self):
        summary = summarize_sets([[21, 18], [19, 21], [21, 15]])
        self.assertEqual((summary["sets_a"], summary["sets_b"], summary["winner"]), (2, 1, "A"))
        self.assertEqual(summarize_sets([[11, 21]])["winner"], "B")

    def test_rejects_ties_empty_and_out_of_range(self):
        for bad in ([], [[21, 21]], [[21, 18], [18, 21]], [[21, 18]] * 6, [[-1, 21]], [[99, 1]], [[21]]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    summarize_sets(bad)


if __name__ == "__main__":
    unittest.main()
