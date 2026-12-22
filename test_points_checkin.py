"""Tích cầu (19/12/2026): buổi đã trả đủ chỉ được tính khi có ít nhất 4 người tự điểm danh QR
bằng máy của mình; một máy điểm danh 2 tên trong tuần thì không tính máy đó."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-points-checkin-")

import pytest
from fastapi.testclient import TestClient

import api.routes_season as season_routes
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_POINTS_FROM", "2020-01-01")
    monkeypatch.setattr(season_routes, "feature_on", lambda name: name in ("shuttle_points", "khai_xuan_pro"))
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _checkin(cur, sid, mid, device, flag="", new_name=0):
    cur.execute(
        "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, '2026-06-15 20:00:00', ?, ?)",
        (sid, mid, device, new_name, flag),
    )


def test_a_paid_session_earns_a_shuttle_only_with_four_qr_checkins():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Điểm Danh"}).json()["token"]
        ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng", "Em")]
        day = "2026-06-15"
        created = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids},
        )
        assert created.status_code in (200, 201), created.text
        sid = created.json()["session"]["id"]
        expense = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids[0], "total_amount": 400000, "participant_ids": ids},
        )
        assert expense.status_code == 201, expense.text
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET status = 'settled' WHERE id = ?", (sid,))
        data = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert data["earned"] == 0 and data["recent"][0]["status"] == "need_checkins" and data["recent"][0]["devices"] == 0

        with db_cursor() as cur:
            _checkin(cur, sid, ids[0], "dev-a")
            _checkin(cur, sid, ids[1], "dev-b")
            _checkin(cur, sid, ids[2], "dev-c", flag="device")  # looks like someone checked in for them: not counted
            _checkin(cur, sid, ids[3], "dev-d", new_name=1)  # a name created at the door: not counted
        assert client.get("/api/shuttle-points", headers=_auth(token)).json()["recent"][0]["devices"] == 2

        with db_cursor() as cur:
            cur.execute("DELETE FROM session_checkins WHERE session_id = ?", (sid,))
            for i, mid in enumerate(ids[:4]):
                _checkin(cur, sid, mid, f"dev-{i}")
        data = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert data["earned"] == 1 and data["sessions"] == 1 and data["gift"] == 2
        assert data["recent"][0]["status"] == "counted" and data["recent"][0]["points"] == 1

        # One phone checking in a second name that week (here in another group) voids that phone.
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        oid = client.post("/api/members", headers=_auth(other), json={"name": "Giả"}).json()["id"]
        osid = client.post("/api/sessions", headers=_auth(other), json={"title": "Khác", "played_at": "2026-06-16", "participant_ids": [oid]}).json()["session"]["id"]
        with db_cursor() as cur:
            _checkin(cur, osid, oid, "dev-0")
        data = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert data["earned"] == 0 and data["recent"][0]["devices"] == 3
