import unittest

from pairing import best_doubles_split, plan_round


def players(*ratings):
    return [{"id": i + 1, "rating": r} for i, r in enumerate(ratings)]


def ids(side):
    return sorted(p["id"] for p in side)


class PairingTests(unittest.TestCase):
    def test_strongest_partners_weakest(self):
        four = players(1200, 1100, 1000, 900)
        side_a, side_b, _ = best_doubles_split(four, {})
        self.assertEqual({tuple(ids(side_a)), tuple(ids(side_b))}, {(1, 4), (2, 3)})

    def test_repeat_partners_are_avoided_when_close(self):
        four = players(1000, 1000, 1000, 1000)
        side_a, side_b, _ = best_doubles_split(four, {(1, 2): 1, (1, 3): 1})
        self.assertEqual({tuple(ids(side_a)), tuple(ids(side_b))}, {(1, 4), (2, 3)})

    def test_one_court_eight_people_bench_four(self):
        result = plan_round(players(*([1000] * 8)), courts=1)
        self.assertEqual(result["courts_used"], 1)
        self.assertEqual(len(result["bench"]), 4)
        court = result["courts"][0]
        self.assertEqual(len(court["side_a"]), 2)
        self.assertEqual(court["win_a"] + court["win_b"], 100)

    def test_people_who_sat_out_play_next(self):
        result = plan_round(players(*([1000] * 6)), courts=1, sat_out={5: 1, 6: 1}, played={1: 1, 2: 1, 3: 1, 4: 1})
        on_court = set(ids(result["courts"][0]["side_a"]) + ids(result["courts"][0]["side_b"]))
        self.assertIn(5, on_court)
        self.assertIn(6, on_court)

    def test_courts_are_grouped_by_level(self):
        result = plan_round(players(1300, 1290, 1280, 1270, 900, 910, 920, 930), courts=2)
        court1 = set(ids(result["courts"][0]["side_a"]) + ids(result["courts"][0]["side_b"]))
        self.assertEqual(court1, {1, 2, 3, 4})
        for court in result["courts"]:
            self.assertLess(abs(court["rating_a"] - court["rating_b"]), 20)

    def test_too_few_players_and_court_cap(self):
        result = plan_round(players(1000, 1000, 1000), courts=1)
        self.assertEqual(result["courts"], [])
        self.assertIn("4", result["note"])
        singles = plan_round(players(1000, 1000, 1000), courts=3, mode="singles")
        self.assertEqual(singles["courts_used"], 1)
        self.assertEqual(len(singles["bench"]), 1)
        five = plan_round(players(*([1000] * 5)), courts=3)
        self.assertEqual(five["courts_used"], 1)

    def test_reroll_is_fair_and_reproducible(self):
        group = players(1100, 1050, 1000, 950, 1020, 980, 1010, 990)
        first = plan_round(group, courts=2, seed=7)
        again = plan_round(group, courts=2, seed=7)
        self.assertEqual(first["courts"], again["courts"])
        for court in first["courts"]:
            self.assertLess(abs(court["rating_a"] - court["rating_b"]), 80)

    def test_duplicates_and_missing_ratings(self):
        result = plan_round([{"id": 1}, {"id": 1}, {"id": 2}, {"id": 3}, {"id": 4, "rating": None}], courts=1)
        self.assertEqual(result["courts_used"], 1)
        self.assertEqual(result["courts"][0]["rating_a"], 1000)

    def test_rotation_over_an_evening_is_fair(self):
        group = players(*([1000] * 6))
        sat, played, partners = {}, {}, []
        for _ in range(6):
            result = plan_round(group, courts=1, sat_out=sat, played=played, partners=partners)
            for p in result["bench"]:
                sat[p["id"]] = sat.get(p["id"], 0) + 1
            for court in result["courts"]:
                for side in (court["side_a"], court["side_b"]):
                    for p in side:
                        played[p["id"]] = played.get(p["id"], 0) + 1
                    partners.append([side[0]["id"], side[1]["id"]])
        self.assertEqual(set(played.values()), {4})
        self.assertEqual(set(sat.values()), {2})


if __name__ == "__main__":
    unittest.main()
