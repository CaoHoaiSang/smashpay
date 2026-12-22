"""Nhận tên trong nhóm sau khi đăng nhập (15/12/2026).

- A logged-in person takes a name; nothing changes until a host says yes.
- After the yes only that person changes the account money for the name is sent to.
  A host can take the claim away (the earlier account comes back) but not type over it.
- A wrong yes can be undone three ways: the person, a host, the real owner asking.
- A member phone never learns who holds a name. Other groups cannot touch any of it.
Providers are faked: no network."""

import os
import sqlite3
import tempfile
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-claims-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from api import name_claims
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

APP = {"X-SmashPay-App": "1"}
PEOPLE = {
    "code-hoang": ("google", "g-hoang", "Trần Minh Hoàng", "h•••g@gmail.com"),
    "code-trang": ("google", "g-trang", "Lê Thu Trang", "t•••g@gmail.com"),
    "code-host": ("google", "g-host", "Anh Sang", "s•••g@gmail.com"),
    "code-zalo": ("zalo", "z-binh", "Bình", ""),
}
BANK_A = {"bank_id": "MB", "account_no": "0900000001", "account_name": "TRAN MINH HOANG"}
BANK_B = {"bank_id": "VCB", "account_no": "0700000002", "account_name": "LE THU TRANG"}


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    init_db()
    reset_limiters()
    for prefix in ("ZALO_APP", "GOOGLE_CLIENT"):
        monkeypatch.setenv(f"SMASHPAY_{prefix}_ID", f"{prefix.lower()}-id")
        monkeypatch.setenv(f"SMASHPAY_{prefix}_SECRET", f"{prefix.lower()}-secret-value")

    def fake_profile(provider, code, verifier):
        if code not in PEOPLE or PEOPLE[code][0] != provider:
            raise login_providers.LoginError("bad code")
        _, subject, name, hint = PEOPLE[code]
        return {"subject": subject, "name": name, "hint": hint}

    monkeypatch.setattr(login_providers, "fetch_profile", fake_profile)
    yield
    reset_limiters()


def _auth(token, **more):
    return {"Authorization": f"Bearer {token}", **more}


def _mine(token, device="device-key-0001"):
    """Headers of the app on a logged-in phone."""
    return _auth(token, **APP, **{"X-Device-Key": device})


def _login(client, code, tokens=()):
    provider = PEOPLE[code][0]
    started = client.post("/api/auth/start", headers=APP, json={"provider": provider, "next": "/", "tokens": list(tokens)})
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
    res = client.get(f"/api/auth/{provider}/callback", params={"code": code, "state": state}, follow_redirects=False)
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


def _add(client, token, name, **bank):
    res = client.post("/api/members", headers=_auth(token), json={"name": name, **bank})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _member(client, token, member_id):
    return next(m for m in client.get("/api/members", headers=_auth(token)).json() if m["id"] == member_id)


def _log_text(client, token):
    entries = client.get("/api/money-log", headers=_auth(token)).json()["entries"]
    return "\n".join(line for e in entries for line in e["lines"])


def _setup(host, name="Nhóm Nhận Tên"):
    """A group with Hoàng (account A typed by the host), Hoàng Anh and Bình."""
    owner, group = _group(host, name)
    ids = {
        "Hoàng": _add(host, owner, "Hoàng", **BANK_A),
        "Hoàng Anh": _add(host, owner, "Hoàng Anh"),
        "Bình": _add(host, owner, "Bình"),
    }
    return owner, group, ids


def _phone(owner, group, label, code):
    """A member phone in the group, logged in."""
    client = TestClient(app)
    token = _member_token(client, owner, group["invite_code"], label)
    _login(client, code, tokens=[token])
    return client, token


def _claim(client, token, member_id, device="device-key-0001"):
    return client.post("/api/claims", headers=_mine(token, device), json={"member_id": member_id})


def _approve(host, owner, member_id):
    waiting = host.get("/api/claims", headers=_auth(owner)).json()["pending"]
    claim = next(c for c in waiting if c["member_id"] == member_id)
    res = host.post(f"/api/claims/{claim['id']}/approve", headers=_auth(owner))
    assert res.status_code == 200, res.text
    return claim["id"]


def test_a_claim_needs_a_login_and_changes_nothing_until_a_host_says_yes():
    with TestClient(app) as host:
        owner, group, ids = _setup(host)
        guest = TestClient(app)
        guest_token = _member_token(guest, owner, group["invite_code"], "Máy lạ")
        # Not logged in, or not from the app: no claim.
        assert guest.post("/api/claims", headers=_mine(guest_token), json={"member_id": ids["Hoàng"]}).status_code == 403
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert hoang.post("/api/claims", headers=_auth(token), json={"member_id": ids["Hoàng"]}).status_code == 403

        res = _claim(hoang, token, ids["Hoàng"])
        assert res.status_code == 201, res.text
        mine = res.json()["mine"]
        assert mine["status"] == "pending" and mine["member_name"] == "Hoàng"
        # Waiting gives no power over the account, and the list does not call the name taken.
        change = hoang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B})
        assert change.status_code == 403
        assert _member(host, owner, ids["Hoàng"])["claimed"] == 0
        # A member phone sees no one else's request; the host sees who asks, masked.
        seen = guest.get("/api/claims", headers=_auth(guest_token)).json()
        assert "pending" not in seen and "claimed" not in seen
        assert all(not n["taken"] for n in seen["names"])
        waiting = host.get("/api/claims", headers=_auth(owner)).json()["pending"]
        assert len(waiting) == 1
        assert waiting[0]["person"] == {"name": "Trần Minh Hoàng", "hint": "h•••g@gmail.com", "provider": "Google"}
        assert any(line["ok"] and "gần giống" in line["text"] for line in waiting[0]["lines"])
        # Only a host answers.
        assert guest.post(f"/api/claims/{waiting[0]['id']}/approve", headers=_auth(guest_token)).status_code == 403
        assert hoang.post(f"/api/claims/{waiting[0]['id']}/approve", headers=_mine(token)).status_code == 403


def test_after_the_yes_only_that_person_changes_the_account():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Chính Chủ")
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        other, other_token = _phone(owner, group, "Máy Trang", "code-trang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"
        assert _member(host, owner, ids["Hoàng"])["claimed"] == 1
        assert _member(host, owner, ids["Hoàng"])["bank_self"] == 0  # still the number the host typed

        # The host can no longer type another number over it, nor can another logged-in member.
        for client, tok in ((host, _auth(owner, **APP)), (other, _mine(other_token))):
            res = client.put(f"/api/members/{ids['Hoàng']}", headers=tok, json={"name": "Hoàng", **BANK_B})
            assert res.status_code == 403, res.text
        assert "chính Hoàng giữ" in host.put(
            f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json={"name": "Hoàng", **BANK_B}
        ).json()["detail"]
        # ...but still renames, hides, marks as guest: only the account is the person's.
        renamed = host.put(f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json={"name": "Hoàng béo", **BANK_A})
        assert renamed.status_code == 200 and renamed.json()["name"] == "Hoàng béo"
        host.put(f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json={"name": "Hoàng", **BANK_A})

        # The person confirms the host's number as theirs, then changes it. The cookie alone
        # (a form on another site) is not enough: the app header must be there.
        assert hoang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_A}).status_code == 200
        assert _member(host, owner, ids["Hoàng"])["bank_self"] == 1
        no_header = hoang.put(f"/api/members/{ids['Hoàng']}", headers=_auth(token), json={"name": "Hoàng", **BANK_B})
        assert no_header.status_code == 403
        mine = hoang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B})
        assert mine.status_code == 200, mine.text
        row = _member(host, owner, ids["Hoàng"])
        assert row["account_no"] == BANK_B["account_no"] and row["bank_changed_by"] == "Hoàng (chính chủ)"
        text = _log_text(host, owner)
        assert "Trần Minh Hoàng (h•••g@gmail.com) là Hoàng: đã được duyệt" in text
        assert "Hoàng xác nhận tài khoản nhận tiền là của mình" in text
        assert "Đổi tài khoản nhận tiền của Hoàng: MB ••••0001 → VCB ••••0002" in text
        # The person holds one name: another needs "Không phải tôi" first.
        assert _claim(hoang, token, ids["Bình"]).status_code == 409


def _paid_transfer(host, owner, ids, payer, receiver, day="2026-12-10"):
    sid = host.post(
        "/api/sessions", headers=_auth(owner), json={"title": "Cầu thứ 5", "played_at": day, "participant_ids": [ids[payer], ids[receiver]]}
    ).json()["session"]["id"]
    res = host.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(owner),
        json={
            "category": "court",
            "title": "Tiền sân",
            "split_type": "equal_split",
            "payer_id": ids[receiver],
            "total_amount": 200000,
            "participant_ids": [ids[payer], ids[receiver]],
        },
    )
    assert res.status_code == 201, res.text
    full = host.get(f"/api/sessions/{sid}", headers=_auth(owner)).json()
    todo = [s["id"] for s in full["settlements"] if s["to_member_id"] == ids[receiver]]
    assert todo
    assert host.post("/api/settlements/mark-paid", headers=_auth(owner), json={"settlement_ids": todo}).status_code == 200


def test_a_wrong_yes_is_undone_by_the_host_and_the_old_account_comes_back():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Duyệt Nhầm")
        trang, token = _phone(owner, group, "Máy Trang", "code-trang")
        assert _claim(trang, token, ids["Hoàng"]).status_code == 201
        claim_id = _approve(host, owner, ids["Hoàng"])
        _paid_transfer(host, owner, ids, "Bình", "Hoàng", "2026-12-09")  # before her number: not listed
        with db_cursor() as cur:  # an hour earlier (times are kept to the second)
            cur.execute("UPDATE settlements SET paid_at = '2026-12-09T13:00:00Z' WHERE to_member_id = ?", (ids["Hoàng"],))
        assert trang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B}).status_code == 200
        _paid_transfer(host, owner, ids, "Bình", "Hoàng")  # paid into the wrong account

        held = host.get("/api/claims", headers=_auth(owner)).json()["claimed"]
        assert held[0]["person"]["name"] == "Lê Thu Trang" and held[0]["bank_self"] is True
        done = host.post(f"/api/claims/{claim_id}/remove", headers=_auth(owner))
        assert done.status_code == 200, done.text
        body = done.json()
        assert body["restored"] is True and body["claimed"] == []
        assert [(p["from_name"], p["amount"]) for p in body["paid_during"]] == [("Bình", 100000)]
        row = _member(host, owner, ids["Hoàng"])
        assert (row["bank_id"], row["account_no"], row["claimed"], row["bank_self"]) == ("MB", BANK_A["account_no"], 0, 0)
        assert row["bank_changed_at"], "a QR page must be able to warn that the account just changed"
        text = _log_text(host, owner)
        assert "Host gỡ: Lê Thu Trang (t•••g@gmail.com) không còn là Hoàng" in text
        assert "Tài khoản nhận tiền của Hoàng: VCB ••••0002 → MB ••••0001" in text
        assert "có 1 lượt đã trả cho Hoàng, tổng 100.000đ" in text
        # She no longer holds it, and the account is the host's to manage again.
        assert trang.get("/api/claims", headers=_mine(token)).json()["mine"] is None
        assert trang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B}).status_code == 403
        assert host.put(f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json={"name": "Hoàng", **BANK_B}).status_code == 200
        assert host.post(f"/api/claims/{claim_id}/remove", headers=_auth(owner)).status_code == 404


def test_the_person_gives_the_name_up_and_picks_again():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Chọn Lại")
        trang, token = _phone(owner, group, "Máy Trang", "code-trang")
        # Changing one's mind while waiting just replaces the request.
        assert _claim(trang, token, ids["Hoàng"]).status_code == 201
        assert _claim(trang, token, ids["Bình"]).json()["mine"]["member_name"] == "Bình"
        assert [c["member_name"] for c in host.get("/api/claims", headers=_auth(owner)).json()["pending"]] == ["Bình"]
        _approve(host, owner, ids["Bình"])
        assert trang.put(f"/api/members/{ids['Bình']}", headers=_mine(token), json={"name": "Bình", **BANK_B}).status_code == 200
        gone = trang.post("/api/claims/mine/release", headers=_mine(token))
        assert gone.status_code == 200 and gone.json()["mine"] is None and gone.json()["restored"] is True
        assert _member(host, owner, ids["Bình"])["account_no"] == ""  # Bình had no account before
        assert "Tự bỏ tên: Lê Thu Trang (t•••g@gmail.com) không còn là Bình" in _log_text(host, owner)
        # Picking the right name needs a host's yes again.
        again = _claim(trang, token, ids["Hoàng Anh"])
        assert again.status_code == 201 and again.json()["mine"]["status"] == "pending"
        assert trang.post("/api/claims/mine/release", headers=_auth(token)).status_code == 403  # not from the app


def test_the_real_owner_asks_and_the_host_picks_one():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Hai Người")
        trang, trang_token = _phone(owner, group, "Máy Trang", "code-trang")
        assert _claim(trang, trang_token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert trang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(trang_token), json={"name": "Hoàng", **BANK_B}).status_code == 200

        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        names = hoang.get("/api/claims", headers=_mine(token)).json()["names"]
        assert next(n for n in names if n["name"] == "Hoàng")["taken"] is True
        asked = _claim(hoang, token, ids["Hoàng"], device="device-key-hoang")
        assert asked.status_code == 201 and asked.json()["mine"]["status"] == "pending"
        assert "person" not in next(n for n in asked.json()["names"] if n["name"] == "Hoàng")  # not who holds it

        waiting = host.get("/api/claims", headers=_auth(owner)).json()["pending"]
        assert waiting[0]["holder"]["person"]["name"] == "Lê Thu Trang"
        assert host.post(f"/api/claims/{waiting[0]['id']}/approve", headers=_auth(owner)).status_code == 200
        assert trang.get("/api/claims", headers=_mine(trang_token)).json()["mine"] is None
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"
        row = _member(host, owner, ids["Hoàng"])
        assert row["account_no"] == BANK_A["account_no"] and row["claimed"] == 1
        assert "Host chọn người khác cho tên này: Lê Thu Trang" in _log_text(host, owner)
        # Saying no leaves the holder alone.
        assert _claim(trang, trang_token, ids["Hoàng"]).status_code == 201
        again = host.get("/api/claims", headers=_auth(owner)).json()["pending"][0]
        assert host.post(f"/api/claims/{again['id']}/decline", headers=_auth(owner)).status_code == 200
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"
        assert trang.get("/api/claims", headers=_mine(trang_token)).json()["mine"] is None


def test_a_host_phone_is_its_own_yes_but_not_over_someone_elses_name():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Host Tự Nhận")
        _login(host, "code-host", tokens=[owner])
        mine = _claim(host, owner, ids["Bình"]).json()["mine"]
        assert mine["status"] == "approved"
        assert "Anh Sang (s•••g@gmail.com) tự nhận là Bình (máy Trưởng nhóm)" in _log_text(host, owner)
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert host.post("/api/claims/mine/release", headers=_mine(owner)).status_code == 200
        over = _claim(host, owner, ids["Hoàng"]).json()["mine"]
        assert over["status"] == "pending", "a host cannot simply take a name another person holds"
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"


def test_what_the_phone_did_before_is_the_hosts_evidence():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Bằng Chứng")
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO fund_viewers (group_id, member_id, device_key, claimed_at) VALUES (?, ?, ?, '2026-11-12 20:00:00')",
                (group["id"], ids["Hoàng"], "device-key-hoang"),
            )
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        trang, trang_token = _phone(owner, group, "Máy Trang", "code-trang")
        assert _claim(hoang, token, ids["Hoàng"], device="device-key-hoang").status_code == 201
        # Trang's request comes from the phone that has been "Hoàng" all along.
        assert _claim(trang, trang_token, ids["Hoàng Anh"], device="device-key-hoang").status_code == 201
        waiting = {c["member_name"]: c for c in host.get("/api/claims", headers=_auth(owner)).json()["pending"]}
        good = waiting["Hoàng"]
        assert {"ok": True, "text": "Máy này đã dùng tên Hoàng từ 12/11"} in good["lines"]
        assert not good["warn"]  # the phone is new in the group, but it has been Hoàng for a month
        odd = waiting["Hoàng Anh"]
        texts = [line["text"] for line in odd["lines"] if not line["ok"]]
        assert "Chưa thấy máy này dùng tên Hoàng Anh" in texts
        assert "Máy này từng dùng tên khác: Hoàng" in texts
        assert "Tên Google khác tên trong nhóm" in texts
        assert odd["warn"] is True
        # The key itself is never shown, hashed or not.
        assert "device-key-hoang" not in str(waiting) and name_claims.device_hash("device-key-hoang") not in str(waiting)


def test_taking_the_phone_out_of_the_group_ends_the_claim():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Gỡ Máy")
        trang, token = _phone(owner, group, "Máy Trang", "code-trang")
        assert _claim(trang, token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert trang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B}).status_code == 200
        key = next(d["device_key"] for d in host.get("/api/group/devices", headers=_auth(owner)).json() if d["label"] == "Máy Trang")
        assert host.delete(f"/api/group/devices/{key}", headers=_auth(owner)).status_code == 200
        row = _member(host, owner, ids["Hoàng"])
        assert (row["claimed"], row["account_no"]) == (0, BANK_A["account_no"])
        assert "Host gỡ máy khỏi nhóm: Lê Thu Trang" in _log_text(host, owner)


def test_erasing_the_login_gives_the_name_back_to_the_host():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Xóa Tài Khoản")
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert hoang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(token), json={"name": "Hoàng", **BANK_B}).status_code == 200
        assert hoang.request("DELETE", "/api/account", headers=APP).status_code == 200
        row = _member(host, owner, ids["Hoàng"])
        # Not a dispute: his number stays, and the host looks after the name again.
        assert (row["claimed"], row["account_no"]) == (0, BANK_B["account_no"])
        assert host.get("/api/claims", headers=_auth(owner)).json()["claimed"] == []
        assert "Xóa tài khoản đăng nhập: Trần Minh Hoàng (h•••g@gmail.com) không còn là Hoàng" in _log_text(host, owner)
        assert host.put(f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json={"name": "Hoàng", **BANK_A}).status_code == 200


def test_the_browser_counts_the_sheet_but_cannot_fake_an_approval():
    with TestClient(app) as client:
        seen = client.post("/api/monetization/events", json={"event_type": "name_claim_view", "target_id": "open_login"})
        assert seen.status_code == 200, seen.text
        # "name_claim" (request / approve / decline / remove) is written by the server only.
        assert client.post("/api/monetization/events", json={"event_type": "name_claim", "target_id": "approve"}).status_code == 400


def test_other_groups_cannot_see_or_touch_a_claim():
    with TestClient(app) as host, TestClient(app) as stranger:
        owner, group, ids = _setup(host, "Nhóm Riêng A")
        other_owner, other_group = _group(stranger, "Nhóm Riêng B")
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        claim_id = host.get("/api/claims", headers=_auth(owner)).json()["pending"][0]["id"]
        for action in ("approve", "decline", "remove"):
            assert stranger.post(f"/api/claims/{claim_id}/{action}", headers=_auth(other_owner)).status_code == 404
        assert stranger.get("/api/claims", headers=_auth(other_owner)).json()["pending"] == []
        assert stranger.get(f"/api/claims/names/{ids['Hoàng']}", headers=_auth(other_owner)).status_code == 404
        # A login in group B cannot take a name of group A through B's phone.
        _login(stranger, "code-trang", tokens=[other_owner])
        assert _claim(stranger, other_owner, ids["Hoàng"]).status_code == 404
        facts = hoang.get(f"/api/claims/names/{ids['Hoàng']}", headers=_auth(token)).json()
        assert facts["name"] == "Hoàng" and facts["sessions"] == 0 and facts["with"] == []


def test_the_pay_page_says_when_the_account_changed_and_whose_word_it_is():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Nhãn QR")
        with db_cursor() as cur:  # the host typed Hoàng's account a month ago: nothing to say
            cur.execute("UPDATE members SET bank_changed_at = '2026-01-05 09:00:00' WHERE id = ?", (ids["Hoàng"],))
        sid = host.post(
            "/api/sessions", headers=_auth(owner), json={"title": "Cầu", "played_at": "2026-12-10", "participant_ids": [ids["Bình"], ids["Hoàng"]]}
        ).json()["session"]["id"]
        host.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(owner),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Hoàng"], "total_amount": 200000, "participant_ids": [ids["Bình"], ids["Hoàng"]]},
        )
        token = host.post(f"/api/sessions/{sid}/pay-link", headers=_auth(owner)).json()["token"]

        def pay():
            return TestClient(app).get(f"/api/public/pay/{token}", params={"me": ids["Bình"]}).json()["me"]["pays"][0]

        first = pay()
        assert (first["account_changed"], first["account_self"]) == ("", False)
        hoang, phone = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, phone, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        assert hoang.put(f"/api/members/{ids['Hoàng']}", headers=_mine(phone), json={"name": "Hoàng", **BANK_B}).status_code == 200
        after = pay()
        assert after["account_no"] == BANK_B["account_no"] and after["account_self"] is True
        assert len(after["account_changed"]) == 10, "the day it changed, for a week"
        with db_cursor() as cur:  # eight days later the notice is gone; "tự nhập" stays
            cur.execute("UPDATE members SET bank_changed_at = datetime('now', '+7 hours', '-8 days') WHERE id = ?", (ids["Hoàng"],))
        later = pay()
        assert (later["account_changed"], later["account_self"]) == ("", True)


def test_the_confirmed_name_wins_over_the_one_a_phone_remembers():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Nhớ Tên")
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        _approve(host, owner, ids["Hoàng"])
        # Another phone of his still remembers "Bình" from before: logging in there changes nothing.
        linked = hoang.post("/api/account/link-device", headers=APP, json={"devices": [{"token": token, "member_id": ids["Bình"]}]})
        assert linked.status_code == 200, linked.text
        mine = next(g for g in hoang.get("/api/account").json()["groups"] if g["group_id"] == group["id"])
        assert mine["member_id"] == ids["Hoàng"]


def test_too_many_changes_in_a_month_stop():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Đổi Nhiều")
        trang, token = _phone(owner, group, "Máy Trang", "code-trang")
        codes = [_claim(trang, token, ids["Hoàng" if i % 2 else "Bình"]).status_code for i in range(8)]
        assert codes[:6] == [201] * 6 and codes[6:] == [429, 429]


def test_only_the_masked_address_is_kept():
    assert login_providers.mask_email("Hoang.Tran@Gmail.com") == "h•••n@gmail.com"
    assert login_providers.mask_email("ab@x.vn") == "a•••@x.vn"
    for bad in ("", None, "no-at-sign", "a@nodot", "two words@x.vn"):
        assert login_providers.mask_email(bad) == ""
    assert "email" in login_providers.authorize_url("google", "state", "verifier")
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Che Email")
        _login(host, "code-zalo", tokens=[owner])  # a provider with no e-mail still works
        assert _claim(host, owner, ids["Bình"]).json()["person"] == {"name": "Bình", "hint": "", "provider": "Zalo"}
    with db_cursor() as cur:
        cur.execute("SELECT hint FROM account_identities WHERE hint != ''")
        assert all("•••" in row["hint"] for row in cur.fetchall())


def test_a_backup_carries_no_claims():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Nhóm Sao Lưu Tên")
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"]).status_code == 201
        res = host.get("/api/group/backup", headers=_auth(owner))
        assert res.status_code == 200, res.text
        path = os.path.join(tempfile.mkdtemp(prefix="smashpay-claims-backup-"), "copy.db")
        with open(path, "wb") as fh:
            fh.write(res.content)
        con = sqlite3.connect(path)
        try:
            assert con.execute("SELECT COUNT(*) FROM name_claims").fetchone()[0] == 0
        finally:
            con.close()


def test_a_deputy_waits_for_the_leader_and_never_answers_themself():
    """22/12/2026: a Phó nhóm became any person at once, and with that could change the bank
    account the group pays that person on."""
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Phó nhóm nhận tên")
        _login(host, "code-host", tokens=[owner])
        deputy, dep = _phone(owner, group, "Máy Phó", "code-trang")
        key = next(d["device_key"] for d in host.get("/api/group/devices", headers=_auth(owner)).json() if d["label"] == "Máy Phó")
        assert host.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200

        # a free name: it waits, and the phone that asked cannot say yes
        asked = _claim(deputy, dep, ids["Hoàng"])
        assert asked.status_code == 201 and asked.json()["mine"]["status"] == "pending"
        row = next(c for c in asked.json()["pending"] if c["member_id"] == ids["Hoàng"])
        assert row["wait_for"] == "self"
        for action in ("approve", "decline"):
            assert deputy.post(f"/api/claims/{row['id']}/{action}", headers=_mine(dep)).status_code == 403
        # nor another Phó nhóm phone that is not logged in
        other = _member_token(TestClient(app), owner, group["invite_code"], "Máy Phó 2")
        key2 = next(d["device_key"] for d in host.get("/api/group/devices", headers=_auth(owner)).json() if d["label"] == "Máy Phó 2")
        host.post(f"/api/group/devices/{key2}/role", headers=_auth(owner), json={"role": "owner"})
        with TestClient(app) as plain:
            no = plain.post(f"/api/claims/{row['id']}/approve", headers=_auth(other))
            assert no.status_code == 403 and "Trưởng nhóm" in no.json()["detail"]
        mine = next(c for c in host.get("/api/claims", headers=_mine(owner)).json()["pending"] if c["id"] == row["id"])
        assert mine["wait_for"] == ""
        assert host.post(f"/api/claims/{row['id']}/decline", headers=_mine(owner)).status_code == 200

        # an ordinary member asking for a free name: a Phó nhóm still says yes
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        assert _claim(hoang, token, ids["Hoàng"], device="device-key-hoang").status_code == 201
        ask = next(c for c in deputy.get("/api/claims", headers=_mine(dep)).json()["pending"] if c["member_id"] == ids["Hoàng"])
        assert ask["wait_for"] == "" and deputy.post(f"/api/claims/{ask['id']}/approve", headers=_mine(dep)).status_code == 200

        # a name somebody holds: asked for, never self-approved, and not taken away either
        assert _claim(deputy, dep, ids["Hoàng"]).json()["mine"]["status"] == "pending"
        over = next(c for c in deputy.get("/api/claims", headers=_mine(dep)).json()["pending"] if c["member_id"] == ids["Hoàng"])
        assert deputy.post(f"/api/claims/{over['id']}/approve", headers=_mine(dep)).status_code == 403
        held = next(c for c in deputy.get("/api/claims", headers=_mine(dep)).json()["claimed"] if c["member_id"] == ids["Hoàng"])
        assert deputy.post(f"/api/claims/{held['id']}/remove", headers=_mine(dep)).status_code == 403
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"
        assert host.post(f"/api/claims/{held['id']}/remove", headers=_mine(owner)).status_code == 200


def test_the_leader_does_not_answer_their_own_dispute():
    with TestClient(app) as host:
        owner, group, ids = _setup(host, "Trưởng nhóm tranh tên")
        _login(host, "code-host", tokens=[owner])
        hoang, token = _phone(owner, group, "Máy Hoàng", "code-hoang")
        _claim(hoang, token, ids["Hoàng"])
        _approve(host, owner, ids["Hoàng"])
        over = _claim(host, owner, ids["Hoàng"]).json()
        ask = next(c for c in over["pending"] if c["member_id"] == ids["Hoàng"])
        assert ask["wait_for"] == "self"
        no = host.post(f"/api/claims/{ask['id']}/approve", headers=_mine(owner))
        assert no.status_code == 403 and "chính bạn" in no.json()["detail"]
        assert hoang.get("/api/claims", headers=_mine(token)).json()["mine"]["status"] == "approved"
