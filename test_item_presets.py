"""Đợt 8.2 Món riêng từng người: saved prices, and per-person items keep the session total."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-items-")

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


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def test_host_keeps_the_price_list_everyone_reads_it():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Món"}).json()["token"]
        assert client.get("/api/item-presets", headers=_auth(owner)).json()["items"] == []
        saved = client.put(
            "/api/item-presets",
            headers=_auth(owner),
            json={"items": [
                {"name": "Nước suối", "amount": 10000},
                {"name": "Revive", "amount": 15000},
                {"name": "  revive ", "amount": 17000},  # same name: the last one wins
                {"name": "Thuê vợt", "amount": 30000},
                {"name": "Đĩa trái cây", "amount": 60000, "pricing_mode": "split_total"},
            ]},
        ).json()["items"]
        assert [(p["name"], p["amount"]) for p in saved] == [("Nước suối", 10000), ("revive", 17000), ("Thuê vợt", 30000), ("Đĩa trái cây", 60000)]
        assert saved[-1]["pricing_mode"] == "split_total"

        invite = client.get("/api/group", headers=_auth(owner)).json()["invite_code"]
        member = _member_token(client, owner, invite, "Bạn chơi")
        assert len(client.get("/api/item-presets", headers=_auth(member)).json()["items"]) == 4
        assert client.put("/api/item-presets", headers=_auth(member), json={"items": []}).status_code == 403
        too_many = [{"name": f"Món {i}", "amount": 1000} for i in range(21)]
        assert client.put("/api/item-presets", headers=_auth(owner), json={"items": too_many}).status_code == 422

        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get("/api/item-presets", headers=_auth(other)).json()["items"] == []


def test_saved_items_keep_their_kind():
    """17/12/2026: a snack saved from "Bánh ngọt" is not offered among drinks; the same name may be
    both; items saved before kinds existed ('') keep showing everywhere."""
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Loại Món"}).json()["token"]
        saved = client.put(
            "/api/item-presets",
            headers=_auth(owner),
            json={"items": [
                {"name": "Bánh flan", "amount": 12000, "kind": "snack"},
                {"name": "Revive", "amount": 15000, "kind": "drink"},
                {"name": "Trà sữa", "amount": 30000, "kind": "drink"},
                {"name": "Trà sữa", "amount": 25000, "kind": "snack"},  # a different kind: both stay
                {"name": "trà sữa", "amount": 32000, "kind": "drink"},  # same kind: the last wins
                {"name": "Nước suối", "amount": 10000},
            ]},
        ).json()["items"]
        assert [(p["name"], p["kind"], p["amount"]) for p in saved] == [
            ("Bánh flan", "snack", 12000),
            ("Revive", "drink", 15000),
            ("trà sữa", "drink", 32000),
            ("Trà sữa", "snack", 25000),
            ("Nước suối", "", 10000),
        ]
        bad = client.put("/api/item-presets", headers=_auth(owner), json={"items": [{"name": "X", "amount": 1, "kind": "<b>"}]})
        assert bad.status_code == 422


def test_per_person_items_add_up_to_the_session_total():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Món Riêng"}).json()["token"]
        ids = {n: client.post("/api/members", headers=_auth(owner), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng")}
        people = list(ids.values())
        sid = client.post(
            "/api/sessions", headers=_auth(owner), json={"title": "Cầu tối", "played_at": "2026-12-11", "participant_ids": people}
        ).json()["session"]["id"]
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(owner),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 200000, "participant_ids": people},
        )
        res = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(owner),
            json={
                "category": "drink",
                "title": "Nước",
                "split_type": "itemized",
                "payer_id": ids["An"],
                "items": [
                    {"item_name": "Nước suối", "amount": 10000, "pricing_mode": "per_person", "participant_ids": [ids["An"], ids["Bình"]]},
                    {"item_name": "Revive", "amount": 17000, "pricing_mode": "per_person", "participant_ids": [ids["Chi"]]},
                    {"item_name": "Thuê vợt", "amount": 30000, "pricing_mode": "per_person", "participant_ids": [ids["Dũng"]]},
                ],
            },
        )
        assert res.status_code == 201, res.text
        full = client.get(f"/api/sessions/{sid}", headers=_auth(owner)).json()
        share = {m["name"]: m["consumed"] for m in full["summary"]["member_summaries"]}
        assert share == {"An": 60000, "Bình": 60000, "Chi": 67000, "Dũng": 80000}
        assert sum(share.values()) == full["summary"]["total_spent"] == 200000 + 20000 + 17000 + 30000
