"""Ai đi (K2, 18/12/2026): people added after the costs were written join the "chia đều" costs
that covered everybody, only when the sheet asks (join_full_splits)."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-people-join-")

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


def _setup(client):
    token = client.post("/api/groups", json={"name": "CLB Ai Đi"}).json()["token"]
    ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng", "Em")]
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Tối thứ 6", "played_at": "2026-12-18", "participant_ids": ids[:3]},
    ).json()["session"]["id"]

    def add(title, people, split="equal_split"):
        body = {"category": "court", "title": title, "payer_id": ids[0], "split_type": split, "total_amount": 300000, "participant_ids": people}
        res = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json=body)
        assert res.status_code in (200, 201), res.text

    add("Tiền sân", ids[:3])
    add("Nước riêng", ids[:2])
    return token, ids, sid


def _update(client, token, sid, people, join):
    cur = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
    res = client.put(
        f"/api/sessions/{sid}",
        headers=_auth(token),
        json={"participant_ids": people, "join_full_splits": join, "base_updated_at": cur["session"]["updated_at"]},
    )
    assert res.status_code == 200, res.text
    return {e["title"]: sorted(e["participant_ids"]) for e in res.json()["expenses"]}


def test_added_person_joins_costs_that_covered_everyone():
    with TestClient(app) as client:
        token, ids, sid = _setup(client)
        got = _update(client, token, sid, ids[:4], True)
        assert got["Tiền sân"] == sorted(ids[:4])
        assert got["Nước riêng"] == sorted(ids[:2])  # did not cover everybody: unchanged


def test_without_the_flag_nothing_changes():
    with TestClient(app) as client:
        token, ids, sid = _setup(client)
        got = _update(client, token, sid, ids[:4], False)
        assert got["Tiền sân"] == sorted(ids[:3])


def test_swap_one_person_for_another():
    with TestClient(app) as client:
        token, ids, sid = _setup(client)
        got = _update(client, token, sid, [ids[0], ids[1], ids[4]], True)
        assert got["Tiền sân"] == sorted([ids[0], ids[1], ids[4]])
        assert got["Nước riêng"] == sorted(ids[:2])
