"""Đợt 5.6: mời nhóm khác, cả hai được quà — once, only after real evenings."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-refgift-")

from referral_gift import progress, real_days

TODAY = date(2027, 3, 10)


def _s(created, people=4, total=200000, played=None, devices=4):
    return {"created": created, "played": played or created, "people": people, "total": total, "devices": devices}


class RealEveningsTest(unittest.TestCase):
    def test_only_real_evenings_on_different_days_count(self):
        sessions = [
            _s("2027-03-01"),
            _s("2027-03-01"),  # same day as another: counts once
            _s("2027-03-02", people=3),  # too few players
            _s("2027-03-03", total=0),  # no money spent
            _s("2027-03-04", played="2027-04-01"),  # in the future
            _s("2027-03-05"),
            _s("2027-03-06", devices=3),  # only 3 new phones checked in
        ]
        self.assertEqual(real_days(sessions, TODAY), 2)
        self.assertEqual(progress(sessions, 3, TODAY), {"done": 2, "need": 3, "ready": False})
        self.assertTrue(progress(sessions + [_s("2027-03-08")], 3, TODAY)["ready"])
        self.assertFalse(progress(sessions, 0, TODAY)["ready"])


def test_both_groups_get_the_gift_once(monkeypatch):
    from fastapi.testclient import TestClient

    import api.referral_gifts as rg
    import notices
    from database import db_cursor
    from main import app

    monkeypatch.setattr(rg, "pro_settings", lambda: {"enabled": True, "referral_days": 30, "referral_gift_sessions": 3})
    monkeypatch.setattr(rg, "pro_plans", lambda pro: [{"id": "month"}])
    monkeypatch.setattr(notices, "HOLDOUT_PERCENT", 0)
    auth = lambda t: {"Authorization": f"Bearer {t}"}
    with TestClient(app) as client:
        a = client.post("/api/groups", json={"name": "CLB Người Mời"}).json()["token"]
        code = client.get("/api/group/referral", headers=auth(a)).json()["ref_code"]
        b = client.post("/api/groups", json={"name": "CLB Được Mời", "ref": code}).json()["token"]
        a_id = client.get("/api/group", headers=auth(a)).json()["id"]
        b_id = client.get("/api/group", headers=auth(b)).json()["id"]
        people = [client.post("/api/members", headers=auth(b), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng")]

        def evening(days_ago):
            day = (date.today() - timedelta(days=days_ago)).isoformat()
            sid = client.post("/api/sessions", headers=auth(b), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": people}).json()["session"]["id"]
            client.post(
                f"/api/sessions/{sid}/expenses", headers=auth(b),
                json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": people[0], "total_amount": 240000, "participant_ids": people},
            )
            with db_cursor() as cur:  # entered on that day, not all today; everyone checked in with the QR
                cur.execute("UPDATE sessions SET created_at = ? WHERE id = ?", (f"{day} 21:00:00", sid))
                for mid in people:
                    cur.execute(
                        "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, ?, 0, '')",
                        (sid, mid, f"rg-{b_id}-{mid}", f"{day} 20:00:00"),
                    )

        evening(6)
        evening(3)
        card = client.get("/api/group/pro", headers=auth(b)).json()["referral"]
        assert card["mine"]["from_name"] == "CLB Người Mời" and card["mine"]["done"] == 2 and not card["mine"]["ready"]
        assert client.get("/api/group", headers=auth(b)).json()["is_pro"] is False

        evening(1)
        b_group = client.get("/api/group", headers=auth(b)).json()
        assert b_group["is_pro"] is True
        a_group = client.get("/api/group", headers=auth(a)).json()
        assert a_group["is_pro"] is True
        first_until = b_group["pro_until"]

        # Once only: more evenings or more phones never give it again.
        evening(0)
        assert client.get("/api/group", headers=auth(b)).json()["pro_until"] == first_until
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM referral_gifts WHERE referred_group_id = ?", (b_id,))
            assert cur.fetchone()["n"] == 1
        assert client.get("/api/group/pro", headers=auth(a)).json()["referral"]["gifts"] == 1

        # Both owners get a thank-you notice.
        ids_a = [n["id"] for n in client.get("/api/notices", headers=auth(a)).json()["notices"]]
        ids_b = [n["id"] for n in client.get("/api/notices", headers=auth(b)).json()["notices"]]
        assert f"qua-gioi-thieu-{b_id}" in ids_a and f"qua-gioi-thieu-{b_id}" in ids_b

        # A group that came from a ?ref= link before this version ran is not "new".
        old = client.post("/api/groups", json={"name": "CLB Cũ", "ref": code}).json()["token"]
        old_id = client.get("/api/group", headers=auth(old)).json()["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE groups SET created_at = '2020-01-01 08:00:00' WHERE id = ?", (old_id,))
        assert client.get("/api/group/pro", headers=auth(old)).json()["referral"]["mine"] is None

        # A group without a referrer never gets anything.
        c = client.post("/api/groups", json={"name": "CLB Tự Tìm"}).json()["token"]
        assert client.get("/api/group/pro", headers=auth(c)).json()["referral"]["mine"] is None
        assert a_id != b_id


if __name__ == "__main__":
    unittest.main()
