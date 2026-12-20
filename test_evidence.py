"""Bằng chứng cho quà (19/12/2026): người, buổi, cụm nhóm, mỗi số điện thoại / địa chỉ 1 ống
mỗi 30 ngày, và màn duyệt của chủ web."""

import os
import tempfile
import unittest
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-evidence-")

import pytest
from fastapi.testclient import TestClient

import api.routes_season as season_routes
import evidence as ev
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "evidence-test-admin-key"


def _row(sid, device, who, day, flag="", new_name=0):
    return {"session_id": sid, "device": device, "who": who, "day": day, "flag": flag, "new_name": new_name}


class EvidenceMathTests(unittest.TestCase):
    def test_a_phone_used_for_two_names_in_a_week_is_dropped_everywhere(self):
        rows = [
            _row(1, "a", "an", date(2027, 3, 1)),
            _row(2, "a", "binh", date(2027, 3, 3)),  # same week, another name
            _row(3, "a", "an", date(2027, 3, 9)),  # next week: fine again
            _row(1, "b", "chi", date(2027, 3, 1)),
            _row(4, "b", "chi", date(2027, 3, 2)),  # the same name in another group: one person
            _row(1, "c", "dung", date(2027, 3, 1), flag="name:5"),
            _row(1, "d", "em", date(2027, 3, 1), new_name=1),
        ]
        conflicts = ev.device_conflicts(rows)
        self.assertEqual(ev.session_devices(rows, conflicts), {1: {"b"}, 3: {"a"}, 4: {"b"}})
        self.assertEqual(ev.norm_name("  Dũng "), ev.norm_name("dung"))

    def test_groups_sharing_most_phones_are_one_cluster(self):
        groups = {
            1: {"a", "b", "c", "d", "e"},
            2: {"a", "b", "c", "x"},  # 3 of its 4 phones are group 1's
            3: {"a", "y", "z", "w"},  # shares one phone: a player in two groups
            4: {"p", "q"},
        }
        roots = ev.clusters(groups)
        self.assertEqual(roots[2], 1)
        self.assertEqual(roots[3], 3)
        self.assertEqual(ev.shared_with(groups, 1), [{"group_id": 2, "shared": 3, "of": 4}])

    def test_phone_and_address_keys_ignore_spaces_case_and_accents(self):
        self.assertEqual(ev.fingerprint("phone", "+84 901 234 567"), ev.fingerprint("phone", "0901234567"))
        self.assertEqual(ev.fingerprint("address", "12 Lê Lợi, Q1"), ev.fingerprint("address", "12 le loi q1"))
        self.assertNotEqual(ev.fingerprint("address", "12 Lê Lợi, Q1"), ev.fingerprint("address", "14 Lê Lợi, Q1"))
        self.assertEqual(ev.fingerprint("phone", "abc"), "")

    def test_checks_are_ready_only_when_every_one_passes(self):
        good = {"sessions": 5, "min_devices": 4, "max_devices": 7, "devices": 9, "conflicts": 0,
                "recipient": {"name": "Hoàng", "since": "2/11"}}
        checks = ev.redemption_checks(good)
        self.assertTrue(ev.ready(checks))
        self.assertIn("4–7 máy", checks[0]["text"])
        bad = ev.redemption_checks({**good, "repeat_phone": {"group_id": 41, "day": "2/12"}, "cluster": [{"group_id": 41, "shared": 6, "of": 8}]})
        self.assertFalse(ev.ready(bad))
        self.assertIn("nhóm #41", " ".join(c["text"] for c in bad))
        self.assertFalse(ev.ready(ev.redemption_checks({**good, "recipient": None})))


# ---------------------------------------------------------------- API


@pytest.fixture()
def fresh(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 4, 30))
    monkeypatch.setattr(season_routes, "feature_on", lambda name: name in ("shuttle_redeem_orders", "shuttle_points", "khai_xuan_pro"))
    yield monkeypatch
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group_with_points(client, name, tag, phones=None):
    """A group with 6 counted sessions (each with 4 QR check-ins) and a host holding a name."""
    made = client.post("/api/groups", json={"name": name}).json()
    token, gid = made["token"], made["group"]["id"]
    ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng")]
    phones = phones or [f"{tag}-{i}" for i in range(4)]
    for week in range(6):
        day = date(2027, 3, 1 + 7 * (week % 4)).isoformat() if week < 4 else date(2027, 2, 1 + 7 * (week - 4)).isoformat()
        sid = client.post("/api/sessions", headers=_auth(token), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids}).json()["session"]["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET status = 'settled' WHERE id = ?", (sid,))
            for mid, phone in zip(ids, phones):
                cur.execute(
                    "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, ?, 0, '')",
                    (sid, mid, phone, f"{day} 20:00:00"),
                )
    with db_cursor() as cur:
        cur.execute("INSERT INTO accounts (name) VALUES (?)", (f"Chủ {name}",))
        account = cur.lastrowid
        cur.execute(
            "INSERT INTO name_claims (group_id, account_id, member_id, status, created_at, decided_at) VALUES (?, ?, ?, 'approved', '2027-01-01', '2027-01-02 10:00:00')",
            (gid, account, ids[0]),
        )
    return token, gid, account


def test_one_tube_per_phone_number_and_address_every_30_days_across_groups(fresh):
    body = {"tube": 6, "recipient": "Anh Tư", "phone": "0933 444 555", "address": "77 Pasteur, Q3, TP.HCM"}
    with TestClient(app) as client:
        a_token, a_id, a_acc = _group_with_points(client, "CLB Một", "one")
        b_token, b_id, b_acc = _group_with_points(client, "CLB Hai", "two")
        fresh.setattr(season_routes, "login_account_id", lambda request: a_acc)
        assert client.get("/api/shuttle-points", headers=_auth(a_token)).json()["available"] >= 6
        assert client.post("/api/shuttle-points/redeem", headers=_auth(a_token), json=body).status_code == 201

        fresh.setattr(season_routes, "login_account_id", lambda request: b_acc)
        again = client.post("/api/shuttle-points/redeem", headers=_auth(b_token), json={**body, "phone": "+84933444555", "address": "Khác 99"})
        assert again.status_code == 409 and "Số điện thoại" in again.json()["detail"]
        again = client.post("/api/shuttle-points/redeem", headers=_auth(b_token), json={**body, "phone": "0911111111", "address": "77 pasteur q3 tp hcm"})
        assert again.status_code == 409 and "Địa chỉ" in again.json()["detail"]

        # Delivery wipes the details; the one-way keys still stop a repeat.
        admin = {"X-Admin-Key": ADMIN_KEY}
        rid = next(r["id"] for r in client.get("/api/admin/redemptions", headers=admin).json() if r["group_id"] == a_id)
        assert client.post(f"/api/admin/redemptions/{rid}/deliver", headers=admin).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT phone, address, phone_hash, address_hash FROM shuttle_redemptions WHERE id = ?", (rid,))
            row = cur.fetchone()
            assert row["phone"] == "" and row["address"] == "" and row["phone_hash"] and row["address_hash"]
            assert "0933" not in row["phone_hash"]
        assert client.post("/api/shuttle-points/redeem", headers=_auth(b_token), json=body).status_code == 409
        fine = client.post("/api/shuttle-points/redeem", headers=_auth(b_token), json={**body, "phone": "0911111111", "address": "45 Hai Bà Trưng"})
        assert fine.status_code == 201, fine.text


def test_admin_sees_a_cluster_and_the_group_never_does(fresh):
    with TestClient(app) as client:
        a_token, a_id, a_acc = _group_with_points(client, "CLB Gốc", "same")
        b_token, b_id, b_acc = _group_with_points(client, "CLB Tách", "same")  # the same four phones
        fresh.setattr(season_routes, "login_account_id", lambda request: b_acc)
        body = {"tube": 6, "recipient": "Chị Ba", "phone": "0922222222", "address": "8 Nguyễn Huệ"}
        assert client.post("/api/shuttle-points/redeem", headers=_auth(b_token), json=body).status_code == 201
        listed = client.get("/api/admin/redemptions", headers={"X-Admin-Key": ADMIN_KEY}).json()
        mine = next(r for r in listed if r["group_id"] == b_id)
        assert mine["ready"] is False
        cluster = [c for c in mine["checks"] if c["key"] == "cluster"]
        assert cluster and cluster[0]["ok"] is None and f"#{a_id}" in cluster[0]["text"]
        seen = client.get("/api/shuttle-points", headers=_auth(b_token)).text
        assert "cụm" not in seen and "checks" not in seen


def test_a_group_split_off_from_the_referrer_is_not_a_new_group(fresh):
    with TestClient(app) as client:
        a_token, a_id, _ = _group_with_points(client, "CLB Mời", "ref")
        code = client.get("/api/group/referral", headers=_auth(a_token)).json()["ref_code"]
        b = client.post("/api/groups", json={"name": "CLB Nhánh", "ref": code}).json()
        with db_cursor() as cur:
            cur.execute("SELECT referred_by FROM groups WHERE id = ?", (b["group"]["id"],))
            assert cur.fetchone()["referred_by"] == a_id
        ids = [client.post("/api/members", headers=_auth(b["token"]), json={"name": n}).json()["id"] for n in ("E", "F", "G", "H")]
        sid = client.post("/api/sessions", headers=_auth(b["token"]), json={"title": "Nhánh", "played_at": "2027-03-03", "participant_ids": ids}).json()["session"]["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET status = 'settled' WHERE id = ?", (sid,))
            for i, mid in enumerate(ids):
                cur.execute(
                    "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, '2027-03-03 20:00:00', 0, '')",
                    (sid, mid, f"ref-{i}"),  # the referrer's own phones
                )
        assert client.get("/api/shuttle-points", headers=_auth(a_token)).json()["referrals"] == 0
        with db_cursor() as cur:
            cur.execute("UPDATE session_checkins SET device_hash = 'new-' || member_id WHERE session_id = ?", (sid,))
        assert client.get("/api/shuttle-points", headers=_auth(a_token)).json()["referrals"] == 1


if __name__ == "__main__":
    unittest.main()


def test_owner_can_ship_anyway_or_decline_and_the_group_only_hears_it_will_be_contacted(fresh):
    admin = {"X-Admin-Key": ADMIN_KEY}
    with TestClient(app) as client:
        token, gid, acc = _group_with_points(client, "CLB Duyệt", "rev")
        fresh.setattr(season_routes, "login_account_id", lambda request: acc)
        body = {"tube": 6, "recipient": "Chị Năm", "phone": "0944555666", "address": "9 Lý Tự Trọng"}
        assert client.post("/api/shuttle-points/redeem", headers=_auth(token), json=body).status_code == 201
        rid = next(r["id"] for r in client.get("/api/admin/redemptions", headers=admin).json() if r["group_id"] == gid)
        assert client.post(f"/api/admin/redemptions/{rid}/approve", headers=admin).status_code == 200
        mine = next(r for r in client.get("/api/admin/redemptions", headers=admin).json() if r["id"] == rid)
        assert mine["approved"] is True and mine["status"] == "pending"
        before = client.get("/api/shuttle-points", headers=_auth(token)).json()["available"]
        assert client.post(f"/api/admin/redemptions/{rid}/cancel", headers=admin).status_code == 200
        after = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert after["available"] == before + 6
        assert after["redemptions"][0]["status"] == "declined"
        assert client.post(f"/api/admin/redemptions/{rid}/approve", headers=admin).status_code == 404
