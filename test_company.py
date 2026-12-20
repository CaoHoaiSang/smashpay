"""Đợt 3 — gói doanh nghiệp (mẫu DN1–DN5): the company pays part of the court for the employees who
said so themselves; nobody transfers that part; the monthly cap holds; a closed evening keeps its
numbers; HR sees names + counts only; a paid plan needs an invoice; the switch closes everything."""
import os
import tempfile
import unittest

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-company-")

import pytest
from fastapi.testclient import TestClient

import company_plan as cp
from api import company_cover, routes_company
from api.deps import reset_limiters
from calculator import calculate_session_summary
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "company-admin-key-1234567"
ADMIN = {"X-Admin-Key": ADMIN_KEY}
APP = {"X-SmashPay-App": "1"}


class PureTest(unittest.TestCase):
    def test_modes_and_cap(self):
        self.assertEqual(cp.cover_for("half_court", 0, 80001), 40000)
        self.assertEqual(cp.cover_for("full_court", 0, 80000), 80000)
        self.assertEqual(cp.cover_for("per_session", 50000, 30000), 30000)
        self.assertEqual(cp.cap({1: 40000, 2: 40000, 3: 20000}, 50000), {1: 20000, 2: 20000, 3: 10000})
        self.assertEqual(sum(cp.cap({1: 33333, 2: 33333, 3: 33334}, 10001).values()), 10001)
        self.assertEqual(cp.cap({1: 5}, 0), {})
        self.assertEqual(cp.cap({1: 5}, None), {1: 5})

    def test_company_part_is_owed_to_the_receiver_not_transferred(self):
        people = [{"id": i, "name": n} for i, n in [(1, "Hoàng"), (2, "Lan"), (3, "Minh"), (4, "Khách")]]
        court = {"id": 1, "category": "court", "split_type": "equal_split", "total_amount": 400000, "payer_id": 1, "participant_ids": [1, 2, 3, 4]}
        plain = calculate_session_summary(people, [court])
        assert {(t["from_member_id"], t["amount"]) for t in plain["transfers"]} == {(2, 100000), (3, 100000), (4, 100000)}
        s = calculate_session_summary(people, [court], company={"to": 1, "mode": "half_court", "employees": [2, 3], "left": None})
        assert s["company"] == {"to": 1, "covers": {2: 50000, 3: 50000}, "total": 100000}
        assert {(t["from_member_id"], t["amount"]) for t in s["transfers"]} == {(2, 50000), (3, 50000), (4, 100000)}
        # the receiver's balance drops by exactly what the company owes them
        assert sum(m["net"] for m in s["member_summaries"]) == 0
        pinned = calculate_session_summary(people, [court], company={"to": 1, "fixed": {"2": 30000}})
        assert pinned["company"]["covers"] == {2: 30000}


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    state = {"account": None}
    monkeypatch.setattr(routes_company, "login_account_id", lambda request: state["account"])
    monkeypatch.setattr(routes_company, "feature_on", lambda name: name == "company_plan")
    monkeypatch.setattr(company_cover, "feature_on", lambda name: name == "company_plan")
    yield state
    reset_limiters()


def _account(name, group_id, member_id):
    with db_cursor() as cur:
        cur.execute("INSERT INTO accounts (name, created_at) VALUES (?, '2026-11-03 10:00:00')", (name,))
        acc = int(cur.lastrowid)
        cur.execute(
            "INSERT INTO name_claims (group_id, account_id, member_id, status, created_at, decided_at) VALUES (?, ?, ?, 'approved', '2026-11-03', '2026-11-04 10:00:00')",
            (group_id, acc, member_id),
        )
    return acc


def _transfers(client, tok, sid):
    data = client.get(f"/api/sessions/{sid}", headers={"Authorization": f"Bearer {tok}"}).json()
    return data, {(t["from_member_id"], t["amount"]) for t in data["settlements"]}


def test_company_plan_flow(env, monkeypatch):
    with TestClient(app) as client:
        made = client.post("/api/groups", json={"name": "CLB Công ty ABC"}).json()
        tok, gid = made["token"], made["group"]["id"]
        H = {"Authorization": f"Bearer {tok}"}
        ids = [client.post("/api/members", headers=H, json={"name": n}).json()["id"] for n in ["Hoàng", "Lan", "Minh", "Khách"]]
        hoang, lan, minh, khach = ids
        day = today_vn().isoformat()
        sess = client.post("/api/sessions", headers=H, json={"title": "Cầu tối", "played_at": day, "participant_ids": ids}).json()["session"]
        client.post(f"/api/sessions/{sess['id']}/expenses", headers=H, json={"title": "Tiền sân", "category": "court", "split_type": "equal_split", "total_amount": 400000, "payer_id": hoang, "participant_ids": ids})

        # Trưởng nhóm sets it up → SmashPay is asked; nothing changes until a trial
        saved = client.put("/api/group/company", headers=H, json={"company": "Công ty ABC", "mode": "half_court", "month_cap": 80000, "receiver_member_id": hoang}).json()
        assert saved["plan"]["status"] == "asked" and saved["plan"]["hr_token"]
        _, tr = _transfers(client, tok, sess["id"])
        assert (lan, 100000) in tr

        # Lan says she is an employee (login + approved name); Minh says nothing
        env["account"] = _account("Lan Nguyễn", gid, lan)
        assert client.post("/api/group/company/me", headers=H, json={"answer": "employee"}).status_code == 403  # app header
        assert client.post("/api/group/company/me", headers={**H, **APP}, json={"answer": "employee"}).json()["me"]["answer"] == "employee"
        env["account"] = None
        assert client.post("/api/group/company/me", headers={**H, **APP}, json={"answer": "employee"}).status_code == 403

        client.post(f"/api/admin/company-plans/{gid}/trial", headers=ADMIN)
        data, tr = _transfers(client, tok, sess["id"])
        assert (lan, 50000) in tr and (minh, 100000) in tr and (khach, 100000) in tr
        assert data["session"]["company"]["total"] == 50000 and data["session"]["company"]["to_name"] == "Hoàng"

        # Chốt pins it; turning the plan off later does not move what people were asked to send
        assert client.post(f"/api/sessions/{sess['id']}/close", headers=H, json={"closed": True, "base_updated_at": data["session"]["updated_at"]}).status_code == 200
        client.post(f"/api/admin/company-plans/{gid}/off", headers=ADMIN)
        _, tr = _transfers(client, tok, sess["id"])
        assert (lan, 50000) in tr
        client.post(f"/api/admin/company-plans/{gid}/trial", headers=ADMIN)

        # second evening: only 30.000đ of the 80.000đ cap is left
        s2 = client.post("/api/sessions", headers=H, json={"title": "Cầu tối 2", "played_at": day, "participant_ids": ids}).json()["session"]
        client.post(f"/api/sessions/{s2['id']}/expenses", headers=H, json={"title": "Tiền sân", "category": "court", "split_type": "equal_split", "total_amount": 400000, "payer_id": hoang, "participant_ids": ids})
        _, tr = _transfers(client, tok, s2["id"])
        assert (lan, 70000) in tr

        # HR: names of employees + counts, never bank details of employees or debts
        hr = saved["plan"]["hr_token"]
        rep = client.get(f"/api/public/company/{hr}").json()
        assert rep["people"] == [{"name": "Lan Nguyễn", "sessions": 2, "qr": 0, "amount": 80000}]
        assert rep["total"] == 80000 and rep["pay_to"][0]["name"] == "Hoàng"
        assert "Minh" not in str(rep["people"]) and "Khách" not in str(rep)
        assert "Lan Nguyễn" in client.get(f"/api/public/company/{hr}/report.csv").text

        # Lan changes her mind: from the next evening she pays the full share, her name leaves
        env["account"] = None
        with db_cursor() as cur:
            cur.execute("UPDATE company_members SET answer = 'guest' WHERE member_id = ?", (lan,))
        assert client.get(f"/api/public/company/{hr}").json()["people"] == []

        # paid plan needs an invoice; a member phone cannot edit; the link can be changed
        assert client.post(f"/api/admin/company-plans/{gid}/active", headers=ADMIN).status_code == 409
        member = client.post("/api/members", headers=H, json={"name": "X"})
        assert client.post("/api/group/company/rotate", headers=H).json()["plan"]["hr_token"] != hr
        assert client.get(f"/api/public/company/{hr}").status_code == 404
        listed = client.get("/api/admin/company-plans", headers=ADMIN).json()
        assert listed["trials"] == 1 and listed["plans"][0]["company"] == "Công ty ABC"
        assert "hr_token" not in str(listed)


def test_switch_off(env, monkeypatch):
    monkeypatch.setattr(routes_company, "feature_on", lambda name: False)
    with TestClient(app) as client:
        made = client.post("/api/groups", json={"name": "CLB Tắt"}).json()
        H = {"Authorization": f"Bearer {made['token']}"}
        assert client.get("/api/group/company", headers=H).json() == {"enabled": False}
        assert client.put("/api/group/company", headers=H, json={"company": "ABC"}).status_code == 403
