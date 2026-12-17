"""Shuttles already used before a tube purchase was recorded."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-shuttle-used-before-")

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


def _group(client, names=("Hoàng", "Lan", "Minh", "Tú")):
    token = client.post("/api/groups", json={"name": "CLB Ống dở"}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _session(client, token, people, title="Cầu thứ 6"):
    res = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": title, "played_at": "2026-12-11", "participant_ids": people},
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["session"]["id"]


def _buy(client, token, **extra):
    body = {"tubes": 1, "per_tube": 12, "price_per_tube": 240000, "bought_on": "2026-12-01"}
    body.update(extra)
    return client.post("/api/shuttles/batches", headers=_auth(token), json=body)


def _shuttle_expenses(session):
    return [e for e in session["expenses"] if e["category"] == "shuttle"]


def test_used_before_without_session_leaves_stock_uncharged():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        sid = _session(client, token, people)
        res = _buy(client, token, payer_id=ids["Lan"], brand="Hải Yến", used_before=3)
        assert res.status_code == 201, res.text
        card = res.json()
        assert "session" not in card
        assert card["stock"] == 9
        batch = card["batches"][0]
        assert batch["spent_before"] == 3 and batch["used"] == 3 and "used_before" not in batch
        assert client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["expenses"] == []
        assert card["used_total"] == 0 and card["recent"] == []

        # A session id with nothing already used is ignored.
        ignored = _buy(client, token, payer_id=ids["Lan"], used_before=0, used_session_id=999999)
        assert ignored.status_code == 201, ignored.text
        assert "session" not in ignored.json()
        assert ignored.json()["stock"] == 21


def test_used_before_larger_than_the_tubes_is_rejected():
    with TestClient(app) as client:
        token, ids = _group(client)
        res = _buy(client, token, payer_id=ids["Lan"], used_before=13)
        assert res.status_code == 400
        assert res.json()["detail"] == "Số quả đã dùng nhiều hơn số quả vừa ghi."
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 0


def test_used_before_charged_to_a_session():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        sid = _session(client, token, people)
        res = _buy(client, token, payer_id=ids["Lan"], brand="Hải Yến", used_before=3, used_session_id=sid)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["stock"] == 9
        assert body["batches"][0]["spent_before"] == 0
        expenses = _shuttle_expenses(body["session"])
        assert len(expenses) == 1
        exp = expenses[0]
        assert exp["total_amount"] == 60000
        assert exp["payer_id"] == ids["Lan"]
        assert exp["split_type"] == "equal_split"
        assert set(exp["participant_ids"]) == set(people)
        assert "3 quả" in exp["title"]
        state = client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()
        assert state["applied"]["count"] == 3 and state["applied"]["amount"] == 60000


def test_keeps_another_payers_usage_and_combines_the_same_payer():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        sid = _session(client, token, people)
        assert _buy(client, token, payer_id=ids["Minh"], brand="Thành Công").status_code == 201
        used = client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json={"count": 4})
        assert used.status_code == 200, used.text
        old = _shuttle_expenses(used.json()["session"])
        assert len(old) == 1
        old_amount = old[0]["total_amount"]

        added = _buy(client, token, payer_id=ids["Lan"], brand="Hải Yến", used_before=2, used_session_id=sid)
        assert added.status_code == 201, added.text
        expenses = _shuttle_expenses(added.json()["session"])
        assert len(expenses) == 2
        kept = next(e for e in expenses if e["payer_id"] == ids["Minh"])
        fresh = next(e for e in expenses if e["payer_id"] == ids["Lan"])
        assert kept["total_amount"] == old_amount
        assert fresh["total_amount"] == 40000
        state = client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()
        assert state["applied"]["count"] == 6
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == (12 - 4) + (12 - 2)


def test_same_payer_combines_the_count_in_one_expense():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        sid = _session(client, token, people)
        assert _buy(client, token, payer_id=ids["Lan"], brand="Hải Yến").status_code == 201
        used = client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json={"count": 4})
        assert used.status_code == 200, used.text
        merged = _buy(client, token, payer_id=ids["Lan"], brand="Hải Yến", used_before=2, used_session_id=sid)
        assert merged.status_code == 201, merged.text
        one = _shuttle_expenses(merged.json()["session"])
        assert len(one) == 1
        assert one[0]["payer_id"] == ids["Lan"]
        assert one[0]["total_amount"] == used.json()["session"]["expenses"][0]["total_amount"] + 40000
        assert "6 quả" in one[0]["title"]
        assert client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()["applied"]["count"] == 6


def test_other_group_and_locked_session():
    with TestClient(app) as client:
        token, ids = _group(client)
        other, other_ids = _group(client, ("Xuân",))
        other_sid = _session(client, other, list(other_ids.values()))
        foreign = _buy(client, token, payer_id=ids["Lan"], used_before=3, used_session_id=other_sid)
        assert foreign.status_code == 404
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 0

        sid = _session(client, token, list(ids.values()))
        with db_cursor() as cur:
            cur.execute(
                "UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?",
                ("2026-01-01", "2026-01-01", sid),
            )
        locked = _buy(client, token, payer_id=ids["Lan"], used_before=3, used_session_id=sid)
        assert locked.status_code == 423
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 0


def test_clearing_or_deleting_the_session_returns_the_shuttles():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        sid = _session(client, token, people)
        charged = _buy(client, token, payer_id=ids["Lan"], used_before=3, used_session_id=sid)
        assert charged.status_code == 201, charged.text
        assert charged.json()["stock"] == 9
        cleared = client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json={"count": 0})
        assert cleared.status_code == 200, cleared.text
        assert cleared.json()["shuttles"]["applied"] is None
        assert cleared.json()["session"]["expenses"] == []
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 12

        other = _session(client, token, people, "Cầu thứ 3")
        again = _buy(client, token, payer_id=ids["Lan"], used_before=3, used_session_id=other)
        assert again.status_code == 201, again.text
        # The first tube is full again (12) and this one still has 3 out, so stock is 21 before delete.
        assert again.json()["stock"] == 21
        assert client.delete(f"/api/sessions/{other}", headers=_auth(token)).status_code in (200, 204)
        card = client.get("/api/shuttles", headers=_auth(token)).json()
        assert card["stock"] == 24
