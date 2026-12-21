"""Who runs a sign-up sheet (21/12/2026): Trưởng / Phó nhóm and the phone that opened it. Any
member phone could delete the leader's sheet with strangers on it. Also: a sheet whose evening is over takes no more names."""

import os
import tempfile
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-signup-rights-")

import pytest
from fastapi.testclient import TestClient

import api.routes_signups as routes_signups
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2027, 3, 1))
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _leader_and_member(client):
    made = client.post("/api/groups", json={"name": "CLB Lịch"}).json()
    leader = made["token"]
    code = client.get("/api/group", headers=_auth(leader)).json()["invite_code"]
    asked = client.post("/api/groups/requests", json={"code": code, "display_name": "Lan"})
    assert asked.status_code == 202, asked.text
    request_id = client.get("/api/group/requests", headers=_auth(leader)).json()[0]["id"]
    done = client.post(f"/api/group/requests/{request_id}/approve", headers=_auth(leader))
    assert done.status_code == 200, done.text
    with db_cursor() as cur:
        cur.execute("SELECT group_id FROM access_tokens WHERE token = ?", (leader,))
        gid = cur.fetchone()["group_id"]
        cur.execute("SELECT token FROM access_tokens WHERE group_id = ? AND role = 'member'", (gid,))
        member = cur.fetchone()["token"]
    return leader, member


def _sheet(client, token, day="2027-03-05", **extra):
    return client.post(
        "/api/signups",
        headers=_auth(token),
        json={"title": "Cầu tối", "date": day, "time": "19:00", "venue": "Sân A", "slots": 4, **extra},
    )


def test_a_member_phone_reads_the_sheet_and_adds_names_but_does_not_run_it():
    with TestClient(app) as client:
        leader, member = _leader_and_member(client)
        sheet = _sheet(client, leader).json()
        sid = sheet["id"]
        client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "Khách", "device_key": "k" * 20})

        listed = client.get("/api/signups", headers=_auth(member)).json()
        assert [s["id"] for s in listed] == [sid] and listed[0]["is_owner"] is False
        assert listed[0]["can_manage"] is False
        added = client.post(f"/api/signups/{sid}/entries", headers=_auth(member), json={"name": "Bạn của Lan"})
        assert added.status_code == 201, added.text
        entry = added.json()["going"][0]["id"]

        refused = [
            client.patch(f"/api/signups/{sid}", headers=_auth(member), json={"status": "closed"}),
            client.patch(f"/api/signups/{sid}", headers=_auth(member), json={"slots": 40}),
            client.delete(f"/api/signups/{sid}/entries/{entry}", headers=_auth(member)),
            client.post(f"/api/signups/{sid}/next", headers=_auth(member)),
            client.delete(f"/api/signups/{sid}", headers=_auth(member)),
        ]
        assert [r.status_code for r in refused] == [403] * 5
        assert "Trưởng nhóm" in refused[-1].json()["detail"]
        now = client.get("/api/signups", headers=_auth(leader)).json()[0]
        assert now["status"] == "open" and now["slots"] == 4 and len(now["going"]) == 2
        assert client.delete(f"/api/signups/{sid}", headers=_auth(leader)).status_code == 200


def test_the_phone_that_opened_a_sheet_runs_it_and_so_do_the_hosts():
    with TestClient(app) as client:
        leader, member = _leader_and_member(client)
        mine = _sheet(client, member, repeat_weekly=True)
        assert mine.status_code == 201 and mine.json()["can_manage"] is True and mine.json()["is_owner"] is False
        sid = mine.json()["id"]
        assert client.patch(f"/api/signups/{sid}", headers=_auth(member), json={"slots": 6}).status_code == 200
        nxt = client.post(f"/api/signups/{sid}/next", headers=_auth(member))
        assert nxt.status_code == 201 and nxt.json()["can_manage"] is True  # next week's too
        assert client.patch(f"/api/signups/{sid}", headers=_auth(leader), json={"status": "closed"}).status_code == 200
        assert client.delete(f"/api/signups/{sid}", headers=_auth(member)).status_code == 200


def test_no_names_once_the_evening_is_over_and_old_sheets_close_themselves(monkeypatch):
    with TestClient(app) as client:
        leader, _ = _leader_and_member(client)
        sheet = _sheet(client, leader).json()
        link = f"/api/public/signups/{sheet['token']}"
        body = {"name": "Tú", "device_key": "t" * 20}
        monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2027, 3, 5))  # the day itself
        assert client.post(f"{link}/entries", json=body).status_code == 201

        monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2027, 3, 6))
        page = client.get(link).json()
        assert page["status"] == "closed" and page["past"] is True and len(page["going"]) == 1
        late = client.post(f"{link}/entries", json={"name": "Muộn", "device_key": "m" * 20})
        assert late.status_code == 409 and "đã qua" in late.json()["detail"]
        # The host still sees it for a week: the evening may not have been created yet.
        assert client.get("/api/signups", headers=_auth(leader)).json()[0]["status"] == "open"

        monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2027, 3, 13))
        assert client.get("/api/signups", headers=_auth(leader)).json() == []


def test_an_old_sheet_with_deposits_stays_until_the_money_is_settled(monkeypatch):
    with TestClient(app) as client:
        leader, _ = _leader_and_member(client)
        sheet = _sheet(client, leader).json()
        client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "Tú", "device_key": "t" * 20})
        with db_cursor() as cur:
            cur.execute("UPDATE signup_entries SET paid_amount = 50000 WHERE signup_id = ?", (sheet["id"],))
        monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2027, 4, 20))
        kept = client.get("/api/signups", headers=_auth(leader)).json()
        assert [s["id"] for s in kept] == [sheet["id"]] and kept[0]["status"] == "open"
