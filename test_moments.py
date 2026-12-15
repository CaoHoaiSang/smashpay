"""Đợt 5.7: khoảnh khắc cầu lông (pure rules in milestones.py + the save-match toast)."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-moments-")

import milestones as m

THU = date(2027, 3, 11)  # a Thursday


def weekend_days(n, end=THU):
    out, day = [], end - timedelta(days=1)
    while len(out) < n:
        if day.weekday() >= 5:
            out.append(day.isoformat())
        day -= timedelta(days=1)
    return out


class WeekendNudgeTests(unittest.TestCase):
    def test_weekend_group_owner_on_thursday_and_friday(self):
        days = weekend_days(6)
        n = m.weekend_nudge(days, THU, "owner", False)
        self.assertEqual(n["id"], "keo-cuoi-tuan-2027-03-13")
        self.assertEqual(n["cta"]["action"], "signup")
        self.assertIsNotNone(m.weekend_nudge(days, THU + timedelta(days=1), "owner", False))
        self.assertIsNone(m.weekend_nudge(days, THU - timedelta(days=1), "owner", False))  # Wednesday
        self.assertIsNone(m.weekend_nudge(days, THU, "member", False))
        self.assertIsNone(m.weekend_nudge(days, THU, "owner", True))  # a sheet for Sat/Sun is up

    def test_weekday_groups_and_new_groups_get_nothing(self):
        weekdays = [(THU - timedelta(days=7 * i)).isoformat() for i in range(1, 7)]
        self.assertIsNone(m.weekend_nudge(weekdays, THU, "owner", False))
        self.assertIsNone(m.weekend_nudge(weekend_days(3), THU, "owner", False))


class GroupMomentTests(unittest.TestCase):
    def rows(self, people):
        start = date(2027, 3, 1)
        return [
            {"id": i + 1, "played": (start + timedelta(days=i)).isoformat(), "created": (start + timedelta(days=i)).isoformat(), "people": p}
            for i, p in enumerate(people)
        ]

    def test_record_crowd_only_for_a_fresh_new_record(self):
        rows = self.rows([6, 8, 7, 8, 9, 12])
        last = date.fromisoformat(rows[-1]["played"])
        n = m.record_crowd(rows, last + timedelta(days=1))
        self.assertIn("12 người", n["title"])
        self.assertIsNone(m.record_crowd(rows, last + timedelta(days=4)))  # too long ago
        self.assertIsNone(m.record_crowd(self.rows([6, 8, 7, 12, 9, 12]), last))  # ties the record
        self.assertIsNone(m.record_crowd(self.rows([2, 3, 2, 3, 5]), date(2027, 3, 5)))  # too small

    def test_shuttle_under_one_tube_for_the_owner(self):
        today = date(2027, 3, 10)
        n = m.shuttle_low(7, True, True, "owner", today)
        self.assertIn("7 quả", n["title"])
        self.assertEqual(n["cta"]["action"], "shuttles")
        self.assertNotIn("http", str(n))  # no shop link inside the notice
        self.assertIn("hết", m.shuttle_low(0, True, True, "owner", today)["title"])
        self.assertIsNone(m.shuttle_low(12, True, True, "owner", today))
        self.assertIsNone(m.shuttle_low(5, True, False, "owner", today))  # stock not used lately
        self.assertIsNone(m.shuttle_low(5, True, True, "member", today))
        # With the group's usual evening known, that is the line (not one tube).
        self.assertIn("chưa đủ 1 buổi (~8 quả)", m.shuttle_low(7, True, True, "owner", today, need=8)["title"])
        self.assertIsNone(m.shuttle_low(8, True, True, "owner", today, need=8))
        self.assertIsNotNone(m.shuttle_low(13, True, True, "owner", today, need=16))

    def test_month_recap_end_and_start_of_month(self):
        rows = [{"played": f"2027-03-0{d}"} for d in (2, 5, 9)]
        self.assertEqual(m.month_recap(rows, date(2027, 3, 29))["cta"]["arg"], "2027-03")
        self.assertEqual(m.month_recap(rows, date(2027, 4, 2))["id"], "tong-ket-thang-2027-03")
        self.assertIsNone(m.month_recap(rows, date(2027, 3, 20)))
        self.assertIsNone(m.month_recap(rows[:2], date(2027, 3, 30)))


class MatchMomentTests(unittest.TestCase):
    def test_tied_at_the_last_point(self):
        self.assertEqual(m.thriller([[21, 15], [22, 20]], 21), {"set": 2, "score": [22, 20], "tie": 20})
        self.assertIsNone(m.thriller([[21, 19]], 21))
        self.assertEqual(m.thriller([[16, 14]], 15)["tie"], 14)
        self.assertEqual(m.thriller([[21, 20]], 15)["tie"], 14)  # 3×15 reaching the cap
        self.assertEqual(m.thriller([[30, 29]], 0)["tie"], 20)  # typed in by hand
        self.assertIsNone(m.thriller([[21, 19]], 0))

    def test_elo_marks_only_the_first_time(self):
        self.assertEqual(m.elo_marks({1: 1090, 2: 1150}, {1: 1105, 2: 1160}), [{"id": 1, "mark": 1100}])
        self.assertEqual(m.elo_marks({1: 1120}, {1: 1105}), [])
        self.assertEqual(m.elo_marks({1: 1195}, {1: 1310}), [{"id": 1, "mark": 1300}])
        self.assertEqual(m.elo_marks({}, {3: 1012}), [])


def test_save_match_returns_moments(monkeypatch):
    from fastapi.testclient import TestClient

    import notices
    from main import app

    monkeypatch.setattr(notices, "HOLDOUT_PERCENT", 0)
    auth = lambda t: {"Authorization": f"Bearer {t}"}
    with TestClient(app) as client:
        t = client.post("/api/groups", json={"name": "CLB Khoảnh Khắc"}).json()["token"]
        a, b = (client.post("/api/members", headers=auth(t), json={"name": n}).json()["id"] for n in ("Hải", "Quân"))
        saved = client.post(
            "/api/matches", headers=auth(t), json={"side_a": [a], "side_b": [b], "set_scores": [[22, 20]], "points": 21}
        ).json()
        assert [x["kind"] for x in saved["moments"]] == ["thriller"]
        assert "20-20" in saved["moments"][0]["text"]
        normal = client.post(
            "/api/matches", headers=auth(t), json={"side_a": [a], "side_b": [b], "set_scores": [[21, 10]], "points": 21}
        ).json()
        assert normal["moments"] == []
        # Off with the group's switch.
        assert client.put("/api/group/notices", headers=auth(t), json={"enabled": False}).status_code == 200
        quiet = client.post(
            "/api/matches", headers=auth(t), json={"side_a": [b], "side_b": [a], "set_scores": [[22, 20]], "points": 21}
        ).json()
        assert quiet["moments"] == []


if __name__ == "__main__":
    unittest.main()
