"""Đợt 8.4 Giữ cặp và tách người khi chia cặp."""

import os
import random
import tempfile
import unittest

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-pairing-rules-")

from pairing import plan_round


def _players(n, spread=40):
    return [{"id": i, "name": f"P{i}", "rating": 1200 - i * spread} for i in range(1, n + 1)]


def _teams(plan):
    return [{p["id"] for p in c[side]} for c in plan["courts"] for side in ("side_a", "side_b")]


def _on_court(plan):
    return {p["id"] for c in plan["courts"] for p in c["side_a"] + c["side_b"]}


class PairingRulesTest(unittest.TestCase):
    def test_together_pair_are_partners_and_play_or_wait_together(self):
        # 1 (strongest) and 8 (weakest) pinned: they still end up partners, every re-roll.
        for seed in [None] + list(range(25)):
            plan = plan_round(_players(10), 2, together=[(1, 8)], seed=seed)
            on = _on_court(plan)
            self.assertEqual(1 in on, 8 in on)
            if 1 in on:
                self.assertIn({1, 8}, _teams(plan))
            self.assertEqual(plan["note"], "")

    def test_apart_pair_are_never_partners(self):
        for seed in [None] + list(range(25)):
            plan = plan_round(_players(8, spread=1), 2, apart=[(1, 2), (3, 4), (1, 3)], seed=seed)
            for team in _teams(plan):
                self.assertNotIn(team, ({1, 2}, {3, 4}, {1, 3}))

    def test_the_pinned_pair_waits_together_when_one_seat_is_left(self):
        # 6 people, 1 court: everyone waited the same, the pair is first in line but 4 seats.
        sat = {1: 2, 6: 2}
        plan = plan_round(_players(6), 1, together=[(1, 6)], sat_out=sat)
        self.assertTrue({1, 6} <= _on_court(plan))
        self.assertIn({1, 6}, _teams(plan))

    def test_impossible_rules_are_reported_not_hung(self):
        # 4 people, 1 court, A apart from everyone: no split can keep it.
        plan = plan_round(_players(4), 1, apart=[(1, 2), (1, 3), (1, 4)])
        self.assertEqual(len(plan["courts"]), 1)
        self.assertIn("không tách được", plan["note"])
        # Contradicting rules: reported, both dropped.
        plan = plan_round(_players(4), 1, together=[(1, 2)], apart=[(1, 2)])
        self.assertIn("vừa ghim chung đội vừa tách", plan["note"])
        # One person pinned to two people: the second pin is reported.
        plan = plan_round(_players(8), 2, together=[(1, 2), (1, 3)])
        self.assertIn("đã ghim chung đội với", plan["note"])
        self.assertIn({1, 2}, _teams(plan))

    def test_a_big_random_night_always_keeps_the_rules_or_says_so(self):
        rng = random.Random(7)
        for _ in range(200):
            n = rng.randint(4, 20)
            players = [{"id": i, "name": f"P{i}", "rating": rng.randint(800, 1400)} for i in range(1, n + 1)]
            ids = list(range(1, n + 1))
            rng.shuffle(ids)
            together = [(ids[0], ids[1])] if n >= 6 else []
            apart = [(ids[2], ids[3]), (ids[3], ids[4])] if n >= 5 else []
            plan = plan_round(players, rng.randint(1, 4), together=together, apart=apart, seed=rng.randint(0, 9999))
            teams = _teams(plan)
            if together:
                on = _on_court(plan)
                self.assertEqual(together[0][0] in on, together[0][1] in on)
                if together[0][0] in on:
                    self.assertIn(set(together[0]), teams)
            if "không tách được" not in plan["note"]:
                for a, b in apart:
                    self.assertNotIn({a, b}, teams)

    def test_singles_ignore_team_rules(self):
        plan = plan_round(_players(4), 2, mode="singles", together=[(1, 2)], apart=[(3, 4)])
        self.assertEqual(plan["note"], "")
        self.assertEqual(len(plan["courts"]), 2)


def test_host_saves_rules_and_the_planner_uses_them():
    from fastapi.testclient import TestClient

    from api.deps import reset_limiters
    from database import init_db
    from main import app

    init_db()
    reset_limiters()
    auth = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Ghim Cặp"}).json()["token"]
        ids = {n: client.post("/api/members", headers=auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng", "Em", "Gia", "Hà", "Khoa")}
        r = client.post("/api/matches/pairing-rules", headers=auth(token), json={"a_id": ids["An"], "b_id": ids["Khoa"], "kind": "together"})
        assert r.status_code == 200, r.text
        clash = client.post("/api/matches/pairing-rules", headers=auth(token), json={"a_id": ids["Bình"], "b_id": ids["An"], "kind": "together"})
        assert clash.status_code == 409
        client.post("/api/matches/pairing-rules", headers=auth(token), json={"a_id": ids["Bình"], "b_id": ids["Chi"], "kind": "apart"})
        rules = client.get("/api/matches/pairing-rules", headers=auth(token)).json()["rules"]
        assert {(x["a_name"], x["b_name"], x["kind"]) for x in rules} == {("An", "Khoa", "together"), ("Bình", "Chi", "apart")}
        assert client.post("/api/matches/pairing-rules", headers=auth(token), json={"a_id": ids["An"], "b_id": ids["An"], "kind": "apart"}).status_code == 400

        plan = client.post("/api/matches/pairing", headers=auth(token), json={"player_ids": list(ids.values()), "courts": 2}).json()
        teams = [{p["name"] for p in c[s]} for c in plan["courts"] for s in ("side_a", "side_b")]
        assert {"An", "Khoa"} in teams and {"Bình", "Chi"} not in teams

        # Same pair again replaces the rule; removing it frees the planner.
        client.post("/api/matches/pairing-rules", headers=auth(token), json={"a_id": ids["Khoa"], "b_id": ids["An"], "kind": "apart"})
        kinds = {(x["a_name"], x["b_name"]): x["kind"] for x in client.get("/api/matches/pairing-rules", headers=auth(token)).json()["rules"]}
        assert kinds[("An", "Khoa")] == "apart"
        left = client.delete(f"/api/matches/pairing-rules/{ids['Khoa']}/{ids['An']}", headers=auth(token)).json()["rules"]
        assert len(left) == 1

        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get("/api/matches/pairing-rules", headers=auth(other)).json()["rules"] == []
        assert client.post("/api/matches/pairing-rules", headers=auth(other), json={"a_id": ids["An"], "b_id": ids["Hà"], "kind": "apart"}).status_code in (400, 403, 404)


if __name__ == "__main__":
    unittest.main()
