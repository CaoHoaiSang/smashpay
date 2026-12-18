"""Shuttle stock (kho cầu): buy tubes, use a few per session, pay back the buyer."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-shuttles-")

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


def _group(client, names=("Hoàng", "Lan", "Minh", "Tú")):
    token = client.post("/api/groups", json={"name": "CLB Kho Cầu"}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _session(client, token, people, title="Cầu thứ 6", template=None):
    body = {"title": title, "played_at": "2026-12-11", "participant_ids": people}
    if template:
        body["template_session_id"] = template
    res = client.post("/api/sessions", headers=_auth(token), json=body)
    assert res.status_code in (200, 201), res.text
    return res.json()["session"]["id"]


def _use(client, token, sid, count):
    return client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json={"count": count})


def test_buy_use_pay_back_and_undo():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        empty = client.get("/api/shuttles", headers=_auth(token)).json()
        assert empty["stock"] == 0 and empty["batches"] == [] and empty["low"] is False

        assert client.post("/api/shuttles/batches", headers=_auth(token), json={"tubes": 1, "price_per_tube": 240000, "payer_id": 999999}).status_code == 400
        assert client.post("/api/shuttles/batches", headers=_auth(token), json={"tubes": 1, "price_per_tube": 240000, "payer_id": ids["Lan"], "bought_on": "2999-01-01"}).status_code == 400
        first = client.post(
            "/api/shuttles/batches",
            headers=_auth(token),
            json={"tubes": 1, "price_per_tube": 240000, "payer_id": ids["Lan"], "brand": "Hải Yến S70", "bought_on": "2026-12-01"},
        )
        assert first.status_code == 201, first.text
        client.post(
            "/api/shuttles/batches",
            headers=_auth(token),
            json={"tubes": 2, "price_per_tube": 300000, "payer_id": ids["Minh"], "brand": "Thành Công", "bought_on": "2026-12-05"},
        )
        card = client.get("/api/shuttles", headers=_auth(token)).json()
        assert card["stock"] == 36 and [b["brand"] for b in card["batches"]] == ["Thành Công", "Hải Yến S70"]

        sid = _session(client, token, people)
        state = client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()
        assert state["available"] == 36 and state["applied"] is None and state["participants"] == 4

        # 15 shuttles: the 12 of Lan's older tube, then 3 of Minh's.
        res = _use(client, token, sid, 15)
        assert res.status_code == 200, res.text
        body = res.json()
        applied = body["shuttles"]["applied"]
        assert applied["count"] == 15 and applied["amount"] == 240000 + 75000
        expenses = {e["title"]: e for e in body["session"]["expenses"]}
        assert expenses["Cầu trong kho · 12 quả (Hải Yến S70)"]["total_amount"] == 240000
        assert expenses["Cầu trong kho · 3 quả (Thành Công)"]["total_amount"] == 75000
        transfers = {(s["from_name"], s["to_name"]): s["amount"] for s in body["session"]["settlements"]}
        # Each owes 315000 / 4 = 78750; Lan is owed 240000 and Minh 75000.
        assert sum(a for (frm, to), a in transfers.items() if to == "Lan") == 240000 - 78750
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 21

        # Changing the figure replaces it rather than adding.
        again = _use(client, token, sid, 6).json()
        assert again["shuttles"]["applied"]["count"] == 6
        assert [e["title"] for e in again["session"]["expenses"]] == ["Cầu trong kho · 6 quả (Hải Yến S70)"]
        assert again["session"]["expenses"][0]["total_amount"] == 120000
        assert _use(client, token, sid, 40).status_code == 400

        # A session made from this one as a template does not copy the stock expense.
        copy = _session(client, token, people, "Cầu thứ 3", template=sid)
        copied = client.get(f"/api/sessions/{copy}", headers=_auth(token)).json()
        assert copied["expenses"] == []
        # The next session continues Lan's tube: shuttles 7..12, then Minh's.
        nxt = _use(client, token, copy, 8).json()["shuttles"]["applied"]
        assert [(l["count"], l["amount"]) for l in nxt["lines"]] == [(6, 120000), (2, 50000)]

        # Deleting the stock expense by hand puts the shuttles back.
        exp_id = again["session"]["expenses"][0]["id"]
        client.delete(f"/api/expenses/{exp_id}", headers=_auth(token))
        assert client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()["applied"] is None
        card = client.get("/api/shuttles", headers=_auth(token)).json()
        assert card["stock"] == 36 - 8 and card["recent"][0]["count"] == 8

        # A used batch cannot be deleted once someone has paid, but can be marked used up.
        lan_batch = next(b for b in card["batches"] if b["brand"] == "Hải Yến S70")
        using = client.get(f"/api/sessions/{copy}", headers=_auth(token)).json()
        assert client.patch(
            f"/api/settlements/{using['settlements'][0]['id']}",
            headers=_auth(token),
            json={"is_paid": True},
        ).status_code == 200
        assert client.delete(f"/api/shuttles/batches/{lan_batch['id']}", headers=_auth(token)).status_code == 409
        closed = client.post(f"/api/shuttles/batches/{lan_batch['id']}/close", headers=_auth(token), json={"closed": True}).json()
        assert closed["stock"] == 22  # Minh's 24 minus the 2 used
        # Undo: count 0 removes the session's stock expenses.
        undone = _use(client, token, copy, 0).json()
        assert undone["shuttles"]["applied"] is None and undone["session"]["expenses"] == []
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 24

        # Another group cannot see or use this stock.
        other, _ = _group(client, ("Xuân",))
        assert client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(other)).status_code == 404
        assert client.get("/api/shuttles", headers=_auth(other)).json()["stock"] == 0
        assert client.post(f"/api/shuttles/batches/{lan_batch['id']}/close", headers=_auth(other), json={"closed": False}).status_code == 404


def test_deleting_the_session_returns_its_shuttles():
    with TestClient(app) as client:
        token, ids = _group(client, ("An", "Bình"))
        client.post("/api/shuttles/batches", headers=_auth(token), json={"tubes": 1, "price_per_tube": 265000, "payer_id": ids["An"]})
        sid = _session(client, token, list(ids.values()))
        used = _use(client, token, sid, 5).json()
        assert used["shuttles"]["applied"]["amount"] == 110417  # 5 × 265000 / 12, rounded
        assert client.get("/api/shuttles", headers=_auth(token)).json()["stock"] == 7
        client.delete(f"/api/sessions/{sid}", headers=_auth(token))
        card = client.get("/api/shuttles", headers=_auth(token)).json()
        assert card["stock"] == 12 and card["recent"] == []
        assert client.put("/api/sessions/999999/shuttles", headers=_auth(token), json={"count": 1}).status_code == 404
