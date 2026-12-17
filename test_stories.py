"""17/12/2026 Tin của nhóm: one photo + one line, only the group sees it, gone after 24 hours,
replies go to the poster alone (api/routes_stories.py)."""

import base64
import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-stories-")

import pytest
from fastapi.testclient import TestClient

from api import routes_stories
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


def _seg(marker, payload):
    return b"\xff" + bytes([marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def _jpeg(w=320, h=320, exif=True):
    """A tiny but well-formed JPEG: SOI, (EXIF with a fake GPS tag), JFIF, SOF0, SOS, data, EOI."""
    app1 = _seg(0xE1, b"Exif\x00\x00GPS-HANOI")
    app0 = _seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    sof = _seg(0xC0, b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    sos = _seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    return b"\xff\xd8" + (app1 if exif else b"") + app0 + sof + sos + b"\x12\x34" * 40 + b"\xff\xd9"


def _b64(raw):
    return base64.b64encode(raw).decode()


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


def _group(client, name):
    host = client.post("/api/groups", json={"name": name}).json()["token"]
    invite = client.get("/api/group", headers=_auth(host)).json()["invite_code"]
    lan = client.post("/api/members", json={"name": "Lan"}, headers=_auth(host)).json()["id"]
    hoang = client.post("/api/members", json={"name": "Hoàng"}, headers=_auth(host)).json()["id"]
    return host, invite, lan, hoang


def test_clean_jpeg_drops_exif_and_reads_size():
    clean, w, h = routes_stories.clean_jpeg(_jpeg(640, 480))
    assert (w, h) == (640, 480)
    assert b"Exif" not in clean and b"GPS" not in clean and b"JFIF" in clean
    for bad in (b"GIF89a" + b"\x00" * 80, _jpeg()[:-60], b"\xff\xd8" + b"\x00" * 80):
        with pytest.raises(ValueError):
            routes_stories.clean_jpeg(bad)


def test_post_view_react_reply_and_privacy():
    with TestClient(app) as client:
        host, invite, lan, hoang = _group(client, "CLB Tin")
        phone = _member_token(client, host, invite, "Máy của Lan")

        res = client.post("/api/stories", json={"member_id": lan, "caption": "  Tối nay   3 sân kín người ", "photo": _b64(_jpeg())}, headers=_auth(phone))
        assert res.status_code == 200, res.text
        sid = res.json()["id"]

        photo = client.get(f"/api/stories/{sid}/photo", headers=_auth(host))
        assert photo.status_code == 200 and photo.headers["content-type"] == "image/jpeg"
        assert b"Exif" not in photo.content and photo.headers["x-content-type-options"] == "nosniff"
        assert client.get(f"/api/stories/{sid}/photo").status_code == 401  # never public

        # another group never sees it
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get(f"/api/stories/{sid}/photo", headers=_auth(other)).status_code == 404
        assert client.get("/api/stories", headers=_auth(other)).json()["people"] == []

        seen = client.get("/api/stories", headers=_auth(host)).json()["people"][0]
        assert seen["name"] == "Lan" and seen["unseen"] is True
        assert seen["stories"][0]["caption"] == "Tối nay 3 sân kín người"

        assert client.post(f"/api/stories/{sid}/view", json={"member_id": hoang}, headers=_auth(host)).status_code == 200
        r = client.post(f"/api/stories/{sid}/react", json={"member_id": hoang, "kind": "fire"}, headers=_auth(host)).json()
        assert r == {"on": True, "reactions": {"fire": 1, "cup": 0}}
        assert client.post(f"/api/stories/{sid}/react", json={"kind": "fire"}, headers=_auth(host)).json()["on"] is False
        client.post(f"/api/stories/{sid}/react", json={"kind": "cup"}, headers=_auth(host))
        assert client.post(f"/api/stories/{sid}/react", json={"kind": "heart"}, headers=_auth(host)).status_code == 400
        assert client.post(f"/api/stories/{sid}/react", json={"kind": "fire"}, headers=_auth(phone)).status_code == 400  # own story
        assert client.post(f"/api/stories/{sid}/reply", json={"member_id": hoang, "text": "Đẹp quá!"}, headers=_auth(host)).status_code == 200

        mine = client.get("/api/stories", headers=_auth(phone)).json()["people"][0]["stories"][0]
        assert mine["mine"] and mine["viewers"] == ["Hoàng"] and mine["reactions"] == {"fire": 0, "cup": 1}
        assert [r["text"] for r in mine["replies"]] == ["Đẹp quá!"]

        # a third phone sees the count and who looked, never the reply
        third = _member_token(client, host, invite, "Máy thứ ba")
        theirs = client.get("/api/stories", headers=_auth(third)).json()["people"][0]["stories"][0]
        assert theirs["replies"] == [] and theirs["seen"] is False and theirs["can_delete"] is False
        assert client.delete(f"/api/stories/{sid}", headers=_auth(third)).status_code == 403

        # a group backup never carries stories, and so never the private reply
        backup = client.get("/api/group/backup", headers=_auth(host))
        assert backup.status_code == 200
        assert "Đẹp quá!".encode("utf-8") not in backup.content
        assert "3 sân kín người".encode("utf-8") not in backup.content

        # the host removes it: file gone too
        with db_cursor() as cur:
            cur.execute("SELECT photo FROM group_stories WHERE id = ?", (sid,))
            name = cur.fetchone()["photo"]
        gid = client.get("/api/group", headers=_auth(host)).json()["id"]
        path = routes_stories._photo_path(gid, name)
        assert path.exists()
        assert client.delete(f"/api/stories/{sid}", headers=_auth(host)).status_code == 200
        assert not path.exists()
        assert client.get(f"/api/stories/{sid}/photo", headers=_auth(phone)).status_code == 404


def test_expiry_limits_and_bad_input():
    with TestClient(app) as client:
        host, invite, lan, hoang = _group(client, "CLB Hết Hạn")
        assert client.post("/api/stories", json={"member_id": lan, "photo": _b64(b"GIF89a" * 30)}, headers=_auth(host)).status_code == 400
        assert client.post("/api/stories", json={"member_id": 999999, "photo": _b64(_jpeg())}, headers=_auth(host)).status_code == 400
        ids = [client.post("/api/stories", json={"member_id": lan, "photo": _b64(_jpeg())}, headers=_auth(host)).json()["id"] for _ in range(routes_stories.MAX_PER_PHONE)]
        assert client.post("/api/stories", json={"member_id": lan, "photo": _b64(_jpeg())}, headers=_auth(host)).status_code == 409
        assert client.get("/api/stories", headers=_auth(host)).json()["left"] == 0

        # 24 hours later: swept with its file
        with db_cursor() as cur:
            cur.execute("SELECT photo FROM group_stories WHERE id = ?", (ids[0],))
            name = cur.fetchone()["photo"]
            cur.execute("UPDATE group_stories SET expires_at = '2000-01-01 00:00:00' WHERE id = ?", (ids[0],))
        gid = client.get("/api/group", headers=_auth(host)).json()["id"]
        people = client.get("/api/stories", headers=_auth(host)).json()["people"]
        assert ids[0] not in [s["id"] for p in people for s in p["stories"]]
        assert not routes_stories._photo_path(gid, name).exists()
        assert client.post(f"/api/stories/{ids[0]}/view", json={}, headers=_auth(host)).status_code == 404
