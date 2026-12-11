"""Integration tests for the cross-session "still owed" list and bulk mark-paid."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-debts-")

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


def _group(client, name, people):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {}
    for person in people:
        body = {"name": person, "bank_id": "MB", "account_no": "0912345678"} if person == "Hoàng" else {"name": person}
        ids[person] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    return token, ids


def _session(client, token, ids, day, payer, amount):
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": f"Cầu {day}", "played_at": day, "participant_ids": list(ids.values())},
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={
            "category": "court",
            "title": "Tiền sân",
            "split_type": "equal_split",
            "payer_id": ids[payer],
            "total_amount": amount,
            "participant_ids": list(ids.values()),
        },
    )
    assert res.status_code == 201
    return sid, res.json()


def test_debts_add_up_across_sessions_and_bulk_mark_paid():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Nợ", ["Hoàng", "Lan", "Minh"])
        _session(client, token, ids, "2026-12-01", "Hoàng", 300000)
        _session(client, token, ids, "2026-12-05", "Hoàng", 150000)
        _, third = _session(client, token, ids, "2026-12-08", "Lan", 90000)

        debts = client.get("/api/debts", headers=_auth(token)).json()
        assert debts["sessions"] == 3
        pairs = {(p["from_name"], p["to_name"]): p for p in debts["pairs"]}
        minh_hoang = pairs[("Minh", "Hoàng")]
        assert minh_hoang["total"] == 150000
        assert [item["played_at"] for item in minh_hoang["items"]] == ["2026-12-01", "2026-12-05"]
        assert minh_hoang["to_bank_id"] == "MB" and minh_hoang["to_account_no"] == "0912345678"
        # Lan owes Hoàng in two sessions while Hoàng owes Lan in the third: shown as an offset hint.
        assert pairs[("Lan", "Hoàng")]["total"] == 150000
        assert pairs[("Hoàng", "Lan")]["total"] == 30000
        assert pairs[("Lan", "Hoàng")]["reverse_total"] == 30000
        assert debts["total_unpaid"] == sum(p["total"] for p in debts["pairs"])
        assert debts["pairs"][0]["total"] >= debts["pairs"][-1]["total"]

        # Minh pays Hoàng everything in one go.
        ids_to_pay = [item["settlement_id"] for item in minh_hoang["items"]]
        res = client.post("/api/settlements/mark-paid", headers=_auth(token), json={"settlement_ids": ids_to_pay + ids_to_pay})
        assert res.status_code == 200
        assert res.json() == {"updated": 2, "requested": 2}
        again = client.post("/api/settlements/mark-paid", headers=_auth(token), json={"settlement_ids": ids_to_pay})
        assert again.json()["updated"] == 0
        after = {(p["from_name"], p["to_name"]) for p in client.get("/api/debts", headers=_auth(token)).json()["pairs"]}
        assert ("Minh", "Hoàng") not in after

        # Paying the last debts of a session flips it to settled and drops it from the list.
        third_id = third["session"]["id"]
        rest = [s["id"] for s in third["settlements"] if not s["is_paid"]]
        client.post("/api/settlements/mark-paid", headers=_auth(token), json={"settlement_ids": rest})
        assert client.get(f"/api/sessions/{third_id}", headers=_auth(token)).json()["session"]["status"] == "settled"
        assert all(
            item["session_id"] != third_id
            for p in client.get("/api/debts", headers=_auth(token)).json()["pairs"]
            for item in p["items"]
        )


def test_debts_are_private_to_the_group():
    with TestClient(app) as client:
        token_a, ids_a = _group(client, "CLB A", ["Hoàng", "Lan"])
        token_b, _ = _group(client, "CLB B", ["Tú"])
        _, full = _session(client, token_a, ids_a, "2026-12-01", "Hoàng", 100000)
        foreign = [s["id"] for s in full["settlements"]]
        assert client.get("/api/debts", headers=_auth(token_b)).json()["pairs"] == []
        res = client.post("/api/settlements/mark-paid", headers=_auth(token_b), json={"settlement_ids": foreign})
        assert res.json()["updated"] == 0
        assert client.get("/api/debts", headers=_auth(token_a)).json()["total_unpaid"] == 50000
        assert client.get("/api/debts").status_code == 401
        assert client.post("/api/settlements/mark-paid", headers=_auth(token_a), json={"settlement_ids": []}).status_code == 422
