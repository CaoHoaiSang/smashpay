"""Rời nhóm on the server and handing over Trưởng nhóm with "Nhận" (mockup V6, 19/12/2026)."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-leave-")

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


def _key(client, token, label):
    devices = client.get("/api/group/devices", headers=_auth(token)).json()
    return next(d["device_key"] for d in devices if d["label"] == label)


def _group(name="CLB Rời"):
    client = TestClient(app)
    created = client.post("/api/groups", json={"name": name}).json()
    return client, created["token"], created["group"]


def test_member_leaves_on_the_server():
    client, leader, g = _group()
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    assert client.post("/api/group/leave", headers=_auth(lan)).status_code == 200
    assert client.get("/api/group", headers=_auth(lan)).status_code == 401
    labels = [d["label"] for d in client.get("/api/group/devices", headers=_auth(leader)).json()]
    assert "Máy Lan" not in labels


def test_last_leader_cannot_leave_while_others_stay():
    client, leader, g = _group()
    _member_token(client, leader, g["invite_code"], "Máy Lan")
    res = client.post("/api/group/leave", headers=_auth(leader))
    assert res.status_code == 409
    assert res.json()["detail"]["code"] == "leader_last"
    assert client.get("/api/group", headers=_auth(leader)).json()["is_leader"] is True


def test_alone_leader_may_leave():
    client, leader, _g = _group()
    assert client.post("/api/group/leave", headers=_auth(leader)).status_code == 200
    assert client.get("/api/group", headers=_auth(leader)).status_code == 401


def test_offer_changes_nothing_until_taken_then_leader_leaves():
    client, leader, g = _group()
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    key = _key(client, leader, "Máy Lan")
    old_code = client.get("/api/group", headers=_auth(leader)).json()["owner_code"]

    made = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key, "after": "leave"})
    assert made.status_code == 200, made.text
    offer = made.json()["offer"]
    assert offer["from_me"] is True and offer["after"] == "leave"
    # Not taken yet: nothing moved.
    assert client.get("/api/group", headers=_auth(leader)).json()["is_leader"] is True
    assert client.get("/api/group", headers=_auth(lan)).json()["role"] == "member"
    mine = client.get("/api/group/leader-offer", headers=_auth(lan)).json()["offer"]
    assert mine["for_me"] is True and mine["id"] == offer["id"]

    # Somebody else cannot take it.
    third = _member_token(client, leader, g["invite_code"], "Máy Tú")
    assert client.get("/api/group/leader-offer", headers=_auth(third)).json()["offer"] is None
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(third)).status_code == 403

    took = client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan))
    assert took.status_code == 200, took.text
    view = client.get("/api/group", headers=_auth(lan)).json()
    assert view["is_leader"] is True and view["role"] == "owner"
    assert view["owner_code"] and view["owner_code"] != old_code
    # The giver chose "Rời nhóm": that phone is out of the group.
    assert client.get("/api/group", headers=_auth(leader)).status_code == 401
    # The offer is used.
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan)).status_code == 404


@pytest.mark.parametrize("after,role", [("owner", "owner"), ("member", "member")])
def test_giver_stays_as_chosen(after, role):
    client, leader, g = _group(f"CLB {after}")
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    key = _key(client, leader, "Máy Lan")
    offer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key, "after": after}).json()["offer"]
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan)).status_code == 200
    view = client.get("/api/group", headers=_auth(leader)).json()
    assert view["is_leader"] is False and view["role"] == role
    # The old leader can now leave freely.
    assert client.post("/api/group/leave", headers=_auth(leader)).status_code == 200


def test_decline_and_take_back():
    client, leader, g = _group()
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    key = _key(client, leader, "Máy Lan")
    offer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key}).json()["offer"]
    assert client.post(f"/api/group/leader-offer/{offer['id']}/decline", headers=_auth(lan)).json()["status"] == "declined"
    assert client.get("/api/group/leader-offer", headers=_auth(lan)).json()["offer"] is None
    again = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key}).json()["offer"]
    assert client.post(f"/api/group/leader-offer/{again['id']}/decline", headers=_auth(leader)).json()["status"] == "cancelled"
    assert client.get("/api/group", headers=_auth(leader)).json()["is_leader"] is True


def test_only_the_leader_offers_and_not_to_itself():
    client, leader, g = _group()
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    me = next(d["device_key"] for d in client.get("/api/group/devices", headers=_auth(leader)).json() if d["is_current"])
    assert client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": me}).status_code == 400
    key = _key(client, leader, "Máy Lan")
    assert client.post("/api/group/leader-offer", headers=_auth(lan), json={"device_key": key}).status_code == 403


def test_other_group_phone_is_not_found():
    client, leader, _g = _group("CLB A")
    other_client, other_leader, other_g = _group("CLB B")
    _member_token(other_client, other_leader, other_g["invite_code"], "Máy Ngoài")
    key = _key(other_client, other_leader, "Máy Ngoài")
    assert client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key}).status_code == 404


def test_offer_lapses_when_the_giver_leaves_the_seat():
    client, leader, g = _group()
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    tu = _member_token(client, leader, g["invite_code"], "Máy Tú")
    offer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": _key(client, leader, "Máy Lan")}).json()["offer"]
    # A newer offer to Tú replaces the one to Lan.
    newer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": _key(client, leader, "Máy Tú")}).json()["offer"]
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan)).status_code == 404
    assert client.post(f"/api/group/leader-offer/{newer['id']}/accept", headers=_auth(tu)).status_code == 200


def test_backup_never_carries_offers():
    import sqlite3
    import tempfile as _t

    client, leader, g = _group("CLB Sao lưu")
    _member_token(client, leader, g["invite_code"], "Máy Lan")
    key = _key(client, leader, "Máy Lan")
    assert client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": key}).status_code == 200
    res = client.get("/api/group/backup", headers=_auth(leader))
    assert res.status_code == 200, res.text
    path = os.path.join(_t.mkdtemp(), "b.db")
    with open(path, "wb") as fh:
        fh.write(res.content)
    con = sqlite3.connect(path)
    try:
        assert con.execute("SELECT COUNT(*) FROM leader_offers").fetchone()[0] == 0
    finally:
        con.close()


# ----- fixes after review (19/12/2026) -----
from database import db_cursor  # noqa: E402


def _row(token):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM access_tokens WHERE token = ?", (token,))
        r = cur.fetchone()
        return dict(r) if r else None


def test_offer_from_a_giver_who_no_longer_leads_stays_cancelled():
    client, leader, g = _group("CLB Lời Cũ")
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    minh = _member_token(client, leader, g["invite_code"], "Máy Minh")
    offer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": _key(client, leader, "Máy Lan"), "after": "owner"}).json()["offer"]
    with db_cursor() as cur:  # the seat moved some other way meanwhile
        cur.execute("UPDATE access_tokens SET is_leader = 0 WHERE token = ?", (leader,))
        cur.execute("UPDATE access_tokens SET is_leader = 1, role = 'owner' WHERE token = ?", (minh,))
    res = client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan))
    assert res.status_code == 409
    # the cancel is kept: the offer does not come back, cannot be taken later
    assert client.get("/api/group/leader-offer", headers=_auth(lan)).json()["offer"] is None
    with db_cursor() as cur:
        cur.execute("UPDATE access_tokens SET is_leader = 1 WHERE token = ?", (leader,))
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan)).status_code == 404
    assert _row(lan)["is_leader"] == 0


def test_leader_leaving_hands_the_seat_to_their_own_other_phone():
    client, leader, g = _group("CLB Hai Máy")
    pho = _member_token(client, leader, g["invite_code"], "Máy Phó")
    assert client.post(f"/api/group/devices/{_key(client, leader, 'Máy Phó')}/role", headers=_auth(leader), json={"role": "owner"}).status_code == 200
    second = _member_token(client, leader, g["invite_code"], "Máy 2 của Trưởng nhóm")
    with db_cursor() as cur:  # both leader phones share one login; the second carries no flag yet
        cur.execute("INSERT INTO accounts (name) VALUES ('Trưởng nhóm')")
        acc = cur.lastrowid
        cur.execute("UPDATE access_tokens SET account_id = ? WHERE token IN (?, ?)", (acc, leader, second))
    assert client.post("/api/group/leave", headers=_auth(leader)).status_code == 200
    assert _row(second)["is_leader"] == 1 and _row(second)["role"] == "owner"
    assert _row(pho)["is_leader"] == 0  # the Phó nhóm did not get the seat by itself


def test_phone_that_leaves_gets_no_more_pushes_of_the_group():
    client, leader, g = _group("CLB Thôi Báo")
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    member = client.post("/api/members", headers=_auth(leader), json={"name": "Lan"}).json()["id"]
    lan_key = _row(lan)["device_key"]
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO push_subscriptions (group_id, member_id, device_hash, endpoint, p256dh, auth, turn, stock, fund, token_device)
               VALUES (?, ?, 'hash-lan-0001', 'https://fcm.googleapis.com/fcm/send/lan', 'p', 'a', 1, 1, 1, ?)""",
            (g["id"], member, lan_key),
        )
    assert client.post("/api/group/leave", headers=_auth(lan)).status_code == 200
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM push_subscriptions WHERE group_id = ?", (g["id"],))
        assert cur.fetchone()["n"] == 0


def test_offer_goes_away_after_seven_days_and_any_leader_phone_sees_it():
    client, leader, g = _group("CLB Hết Hạn")
    lan = _member_token(client, leader, g["invite_code"], "Máy Lan")
    offer = client.post("/api/group/leader-offer", headers=_auth(leader), json={"device_key": _key(client, leader, "Máy Lan"), "after": "owner"}).json()["offer"]
    with db_cursor() as cur:
        cur.execute("UPDATE leader_offers SET created_at = '2026-01-01 08:00:00' WHERE id = ?", (offer["id"],))
    assert client.post(f"/api/group/leader-offer/{offer['id']}/accept", headers=_auth(lan)).status_code == 404
    assert client.get("/api/group/leader-offer", headers=_auth(leader)).json()["offer"] is None
    assert _row(lan)["is_leader"] == 0
