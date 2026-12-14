"""Đợt 7: đăng nhập nhanh (Zalo / Facebook / Google) — optional for players, required for
hosts only when `features.host_login` is on. Providers are faked: no network."""

import os
import tempfile
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-auth-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from database import db_cursor
from main import app

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}
APP = {"X-SmashPay-App": "1"}
PEOPLE = {
    "zalo-code-sang": ("zalo", "z-1001", "Sang Zalo"),
    "google-code-sang": ("google", "g-2002", "Sang Google"),
    "google-code-lan": ("google", "g-3003", "Lan"),
    "zalo-code-minh": ("zalo", "z-4004", "Minh"),
}


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    from api.deps import reset_limiters

    reset_limiters()
    for prefix in ("ZALO_APP", "GOOGLE_CLIENT"):
        monkeypatch.setenv(f"SMASHPAY_{prefix}_ID", f"{prefix.lower()}-id")
        monkeypatch.setenv(f"SMASHPAY_{prefix}_SECRET", f"{prefix.lower()}-secret-value")
    monkeypatch.delenv("SMASHPAY_FACEBOOK_APP_ID", raising=False)
    monkeypatch.delenv("SMASHPAY_FACEBOOK_APP_SECRET", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)

    def fake_profile(provider, code, verifier):
        assert verifier, "the PKCE verifier from start must come back"
        if code not in PEOPLE or PEOPLE[code][0] != provider:
            raise login_providers.LoginError("bad code")
        _, subject, name = PEOPLE[code]
        return {"subject": subject, "name": name}

    monkeypatch.setattr(login_providers, "fetch_profile", fake_profile)
    yield


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, provider, code, tokens=(), next_path="/"):
    started = client.post("/api/auth/start", headers=APP, json={"provider": provider, "next": next_path, "tokens": list(tokens)})
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
    res = client.get(f"/api/auth/{provider}/callback", params={"code": code, "state": state}, follow_redirects=False)
    assert res.status_code == 303, res.text
    return res.headers["location"]


def _group(client, name):
    body = client.post("/api/groups", json={"name": name})
    assert body.status_code == 201, body.text
    return body.json()["token"], body.json()["group"]


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _add_member(client, token, name):
    res = client.post("/api/members", headers=_auth(token), json={"name": name})
    assert res.status_code in (200, 201), res.text
    return res.json()["id"]


def _switch_host_login(client, on):
    cfg = client.get("/api/admin/monetization", headers=ADMIN).json()["config"]
    res = client.put("/api/admin/monetization", headers=ADMIN, json={"features": {**cfg["features"], "host_login": on}})
    assert res.status_code == 200, res.text


def _accounts_count():
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM accounts")
        return int(cur.fetchone()["n"])


def test_buttons_only_for_registered_providers_and_no_secret_leaks():
    with TestClient(app) as client:
        body = client.get("/api/auth/providers").json()
        assert [p["id"] for p in body["providers"]] == ["zalo", "google"]  # Zalo first, Facebook not registered
        assert "secret" not in str(body)
        assert client.post("/api/auth/start", json={"provider": "zalo"}).status_code == 403  # no app header
        assert client.post("/api/auth/start", headers=APP, json={"provider": "facebook"}).status_code == 404
        url = client.post("/api/auth/start", headers=APP, json={"provider": "zalo"}).json()["url"]
        assert url.startswith("https://oauth.zaloapp.com/v4/permission?") and "code_challenge=" in url
        assert "secret" not in url
        g = client.post("/api/auth/start", headers=APP, json={"provider": "google"}).json()["url"]
        assert "code_challenge_method=S256" in g and "secret" not in g


def test_login_sets_an_httponly_cookie_and_keeps_no_raw_token():
    with TestClient(app) as client:
        assert client.get("/api/account").json() == {"account": None, "groups": []}
        res_loc = _login(client, "zalo", "zalo-code-sang", next_path="/?tab=stats")
        assert res_loc == "/?tab=stats&dang-nhap=ok"
        cookie = client.cookies.get("smashpay_login")
        assert cookie and len(cookie) > 30
        me = client.get("/api/account").json()
        assert me["account"]["name"] == "Sang Zalo"
        assert [m["provider"] for m in me["account"]["methods"]] == ["zalo"]
        with db_cursor() as cur:
            cur.execute("SELECT id FROM account_sessions")
            assert all(cookie not in row["id"] for row in cur.fetchall())
        # Log out ends the session on the server.
        assert client.post("/api/auth/logout", headers=APP).json()["ok"] is True
        assert client.get("/api/account").json()["account"] is None


def test_bad_or_reused_state_and_foreign_next_are_refused():
    with TestClient(app) as client:
        loc = client.get("/api/auth/zalo/callback", params={"code": "zalo-code-sang", "state": "made-up"}, follow_redirects=False)
        assert loc.headers["location"] == "/?dang-nhap=het-han"
        started = client.post("/api/auth/start", headers=APP, json={"provider": "zalo", "next": "//evil.example/x"}).json()
        state = parse_qs(urlparse(started["url"]).query)["state"][0]
        first = client.get("/api/auth/zalo/callback", params={"code": "zalo-code-sang", "state": state}, follow_redirects=False)
        assert first.headers["location"] == "/?dang-nhap=ok"  # never another site
        again = client.get("/api/auth/zalo/callback", params={"code": "zalo-code-sang", "state": state}, follow_redirects=False)
        assert again.headers["location"] == "/?dang-nhap=het-han"  # one use only
        started = client.post("/api/auth/start", headers=APP, json={"provider": "google"}).json()
        state = parse_qs(urlparse(started["url"]).query)["state"][0]
        bad = client.get("/api/auth/google/callback", params={"code": "nope", "state": state}, follow_redirects=False)
        assert bad.headers["location"] == "/?dang-nhap=loi"


def test_old_group_keeps_its_owner_and_the_first_host_login_claims_it():
    with TestClient(app) as phone:
        owner_token, group = _group(phone, "Nhóm Cũ Thử")
        untouched_token, _ = _group(phone, "Nhóm Không Ai Đăng Nhập")
        try:
            _switch_host_login(phone, True)
            # Switch on, nobody logged in yet: the old owner device still works as before.
            assert phone.get("/api/group/requests", headers=_auth(owner_token)).status_code == 200
            # The host logs in from that phone: the group is tied to the account.
            _login(phone, "zalo", "zalo-code-sang", tokens=[owner_token])
            linked = phone.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner_token}]}).json()
            assert [g["group_id"] for g in linked["groups"] if g["role"] == "owner"] == [group["id"]]
            assert phone.get("/api/group/requests", headers=_auth(owner_token)).status_code == 200

            with TestClient(app) as other:  # same owner device token, no login cookie
                refused = other.get("/api/group/requests", headers=_auth(owner_token))
                assert refused.status_code == 403 and refused.headers.get("x-smashpay-login") == "host"
                view = other.get("/api/group", headers=_auth(owner_token)).json()
                assert view["role"] == "member" and view["host_needs_login"] is True and "owner_code" not in view
                # Members and payments never need a login.
                assert other.get("/api/sessions", headers=_auth(owner_token)).status_code == 200
                # A group nobody has claimed keeps working without login.
                assert other.get("/api/group/requests", headers=_auth(untouched_token)).status_code == 200
                # New groups need a login while the switch is on.
                refused_new = other.post("/api/groups", json={"name": "Nhóm Mới"})
                assert refused_new.status_code == 403 and refused_new.headers.get("x-smashpay-login") == "host"
            made = phone.post("/api/groups", json={"name": "Nhóm Mới Có Chủ"})
            assert made.status_code == 201
            mine = phone.get("/api/account").json()["groups"]
            assert any(g["name"] == "Nhóm Mới Có Chủ" and g["role"] == "owner" for g in mine)
        finally:
            _switch_host_login(phone, False)
        # Switch off: the old device is a host again without logging in.
        with TestClient(app) as other:
            assert other.get("/api/group/requests", headers=_auth(owner_token)).status_code == 200


def test_player_keeps_name_and_groups_on_a_new_phone():
    with TestClient(app) as host:
        owner_token, group = _group(host, "Nhóm Đổi Máy")
        lan_id = _add_member(host, owner_token, "Lan")
    with TestClient(app) as old_phone:
        member_token = _member_token(old_phone, owner_token, group["invite_code"], "Máy Lan")
        _login(old_phone, "google", "google-code-lan", tokens=[member_token])
        linked = old_phone.post(
            "/api/account/link-device", headers=APP, json={"devices": [{"token": member_token, "member_id": lan_id}]}
        ).json()
        row = next(g for g in linked["groups"] if g["group_id"] == group["id"])
        assert row["role"] == "member" and row["member_id"] == lan_id and row["member_name"] == "Lan"
    with TestClient(app) as new_phone:
        assert _login(new_phone, "google", "google-code-lan") == "/?dang-nhap=ok"
        entered = new_phone.post(f"/api/account/groups/{group['id']}/enter", headers=APP)
        assert entered.status_code == 200, entered.text
        body = entered.json()
        assert body["group"]["role"] == "member" and body["member_id"] == lan_id
        assert new_phone.get("/api/group", headers=_auth(body["token"])).status_code == 200
        assert new_phone.post("/api/account/groups/999999/enter", headers=APP).status_code == 404


def test_second_login_method_on_the_same_phone_asks_before_merging():
    with TestClient(app) as phone:
        owner_token, group = _group(phone, "Nhóm Gộp")
        _login(phone, "zalo", "zalo-code-minh", tokens=[owner_token])
        phone.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner_token}]})
        phone.post("/api/auth/logout", headers=APP)
        before = _accounts_count()
        # Same phone, now Google (a new identity): no silent second account, a question.
        loc = _login(phone, "google", "google-code-sang", tokens=[owner_token])
        assert loc == "/?dang-nhap=gop"
        assert _accounts_count() == before
        ask = phone.get("/api/auth/merge").json()
        assert ask["provider"] == "google" and ask["into"]["name"] == "Minh" and ask["other"] is None
        done = phone.post("/api/auth/merge", headers=APP, json={"accept": True}).json()
        assert sorted(m["provider"] for m in done["account"]["methods"]) == ["google", "zalo"]
        assert _accounts_count() == before
        assert any(g["group_id"] == group["id"] for g in done["groups"])
        assert phone.get("/api/auth/merge").status_code == 404  # answered once


def test_saying_no_keeps_two_accounts_apart():
    with TestClient(app) as phone:
        owner_token, _ = _group(phone, "Nhóm Không Gộp")
        _login(phone, "zalo", "zalo-code-sang", tokens=[owner_token])
        phone.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner_token}]})
        sang = phone.get("/api/account").json()["account"]["id"]
        phone.post("/api/auth/logout", headers=APP)
        assert _login(phone, "google", "google-code-lan", tokens=[owner_token]) == "/?dang-nhap=gop"
        ask = phone.get("/api/auth/merge").json()
        assert ask["into"]["id"] == sang and ask["other"]["name"] == "Lan"  # Lan already has an account
        kept = phone.post("/api/auth/merge", headers=APP, json={"accept": False}).json()
        assert kept["account"]["name"] == "Lan" and kept["account"]["id"] != sang


def test_cohost_and_removal_follow_the_account():
    with TestClient(app) as host:
        owner_token, group = _group(host, "Nhóm Đồng Host")
        _login(host, "zalo", "zalo-code-sang", tokens=[owner_token])
        host.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner_token}]})
    with TestClient(app) as minh:
        member_token = _member_token(minh, owner_token, group["invite_code"], "Máy Minh")
        _login(minh, "zalo", "zalo-code-minh", tokens=[member_token])
        minh.post("/api/account/link-device", headers=APP, json={"devices": [{"token": member_token}]})
        devices = host.get("/api/group/devices", headers=_auth(owner_token))
        assert devices.status_code == 200, devices.text
        key = next(d["device_key"] for d in devices.json() if d["label"] == "Máy Minh")
        assert host.post(f"/api/group/devices/{key}/role", headers=_auth(owner_token), json={"role": "owner"}).status_code == 200
        mine = minh.get("/api/account").json()["groups"]
        assert next(g for g in mine if g["group_id"] == group["id"])["role"] == "owner"
        # A new phone of Minh opens the group as host.
        with TestClient(app) as minh_tablet:
            _login(minh_tablet, "zalo", "zalo-code-minh")
            entered = minh_tablet.post(f"/api/account/groups/{group['id']}/enter", headers=APP).json()
            assert entered["group"]["role"] == "owner"
        # Host takes Minh out: his account leaves the group on every phone.
        assert host.post(f"/api/group/devices/{key}/role", headers=_auth(owner_token), json={"role": "member"}).status_code == 200
        assert next(g for g in minh.get("/api/account").json()["groups"] if g["group_id"] == group["id"])["role"] == "member"
        tablet_key = next(
            d["device_key"]
            for d in host.get("/api/group/devices", headers=_auth(owner_token)).json()
            if d["label"].startswith("Minh")
        )
        assert host.delete(f"/api/group/devices/{tablet_key}", headers=_auth(owner_token)).status_code == 200
        assert any(g["group_id"] == group["id"] for g in minh.get("/api/account").json()["groups"])  # phone still in
        assert host.delete(f"/api/group/devices/{key}", headers=_auth(owner_token)).status_code == 200
        assert all(g["group_id"] != group["id"] for g in minh.get("/api/account").json()["groups"])
        assert minh.post(f"/api/account/groups/{group['id']}/enter", headers=APP).status_code == 404


def test_deleting_the_account_keeps_the_group_and_the_phone():
    with TestClient(app) as phone:
        owner_token, group = _group(phone, "Nhóm Xóa Tài Khoản")
        _login(phone, "zalo", "zalo-code-sang", tokens=[owner_token])
        phone.post("/api/account/link-device", headers=APP, json={"devices": [{"token": owner_token}]})
        assert phone.delete("/api/account").status_code == 403  # no app header
        assert phone.delete("/api/account", headers=APP).json()["ok"] is True
        assert phone.get("/api/account").json()["account"] is None
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM account_identities WHERE provider = 'zalo' AND subject = 'z-1001'")
            assert cur.fetchone()["n"] == 0
            cur.execute("SELECT COUNT(*) AS n FROM account_links WHERE group_id = ?", (group["id"],))
            assert cur.fetchone()["n"] == 0
        assert phone.get("/api/group", headers=_auth(owner_token)).json()["role"] == "owner"


def test_using_the_app_keeps_the_phone_logged_in():
    """Đợt 8.9: the server rolls the 180 days on use; the phone's cookie must roll with it."""
    import time

    from api.deps import LOGIN_SECONDS, login_session_id

    with TestClient(app) as phone:
        _login(phone, "google", "google-code-lan")
        first = phone.get("/api/account")
        assert first.status_code == 200 and "set-cookie" not in first.headers  # used just now: nothing to roll
        me = login_session_id(phone.cookies.get("smashpay_login"))
        with db_cursor() as cur:
            cur.execute("UPDATE account_sessions SET last_seen = ?, expires_at = ? WHERE id = ?", (time.time() - 7200, time.time() + 86400, me))
        later = phone.get("/api/account")
        assert later.status_code == 200
        cookie = later.headers.get("set-cookie", "")
        assert "smashpay_login=" in cookie and f"Max-Age={LOGIN_SECONDS}" in cookie and "HttpOnly" in cookie and "Path=/api" in cookie
        with db_cursor() as cur:
            cur.execute("SELECT expires_at FROM account_sessions WHERE id = ?", (me,))
            assert cur.fetchone()[0] > time.time() + LOGIN_SECONDS - 60
        # Long unused (past the expiry): logged out cleanly, and logging in again finds the same account.
        with db_cursor() as cur:
            cur.execute("UPDATE account_sessions SET expires_at = ? WHERE id = ?", (time.time() - 1, me))
        assert phone.get("/api/account").json().get("account") in (None, {})
        _login(phone, "google", "google-code-lan")
        assert phone.get("/api/account").json()["account"]["name"] == "Lan"
