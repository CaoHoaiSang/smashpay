"""Buổi chơi theo 3 bước (H1–H3): "Chốt" an evening's costs, and the history rows' paid ring."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-session-close-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client):
    token = client.post("/api/groups", json={"name": "CLB Chốt Tiền"}).json()["token"]
    ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("Hoàng", "Lan", "Minh", "Tú")]
    return token, ids


def _session(client, token, people):
    res = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Cầu tối thứ 6", "played_at": "2026-12-18", "participant_ids": people},
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["session"]


def _court(client, token, sid, payer, people, amount=400000):
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={
            "category": "court",
            "title": "Tiền sân",
            "payer_id": payer,
            "split_type": "equal_split",
            "total_amount": amount,
            "participant_ids": people,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()


def test_close_needs_costs_then_closes_and_reopens():
    with TestClient(app) as client:
        token, ids = _group(client)
        sid = _session(client, token, ids)["id"]
        empty = client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True})
        assert empty.status_code == 400

        _court(client, token, sid, ids[0], ids)
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert full["session"]["closed_at"] is None
        total = full["summary"]["total_spent"]

        closed = client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True})
        assert closed.status_code == 200, closed.text
        body = closed.json()
        assert body["session"]["closed_at"]
        # Chốt changes no money.
        assert body["summary"]["total_spent"] == total
        assert len(body["settlements"]) == len(full["settlements"])

        # Pressing it twice keeps the first time.
        again = client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True}).json()
        assert again["session"]["closed_at"] == body["session"]["closed_at"]

        reopened = client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": False}).json()
        assert reopened["session"]["closed_at"] == ""  # opened again (NULL = never closed)


def test_close_refuses_a_stale_page():
    with TestClient(app) as client:
        token, ids = _group(client)
        sid = _session(client, token, ids)["id"]
        first = _court(client, token, sid, ids[0], ids)
        stale = first["session"]["updated_at"]
        _court(client, token, sid, ids[1], ids, amount=60000)
        res = client.post(
            f"/api/sessions/{sid}/close",
            headers=_auth(token),
            json={"closed": True, "base_updated_at": "2000-01-01 00:00:00" if not stale else stale},
        )
        assert res.status_code == 409


def test_close_is_group_scoped():
    with TestClient(app) as client:
        token, ids = _group(client)
        sid = _session(client, token, ids)["id"]
        _court(client, token, sid, ids[0], ids)
        other = client.post("/api/groups", json={"name": "Nhóm khác"}).json()["token"]
        res = client.post(f"/api/sessions/{sid}/close", headers=_auth(other), json={"closed": True})
        assert res.status_code == 404


def test_history_rows_count_people_who_paid():
    with TestClient(app) as client:
        token, ids = _group(client)
        sid = _session(client, token, ids)["id"]
        full = _court(client, token, sid, ids[0], ids)
        rows = client.get("/api/sessions", headers=_auth(token)).json()
        row = next(r for r in rows if r["id"] == sid)
        assert row["debtors"] == 3 and row["paid_debtors"] == 0
        assert "closed_at" in row

        first = full["settlements"][0]
        assert client.patch(f"/api/settlements/{first['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        row = next(r for r in client.get("/api/sessions", headers=_auth(token)).json() if r["id"] == sid)
        assert row["debtors"] == 3 and row["paid_debtors"] == 1
