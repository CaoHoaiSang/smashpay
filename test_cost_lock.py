"""Khoá chi phí (mockups L4–L5, 19/12/2026).

- A member phone writes costs only before "Chốt", and only while the group's switch
  "Máy thành viên được ghi và sửa chi phí" is on (on for every group by default).
- After "Chốt" costs are closed to member phones; only Trưởng / Phó nhóm "Mở lại chi phí".
- A later "Chốt" with other amounts says so (chot_changed), so the host sends them again.
"""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-costlock-")

from fastapi.testclient import TestClient

from main import app
from monetization import today_vn


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, label):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": label}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == label)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _setup(client, name):
    host = client.post("/api/groups", json={"name": name}).json()["token"]
    group = client.get("/api/group", headers=_auth(host)).json()
    member = _member_token(client, host, group["invite_code"], "Máy Bình")
    ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
    sid = client.post(
        "/api/sessions",
        headers=_auth(host),
        json={"title": "Tối thứ 6", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())},
    ).json()["session"]["id"]
    return host, member, ids, sid


def _court(ids, amount=300000):
    return {"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": amount, "participant_ids": list(ids.values())}


def _treats(ids):
    return {"kind": "snack", "title": "Bánh", "payers": [{"payer_id": ids["An"], "items": [{"item_name": "Bánh mì", "amount": 20000, "participant_ids": [ids["Chi"]]}]}]}


def test_the_switch_is_on_by_default_and_only_the_leader_turns_it_off():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "Nhóm Khoá Chi Phí")
        assert client.get("/api/group", headers=_auth(host)).json()["member_costs"] is True
        # Before "Chốt", a member phone writes a cost as it always did.
        res = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(member), json=_court(ids))
        assert res.status_code == 201, res.text
        expense_id = res.json()["expenses"][0]["id"]

        assert client.put("/api/group/member-costs", headers=_auth(member), json={"on": False}).status_code == 403
        res = client.put("/api/group/member-costs", headers=_auth(host), json={"on": False})
        assert res.status_code == 200 and res.json() == {"member_costs": False}
        assert client.get("/api/group", headers=_auth(member)).json()["member_costs"] is False
        log = client.get("/api/money-log", headers=_auth(host)).json()["entries"]
        assert any("không ghi, không sửa chi phí" in line for e in log for line in e["lines"])

        # Off: member phones only read the costs.
        res = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(member), json=_court(ids, 100000))
        assert res.status_code == 403 and "Trưởng nhóm, Phó nhóm ghi" in res.json()["detail"]
        assert client.put(f"/api/expenses/{expense_id}", headers=_auth(member), json=_court(ids, 200000)).status_code == 403
        assert client.delete(f"/api/expenses/{expense_id}", headers=_auth(member)).status_code == 403
        assert client.post(f"/api/sessions/{sid}/treats", headers=_auth(member), json=_treats(ids)).status_code == 403
        assert client.put(f"/api/sessions/{sid}/price-plan", headers=_auth(member), json={"plan": {"courts": 3}}).status_code == 403
        assert client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(member), json={"count": 0}).status_code == 403
        assert client.put(f"/api/sessions/{sid}/shuttle-split", headers=_auth(member), json={"by_matches": True}).status_code == 403
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"guest_fee": 50000}).status_code == 403
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(member), json={"closed": True}).status_code == 403
        # Ai đi stays open before "Chốt" (check-in QR does the same).
        res = client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"participant_ids": [ids["An"], ids["Bình"]]})
        assert res.status_code == 200, res.text
        # The host still writes.
        assert client.post(f"/api/sessions/{sid}/expenses", headers=_auth(host), json=_court(ids, 60000)).status_code == 201


def test_after_chot_member_phones_never_edit_and_the_host_reopens():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "Nhóm Sau Chốt")
        full = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(member), json=_court(ids)).json()
        expense_id = full["expenses"][0]["id"]
        # The switch is on: a member phone may "Chốt" itself.
        res = client.post(f"/api/sessions/{sid}/close", headers=_auth(member), json={"closed": True})
        assert res.status_code == 200 and res.json()["session"]["closed_at"]
        assert res.json()["session"]["chot_changed"] is None and "chot_sig" not in res.json()["session"]

        res = client.put(f"/api/expenses/{expense_id}", headers=_auth(member), json=_court(ids, 330000))
        assert res.status_code == 403 and "Mở lại chi phí" in res.json()["detail"]
        assert client.post(f"/api/sessions/{sid}/expenses", headers=_auth(member), json=_court(ids, 1000)).status_code == 403
        assert client.post(f"/api/sessions/{sid}/treats", headers=_auth(member), json=_treats(ids)).status_code == 403
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"participant_ids": [ids["An"]]}).status_code == 403
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(member), json={"closed": False}).status_code == 403
        # Renaming the evening is not money.
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"title": "Tối thứ 6 vui"}).status_code == 200

        # Trưởng / Phó nhóm: "Mở lại chi phí", change, "Chốt" again → the page knows it changed.
        res = client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": False})
        assert res.status_code == 200 and res.json()["session"]["closed_at"] == ""  # opened again, not "never closed"
        assert client.put(f"/api/expenses/{expense_id}", headers=_auth(host), json=_court(ids, 330000)).status_code == 200
        res = client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": True})
        changed = res.json()["session"]["chot_changed"]
        assert changed["from"] == 300000 and changed["to"] == 330000 and changed["at"]
        # The list of evenings does not carry it.
        listed = client.get("/api/sessions", headers=_auth(host)).json()
        rows = listed["sessions"] if isinstance(listed, dict) else listed
        assert all("chot_sig" not in r and "chot_changed" not in r for r in rows)


def test_a_chot_with_the_same_amounts_is_not_a_change():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "Nhóm Chốt Lại")
        client.post(f"/api/sessions/{sid}/expenses", headers=_auth(host), json=_court(ids))
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": True}).status_code == 200
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": False}).status_code == 200
        res = client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": True})
        assert res.json()["session"]["chot_changed"] is None
