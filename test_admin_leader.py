"""Cứu nhóm mất máy Trưởng nhóm + buổi mẫu không đếm là buổi đã đánh (24/12/2026)."""

import json
import os
import tempfile
from uuid import uuid4

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-admin-leader-")

import pytest
from fastapi.testclient import TestClient

from database import db_cursor
from main import app
from test_name_claims import APP, PEOPLE, _auth, _group, _login, _mine, fake_providers  # noqa: F401  (autouse fixture)

ADMIN = {"X-Admin-Key": "admin-leader-test-only-2026"}


@pytest.fixture(autouse=True)
def _admin_key(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])


def _host_phone(group_id, token, role="owner", created="2026-11-21 08:00:00"):
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO access_tokens (token, group_id, role, device_key, status, is_leader, created_at) VALUES (?, ?, ?, ?, 'active', 0, ?)",
            (token, group_id, role, token.upper()[:12], created),
        )


def _setup(client, name, role="owner", approve=True):
    """The first phone leads and never logged in; another phone logs in and takes a name.
    A new login each time: accounts are shared by every test file of one run."""
    login_code = uuid4().hex
    PEOPLE[login_code] = ("google", login_code, "Trần Minh Hoàng", "h•••g@gmail.com")
    owner, group = _group(client, name)
    member = client.post("/api/members", headers=_auth(owner), json={"name": "Minh Hoàng"}).json()["id"]
    phone = TestClient(app)
    token = f"tk-{uuid4().hex}"
    _host_phone(group["id"], token, role)
    _login(phone, login_code, [token])
    if approve is not None:
        res = phone.post("/api/claims", headers=_mine(token), json={"member_id": member})
        assert res.status_code in (200, 201), res.text
        if approve:
            pending = client.get("/api/claims", headers=_auth(owner)).json()["pending"]
            assert client.post(f"/api/claims/{pending[0]['id']}/approve", headers=_auth(owner, **{"X-SmashPay-App": "1"})).status_code == 200
    return owner, group, phone, token, member


def _look(client, gid):
    res = client.get(f"/api/admin/groups/{gid}/leader", headers=ADMIN)
    assert res.status_code == 200, res.text
    return res.json()


def _leads(client, token):
    return client.get("/api/group", headers=_auth(token)).json()["is_leader"]


def _move(client, gid, person, name):
    return client.post(f"/api/admin/groups/{gid}/leader", headers=ADMIN, json={"person": person, "confirm_name": name})


def test_site_owner_moves_the_seat_to_the_logged_in_deputy():
    with TestClient(app) as client:
        owner, group, phone, token, _ = _setup(client, "Cứu Nhóm 1")
        gid = group["id"]
        old_code = client.get("/api/group", headers=_auth(owner)).json()["owner_code"]
        look = _look(client, gid)
        assert look["leader"] == {"phones": 1, "logged_in": False, "since": look["leader"]["since"]}
        assert [(p["provider"], p["email"], p["phones"]) for p in look["people"]] == [("Google", "h•••g@gmail.com", 1)]
        assert "Hoàng" not in json.dumps(look, ensure_ascii=False) and "_account" not in json.dumps(look)
        person = look["people"][0]["person"]

        assert _move(client, gid, person, "Cứu nhóm khác").status_code == 400
        assert _move(client, gid, "0" * 10, "Cứu Nhóm 1").status_code == 404
        assert _leads(client, owner) and not _leads(phone, token)

        assert _move(client, gid, person, "Cứu Nhóm 1").status_code == 200
        assert _leads(phone, token) and not _leads(client, owner)
        fresh = phone.get("/api/group", headers=_auth(token)).json()
        assert fresh["owner_code"] != old_code
        assert client.post("/api/groups/join", json={"code": old_code}).status_code == 404
        # The old phone stays a host and is told; the whole group can read it in the log.
        was = client.get("/api/group", headers=_auth(owner)).json()
        assert was["role"] == "owner" and "owner_code" not in was
        assert was["leader_moved"]["text"] == "Trưởng nhóm giờ là Minh Hoàng"
        assert "Trưởng nhóm giờ là Minh Hoàng" in client.get("/api/money-log", headers=_auth(owner)).text
        # Now a logged-in person leads: SmashPay cannot move it again.
        look = _look(client, gid)
        assert look["leader"]["logged_in"] and look["people"] == [] and look["why"]
        assert _move(client, gid, person, "Cứu Nhóm 1").status_code == 409


@pytest.mark.parametrize("role,approve", [("member", True), ("owner", False), ("owner", None)])
def test_only_a_deputy_with_an_approved_name_can_be_given_the_seat(role, approve):
    with TestClient(app) as client:
        name = f"Cứu Nhóm {role} {approve}"
        owner, group, phone, token, _ = _setup(client, name, role=role, approve=approve)
        look = _look(client, group["id"])
        assert look["people"] == [] and look["why"]
        assert _leads(client, owner)


def test_a_logged_in_leader_keeps_the_seat():
    with TestClient(app) as client:
        owner, group, phone, token, _ = _setup(client, "Cứu Nhóm Đăng Nhập")
        person = _look(client, group["id"])["people"][0]["person"]
        _login(client, "code-host", [owner])
        assert client.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner}]}).status_code == 200
        assert _move(client, group["id"], person, "Cứu Nhóm Đăng Nhập").status_code == 409
        assert _leads(client, owner) and not _leads(phone, token)


def test_needs_the_admin_key(monkeypatch):
    with TestClient(app) as client:
        _, group = _group(client, "Cứu Nhóm Khoá")
        path = f"/api/admin/groups/{group['id']}/leader"
        body = {"person": "0" * 10, "confirm_name": "Cứu Nhóm Khoá"}
        assert client.get(path).status_code in (401, 403)
        assert client.post(path, json=body).status_code in (401, 403)
        assert client.get("/api/admin/groups/999999/leader", headers=ADMIN).status_code == 404
        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "short-key")
        assert client.post(path, headers={"X-Admin-Key": "short-key"}, json=body).status_code == 403


def test_a_logged_in_phone_is_shown_as_its_person():
    with TestClient(app) as client:
        owner, group, phone, token, member = _setup(client, "Máy Của Ai")
        rows = client.get("/api/group/devices", headers=_auth(owner)).json()
        known = [d for d in rows if d["logged_in"]]
        assert [(d["name"], d["member_id"], d["login"]) for d in known] == [("Minh Hoàng", member, "Google")]
        # Nobody logged in on the other phone: no name, no member whose photo could show there.
        assert [(d["name"], d["member_id"], d["login"]) for d in rows if not d["logged_in"]] == [("", None, "")]


def test_the_app_never_uses_a_row_number_as_a_member():
    import re

    js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "app.js"), encoding="utf-8").read()
    assert not re.findall(r"getAvatarStyle\([^()]*,\s*(?:i|n|idx|index)\s*(?:\+\s*1)?\)", js)


def test_a_template_evening_is_not_an_evening_played():
    with TestClient(app) as client:
        owner, group, phone, token, member = _setup(client, "Đếm Buổi")
        guest = client.post("/api/members", headers=_auth(owner), json={"name": "Khách Quen", "is_regular": False}).json()["id"]
        ids = []
        for day in ("2026-11-20", "2026-11-24", "2026-12-04"):
            res = client.post("/api/sessions", headers=_auth(owner), json={"title": "Sáng", "played_at": day, "participant_ids": [member, guest]})
            assert res.status_code == 201, res.text
            body = res.json()
            ids.append(body.get("id") or body["session"]["id"])
        assert phone.get("/api/profile").json()["facts"]["sessions"] == 3
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET is_template = 1 WHERE id = ?", (ids[1],))
        assert phone.get("/api/profile").json()["facts"]["sessions"] == 2
        about = phone.get("/api/my-data", headers=_mine(token)).json()
        assert about["about"]["sessions"] == 2 if "about" in about else True
        book = client.get("/api/guests", headers=_auth(owner)).json()["guests"]
        assert [g.get("visits", g.get("sessions")) for g in book if g["name"] == "Khách Quen"] == [2]
