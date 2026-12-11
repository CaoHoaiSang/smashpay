"""Integration tests for the fixed drop-in price (giá khách vãng lai) of a session."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-guest-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _setup(client):
    token = client.post("/api/groups", json={"name": "CLB Vãng Lai"}).json()["token"]
    ids = {}
    for name, regular in (("An", True), ("Bình", True), ("Khách Tú", False)):
        res = client.post("/api/members", headers=_auth(token), json={"name": name, "is_regular": regular})
        assert res.status_code == 201
        ids[name] = res.json()["id"]
    return token, ids


def _rows(full):
    return {row["name"]: row for row in full["summary"]["member_summaries"]}


def _add_court_and_shuttle(client, token, session_id, ids):
    everyone = list(ids.values())
    for category, title, amount in (("court", "Tiền sân", 240000), ("shuttle", "Cầu", 60000)):
        res = client.post(
            f"/api/sessions/{session_id}/expenses",
            headers=_auth(token),
            json={
                "category": category,
                "title": title,
                "split_type": "equal_split",
                "payer_id": ids["An"],
                "total_amount": amount,
                "participant_ids": everyone,
            },
        )
        assert res.status_code == 201
    return client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json()


def test_guest_pays_the_fixed_price_and_regulars_split_the_rest():
    with TestClient(app) as client:
        token, ids = _setup(client)
        created = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Tối thứ 6", "played_at": "2026-12-11", "guest_fee": 120000, "participant_ids": list(ids.values())},
        )
        assert created.status_code == 201
        assert created.json()["session"]["guest_fee"] == 120000
        full = _add_court_and_shuttle(client, token, created.json()["session"]["id"], ids)
        rows = _rows(full)
        assert rows["Khách Tú"]["consumed"] == 120000
        assert rows["Khách Tú"]["is_guest"] is True
        assert rows["An"]["consumed"] == 90000
        assert rows["Bình"]["consumed"] == 90000
        assert full["summary"]["guest_fee"]["applied"] is True
        assert full["summary"]["guest_fee"]["per_guest"] == 120000
        # the payer gets back exactly what the others owe
        assert sum(t["amount"] for t in full["settlements"]) == 210000

        # the history list uses the same rule
        cards = client.get("/api/sessions", headers=_auth(token)).json()
        assert cards[0]["total_spent"] == 300000
        assert cards[0]["total_transfers"] == 2


def test_guest_label_is_frozen_per_session():
    with TestClient(app) as client:
        token, ids = _setup(client)
        session_id = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Buổi cũ", "played_at": "2026-12-10", "guest_fee": 120000, "participant_ids": list(ids.values())},
        ).json()["session"]["id"]
        _add_court_and_shuttle(client, token, session_id, ids)

        # Later the guest becomes a regular member: the old session must not change.
        assert client.put(
            f"/api/members/{ids['Khách Tú']}", headers=_auth(token), json={"name": "Khách Tú", "is_regular": True}
        ).status_code == 200
        rows = _rows(client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json())
        assert rows["Khách Tú"]["consumed"] == 120000

        # Editing the session keeps the people who were already in it as they were.
        full = client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json()
        updated = client.put(
            f"/api/sessions/{session_id}",
            headers=_auth(token),
            json={"title": "Buổi cũ (sửa)", "participant_ids": list(ids.values()), "base_updated_at": full["session"]["updated_at"]},
        )
        assert updated.status_code == 200
        assert _rows(updated.json())["Khách Tú"]["consumed"] == 120000

        # A new session uses the current label: no guests, so an even split.
        new_id = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Buổi mới", "played_at": "2026-12-12", "guest_fee": 120000, "participant_ids": list(ids.values())},
        ).json()["session"]["id"]
        rows = _rows(_add_court_and_shuttle(client, token, new_id, ids))
        assert {row["consumed"] for row in rows.values()} == {100000}


def test_guest_fee_can_be_changed_and_cleared():
    with TestClient(app) as client:
        token, ids = _setup(client)
        session_id = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Buổi", "played_at": "2026-12-11", "participant_ids": list(ids.values())},
        ).json()["session"]["id"]
        full = _add_court_and_shuttle(client, token, session_id, ids)
        assert {row["consumed"] for row in _rows(full).values()} == {100000}

        updated = client.put(
            f"/api/sessions/{session_id}",
            headers=_auth(token),
            json={"guest_fee": 60000, "base_updated_at": full["session"]["updated_at"]},
        ).json()
        assert _rows(updated)["Khách Tú"]["consumed"] == 60000
        assert _rows(updated)["An"]["consumed"] == 120000

        cleared = client.put(
            f"/api/sessions/{session_id}",
            headers=_auth(token),
            json={"guest_fee": 0, "base_updated_at": updated["session"]["updated_at"]},
        ).json()
        assert {row["consumed"] for row in _rows(cleared).values()} == {100000}


def test_guest_fee_validation_and_old_rows():
    with TestClient(app) as client:
        token, ids = _setup(client)
        bad = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "x", "played_at": "2026-12-11", "guest_fee": -1, "participant_ids": list(ids.values())},
        )
        assert bad.status_code == 422
        # Migration is idempotent and the columns exist.
        init_db()
        with db_cursor() as cur:
            cur.execute("PRAGMA table_info(sessions)")
            assert "guest_fee" in {row["name"] for row in cur.fetchall()}
            cur.execute("PRAGMA table_info(session_participants)")
            assert "is_guest" in {row["name"] for row in cur.fetchall()}
