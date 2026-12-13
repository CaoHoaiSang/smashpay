"""Đợt 8.5 Hàng chờ chung trên mọi máy."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-board-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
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


def test_two_phones_see_the_same_queue_and_never_overwrite_blindly():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Hàng Chờ"}).json()
        host = created["token"]
        invite = client.get("/api/group", headers=_auth(host)).json()["invite_code"]
        phone = _member_token(client, host, invite, "Máy sân 2")

        empty = client.get("/api/pairing-board", headers=_auth(phone)).json()
        assert empty["data"] is None and empty["version"] == 0

        tonight = {"present": [1, 2, 3, 4, 5], "courts": 1, "mode": "doubles", "round": 1, "sat_out": {"5": 1}, "played": {"1": 1}, "locked": True}
        first = client.put("/api/pairing-board", headers=_auth(host), json={"data": tonight, "base_version": 0})
        assert first.status_code == 200 and first.json()["version"] == 1

        seen = client.get("/api/pairing-board", headers=_auth(phone)).json()
        assert seen["version"] == 1 and seen["data"]["round"] == 1 and seen["data"]["sat_out"] == {"5": 1}
        assert seen["data"]["day"] == seen["day"]

        # The phone writes on top of version 1; the host, still on version 1, writes too: 409 + newer board.
        assert client.put("/api/pairing-board", headers=_auth(phone), json={"data": {**tonight, "round": 2}, "base_version": 1}).json()["version"] == 2
        late = client.put("/api/pairing-board", headers=_auth(host), json={"data": {**tonight, "round": 9}, "base_version": 1})
        assert late.status_code == 409 and late.json()["board"]["data"]["round"] == 2
        assert client.get("/api/pairing-board", headers=_auth(host)).json()["data"]["round"] == 2

        # Too big is refused; another group never sees it.
        huge = {"partners": [[i, i + 1] for i in range(9000)]}
        assert client.put("/api/pairing-board", headers=_auth(host), json={"data": huge, "base_version": 2}).status_code == 413
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get("/api/pairing-board", headers=_auth(other)).json()["data"] is None
        assert client.get("/api/pairing-board").status_code == 401


def test_yesterday_s_board_reads_as_empty():
    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Hôm Qua"}).json()["token"]
        client.put("/api/pairing-board", headers=_auth(host), json={"data": {"round": 5}, "base_version": 0})
        group_id = client.get("/api/group", headers=_auth(host)).json()["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE pairing_boards SET day = '2020-01-01' WHERE group_id = ?", (group_id,))
        board = client.get("/api/pairing-board", headers=_auth(host)).json()
        assert board["data"] is None
        # A new evening starts from any version.
        assert client.put("/api/pairing-board", headers=_auth(host), json={"data": {"round": 1}, "base_version": 0}).status_code == 200
