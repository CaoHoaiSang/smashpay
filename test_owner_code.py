"""Mã chủ nhóm bị lộ (12/2026): POST /api/group/owner-code/rotate."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-owner-code-")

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


def test_rotating_the_owner_code_kills_the_old_one_and_keeps_hosts():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Đổi Mã Chủ"}).json()
        host = created["token"]
        old_code = created["group"]["owner_code"]
        invite = created["group"]["invite_code"]
        # A second host phone got in with the code before it leaked further.
        second = client.post("/api/groups/join", json={"code": old_code}).json()["token"]
        member = _member_token(client, host, invite, "Lan")

        assert client.post("/api/group/owner-code/rotate").status_code == 401
        assert client.post("/api/group/owner-code/rotate", headers=_auth(member)).status_code == 403

        res = client.post("/api/group/owner-code/rotate", headers=_auth(host))
        assert res.status_code == 200, res.text
        new_code = res.json()["owner_code"]
        assert new_code != old_code and len(new_code) == 10
        assert res.json()["invite_code"] == invite  # the invite link is untouched

        # The old code opens nothing; the new one makes a host.
        assert client.post("/api/groups/join", json={"code": old_code}).status_code == 404
        assert client.get("/api/groups/lookup", params={"code": old_code}).status_code == 404
        joined = client.post("/api/groups/join", json={"code": new_code})
        assert joined.status_code == 200 and joined.json()["group"]["role"] == "owner"

        # Phones that were hosts stay hosts and see the new code; members never see it.
        for token in (host, second):
            group = client.get("/api/group", headers=_auth(token)).json()
            assert group["role"] == "owner" and group["owner_code"] == new_code
        assert "owner_code" not in client.get("/api/group", headers=_auth(member)).json()

        # Members can still ask to join with the invite code.
        assert client.get("/api/groups/lookup", params={"code": invite}).json()["kind"] == "invite"
