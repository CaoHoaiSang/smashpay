"""Trưởng nhóm sits above Phó nhóm (today's owner) and members."""

import os
import tempfile
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-leader-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

APP = {"X-SmashPay-App": "1"}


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


def _devices(client, token):
    res = client.get("/api/group/devices", headers=_auth(token))
    assert res.status_code == 200, res.text
    return res.json()


def _key_for(devices, label=None, token_is_current=False):
    if token_is_current:
        return next(d["device_key"] for d in devices if d["is_current"])
    return next(d["device_key"] for d in devices if d["label"] == label)


def _promote(client, owner_token, invite_code, label):
    token = _member_token(client, owner_token, invite_code, label)
    key = _key_for(_devices(client, owner_token), label)
    res = client.post(f"/api/group/devices/{key}/role", headers=_auth(owner_token), json={"role": "owner"})
    assert res.status_code == 200, res.text
    return token, key


def _login(client, code="google-code-leader"):
    started = client.post("/api/auth/start", headers=APP, json={"provider": "google", "next": "/", "tokens": []})
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
    res = client.get("/api/auth/google/callback", params={"code": code, "state": state}, follow_redirects=False)
    assert res.status_code == 303, res.text


def test_creator_is_the_leader_and_a_promoted_phone_is_pho():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Trưởng"}).json()
        leader = created["token"]
        assert created["group"]["is_leader"] is True
        assert created["group"]["role"] == "owner"
        assert created["group"]["owner_code"]
        view = client.get("/api/group", headers=_auth(leader)).json()
        assert view["is_leader"] is True and view["role"] == "owner" and view["owner_code"] == created["group"]["owner_code"]

        pho, key = _promote(client, leader, created["group"]["invite_code"], "Máy Lan")
        pho_view = client.get("/api/group", headers=_auth(pho)).json()
        assert pho_view["role"] == "owner" and pho_view["is_leader"] is False
        assert "owner_code" not in pho_view
        flags = {d["label"]: d["is_leader"] for d in _devices(client, leader)}
        assert flags["Máy Lan"] is False
        assert any(d["is_leader"] and d["is_current"] for d in _devices(client, leader))


def test_pho_cannot_do_leader_work_but_can_run_an_evening():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Phó"}).json()
        leader, group = created["token"], created["group"]
        pho, pho_key = _promote(client, leader, group["invite_code"], "Máy Phó")
        member = _member_token(client, leader, group["invite_code"], "Máy Thành")
        member_key = _key_for(_devices(client, leader), "Máy Thành")
        leader_key = _key_for(_devices(client, leader), token_is_current=True)

        def forbidden(response):
            assert response.status_code == 403, response.text
            assert "Trưởng nhóm" in response.json()["detail"]

        forbidden(client.post(f"/api/group/devices/{member_key}/role", headers=_auth(pho), json={"role": "owner"}))
        forbidden(client.delete(f"/api/group/devices/{leader_key}", headers=_auth(pho)))
        forbidden(client.post("/api/group/owner-code/rotate", headers=_auth(pho)))
        forbidden(client.request("DELETE", "/api/group", headers=_auth(pho), json={"confirm_name": "CLB Phó"}))
        forbidden(client.post("/api/group/pro-trial", headers=_auth(pho)))
        forbidden(client.post("/api/group/pro-requests", headers=_auth(pho), json={"plan_id": "month"}))
        assert "owner_code" not in client.get("/api/group", headers=_auth(pho)).json()

        started = client.post("/api/group/pro-trial", headers=_auth(leader))
        assert started.status_code == 200, started.text

        an = client.post(
            "/api/members",
            headers=_auth(leader),
            json={"name": "An", "bank_id": "VCB", "account_no": "0123456789", "account_name": "NGUYEN AN"},
        ).json()["id"]
        binh = client.post("/api/members", headers=_auth(leader), json={"name": "Bình"}).json()["id"]

        forbidden(client.put(
            "/api/fund/settings", headers=_auth(pho), json={"holder_member_id": an, "monthly_amount": 0},
        ))
        forbidden(client.post("/api/signups", headers=_auth(pho), json={
            "title": "Tối", "date": "2026-12-20", "time": "19:00", "slots": 4,
            "deposit": 50000, "deposit_member_id": an,
        }))
        forbidden(client.post("/api/autopay/hooks", headers=_auth(pho), json={"member_id": an}))

        # A member phone still comes off the list from a Phó nhóm. An owner phone does not.
        assert client.delete(f"/api/group/devices/{member_key}", headers=_auth(pho)).status_code == 200
        assert client.post("/api/members", headers=_auth(pho), json={"name": "Khách mới"}).status_code == 201
        session = client.post("/api/sessions", headers=_auth(pho), json={
            "title": "Tối", "played_at": "2026-12-18", "participant_ids": [an, binh],
        })
        assert session.status_code == 201, session.text
        session_id = session.json()["session"]["id"]
        expense = client.post(f"/api/sessions/{session_id}/expenses", headers=_auth(pho), json={
            "category": "court", "title": "Sân", "split_type": "equal_split",
            "payer_id": an, "total_amount": 100000, "participant_ids": [an, binh],
        })
        assert expense.status_code == 201, expense.text
        full = client.get(f"/api/sessions/{session_id}", headers=_auth(pho)).json()
        marked = client.patch(
            f"/api/settlements/{full['settlements'][0]['id']}",
            headers=_auth(pho),
            json={"is_paid": True},
        )
        assert marked.status_code == 200, marked.text
        assert pho_key  # the promoted phone is still in the group


def test_joining_with_the_owner_code_makes_a_leader():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Mã Chủ"}).json()
        leader = created["token"]
        code = created["group"]["owner_code"]
        joined = client.post("/api/groups/join", json={"code": code})
        assert joined.status_code == 200, joined.text
        assert joined.json()["group"]["is_leader"] is True
        assert joined.json()["group"]["role"] == "owner"
        second = joined.json()["token"]
        assert client.get("/api/group", headers=_auth(leader)).json()["is_leader"] is True
        assert client.get("/api/group", headers=_auth(second)).json()["owner_code"] == code
        key = next(d["device_key"] for d in _devices(client, second) if d["is_current"])
        demote = client.post(f"/api/group/devices/{key}/role", headers=_auth(leader), json={"role": "member"})
        assert demote.status_code == 400 and demote.json()["detail"] == "Chuyển Trưởng nhóm cho người khác trước."


def test_transfer_retires_the_old_owner_code():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Bàn Giao"}).json()
        leader = created["token"]
        old_code = created["group"]["owner_code"]
        pho, key = _promote(client, leader, created["group"]["invite_code"], "Máy Nhận")
        member_token = _member_token(client, leader, created["group"]["invite_code"], "Máy Thường")
        member_key = _key_for(_devices(client, leader), "Máy Thường")

        not_yet = client.post("/api/group/leader", headers=_auth(leader), json={"device_key": member_key})
        assert not_yet.status_code == 400 and not_yet.json()["detail"] == "Cho máy này làm Phó nhóm trước."
        own = _key_for(_devices(client, leader), token_is_current=True)
        already = client.post("/api/group/leader", headers=_auth(leader), json={"device_key": own})
        assert already.status_code == 400 and already.json()["detail"] == "Máy này đã là Trưởng nhóm."
        missing = client.post("/api/group/leader", headers=_auth(leader), json={"device_key": "KHONGTONTAI"})
        assert missing.status_code == 404
        assert client.post("/api/group/leader", headers=_auth(pho), json={"device_key": key}).status_code == 403

        moved = client.post("/api/group/leader", headers=_auth(leader), json={"device_key": key})
        assert moved.status_code == 200 and moved.json() == {"ok": True}
        old = client.get("/api/group", headers=_auth(leader)).json()
        new = client.get("/api/group", headers=_auth(pho)).json()
        assert old["role"] == "owner" and old["is_leader"] is False and "owner_code" not in old
        assert new["is_leader"] is True and new["owner_code"] != old_code
        assert client.post("/api/groups/join", json={"code": old_code}).status_code == 404
        again = client.post("/api/groups/join", json={"code": new["owner_code"]})
        assert again.status_code == 200 and again.json()["group"]["is_leader"] is True
        with db_cursor() as cur:
            cur.execute(
                "SELECT 1 FROM monetization_events WHERE event_type = 'leader' AND target_id = 'transfer'"
            )
            assert cur.fetchone() is not None
        assert member_token


def test_removing_the_leader_device_heals_to_the_oldest_owner():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Lành"}).json()
        leader = created["token"]
        invite = created["group"]["invite_code"]
        older, _older_key = _promote(client, leader, invite, "Máy Cũ")
        newer, _newer_key = _promote(client, leader, invite, "Máy Mới")
        # A second leader phone (the owner code) removes the original leader phone.
        second = client.post("/api/groups/join", json={"code": created["group"]["owner_code"]}).json()["token"]
        leader_key = next(d["device_key"] for d in _devices(client, leader) if d["is_current"])
        gone = client.delete(f"/api/group/devices/{leader_key}", headers=_auth(second))
        assert gone.status_code == 200, gone.text
        assert client.get("/api/group", headers=_auth(second)).json()["is_leader"] is True
        # The original phone is gone and no leader flag remains: drop the second flag too,
        # the same state as a leader phone removed outside this screen. The oldest owner is healed.
        with db_cursor() as cur:
            cur.execute("DELETE FROM access_tokens WHERE token = ?", (second,))
            cur.execute("UPDATE access_tokens SET is_leader = 0 WHERE group_id = ?", (created["group"]["id"],))
        # The newer owner asks first: leadership still goes to the older owner phone.
        assert client.get("/api/group", headers=_auth(newer)).json()["is_leader"] is False
        healed = client.get("/api/group", headers=_auth(older)).json()
        assert healed["is_leader"] is True and healed["owner_code"]
        flags = {d["label"]: d["is_leader"] for d in _devices(client, older)}
        assert flags["Máy Cũ"] is True and flags["Máy Mới"] is False


def test_a_logged_in_leader_leads_on_a_second_phone(monkeypatch):
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_ID", "google-id")
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_SECRET", "google-secret-value")

    def fake_profile(provider, code, verifier):
        assert provider == "google" and verifier
        return {"subject": "g-leader", "name": "Trưởng"}

    monkeypatch.setattr(login_providers, "fetch_profile", fake_profile)
    with TestClient(app) as phone:
        created = phone.post("/api/groups", json={"name": "CLB Đăng Nhập"}).json()
        token, group = created["token"], created["group"]
        _login(phone)
        linked = phone.post("/api/account/link-device", headers=APP, json={"devices": [{"token": token}]})
        assert linked.status_code == 200, linked.text
    with TestClient(app) as tablet:
        _login(tablet)
        entered = tablet.post(f"/api/account/groups/{group['id']}/enter", headers=APP)
        assert entered.status_code == 200, entered.text
        second = entered.json()["token"]
        view = tablet.get("/api/group", headers=_auth(second)).json()
        assert view["is_leader"] is True and view["role"] == "owner"
        assert view["owner_code"] == group["owner_code"]
        with db_cursor() as cur:
            cur.execute("SELECT is_leader FROM access_tokens WHERE token = ?", (second,))
            assert int(cur.fetchone()["is_leader"]) == 0  # the flag stays on the first phone; the login carries it
        rotated = tablet.post("/api/group/owner-code/rotate", headers=_auth(second))
        assert rotated.status_code == 200, rotated.text
        first_key = next(d["device_key"] for d in _devices(tablet, token) if d["is_leader"])
        blocked = tablet.delete(f"/api/group/devices/{first_key}", headers=_auth(second))
        assert blocked.status_code == 400
        assert "Trưởng nhóm" in blocked.json()["detail"]


def test_old_database_marks_the_oldest_owner_and_keeps_money():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Cũ"}).json()
        leader = created["token"]
        group_id = created["group"]["id"]
        pho, _key = _promote(client, leader, created["group"]["invite_code"], "Máy Sau")
        an = client.post("/api/members", headers=_auth(leader), json={"name": "An"}).json()["id"]
        session = client.post("/api/sessions", headers=_auth(leader), json={
            "title": "Buổi cũ", "played_at": "2026-12-18", "participant_ids": [an],
        }).json()["session"]["id"]
        expense = client.post(f"/api/sessions/{session}/expenses", headers=_auth(leader), json={
            "category": "court", "title": "Sân", "split_type": "equal_split",
            "payer_id": an, "total_amount": 123000, "participant_ids": [an],
        })
        assert expense.status_code == 201, expense.text
        with db_cursor() as cur:
            cur.execute("UPDATE access_tokens SET is_leader = 0 WHERE group_id = ?", (group_id,))
        init_db()
        init_db()
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT token, is_leader FROM access_tokens
                WHERE group_id = ? AND status = 'active' AND role = 'owner'
                ORDER BY created_at ASC, rowid ASC
                """,
                (group_id,),
            )
            rows = cur.fetchall()
            assert rows[0]["token"] == leader and int(rows[0]["is_leader"]) == 1
            assert rows[1]["token"] == pho and int(rows[1]["is_leader"]) == 0
            cur.execute("SELECT total_amount FROM expenses WHERE session_id = ?", (session,))
            assert int(cur.fetchone()["total_amount"]) == 123000
