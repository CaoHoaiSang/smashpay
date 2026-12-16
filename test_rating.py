import unittest

from rating import (
    BASE_RATING,
    K_FACTOR,
    compute_ratings,
    expected_score,
    game_valid,
    leaderboard,
    match_points,
    player_profile,
    rated_only,
    summarize_sets,
)


def m(match_id, side_a, side_b, winner):
    return {"id": match_id, "side_a": side_a, "side_b": side_b, "winner": winner}


class RatingMathTests(unittest.TestCase):
    def test_finished_games_for_each_target(self):
        cases = {
            11: ([(11, 0), (11, 9), (12, 10), (15, 13), (15, 14)], [(10, 8), (11, 10), (12, 9), (15, 2), (16, 14)]),
            15: ([(15, 0), (15, 13), (16, 14), (21, 19), (21, 20)], [(14, 12), (15, 14), (16, 13), (21, 2), (22, 20)]),
            21: ([(21, 0), (21, 19), (22, 20), (25, 23), (30, 28), (30, 29)], [(20, 18), (21, 20), (22, 15), (30, 2), (31, 29)]),
            31: ([(31, 0), (31, 29), (32, 30), (40, 38), (40, 39)], [(30, 28), (31, 30), (32, 25), (40, 2), (41, 39)]),
            5: ([(5, 0), (5, 3), (6, 4), (14, 13)], [(4, 2), (5, 4), (14, 1), (15, 13)]),
            40: ([(40, 0), (40, 38), (41, 39), (49, 48)], [(39, 37), (40, 39), (49, 2), (50, 48)]),
        }
        for target, (valid, invalid) in cases.items():
            for scores, expected in ((valid, True), (invalid, False)):
                for a, b in scores:
                    with self.subTest(target=target, score=(a, b)):
                        self.assertEqual(game_valid(a, b, target), expected)
                        self.assertEqual(game_valid(b, a, target), expected)
                        if expected:
                            self.assertEqual(summarize_sets([[a, b]], target)["winner"], "A")
                        else:
                            with self.assertRaises(ValueError):
                                summarize_sets([[a, b]], target)
        self.assertFalse(game_valid(21, -1, 21))
        self.assertFalse(game_valid(4, 0, 4))
        self.assertFalse(game_valid(41, 0, 41))

    def test_unknown_target_is_the_union_of_standard_games(self):
        for score in ([11, 9], [15, 14], [20, 18], [21, 20], [30, 29]):
            self.assertTrue(game_valid(*score, 0))
            self.assertEqual(summarize_sets([score])["winner"], "A")
        for score in ([30, 2], [22, 15], [31, 29], [20, 17], [31, 0]):
            self.assertFalse(game_valid(*score, 0))
            with self.assertRaises(ValueError):
                summarize_sets([score])
        self.assertEqual(summarize_sets([[11, 9], [9, 15], [30, 29]])["winner"], "A")

    def test_invalid_game_message_names_game_score_and_rule(self):
        with self.assertRaisesRegex(ValueError, "Ván 2: tỷ số 30–2 không hợp lệ.*Ván 21 điểm.*tối đa 19.*20–20.*chạm 30"):
            summarize_sets([[21, 19], [30, 2]], 21)
        with self.assertRaisesRegex(ValueError, "Ván 1: tỷ số 30–2.*11, 15 hoặc 21.*chạm 30"):
            summarize_sets([[30, 2]])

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

    def test_friendly_match_moves_nobody(self):
        """Giao hữu: a 0-point delta, no match/win/form for anyone, and the next rated
        match is worth exactly what it would be without it."""
        friendly = {**m(1, [1], [2], "B"), "friendly": True}
        result = compute_ratings([friendly, m(2, [1], [2], "A")])
        alone = compute_ratings([m(2, [1], [2], "A")])
        self.assertEqual(result["deltas"][1]["a"], 0)
        self.assertEqual(result["deltas"][1]["b"], 0)
        self.assertTrue(result["deltas"][1]["friendly"])
        self.assertEqual(result["deltas"][1]["rating_a"], BASE_RATING)
        self.assertEqual(result["players"], alone["players"])
        only_friendly = compute_ratings([friendly])
        self.assertTrue(all(p["matches"] == 0 and p["rating"] == BASE_RATING for p in only_friendly["players"].values()))
        self.assertEqual(leaderboard(only_friendly["players"]), [])
        self.assertEqual(rated_only([friendly, m(2, [1], [2], "A")]), [m(2, [1], [2], "A")])
        profile = player_profile([friendly, m(2, [1], [2], "A")], result["deltas"], 1)
        self.assertEqual([h["match_id"] for h in profile["history"]], [2])
        self.assertEqual(profile["records"]["singles"]["played"], 1)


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


class PlayerProfileTest(unittest.TestCase):
    def test_history_partners_opponents_and_streaks(self):
        from rating import compute_ratings, player_profile

        # 1 = An, 2 = Bình, 3 = Chi, 4 = Dũng
        matches = [
            {"id": 1, "side_a": [1, 2], "side_b": [3, 4], "winner": "A"},
            {"id": 2, "side_a": [1, 2], "side_b": [3, 4], "winner": "A"},
            {"id": 3, "side_a": [1, 3], "side_b": [2, 4], "winner": "B"},
            {"id": 4, "side_a": [1], "side_b": [4], "winner": "B"},
            {"id": 5, "side_a": [4], "side_b": [1], "winner": "A"},
            {"id": 6, "side_a": [2], "side_b": [3], "winner": "A"},
        ]
        result = compute_ratings(matches)
        profile = player_profile(matches, result["deltas"], 1)
        # Rating line ends at the replayed rating, one point per match An played.
        self.assertEqual([h["match_id"] for h in profile["history"]], [1, 2, 3, 4, 5])
        self.assertEqual(profile["history"][-1]["rating"], result["players"][1]["rating"])
        self.assertEqual(profile["records"], {"singles": {"played": 2, "wins": 0}, "doubles": {"played": 3, "wins": 2}})
        # Bình: 2 matches together, both won. Chi: only 1 together, so not named.
        self.assertEqual(profile["best_partner"]["member_id"], 2)
        self.assertEqual(profile["best_partner"]["win_rate"], 100)
        # Dũng beat An in all 3 singles/doubles meetings but the first two doubles.
        toughest = profile["toughest_opponent"]
        self.assertEqual(toughest["member_id"], 4)
        self.assertEqual((toughest["played"], toughest["wins"]), (5, 2))
        self.assertEqual(profile["streak"], {"kind": "L", "length": 3})
        self.assertEqual(profile["best_win_streak"], 2)
        # Chi: An won 2 of 2 against Chi.
        self.assertEqual(profile["favourite_opponent"]["member_id"], 3)
        # Someone with no matches gets an empty story.
        empty = player_profile(matches, result["deltas"], 99)
        self.assertEqual(empty["history"], [])
        self.assertIsNone(empty["best_partner"])
        self.assertEqual(empty["streak"], {"kind": "", "length": 0})
