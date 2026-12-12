"""Sổ quỹ link (/?quy=<token>): one link for the group, each phone sees only one member."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-fundlink-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from api.routes_fund_link import fund_transfer_note
from database import init_db
from main import app

PHONE_A = "a" * 24
PHONE_B = "b" * 24
PHONE_C = "c" * 24


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _setup(client):
    token = client.post("/api/groups", json={"name": "CLB Sổ Quỹ"}).json()["token"]
    ids = {}
    for name, acc in (("Tú", "0011223344"), ("Lan", ""), ("Minh", ""), ("Hoàng", "")):
        ids[name] = client.post(
            "/api/members", headers=_auth(token), json={"name": name, "bank_id": "VCB" if acc else "", "account_no": acc, "account_name": "TU"}
        ).json()["id"]
    client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Tú"], "monthly_amount": 200000})
    for name, amount in (("Lan", 300000), ("Minh", 50000)):
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": amount})
    client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Hoàng"], "kind": "withdraw", "amount": 40000})
    return token, ids


def test_each_phone_sees_only_the_one_name_it_picked():
    with TestClient(app) as client:
        token, ids = _setup(client)
        fund = client.post("/api/fund/share", headers=_auth(token), json={}).json()
        link = fund["share_token"]
        assert link and len(link) == 10
        # Asking again keeps the same link.
        assert client.post("/api/fund/share", headers=_auth(token), json={}).json()["share_token"] == link

        view = client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_A}).json()
        assert view["me"] is None and view["group_name"] == "CLB Sổ Quỹ"
        # Names only, alphabetical, no amounts anywhere in the list.
        assert [n["name"] for n in view["names"]] == ["Hoàng", "Lan", "Minh", "Tú"]
        assert all(set(n) == {"id", "name", "taken"} for n in view["names"])
        assert view["holder"]["account_no"] == "0011223344" and "member_id" not in view["holder"]
        assert view["summary"]["cash"] == 310000 and view["summary"]["people"] == 4

        # Phone A is Lan: it sees Lan's fund only.
        res = client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Lan"], "device_key": PHONE_A})
        assert res.status_code == 200, res.text
        me = res.json()["me"]
        assert (me["name"], me["balance"]) == ("Lan", 300000)
        assert [h["amount"] for h in me["history"]] == [300000]
        assert me["transfer_note"] == fund_transfer_note(ids["Lan"], "Lan") == f"QUY{ids['Lan']} LAN"

        # Phone A cannot switch to Hoàng, even if it asks.
        res = client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Hoàng"], "device_key": PHONE_A})
        assert res.status_code == 409
        # Phone B cannot open Lan: taken.
        view_b = client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_B}).json()
        assert next(n for n in view_b["names"] if n["name"] == "Lan")["taken"] is True
        assert client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Lan"], "device_key": PHONE_B}).status_code == 409
        # Without a device key, nobody's fund is shown.
        assert client.get(f"/api/public/fund/{link}").json()["me"] is None

        # Phone B is Hoàng (negative balance) and gets a suggested amount.
        hoang = client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Hoàng"], "device_key": PHONE_B}).json()["me"]
        assert hoang["balance"] == -40000 and hoang["status"] == "owing" and hoang["suggest"] >= 40000

        # The app sees who opened their fund; "Mở lại" frees both the name and the phone.
        fund = client.get("/api/fund", headers=_auth(token)).json()
        opened = {m["name"] for m in fund["members"] if m["viewed_at"]}
        assert opened == {"Lan", "Hoàng"}
        client.delete(f"/api/fund/viewers/{ids['Lan']}", headers=_auth(token))
        assert client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_A}).json()["me"] is None
        assert client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Minh"], "device_key": PHONE_A}).json()["me"]["name"] == "Minh"

        # A new link: the old one stops working and every phone picks again.
        new_link = client.post("/api/fund/share", headers=_auth(token), json={"reset": True}).json()["share_token"]
        assert new_link != link
        assert client.get(f"/api/public/fund/{link}").status_code == 404
        assert client.get(f"/api/public/fund/{new_link}", headers={"X-Device-Key": PHONE_B}).json()["me"] is None

        # Another group cannot free names of this group.
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        client.post(f"/api/public/fund/{new_link}/me", json={"member_id": ids["Tú"], "device_key": PHONE_C})
        client.delete(f"/api/fund/viewers/{ids['Tú']}", headers=_auth(other))
        assert client.get(f"/api/public/fund/{new_link}", headers={"X-Device-Key": PHONE_C}).json()["me"]["name"] == "Tú"
        assert client.get("/api/public/fund/NOTAREALID").status_code == 404


def test_paid_report_is_confirmed_by_the_holder():
    with TestClient(app) as client:
        token, ids = _setup(client)
        link = client.post("/api/fund/share", headers=_auth(token), json={}).json()["share_token"]
        # Before picking a name, a phone cannot report.
        assert client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_A, "amount": 200000}).status_code == 403
        client.post(f"/api/public/fund/{link}/me", json={"member_id": ids["Minh"], "device_key": PHONE_A})
        res = client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_A, "amount": 200000})
        assert res.status_code == 201, res.text
        assert [c["amount"] for c in res.json()["me"]["pending"]] == [200000]

        # A report can be taken back while pending.
        second = client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_A, "amount": 10000}).json()["me"]["pending"][0]
        assert client.post(f"/api/public/fund/{link}/me/paid/{second['id']}/cancel", json={"device_key": PHONE_A}).status_code == 200

        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert [(c["name"], c["amount"]) for c in fund["claims"]] == [("Minh", 200000)]
        claim_id = fund["claims"][0]["id"]
        # The holder saw 150k arrive, not 200k: the deposit is what arrived.
        fund = client.post(f"/api/fund/claims/{claim_id}/confirm", headers=_auth(token), json={"amount": 150000}).json()
        assert fund["claims"] == []
        assert next(m for m in fund["members"] if m["name"] == "Minh")["balance"] == 200000
        assert fund["cash"] == sum(m["balance"] for m in fund["members"])
        assert client.post(f"/api/fund/claims/{claim_id}/confirm", headers=_auth(token), json={}).status_code == 409

        me = client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_A}).json()["me"]
        assert me["pending"] == [] and me["confirmed"][0]["amount"] == 150000

        # Dismissed reports leave the balance alone; at most 3 pending at a time.
        for _ in range(3):
            assert client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_A, "amount": 50000}).status_code == 201
        assert client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_A, "amount": 50000}).status_code == 409
        pending = client.get("/api/fund", headers=_auth(token)).json()["claims"]
        fund = client.post(f"/api/fund/claims/{pending[0]['id']}/dismiss", headers=_auth(token)).json()
        assert len(fund["claims"]) == 2
        assert next(m for m in fund["members"] if m["name"] == "Minh")["balance"] == 200000
