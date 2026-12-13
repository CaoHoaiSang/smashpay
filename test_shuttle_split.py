"""Đợt 8.3 Chia tiền cầu theo số trận (tùy chọn từng buổi)."""

import os
import tempfile
import unittest

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-shuttle-split-")

from calculator import _split_integer_by_weights, calculate_session_summary


def _people(*ids):
    return [{"id": i, "name": f"P{i}"} for i in ids]


def _expenses(shuttle=120000):
    return [
        {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 200000, "participant_ids": [1, 2, 3, 4]},
        {"id": 2, "category": "shuttle", "split_type": "equal_split", "payer_id": 2, "total_amount": shuttle, "participant_ids": [1, 2, 3, 4]},
    ]


class ShuttleSplitTest(unittest.TestCase):
    def test_weights_add_up_and_zero_pays_zero(self):
        self.assertEqual(_split_integer_by_weights(100000, [1, 1, 1]), [33334, 33333, 33333])
        self.assertEqual(sum(_split_integer_by_weights(99999, [5, 3, 0, 2])), 99999)
        self.assertEqual(_split_integer_by_weights(50000, [0, 4, 0])[0], 0)

    def test_off_is_per_head_as_before(self):
        before = calculate_session_summary(_people(1, 2, 3, 4), _expenses())
        same = calculate_session_summary(_people(1, 2, 3, 4), _expenses(), shuttle_matches=None)
        self.assertEqual(
            [m["consumed"] for m in before["member_summaries"]],
            [m["consumed"] for m in same["member_summaries"]],
        )
        self.assertEqual({m["breakdown"]["shuttle"] for m in before["member_summaries"]}, {30000})

    def test_on_shares_shuttles_by_matches_court_stays_per_head(self):
        summary = calculate_session_summary(_people(1, 2, 3, 4), _expenses(), shuttle_matches={1: 4, 2: 2, 3: 0, 4: 2})
        by_id = {m["member_id"]: m for m in summary["member_summaries"]}
        self.assertEqual(by_id[1]["breakdown"]["shuttle"], 60000)
        self.assertEqual(by_id[2]["breakdown"]["shuttle"], 30000)
        self.assertEqual(by_id[3]["breakdown"]["shuttle"], 0)  # watched only: no shuttles
        self.assertEqual({m["breakdown"]["court"] for m in summary["member_summaries"]}, {50000})
        self.assertEqual(sum(m["breakdown"]["shuttle"] for m in summary["member_summaries"]), 120000)
        self.assertEqual(sum(m["consumed"] for m in summary["member_summaries"]), summary["total_spent"])

    def test_no_saved_match_falls_back_to_per_head_with_a_note(self):
        summary = calculate_session_summary(_people(1, 2, 3, 4), _expenses(), shuttle_matches={})
        self.assertEqual({m["breakdown"]["shuttle"] for m in summary["member_summaries"]}, {30000})
        self.assertTrue(any("chưa có trận" in w.lower() for w in summary["warnings"]))


def test_session_switch_uses_the_day_s_saved_matches():
    import pytest  # noqa: F401  (pytest-only part)
    from fastapi.testclient import TestClient

    from api.deps import reset_limiters
    from database import init_db
    from main import app

    init_db()
    reset_limiters()
    auth = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Cầu Theo Trận"}).json()["token"]
        ids = {n: client.post("/api/members", headers=auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng", "Em")}
        people = list(ids.values())
        today = client.get("/api/matches", headers=auth(token)).json()  # warm up
        assert "matches" in today or isinstance(today, dict)
        from notices import vn_today

        day = vn_today().isoformat()
        sid = client.post("/api/sessions", headers=auth(token), json={"title": "Cầu", "played_at": day, "participant_ids": people}).json()["session"]["id"]
        for cat, amount, payer in (("court", 250000, "An"), ("shuttle", 100000, "Bình")):
            client.post(
                f"/api/sessions/{sid}/expenses",
                headers=auth(token),
                json={"category": cat, "title": cat, "split_type": "equal_split", "payer_id": ids[payer], "total_amount": amount, "participant_ids": people},
            )
        # 2 doubles + 1 singles today; Em only watched.
        for a, b, score in (
            (["An", "Bình"], ["Chi", "Dũng"], [[21, 15]]),
            (["An", "Chi"], ["Bình", "Dũng"], [[21, 19]]),
            (["An"], ["Bình"], [[21, 10]]),
        ):
            res = client.post("/api/matches", headers=auth(token), json={"side_a": [ids[x] for x in a], "side_b": [ids[x] for x in b], "set_scores": score})
            assert res.status_code in (200, 201), res.text

        full = client.put(f"/api/sessions/{sid}/shuttle-split", headers=auth(token), json={"by_matches": True}).json()
        shuttle = {m["name"]: m["breakdown"]["shuttle"] for m in full["summary"]["member_summaries"]}
        # An 3, Bình 3, Chi 2, Dũng 2, Em 0 → 10 match-slots for 100k.
        assert shuttle == {"An": 30000, "Bình": 30000, "Chi": 20000, "Dũng": 20000, "Em": 0}
        assert {m["breakdown"]["court"] for m in full["summary"]["member_summaries"]} == {50000}
        assert sum(m["consumed"] for m in full["summary"]["member_summaries"]) == full["summary"]["total_spent"] == 350000

        off = client.put(f"/api/sessions/{sid}/shuttle-split", headers=auth(token), json={"by_matches": False}).json()
        assert {m["breakdown"]["shuttle"] for m in off["summary"]["member_summaries"]} == {20000}
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.put(f"/api/sessions/{sid}/shuttle-split", headers=auth(other), json={"by_matches": True}).status_code == 404


if __name__ == "__main__":
    unittest.main()
