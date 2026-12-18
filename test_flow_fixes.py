"""Fixes found by walking every flow end to end (18/12/2026)."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-flow-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app

DEV_A = "f" * 24


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _evening(client, name="CLB Quy Trình"):
    created = client.post("/api/groups", json={"name": name}).json()
    token = created["token"]
    ids = {}
    for n in ("Lan", "Minh", "Hà", "Tuấn"):
        body = {"name": n}
        if n == "Lan":
            body.update({"bank_id": "VCB", "account_no": "0011001234567", "account_name": "NGUYEN THI LAN"})
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    people = list(ids.values())
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": "Cầu tối T5", "played_at": "2026-12-10", "participant_ids": people}
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Lan"], "total_amount": 400_000, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    return created, ids, sid, link


def test_pay_page_counts_only_people_who_had_to_transfer():
    with TestClient(app) as client:
        created, ids, sid, link = _evening(client)
        page = client.get(f"/api/public/pay/{link}").json()
        # Lan fronted the money: she is not "đã trả" before anyone has sent anything.
        assert (page["payers"], page["paid"]) == (3, 0)
        assert (page["people"], page["done"]) == (4, 1)  # kept for pages opened before
        claim = client.post(f"/api/public/pay/{link}/claims", json={"from_member_id": ids["Minh"], "to_member_id": ids["Lan"], "device_key": DEV_A})
        cid = claim.json()["me"]["pays"][0]["claim"]["id"]
        assert client.post(f"/api/settlement-claims/{cid}/confirm", headers=_auth(created["token"])).status_code == 200
        page = client.get(f"/api/public/pay/{link}").json()
        assert (page["payers"], page["paid"]) == (3, 1)


def test_confirming_a_report_refuses_when_the_amount_grew_since():
    with TestClient(app) as client:
        created, ids, sid, link = _evening(client)
        token = created["token"]
        claim = client.post(f"/api/public/pay/{link}/claims", json={"from_member_id": ids["Minh"], "to_member_id": ids["Lan"], "device_key": DEV_A})
        assert claim.status_code == 201, claim.text
        cid = claim.json()["me"]["pays"][0]["claim"]["id"]
        # Drinks added after Minh said he had sent his 100.000đ: his share is now bigger.
        everyone = list(ids.values())
        res = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "drink", "title": "Nước", "split_type": "equal_split", "payer_id": ids["Lan"], "total_amount": 40_000, "participant_ids": everyone},
        )
        assert res.status_code == 201, res.text
        refused = client.post(f"/api/settlement-claims/{cid}/confirm", headers=_auth(token))
        assert refused.status_code == 409
        assert "100.000" in refused.json()["detail"] and "110.000" in refused.json()["detail"]
        minh = next(s for s in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"] if s["from_member_id"] == ids["Minh"])
        assert not minh["is_paid"]
        # "Chưa thấy" still works, and so does marking it by hand.
        assert client.post(f"/api/settlement-claims/{cid}/dismiss", headers=_auth(token)).status_code == 200


def test_sign_up_courts_become_the_evening_courts():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Sân"}).json()["token"]
        client.post("/api/members", headers=_auth(token), json={"name": "Hoàng"})
        sheet = client.post(
            "/api/signups",
            headers=_auth(token),
            json={"title": "Cầu tối thứ 6", "date": "2026-12-18", "time": "19:00", "venue": "Sân Q10", "slots": 12, "courts": 3},
        )
        assert sheet.status_code == 201, sheet.text
        sheet = sheet.json()
        client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "Hoàng"})
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token))
        assert made.status_code == 200, made.text
        assert made.json()["session"]["session"]["price_plan"] == {"courts": 3}

        # No courts on the sheet: the evening keeps the group's prices.
        plain = client.post(
            "/api/signups", headers=_auth(token), json={"title": "Cầu tối CN", "date": "2026-12-20", "time": "19:00", "slots": 12}
        ).json()
        client.post(f"/api/public/signups/{plain['token']}/entries", json={"name": "Hoàng"})
        made = client.post(f"/api/signups/{plain['id']}/session", headers=_auth(token)).json()
        assert made["session"]["session"]["price_plan"] == {}


def test_only_the_leader_sees_the_sepay_key(monkeypatch):
    import api.routes_autopay as routes

    monkeypatch.setattr(routes, "feature_on", lambda name: name == "autopay")
    from test_leader import _promote

    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB SePay"}).json()
        leader = created["token"]
        tu = client.post(
            "/api/members", headers=_auth(leader), json={"name": "Tú", "bank_id": "VCB", "account_no": "0011223344", "account_name": "TRAN TU"}
        ).json()["id"]
        res = client.post("/api/autopay/hooks", headers=_auth(leader), json={"member_id": tu})
        assert res.status_code == 200, res.text
        mine = res.json()
        assert mine["can_manage"] is True and mine["hooks"][0]["api_key"]

        group = client.get("/api/group", headers=_auth(leader)).json()
        pho, _ = _promote(client, leader, group["invite_code"], "Máy Phó")
        seen = client.get("/api/autopay", headers=_auth(pho)).json()
        assert seen["can_manage"] is False
        assert "api_key" not in seen["hooks"][0] and "webhook_url" not in seen["hooks"][0]
        assert seen["hooks"][0]["name"] == "Tú"
