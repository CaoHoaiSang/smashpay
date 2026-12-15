"""Site owner removes a group from /quan-tri when no device holds its host rights."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-admin-group-delete-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def _group_with_session(client, name):
    group = _ok(client.post("/api/groups", json={"name": name}), 201)
    auth = {"Authorization": f"Bearer {group['token']}"}
    a = _ok(client.post("/api/members", json={"name": "An"}, headers=auth), 201)
    b = _ok(client.post("/api/members", json={"name": "Bình"}, headers=auth), 201)
    _ok(client.post("/api/sessions", json={"title": "Tối", "played_at": "2026-12-14", "participant_ids": [a["id"], b["id"]]}, headers=auth), 201)
    return group


def test_find_needs_admin_and_exact_name():
    client = TestClient(app)
    group = _group_with_session(client, "TEST Xoá Quản Trị")
    _group_with_session(client, "TEST Xoá Quản Trị khác")

    assert client.get("/api/admin/groups/find", params={"name": "TEST Xoá Quản Trị"}).status_code == 401
    assert client.get("/api/admin/groups/find", params={"name": "x"}, headers=ADMIN).status_code == 400

    found = _ok(client.get("/api/admin/groups/find", params={"name": "  TEST Xoá Quản Trị "}, headers=ADMIN))["items"]
    assert [g["id"] for g in found] == [group["group"]["id"]]
    assert found[0]["sessions"] == 1 and found[0]["members"] == 2 and found[0]["devices"] >= 1
    assert "invite_code" not in found[0] and "owner_code" not in found[0]

    # A part of a name finds nothing: the page cannot browse groups.
    assert _ok(client.get("/api/admin/groups/find", params={"name": "TEST"}, headers=ADMIN))["items"] == []


def test_delete_needs_exact_name_and_removes_only_that_group():
    client = TestClient(app)
    doomed = _group_with_session(client, "TEST Nhóm bỏ")
    kept = _group_with_session(client, "TEST Nhóm giữ")
    gid = doomed["group"]["id"]

    assert client.request("DELETE", f"/api/admin/groups/{gid}", json={"confirm_name": "TEST Nhóm bỏ"}).status_code == 401
    assert client.request("DELETE", f"/api/admin/groups/{gid}", json={"confirm_name": "TEST nhóm bỏ"}, headers=ADMIN).status_code == 400

    res = _ok(client.request("DELETE", f"/api/admin/groups/{gid}", json={"confirm_name": "TEST Nhóm bỏ"}, headers=ADMIN))
    assert res["deleted"] == {"sessions": 1, "members": 2, "matches": 0}

    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM groups WHERE id = ?", (gid,))
        assert cur.fetchone()["n"] == 0
        cur.execute("SELECT COUNT(*) AS n FROM sessions WHERE group_id = ?", (gid,))
        assert cur.fetchone()["n"] == 0
        cur.execute("SELECT COUNT(*) AS n FROM access_tokens WHERE group_id = ?", (gid,))
        assert cur.fetchone()["n"] == 0

    # The old token no longer opens anything; the other group is untouched.
    assert client.get("/api/group", headers={"Authorization": f"Bearer {doomed['token']}"}).status_code == 401
    assert _ok(client.get("/api/group", headers={"Authorization": f"Bearer {kept['token']}"}))["name"] == "TEST Nhóm giữ"
    assert client.request("DELETE", f"/api/admin/groups/{gid}", json={"confirm_name": "TEST Nhóm bỏ"}, headers=ADMIN).status_code == 404


def test_delete_needs_a_long_admin_key(monkeypatch):
    client = TestClient(app)
    group = _group_with_session(client, "TEST Khoá ngắn")
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "short")
    res = client.request("DELETE", f"/api/admin/groups/{group['group']['id']}", json={"confirm_name": "TEST Khoá ngắn"}, headers={"X-Admin-Key": "short"})
    assert res.status_code == 403
