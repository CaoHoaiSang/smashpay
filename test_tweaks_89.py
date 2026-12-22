"""Đợt 8.9 Chỉnh nhỏ: hủy muộn hết hạn sau 30 ngày, Tìm kèo tự nhận người quen + bộ lọc +
giới hạn tin mỗi ngày. (Cookie đăng nhập tự gia hạn: test_auth.py.)"""

import os
import tempfile
import unittest
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-tweaks-")

from keo import fits_filters


class KeoFilterTests(unittest.TestCase):
    def test_filters(self):
        item = {"starts_at": "2027-03-12T19:00", "guest_fee": 60000, "venue": "Sân Tao Đàn, Q.1", "title": "Kèo tối", "seats_left": 2}
        self.assertTrue(fits_filters(item))
        self.assertTrue(fits_filters(item, day="2027-03-12", max_fee=60000, area="tao dan", min_seats=2))
        self.assertFalse(fits_filters(item, day="2027-03-13"))
        self.assertFalse(fits_filters(item, max_fee=50000))
        self.assertFalse(fits_filters(item, area="Thủ Đức"))
        self.assertFalse(fits_filters(item, min_seats=3))
        self.assertTrue(fits_filters({**item, "seats_left": None}, min_seats=4))  # no seat limit on the sheet


if __name__ == "__main__":
    unittest.main()


import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.deps import reset_limiters  # noqa: E402
from database import db_cursor, init_db  # noqa: E402
from main import app  # noqa: E402
from monetization import today_vn  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_late_give_ups_and_no_shows_both_stop_counting_after_30_days():
    from api.routes_signups import _trust_book, name_key

    with TestClient(app) as client:
        client.post("/api/groups", json={"name": "CLB Sổ Tin Cậy"})
        with db_cursor() as cur:
            cur.execute("SELECT id FROM groups WHERE name = 'CLB Sổ Tin Cậy' ORDER BY id DESC LIMIT 1")
            gid = cur.fetchone()["id"]
            key = name_key("Tú")
            for kind, days in (("late_cancel", 40), ("late_cancel", 10), ("no_show", 40), ("no_show", 10), ("no_show", 100)):
                at = (today_vn() - timedelta(days=days)).isoformat() + " 20:00:00"
                cur.execute(
                    "INSERT INTO reliability_marks (group_id, name, name_key, kind, created_at) VALUES (?, 'Tú', ?, ?, ?)",
                    (gid, key, kind, at),
                )
            book = _trust_book(cur, gid, {key})[key]
        assert book["late"] == 1  # the 40-day-old late give-up has expired
        # 14/12/2026 (owner agreed): no-shows expire after 30 days too; only the 10-day-old one counts.
        assert book["no_show"] == 1


def test_tim_keo_lets_known_players_in_and_strangers_wait(monkeypatch):
    import api.routes_keo as routes_keo

    monkeypatch.setattr(routes_keo, "feature_on", lambda name: name == "open_discovery")
    routes_keo.reset_keo_limiters()
    day = (today_vn() + timedelta(days=3)).isoformat()
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Người Quen"}).json()["token"]
        hoa = client.post("/api/members", headers=_auth(owner), json={"name": "Hoa"}).json()["id"]
        tu = client.post("/api/members", headers=_auth(owner), json={"name": "Tú"}).json()["id"]
        # Hoa and Tú came to three evenings; both once signed up from their own phones.
        old = client.post(
            "/api/signups", headers=_auth(owner), json={"title": "Kèo cũ", "date": today_vn().isoformat(), "time": "19:00", "slots": 8}
        ).json()
        client.post(f"/api/public/signups/{old['token']}/entries", json={"name": "Hoa", "device_key": "phone-of-hoa-01"})
        client.post(f"/api/public/signups/{old['token']}/entries", json={"name": "Tú", "device_key": "phone-of-tu-001"})
        with db_cursor() as cur:  # that evening was 20 days ago
            cur.execute(
                "UPDATE signups SET starts_at = ? WHERE id = ?", ((today_vn() - timedelta(days=20)).isoformat() + " 19:00", old["id"])
            )
        for back in (21, 14, 7):
            client.post(
                "/api/sessions",
                headers=_auth(owner),
                json={"title": f"Buổi {back}", "played_at": (today_vn() - timedelta(days=back)).isoformat(), "participant_ids": [hoa, tu]},
            )
        with db_cursor() as cur:  # Tú gave up late last week: no longer "no strikes"
            cur.execute("SELECT group_id FROM members WHERE id = ?", (tu,))
            gid = cur.fetchone()["group_id"]
            cur.execute(
                "INSERT INTO reliability_marks (group_id, name, name_key, kind, created_at) VALUES (?, 'Tú', 'tu', 'late_cancel', datetime('now', 'localtime'))",
                (gid,),
            )
        sheet = client.post(
            "/api/signups", headers=_auth(owner), json={"title": "Kèo mới", "date": day, "time": "19:00", "venue": "Sân Tao Đàn", "slots": 6, "guest_fee": 60000}
        ).json()
        assert client.put(f"/api/signups/{sheet['id']}/keo", headers=_auth(owner), json={"listed": True}).status_code == 200
        token = next(i for i in client.get("/api/keo").json()["items"] if i["title"] == "Kèo mới")["keo_token"]

        known = client.post(f"/api/keo/{token}/requests", json={"name": "Hoa", "device_key": "phone-of-hoa-01"}).json()["request"]
        assert known["status"] == "approved" and known.get("token") == sheet["token"]
        stranger = client.post(f"/api/keo/{token}/requests", json={"name": "Lạ", "device_key": "phone-stranger-1"}).json()["request"]
        assert stranger["status"] == "pending"
        borrowed = client.post(f"/api/keo/{token}/requests", json={"name": "Hoa", "device_key": "phone-someone-else"}).json()["request"]
        assert borrowed["status"] == "pending"  # the name alone is not enough
        striked = client.post(f"/api/keo/{token}/requests", json={"name": "Tú", "device_key": "phone-of-tu-001"}).json()["request"]
        assert striked["status"] == "pending"
        host = client.get("/api/keo/host", headers=_auth(owner)).json()["sheets"][str(sheet["id"])]
        assert [r["name"] for r in host["decided"] if r["auto"]] == ["Hoa"]
        assert sorted(r["name"] for r in host["pending"]) == ["Hoa", "Lạ", "Tú"]
        going = [e["name"] for e in client.get(f"/api/public/signups/{sheet['token']}").json()["going"]]
        assert going == ["Hoa"]

        # Filters on the public list.
        def titles(**params):
            return [i["title"] for i in client.get("/api/keo", params=params).json()["items"]]

        assert "Kèo mới" in titles(day=day, max_fee=60000, area="tao dan", min_seats=5)
        assert "Kèo mới" not in titles(max_fee=50000)
        assert "Kèo mới" not in titles(area="thu duc")
        assert "Kèo mới" not in titles(min_seats=6)  # 5 seats left
        assert "Kèo mới" not in titles(day=(today_vn() + timedelta(days=4)).isoformat())

        # At most three new listings a day per group.
        for n in range(2, 5):
            extra = client.post(
                "/api/signups", headers=_auth(owner), json={"title": f"Kèo {n}", "date": day, "time": "20:00", "venue": "Sân Tao Đàn", "slots": 4}
            ).json()
            res = client.put(f"/api/signups/{extra['id']}/keo", headers=_auth(owner), json={"listed": True})
            assert res.status_code == (200 if n <= 3 else 429), (n, res.text)
