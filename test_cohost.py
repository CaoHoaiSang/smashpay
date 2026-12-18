"""Đợt 5.3: co-hosts. The owner gives an approved device the owner's rights (and takes them back)."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-cohost-")

from fastapi.testclient import TestClient

from api import routes_groups
from main import app


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _key(client, owner_token, label):
    devices = client.get("/api/group/devices", headers=_auth(owner_token)).json()
    return next(d["device_key"] for d in devices if d["label"] == label)


def test_owner_makes_a_co_host_and_takes_it_back():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Đồng Host"}).json()["token"]
        group = client.get("/api/group", headers=_auth(owner)).json()
        lan = _member_token(client, owner, group["invite_code"], "Máy của Lan")
        assert client.get("/api/group/devices", headers=_auth(lan)).status_code == 403
        key = _key(client, owner, "Máy của Lan")
        res = client.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "owner"})
        assert res.status_code == 200 and res.json()["role"] == "owner"
        assert client.get("/api/group/devices", headers=_auth(lan)).status_code == 200  # straight away
        assert client.get("/api/group", headers=_auth(lan)).json()["role"] == "owner"
        # Only Trưởng nhóm changes roles, and not on their own phone (a Phó nhóm is refused).
        own = next(d["device_key"] for d in client.get("/api/group/devices", headers=_auth(owner)).json() if d["is_current"])
        assert client.post(f"/api/group/devices/{own}/role", headers=_auth(owner), json={"role": "member"}).status_code == 400
        assert client.post(f"/api/group/devices/{key}/role", headers=_auth(lan), json={"role": "member"}).status_code == 403
        assert client.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "member"}).status_code == 200
        assert client.get("/api/group/devices", headers=_auth(lan)).status_code == 403
        # Bad role, another group's device.
        assert client.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "admin"}).status_code == 422
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.post(f"/api/group/devices/{key}/role", headers=_auth(other), json={"role": "owner"}).status_code == 404


def test_at_most_six_owner_devices(monkeypatch):
    monkeypatch.setattr(routes_groups, "MAX_OWNER_DEVICES", 2)
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Giới Hạn Host"}).json()["token"]
        group = client.get("/api/group", headers=_auth(owner)).json()
        for name in ("Máy A", "Máy B"):
            _member_token(client, owner, group["invite_code"], name)
        a, b = _key(client, owner, "Máy A"), _key(client, owner, "Máy B")
        assert client.post(f"/api/group/devices/{a}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200
        res = client.post(f"/api/group/devices/{b}/role", headers=_auth(owner), json={"role": "owner"})
        assert res.status_code == 409 and "2 máy chủ nhóm" in res.json()["detail"]
