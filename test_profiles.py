"""Avatars and "Hồ sơ của tôi" (17/12/2026).

- A profile needs a login; what is saved is cleaned; the photo is a square JPEG without its
  metadata, kept outside the database, never at a public address.
- In a group: anyone picks a character for a name nobody holds; once a logged-in person holds
  the name, only that person changes it and their profile avatar / photo shows. The host can
  take the photo off the name in the group. Other groups never get the photo.
- Tìm kèo: the profile goes along only when the person ticks it from their own login; the facts
  only when they allow it; "Báo ảnh không phù hợp" hides the photo for that group, three groups
  remove it. Deleting the login removes the profile and its photo. A backup never has it.
Providers are faked: no network."""

import base64
import os
import sqlite3
import tempfile
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-profiles-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from api import profiles
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

APP = {"X-SmashPay-App": "1"}
PEOPLE = {
    "code-hoang": ("google", "pg-hoang", "Trần Minh Hoàng", "h•••g@gmail.com"),
    "code-lan": ("google", "pg-lan", "Lan Anh", "l•••h@gmail.com"),
}


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_ID", "google_client-id")
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_SECRET", "google_client-secret-value")

    def fake_profile(provider, code, verifier):
        if code not in PEOPLE or PEOPLE[code][0] != provider:
            raise login_providers.LoginError("bad code")
        _, subject, name, hint = PEOPLE[code]
        return {"subject": subject, "name": name, "hint": hint}

    monkeypatch.setattr(login_providers, "fetch_profile", fake_profile)
    yield
    reset_limiters()


def _seg(marker, payload):
    return b"\xff" + bytes([marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def _jpeg(w=256, h=256):
    app1 = _seg(0xE1, b"Exif\x00\x00GPS-HANOI")
    app0 = _seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    sof = _seg(0xC0, b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    sos = _seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    return base64.b64encode(b"\xff\xd8" + app1 + app0 + sof + sos + b"\x12\x34" * 40 + b"\xff\xd9").decode()


def _auth(token, **more):
    return {"Authorization": f"Bearer {token}", **more}


def _login(client, code, tokens=()):
    started = client.post("/api/auth/start", headers=APP, json={"provider": "google", "next": "/", "tokens": list(tokens)})
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
    res = client.get("/api/auth/google/callback", params={"code": code, "state": state}, follow_redirects=False)
    assert res.status_code == 303, res.text


def _group(client, name):
    body = client.post("/api/groups", json={"name": name})
    assert body.status_code == 201, body.text
    return body.json()["token"], body.json()["group"]


def _member_token(client, owner_token, invite_code, label):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": label}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == label)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _add(client, token, name):
    res = client.post("/api/members", headers=_auth(token), json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _member(client, token, member_id):
    return next(m for m in client.get("/api/members", headers=_auth(token)).json() if m["id"] == member_id)


def _hold_name(host, owner, group, member_id, code="code-hoang"):
    """A logged-in phone takes the name and the host says yes."""
    phone = TestClient(app)
    token = _member_token(phone, owner, group["invite_code"], f"Máy {code}")
    _login(phone, code, tokens=[token])
    res = phone.post("/api/claims", headers=_auth(token, **APP, **{"X-Device-Key": f"dev-{code}-001"}), json={"member_id": member_id})
    assert res.status_code == 201, res.text
    waiting = host.get("/api/claims", headers=_auth(owner)).json()["pending"]
    claim = next(c for c in waiting if c["member_id"] == member_id)
    assert host.post(f"/api/claims/{claim['id']}/approve", headers=_auth(owner)).status_code == 200
    return phone, token


def test_a_profile_needs_a_login():
    with TestClient(app) as client:
        assert client.get("/api/profile").json() == {"logged_in": False}
        assert client.put("/api/profile", headers=APP, json={"level": "TB"}).status_code == 403
        assert client.post("/api/profile/photo", headers=APP, json={"photo": _jpeg()}).status_code == 403
        assert client.get("/api/profile/photo").status_code == 403


def test_what_is_saved_is_cleaned_and_the_photo_has_no_metadata():
    with TestClient(app) as client:
        _login(client, "code-hoang")
        # a write needs the app's own header (a form on another site cannot send it)
        assert client.put("/api/profile", json={"level": "TB"}).status_code == 403
        saved = client.put(
            "/api/profile",
            headers=APP,
            json={
                "avatar": "meo.9",
                "level": "XX",
                "plays": ["d", "x", "zz"],
                "area": "  Cầu   Giấy,  Hà Nội " + "x" * 80,
                "free_time": {"days": ["CN", "T3", "T9"], "parts": ["toi", "khuya"]},
                "intro": "Đánh vui,\n đúng giờ",
                "share_stats": False,
            },
        )
        assert saved.status_code == 200, saved.text
        p = saved.json()["profile"]
        assert p["avatar"] == "" and p["level"] == "" and p["plays"] == ["d", "x"]
        assert p["area"].startswith("Cầu Giấy, Hà Nội") and len(p["area"]) == 40
        # the first version's days + parts read as those parts on those days
        assert p["free_time"] == {"slots": ["T3:toi", "CN:toi"], "days": ["T3", "CN"], "parts": ["toi"]}
        assert p["intro"] == "Đánh vui, đúng giờ" and p["share_stats"] is False
        assert saved.json()["name"] == "Trần Minh Hoàng" and saved.json()["hint"] == "h•••g@gmail.com"
        assert client.put("/api/profile", headers=APP, json={"avatar": "cau.3", "level": "TB+"}).json()["profile"]["avatar"] == "cau.3"

        # photos: square JPEG only, metadata dropped, served to the owner only
        assert client.post("/api/profile/photo", headers=APP, json={"photo": _jpeg(320, 240)}).status_code == 400
        assert client.post("/api/profile/photo", headers=APP, json={"photo": base64.b64encode(b"<svg/>" * 20).decode()}).status_code == 400
        up = client.post("/api/profile/photo", headers=APP, json={"photo": _jpeg()})
        assert up.status_code == 200 and up.json()["profile"]["photo_v"]
        got = client.get("/api/profile/photo")
        assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
        assert b"GPS-HANOI" not in got.content and got.headers["cache-control"].startswith("private")
        assert TestClient(app).get("/api/profile/photo").status_code == 403
        with db_cursor() as cur:
            cur.execute("SELECT account_id, photo FROM account_profiles WHERE photo != ''")
            row = cur.fetchone()
        first = profiles.photo_path(row["account_id"], row["photo"])
        assert first.exists()
        # a new photo replaces the old file
        client.post("/api/profile/photo", headers=APP, json={"photo": _jpeg(300, 300)})
        assert not first.exists()
        gone = client.delete("/api/profile/photo", headers=APP)
        assert gone.status_code == 200 and gone.json()["profile"]["photo_v"] == ""
        assert client.get("/api/profile/photo").status_code == 404


def test_free_time_per_day_and_gender():
    """Owner, 17/12/2026 (mockup E4): "thứ 6 rảnh buổi sáng, thứ 7 rảnh buổi chiều" — free time is
    day × part cells; an optional gender makes "Đôi" read Đôi nam / Đôi nữ."""
    with TestClient(app) as client:
        _login(client, "code-hoang")
        saved = client.put(
            "/api/profile",
            headers=APP,
            json={"plays": ["s", "d"], "gender": "m", "free_time": {"slots": ["T7:chieu", "T6:sang", "T9:toi", "T6:khuya", "T3:toi"]}},
        )
        assert saved.status_code == 200, saved.text
        p = saved.json()["profile"]
        assert p["free_time"] == {"slots": ["T3:toi", "T6:sang", "T7:chieu"], "days": ["T3", "T6", "T7"], "parts": ["sang", "chieu", "toi"]}
        assert p["gender"] == "m" and p["plays"] == ["d", "s"]
        # a phone still on the older app sends no gender: it is kept, not wiped
        again = client.put("/api/profile", headers=APP, json={"plays": ["d"], "free_time": {"days": ["T5"], "parts": []}}).json()["profile"]
        assert again["gender"] == "m"
        assert again["free_time"]["slots"] == ["T5:sang", "T5:chieu", "T5:toi"]  # a day alone = the whole day
        # "Không nói" clears it; anything else is dropped
        assert client.put("/api/profile", headers=APP, json={"gender": ""}).json()["profile"]["gender"] == ""
        assert client.put("/api/profile", headers=APP, json={"gender": "x"}).json()["profile"]["gender"] == ""
        assert client.put("/api/profile", headers=APP, json={"free_time": {"slots": []}}).json()["profile"]["free_time"]["slots"] == []
        # a part alone = that part every day (what the first version showed for it)
        parts_only = client.put("/api/profile", headers=APP, json={"free_time": {"parts": ["toi"]}}).json()["profile"]["free_time"]
        assert parts_only["slots"] == [f"{d}:toi" for d in ("T2", "T3", "T4", "T5", "T6", "T7", "CN")]


def test_avatars_in_a_group_follow_who_holds_the_name():
    with TestClient(app) as host:
        owner, group = _group(host, "Nhóm Avatar")
        hoang = _add(host, owner, "Hoàng")
        binh = _add(host, owner, "Bình")
        member_phone = TestClient(app)
        member = _member_token(member_phone, owner, group["invite_code"], "Máy Bình")

        # nobody holds Bình: any phone of the group picks a character, junk is ignored
        assert member_phone.put(f"/api/members/{binh}/avatar", headers=_auth(member), json={"avatar": "ech.4"}).json()["avatar"] == "ech.4"
        row = _member(host, owner, binh)
        assert row["avatar"] == "ech.4" and row["photo_v"] == "" and row["avatar_locked"] is False
        assert member_phone.put(f"/api/members/{binh}/avatar", headers=_auth(member), json={"avatar": "<script>"}).json()["avatar"] == ""

        # Hoàng is held by a logged-in person: only that person changes the avatar
        phone, token = _hold_name(host, owner, group, hoang)
        assert host.put(f"/api/members/{hoang}/avatar", headers=_auth(owner), json={"avatar": "heo.1"}).status_code == 403
        assert member_phone.put(f"/api/members/{hoang}/avatar", headers=_auth(member), json={"avatar": "heo.1"}).status_code == 403
        mine = phone.put(f"/api/members/{hoang}/avatar", headers=_auth(token, **APP), json={"avatar": "vot.2"})
        assert mine.status_code == 200 and mine.json()["avatar"] == "vot.2"
        assert phone.get("/api/profile").json()["profile"]["avatar"] == "vot.2"  # it is their profile avatar too
        assert _member(host, owner, hoang)["avatar_locked"] is True

        # the profile photo shows on the held name, to this group's phones only
        assert phone.post("/api/profile/photo", headers=APP, json={"photo": _jpeg()}).status_code == 200
        assert _member(host, owner, hoang)["photo_v"]
        seen = member_phone.get(f"/api/members/{hoang}/photo", headers=_auth(member))
        assert seen.status_code == 200 and b"GPS-HANOI" not in seen.content
        assert member_phone.get(f"/api/members/{binh}/photo", headers=_auth(member)).status_code == 404
        other, _ = _group(TestClient(app), "Nhóm Khác")
        assert TestClient(app).get(f"/api/members/{hoang}/photo", headers=_auth(other)).status_code == 404

        # the host takes the photo off the name in this group (a member phone cannot)
        assert member_phone.post(f"/api/members/{hoang}/photo-hidden", headers=_auth(member), json={"hidden": True}).status_code == 403
        assert host.post(f"/api/members/{hoang}/photo-hidden", headers=_auth(owner), json={"hidden": True}).status_code == 200
        assert _member(host, owner, hoang)["photo_v"] == ""
        assert member_phone.get(f"/api/members/{hoang}/photo", headers=_auth(member)).status_code == 404
        host.post(f"/api/members/{hoang}/photo-hidden", headers=_auth(owner), json={"hidden": False})
        assert _member(host, owner, hoang)["photo_v"]

        # the person lets the name go: the group's own pick shows again, the photo does not
        assert phone.post("/api/claims/mine/release", headers=_auth(token, **APP, **{"X-Device-Key": "dev-code-hoang-001"})).status_code == 200
        row = _member(host, owner, hoang)
        assert row["photo_v"] == "" and row["avatar_locked"] is False
        assert member_phone.get(f"/api/members/{hoang}/photo", headers=_auth(member)).status_code == 404

        # a backup never carries a profile
        backup = host.get("/api/group/backup", headers=_auth(owner))
        assert backup.status_code == 200
        path = os.path.join(tempfile.mkdtemp(), "b.db")
        with open(path, "wb") as fh:
            fh.write(backup.content)
        db = sqlite3.connect(path)
        try:
            assert db.execute("SELECT COUNT(*) FROM account_profiles").fetchone()[0] == 0
            assert db.execute("SELECT COUNT(*) FROM profile_photo_reports").fetchone()[0] == 0
        finally:
            db.close()


def test_facts_count_only_what_the_app_recorded():
    with TestClient(app) as host:
        owner, group = _group(host, "Nhóm Số Liệu")
        hoang = _add(host, owner, "Hoàng")
        lan = _add(host, owner, "Lan")
        for day in ("2026-11-03", "2026-11-10", "2026-12-01"):
            res = host.post("/api/sessions", headers=_auth(owner), json={"title": "Tối", "played_at": day, "participant_ids": [hoang, lan]})
            assert res.status_code == 201, res.text
        phone, token = _hold_name(host, owner, group, hoang)
        facts = phone.get("/api/profile").json()["facts"]
        assert facts["sessions"] == 3 and facts["groups"] == 1 and facts["late"] == 0 and facts["no_show"] == 0
        assert facts["since"] <= "2026-11"
        text = str(phone.get("/api/profile").json())
        assert "Nhóm Số Liệu" not in text and "Lan" not in text


def test_tim_keo_host_sees_the_profile_only_when_sent(monkeypatch):
    import api.routes_keo as routes_keo

    monkeypatch.setattr(routes_keo, "feature_on", lambda name: name == "open_discovery")
    routes_keo.reset_keo_limiters()
    day = (date.today() + timedelta(days=3)).isoformat()

    def listed_sheet(client, name):
        owner, _ = _group(client, name)
        sheet = client.post(
            "/api/signups", headers=_auth(owner),
            json={"title": f"Kèo {name}", "date": day, "time": "19:00", "venue": "Sân Cầu Giấy", "slots": 4},
        ).json()
        res = client.put(f"/api/signups/{sheet['id']}/keo", headers=_auth(owner), json={"listed": True})
        assert res.status_code == 200, res.text
        keo_token = next(i for i in client.get("/api/keo").json()["items"] if i["title"] == f"Kèo {name}")["keo_token"]
        return owner, sheet["id"], keo_token

    with TestClient(app) as host:
        owner, sid, keo_token = listed_sheet(host, "Kèo Hồ Sơ")
        stranger = TestClient(app)
        _login(stranger, "code-lan")
        stranger.put("/api/profile", headers=APP, json={"avatar": "tho.3", "level": "TB+", "plays": ["d"], "gender": "f", "area": "Cầu Giấy", "intro": "Đánh vui", "free_time": {"slots": ["T6:sang"]}})
        stranger.post("/api/profile/photo", headers=APP, json={"photo": _jpeg()})

        # not ticked → nothing goes along
        ask = stranger.post(f"/api/keo/{keo_token}/requests", headers=APP, json={"name": "Lan Anh", "device_key": "lan-device-0001"})
        assert ask.status_code == 201
        pending = host.get("/api/keo/host", headers=_auth(owner)).json()["sheets"][str(sid)]["pending"]
        assert pending[0]["profile"] is None
        rid = pending[0]["id"]
        assert host.get(f"/api/keo/host/requests/{rid}/profile", headers=_auth(owner)).status_code == 404
        stranger.post(f"/api/keo/requests/{rid}/cancel", json={"device_key": "lan-device-0001"})

        # ticked, from the person's own login
        ask = stranger.post(
            f"/api/keo/{keo_token}/requests", headers=APP,
            json={"name": "Lan Anh", "device_key": "lan-device-0001", "with_profile": True},
        )
        assert ask.status_code == 201, ask.text
        pending = host.get("/api/keo/host", headers=_auth(owner)).json()["sheets"][str(sid)]["pending"]
        card = pending[0]["profile"]
        assert card["avatar"] == "tho.3" and card["level"] == "TB+" and card["plays"] == ["d"] and card["photo_v"]
        assert card["gender"] == "f"  # so the host reads "Đôi nữ"
        assert card["facts"] is not None and "intro" not in card
        rid = pending[0]["id"]
        full = host.get(f"/api/keo/host/requests/{rid}/profile", headers=_auth(owner)).json()["profile"]
        assert full["intro"] == "Đánh vui" and full["free_time"]["slots"] == ["T6:sang"]
        assert "l•••h" not in str(full) and "pg-lan" not in str(full)
        assert host.get(f"/api/keo/host/requests/{rid}/photo", headers=_auth(owner)).status_code == 200
        # a member phone of the group, or another group's host, cannot look
        other_owner, _ = _group(TestClient(app), "Nhóm Lạ")
        assert TestClient(app).get(f"/api/keo/host/requests/{rid}/profile", headers=_auth(other_owner)).status_code == 404

        # no facts when the person said no
        stranger.put("/api/profile", headers=APP, json={"avatar": "tho.3", "level": "TB+", "share_stats": False})
        assert host.get(f"/api/keo/host/requests/{rid}/profile", headers=_auth(owner)).json()["profile"]["facts"] is None

        # a phone without a login cannot attach anything
        anon = TestClient(app)
        anon.post(f"/api/keo/{keo_token}/requests", headers=APP, json={"name": "Tuấn", "device_key": "tuan-device-001", "with_profile": True})
        tuan = next(r for r in host.get("/api/keo/host", headers=_auth(owner)).json()["sheets"][str(sid)]["pending"] if r["name"] == "Tuấn")
        assert tuan["profile"] is None

        # "Báo ảnh không phù hợp": gone for this group at once
        assert host.post(f"/api/keo/host/requests/{rid}/report-photo", headers=_auth(owner)).json() == {"ok": True, "removed": False}
        assert host.get(f"/api/keo/host/requests/{rid}/photo", headers=_auth(owner)).status_code == 404
        assert host.get(f"/api/keo/host/requests/{rid}/profile", headers=_auth(owner)).json()["profile"]["photo_v"] == ""
        assert stranger.get("/api/profile").json()["profile"]["photo_v"]  # still theirs elsewhere

        # hosts of three different groups → the photo is removed from the profile
        removed = False
        for n in (2, 3):
            o, s, k = listed_sheet(host, f"Kèo Báo {n}")
            stranger.post(f"/api/keo/{k}/requests", headers=APP, json={"name": "Lan Anh", "device_key": "lan-device-0001", "with_profile": True})
            r = host.get("/api/keo/host", headers=_auth(o)).json()["sheets"][str(s)]["pending"][0]["id"]
            removed = host.post(f"/api/keo/host/requests/{r}/report-photo", headers=_auth(o)).json()["removed"]
        assert removed is True
        assert stranger.get("/api/profile").json()["profile"]["photo_v"] == ""


def test_deleting_the_login_removes_the_profile_and_photo():
    with TestClient(app) as client:
        _login(client, "code-hoang")
        client.put("/api/profile", headers=APP, json={"level": "TB"})
        client.post("/api/profile/photo", headers=APP, json={"photo": _jpeg()})
        with db_cursor() as cur:
            cur.execute("SELECT account_id FROM account_profiles WHERE photo != '' ORDER BY rowid DESC LIMIT 1")
            account_id = int(cur.fetchone()["account_id"])
        folder = profiles.AVATARS_DIR / str(account_id)
        assert folder.exists()
        assert client.delete("/api/account", headers=APP).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM account_profiles WHERE account_id = ?", (account_id,))
            assert cur.fetchone()["n"] == 0
        assert not folder.exists()


def test_the_cover_is_a_drawn_one_or_your_own_16_9_photo():
    with TestClient(app) as client:
        _login(client, "code-hoang")
        saved = client.put("/api/profile", headers=APP, json={"level": "TB", "cover": "dem"}).json()["profile"]
        assert saved["cover"] == "dem" and saved["cover_v"] == ""
        assert client.put("/api/profile", headers=APP, json={"cover": "../x"}).json()["profile"]["cover"] == ""
        # own photo: a 16:9 JPEG only, metadata gone, never at a public address
        assert client.post("/api/profile/cover", headers=APP, json={"photo": _jpeg(256, 256)}).status_code == 400
        assert client.post("/api/profile/cover", headers=APP, json={"photo": _jpeg(2000, 1125)}).status_code == 400
        first = client.post("/api/profile/cover", headers=APP, json={"photo": _jpeg(1280, 720)})
        assert first.status_code == 200, first.text
        v1 = first.json()["profile"]["cover_v"]
        got = client.get("/api/profile/cover")
        assert got.status_code == 200 and b"GPS-HANOI" not in got.content
        assert TestClient(app).get("/api/profile/cover").status_code == 403
        v2 = client.post("/api/profile/cover", headers=APP, json={"photo": _jpeg(640, 360)}).json()["profile"]["cover_v"]
        assert v2 and v2 != v1
        with db_cursor() as cur:
            cur.execute("SELECT account_id, cover_photo FROM account_profiles WHERE cover_photo != '' ORDER BY rowid DESC LIMIT 1")
            row = cur.fetchone()
        folder = profiles.AVATARS_DIR / str(row["account_id"])
        assert sorted(p.name for p in folder.iterdir() if p.name.startswith("c")) == [row["cover_photo"]]  # the old one is gone
        assert client.delete("/api/profile/cover", headers=APP).json()["profile"]["cover_v"] == ""
        assert client.get("/api/profile/cover").status_code == 404


def test_your_stories_stay_on_your_profile_when_pinned():
    from api import routes_stories

    with TestClient(app) as host:
        owner, group = _group(host, "Nhóm Tin Hồ Sơ")
        hoang = _add(host, owner, "Hoàng")
        phone, token = _hold_name(host, owner, group, hoang)
        posted = []
        for i in range(4):
            res = phone.post(
                "/api/stories", headers=_auth(token, **APP), json={"member_id": hoang, "caption": f"Tin {i}", "photo": _jpeg(600, 600)}
            )
            assert res.status_code == 200, res.text
            posted.append(res.json()["id"])
        mine = phone.get("/api/profile/stories").json()
        assert [s["id"] for s in mine["stories"]] == posted[::-1] and mine["max_pins"] == 3
        assert all(s["alive"] and not s["pinned"] and s["group_name"] == "Nhóm Tin Hồ Sơ" for s in mine["stories"])
        assert phone.get(f"/api/profile/stories/{posted[0]}/photo").status_code == 200
        # another login sees none of it
        other = TestClient(app)
        _login(other, "code-lan")
        assert other.get("/api/profile/stories").json()["stories"] == []
        assert other.get(f"/api/profile/stories/{posted[0]}/photo").status_code == 404
        assert other.post(f"/api/profile/stories/{posted[0]}/pin", headers=APP, json={"pinned": True}).status_code == 404
        # pin three, the fourth is one too many
        for sid in posted[:3]:
            assert phone.post(f"/api/profile/stories/{sid}/pin", headers=APP, json={"pinned": True}).status_code == 200
        assert phone.post(f"/api/profile/stories/{posted[3]}/pin", headers=APP, json={"pinned": True}).status_code == 409
        order = phone.get("/api/profile/stories").json()["stories"]
        assert [s["pinned"] for s in order] == [True, True, True, False]
        # 24 hours later: the group no longer sees them, the pinned ones stay on the profile
        with db_cursor() as cur:
            cur.execute("UPDATE group_stories SET expires_at = '2000-01-01 00:00:00' WHERE id IN (%s)" % ",".join(map(str, posted)))
        group_view = host.get("/api/stories", headers=_auth(owner)).json()
        assert all(st["id"] not in posted for p in group_view["people"] for st in p["stories"])
        assert host.get(f"/api/stories/{posted[0]}/photo", headers=_auth(owner)).status_code == 404
        left = phone.get("/api/profile/stories").json()["stories"]
        assert sorted(s["id"] for s in left) == sorted(posted[:3]) and not any(s["alive"] for s in left)
        assert phone.get(f"/api/profile/stories/{posted[1]}/photo").status_code == 200
        # an expired story cannot be pinned again once let go
        assert phone.post(f"/api/profile/stories/{posted[2]}/pin", headers=APP, json={"pinned": False}).status_code == 200
        assert [s["id"] for s in phone.get("/api/profile/stories").json()["stories"]].count(posted[2]) == 0
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM group_stories WHERE id = ?", (posted[2],))
            assert cur.fetchone()["n"] == 0
        # delete your own
        assert phone.delete(f"/api/profile/stories/{posted[1]}", headers=APP).status_code == 200
        assert [s["id"] for s in phone.get("/api/profile/stories").json()["stories"]] == [posted[0]]
        # let the name go → the pin no longer keeps it
        assert phone.post("/api/claims/mine/release", headers=_auth(token, **APP, **{"X-Device-Key": "dev-code-hoang-001"})).status_code == 200
        with db_cursor() as cur:
            routes_stories.sweep(cur)
            cur.execute("SELECT COUNT(*) AS n FROM group_stories WHERE id = ?", (posted[0],))
            assert cur.fetchone()["n"] == 0


def test_the_host_of_a_keo_sees_the_cover_and_a_report_takes_it_off(monkeypatch):
    import api.routes_keo as routes_keo

    monkeypatch.setattr(routes_keo, "feature_on", lambda name: name == "open_discovery")
    routes_keo.reset_keo_limiters()
    day = (date.today() + timedelta(days=4)).isoformat()
    with TestClient(app) as host:
        owner, _ = _group(host, "Kèo Ảnh Bìa")
        sheet = host.post(
            "/api/signups", headers=_auth(owner),
            json={"title": "Kèo Ảnh Bìa", "date": day, "time": "19:00", "venue": "Sân Mỹ Đình", "slots": 4},
        ).json()
        host.put(f"/api/signups/{sheet['id']}/keo", headers=_auth(owner), json={"listed": True})
        keo_token = next(i for i in host.get("/api/keo").json()["items"] if i["title"] == "Kèo Ảnh Bìa")["keo_token"]
        stranger = TestClient(app)
        _login(stranger, "code-lan")
        stranger.put("/api/profile", headers=APP, json={"level": "TB", "cover": "la"})
        stranger.post("/api/profile/cover", headers=APP, json={"photo": _jpeg(1280, 720)})
        stranger.post(f"/api/keo/{keo_token}/requests", headers=APP, json={"name": "Lan Anh", "device_key": "lan-device-0009", "with_profile": True})
        req = host.get("/api/keo/host", headers=_auth(owner)).json()["sheets"][str(sheet["id"])]["pending"][0]
        assert req["profile"]["cover"] == "la" and req["profile"]["cover_v"]
        assert host.get(f"/api/keo/host/requests/{req['id']}/cover", headers=_auth(owner)).status_code == 200
        host.post(f"/api/keo/host/requests/{req['id']}/report-photo", headers=_auth(owner))
        assert host.get(f"/api/keo/host/requests/{req['id']}/cover", headers=_auth(owner)).status_code == 404
        assert host.get(f"/api/keo/host/requests/{req['id']}/profile", headers=_auth(owner)).json()["profile"]["cover_v"] == ""


def test_your_tin_on_the_profile_shows_icons_viewers_and_replies():
    """L3 (19/12/2026): the profile viewer shows what Thành tích shows the poster."""
    with TestClient(app) as host:
        owner, group = _group(host, "Nhóm Tin L3")
        hoang = _add(host, owner, "Hoàng")
        lan = _add(host, owner, "Lan")
        phone, token = _hold_name(host, owner, group, hoang)
        res = phone.post("/api/stories", headers=_auth(token, **APP), json={"member_id": hoang, "caption": "Tối nay", "photo": _jpeg(600, 600)})
        assert res.status_code == 200, res.text
        sid = res.json()["id"]
        assert host.post(f"/api/stories/{sid}/view", headers=_auth(owner), json={"member_id": lan}).status_code == 200
        assert host.post(f"/api/stories/{sid}/react", headers=_auth(owner), json={"kind": "fire", "member_id": lan}).status_code == 200
        assert host.post(f"/api/stories/{sid}/reply", headers=_auth(owner), json={"text": "Đẹp quá", "member_id": lan}).status_code == 200
        st = phone.get("/api/profile/stories").json()["stories"][0]
        assert st["viewers"] == ["Lan"]
        assert st["reactions"] == {"fire": 1, "cup": 0}
        assert [(r["name"], r["text"]) for r in st["replies"]] == [("Lan", "Đẹp quá")]
        # another login never gets them
        other = TestClient(app)
        _login(other, "code-lan")
        assert other.get("/api/profile/stories").json()["stories"] == []
