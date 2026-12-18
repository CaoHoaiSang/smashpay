"""Đợt 8.1: each member phone sees only its own fund balance; over / under payments to the
fund holder stay on the payer's balance."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-fund-private-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app

PHONE_LAN = "lan-phone-key-0001-abcdef"
PHONE_MINH = "minh-phone-key-0002-abcdef"
PHONE_TU = "tu-phone-key-0003-abcdef12"


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token, device=None):
    headers = {"Authorization": f"Bearer {token}"}
    if device:
        headers["X-Device-Key"] = device
    return headers


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _setup(client):
    created = client.post("/api/groups", json={"name": "CLB Quỹ Riêng"}).json()
    owner = created["token"]
    ids = {n: client.post("/api/members", headers=_auth(owner), json={"name": n}).json()["id"] for n in ("Lan", "Minh", "Tú")}
    for name, amount in (("Lan", 300000), ("Minh", 50000), ("Tú", 100000)):
        client.post("/api/fund/entries", headers=_auth(owner), json={"member_id": ids[name], "amount": amount})
    client.put("/api/fund/settings", headers=_auth(owner), json={"holder_member_id": ids["Tú"], "monthly_amount": 200000})
    invite = client.get("/api/group", headers=_auth(owner)).json()["invite_code"]
    return owner, invite, ids


def test_member_phone_sees_only_its_own_balance_host_and_holder_see_all():
    with TestClient(app) as client:
        owner, invite, ids = _setup(client)
        host_view = client.get("/api/fund", headers=_auth(owner)).json()
        assert {m["name"] for m in host_view["members"]} == {"Lan", "Minh", "Tú"}
        assert host_view["cash"] == sum(m["balance"] for m in host_view["members"]) == 450000

        lan_phone = _member_token(client, owner, invite, "Lan")
        before = client.get("/api/fund", headers=_auth(lan_phone, PHONE_LAN)).json()
        # Not said who it is yet: names to pick from, no money of anyone.
        assert before["private_view"] is True and before["me"] is None
        assert before["members"] == [] and before["history"] == [] and before["claims"] == []
        assert all(set(n) == {"member_id", "name", "taken"} for n in before["names"])
        assert before["cash"] == 450000  # the fund total is the group's, not a person's

        mine = client.post("/api/fund/me", headers=_auth(lan_phone), json={"member_id": ids["Lan"], "device_key": PHONE_LAN}).json()
        assert mine["me"] == ids["Lan"] and [(m["name"], m["balance"]) for m in mine["members"]] == [("Lan", 300000)]
        assert [h["amount"] for h in mine["history"]] == [300000]
        assert set(mine["pay_codes"]) <= {ids["Lan"]}

        # Same name from another phone: refused. The same phone cannot switch names.
        minh_phone = _member_token(client, owner, invite, "Minh")
        taken = client.post("/api/fund/me", headers=_auth(minh_phone), json={"member_id": ids["Lan"], "device_key": PHONE_MINH})
        assert taken.status_code == 409
        switch = client.post("/api/fund/me", headers=_auth(lan_phone), json={"member_id": ids["Minh"], "device_key": PHONE_LAN})
        assert switch.status_code == 409
        names = client.get("/api/fund", headers=_auth(minh_phone, PHONE_MINH)).json()["names"]
        assert next(n for n in names if n["name"] == "Lan")["taken"] is True

        # The holder's own phone keeps the full view (it runs the fund).
        tu_phone = _member_token(client, owner, invite, "Tú")
        client.post("/api/fund/me", headers=_auth(tu_phone), json={"member_id": ids["Tú"], "device_key": PHONE_TU})
        holder_view = client.get("/api/fund", headers=_auth(tu_phone, PHONE_TU)).json()
        assert "private_view" not in holder_view and len(holder_view["members"]) == 3

        # The Sổ quỹ link and the app agree on who the phone is.
        link = client.post("/api/fund/share", headers=_auth(owner), json={}).json()["share_token"]
        public = client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_LAN}).json()
        assert public["me"]["name"] == "Lan" and public["me"]["balance"] == 300000


def test_paying_more_or_less_to_the_holder_stays_on_the_balance():
    with TestClient(app) as client:
        owner, _, ids = _setup(client)
        people = list(ids.values())
        sid = client.post(
            "/api/sessions", headers=_auth(owner), json={"title": "Cầu tối", "played_at": "2026-12-11", "participant_ids": people}
        ).json()["session"]["id"]
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(owner),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Tú"], "total_amount": 150000, "participant_ids": people},
        )
        full = client.get(f"/api/sessions/{sid}", headers=_auth(owner)).json()
        lan_to_tu = next(s for s in full["settlements"] if s["from_member_id"] == ids["Lan"])
        assert lan_to_tu["amount"] == 50000

        def fund():
            f = client.get("/api/fund", headers=_auth(owner)).json()
            assert f["cash"] == sum(m["balance"] for m in f["members"])  # books always balance
            return {m["name"]: m["balance"] for m in f["members"]}

        start = fund()
        # Lan sent 60k for a 50k transfer: the 10k waits as credit for next time.
        res = client.patch(f"/api/settlements/{lan_to_tu['id']}", headers=_auth(owner), json={"is_paid": True, "received": 60000})
        assert res.status_code == 200, res.text
        assert fund()["Lan"] == start["Lan"] + 10000
        # Changed to 45k: the row is replaced, not added: −5k on her balance, no change to send back.
        client.patch(f"/api/settlements/{lan_to_tu['id']}", headers=_auth(owner), json={"is_paid": True, "received": 45000})
        assert fund()["Lan"] == start["Lan"] - 5000
        # Un-marking takes the difference away again.
        client.patch(f"/api/settlements/{lan_to_tu['id']}", headers=_auth(owner), json={"is_paid": False, "reason": "not_arrived"})
        assert fund() == start
        # Exactly the amount, or no amount given: nothing on the fund (as before).
        client.patch(f"/api/settlements/{lan_to_tu['id']}", headers=_auth(owner), json={"is_paid": True, "received": 50000})
        assert fund() == start

        # A transfer to someone who is not the holder cannot carry a difference.
        client.put("/api/fund/settings", headers=_auth(owner), json={"holder_member_id": ids["Minh"], "monthly_amount": 0})
        minh_to_tu = next(s for s in full["settlements"] if s["from_member_id"] == ids["Minh"])
        bad = client.patch(f"/api/settlements/{minh_to_tu['id']}", headers=_auth(owner), json={"is_paid": True, "received": 70000})
        assert bad.status_code == 400
        after = client.get(f"/api/sessions/{sid}", headers=_auth(owner)).json()["settlements"]
        assert not next(s for s in after if s["id"] == minh_to_tu["id"])["is_paid"]  # nothing half-saved
