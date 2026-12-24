"""Dữ liệu của người chơi (mẫu DL1–DL7, 22/12/2026): consent first, a child needs a parent, an
account typed for somebody needs their yes, correct / delete / copy / ask, and reporting a Tin."""

import base64
import csv
import io
import os
import re
import tempfile
from datetime import date

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="smashpay-data-rights-"))
os.environ.setdefault("SMASHPAY_ADMIN_KEY", "test-admin-key-123456")

import pytest
from fastapi.testclient import TestClient

import data_rights as dr
from api import consents, routes_data
from api.deps import reset_limiters
from api.shuttle_alerts import now_vn
from database import db_cursor
from main import app

APP = {"X-SmashPay-App": "1"}
ADMIN = {"X-Admin-Key": os.environ["SMASHPAY_ADMIN_KEY"]}
BANK = {"bank_id": "VCB", "account_no": "0000000000", "account_name": "TRAN THI LAN"}


@pytest.fixture(autouse=True)
def _fresh():
    reset_limiters()
    os.environ["SMASHPAY_ADMIN_KEY"] = ADMIN["X-Admin-Key"]


def _h(key, token=None):
    head = {**APP, "X-Device-Key": key}
    if token:
        head["Authorization"] = f"Bearer {token}"
    return head


def _agree(client, key, **more):
    res = client.post("/api/my-data/consent", headers=_h(key), json={"age": "adult", "agree": True, "place": "create", **more})
    assert res.status_code == 200, res.text
    return res.json()


def _group(client, name, key):
    _agree(client, key)
    res = client.post("/api/groups", headers=_h(key), json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()


def _join(client, owner, key, label="Máy Lan"):
    _agree(client, key, place="join")
    sent = client.post("/api/groups/requests", headers=_h(key), json={"code": owner["group"]["invite_code"], "display_name": label})
    assert sent.status_code == 202, sent.text
    head = _h("host-" + key, owner["token"])
    req = next(r for r in client.get("/api/group/requests", headers=head).json() if r["display_name"] == label)
    client.post(f"/api/group/requests/{req['id']}/approve", headers=head)
    return client.get("/api/groups/requests/status", params={"claim": sent.json()["claim_code"]}).json()["token"]


def _people(client, token, *names):
    return {n: client.post("/api/members", headers=_h("k" * 20, token), json={"name": n}).json()["id"] for n in names}


def _evening(client, token, ids, payer, total=90000):
    s = client.post("/api/sessions", headers=_h("k" * 20, token), json={"title": "Buổi thử", "played_at": now_vn().date().isoformat(), "participant_ids": list(ids.values())}).json()["session"]
    client.post(
        f"/api/sessions/{s['id']}/expenses",
        headers=_h("k" * 20, token),
        json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids[payer], "total_amount": total, "participant_ids": list(ids.values())},
    )
    return s["id"]


# ---------- pure ----------
def test_terms_and_names():
    assert dr.add_workdays(date(2026, 12, 21), 2) == date(2026, 12, 23)
    assert dr.add_workdays(date(2026, 12, 25), 2) == date(2026, 12, 29)  # over a weekend
    assert dr.deadlines("erase", date(2026, 12, 21)) == {"first": "2026-12-23", "due": "2027-01-10"}
    assert dr.extended("view", "2026-12-31") == "2027-01-10"
    assert dr.gone_name(["Lan"]) == "Thành viên đã rời" and dr.gone_name(["Thành viên đã rời"]) == "Thành viên đã rời 2"
    assert dr.typed_by("Máy Hoàng (host)") == "Máy Hoàng" and dr.typed_by("Máy host") == "Trưởng nhóm"


def test_the_phone_and_the_server_mean_the_same_text():
    js = open("static/app.js", encoding="utf-8").read()
    assert re.search(r'CONSENT_VERSION = "([^"]+)"', js).group(1) == dr.VERSION
    page = open("static/mydata.js", encoding="utf-8").read()
    assert dr.VERSION in dr.TEXTS
    for words in ("Tôi đồng ý cho SmashPay lưu các mục trên", "Tên bạn trong nhóm", "Buổi bạn đi, tiền bạn trả", "Số tài khoản, nếu bạn nhận tiền", "Chỉ để chia tiền. Rút lại lúc nào cũng được.", "Tôi là ba, mẹ hoặc người giám hộ", "và đồng ý cho con dùng SmashPay để chia tiền sân"):
        assert words in page, words


# ---------- DL1, DL2 ----------
def test_nothing_is_stored_before_the_yes():
    key = "phone-never-asked-01"
    with TestClient(app) as client:
        res = client.post("/api/groups", headers=_h(key), json={"name": "CLB Chưa Hỏi"})
        assert res.status_code == 428 and "đồng ý" in res.json()["detail"]
        assert client.post("/api/groups", json={"name": "CLB Không Máy"}).status_code == 428
        assert client.post("/api/my-data/consent", headers=_h(key), json={"age": "adult", "agree": False}).status_code == 400
        assert client.post("/api/my-data/consent", headers={"X-Device-Key": key}, json={"age": "adult", "agree": True}).status_code == 403
        seen = _agree(client, key)
        assert seen["given"] and seen["age"] == "adult" and seen["version"] == dr.VERSION
        assert client.post("/api/groups", headers=_h(key), json={"name": "CLB Đã Hỏi"}).status_code == 201


def test_a_new_text_is_asked_again(monkeypatch):
    key = "phone-new-text-001"
    with TestClient(app) as client:
        _agree(client, key)
        monkeypatch.setattr(dr, "VERSION", "2099-01-01")
        assert client.post("/api/groups", headers=_h(key), json={"name": "CLB Bản Mới"}).status_code == 428


def test_signing_up_asks_too_but_paying_does_not():
    host, guest = "phone-host-signup-01", "phone-guest-signup-1"
    with TestClient(app) as client:
        g = _group(client, "CLB Ghi Tên", host)
        sheet = client.post("/api/signups", headers=_h(host, g["token"]), json={"title": "Tối nay", "date": now_vn().date().replace(year=now_vn().year + 1).isoformat()[:10]}).json()
        url = f"/api/public/signups/{sheet['token']}/entries"
        assert client.post(url, headers=_h(guest), json={"name": "Lan", "device_key": guest}).status_code == 428
        _agree(client, guest, place="signup")
        # an older page sends the key in the body only
        assert client.post(url, json={"name": "Lan", "device_key": guest}).status_code == 201
        ids = _people(client, g["token"], "Hoàng", "Lan")
        sid = _evening(client, g["token"], ids, "Hoàng")
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_h(host, g["token"])).json()
        token = link.get("token") or link["url"].split("tra=")[1]
        assert client.get(f"/api/public/pay/{token}", headers={"X-Device-Key": "phone-only-pays-001"}).status_code == 200
        sent = client.post(f"/api/public/pay/{token}/claims", json={"from_member_id": ids["Lan"], "to_member_id": ids["Hoàng"], "device_key": "phone-only-pays-001"})
        assert sent.status_code in (200, 201), sent.text


def test_a_child_needs_a_parent_and_some_parts_stay_off():
    host, kid = "phone-host-child-01", "phone-kid-000000001"
    with TestClient(app) as client:
        g = _group(client, "CLB Nhí", host)
        ask = {"age": "child", "agree": True}
        assert client.post("/api/my-data/consent", headers=_h(kid), json=ask).status_code == 400
        assert client.post("/api/my-data/consent", headers=_h(kid), json={**ask, "guardian_ok": True}).status_code == 400
        assert client.post("/api/my-data/consent", headers=_h(kid), json={**ask, "guardian": "Mẹ Hà"}).status_code == 400
        seen = _agree(client, kid, age="child", guardian_ok=True, guardian="  Mẹ   Hà ")
        assert seen["age"] == "child" and seen["guardian"] == "Mẹ Hà"
        sent = client.post("/api/groups/requests", headers=_h(kid), json={"code": g["group"]["invite_code"], "display_name": "Bé Na"})
        assert sent.status_code == 202
        head = _h(host, g["token"])
        req = client.get("/api/group/requests", headers=head).json()[0]
        client.post(f"/api/group/requests/{req['id']}/approve", headers=head)
        token = client.get("/api/groups/requests/status", params={"claim": sent.json()["claim_code"]}).json()["token"]
        ids = _people(client, g["token"], "Bé Na")
        no = client.post("/api/stories", headers=_h(kid, token), json={"member_id": ids["Bé Na"], "caption": "", "photo": _jpeg()})
        assert no.status_code == 403 and "dưới 16 tuổi" in no.json()["detail"]
        _agree(client, kid, place="settings")  # turned 16, or tapped the wrong one
        assert client.post("/api/stories", headers=_h(kid, token), json={"member_id": ids["Bé Na"], "caption": "", "photo": _jpeg()}).status_code == 200


def test_login_is_off_on_a_childs_phone(monkeypatch):
    import login_providers

    kid = "phone-kid-login-0001"
    monkeypatch.setattr(login_providers, "configured", lambda: ["google"])
    monkeypatch.setattr(login_providers, "authorize_url", lambda *a: "https://example.com/login")
    with TestClient(app) as client:
        _agree(client, kid, age="child", guardian_ok=True, guardian="Ba Nam")
        assert client.post("/api/auth/start", headers=_h(kid), json={"provider": "google", "next": "/", "tokens": []}).status_code == 403
        assert client.post("/api/auth/start", headers=_h("phone-grown-up-0001"), json={"provider": "google", "next": "/", "tokens": []}).status_code == 200


def test_the_yes_can_be_taken_back():
    key = "phone-withdraws-001"
    with TestClient(app) as client:
        _agree(client, key)
        assert client.post("/api/my-data/withdraw", headers=_h(key)).json()["given"] is False
        assert client.post("/api/groups", headers=_h(key), json={"name": "CLB Rút Lại"}).status_code == 428
        with db_cursor() as cur:
            cur.execute("SELECT action FROM consents WHERE device_hash = ? ORDER BY id", (consents.device_hash(key),))
            assert [r["action"] for r in cur.fetchall()] == ["give", "withdraw"]  # nothing is edited


# ---------- DL3 ----------
def test_a_number_typed_for_somebody_needs_their_yes():
    host = "phone-host-bank-001"
    with TestClient(app) as client:
        g = _group(client, "CLB Ghi Hộ", host)
        head = _h(host, g["token"])
        res = client.post("/api/members", headers=head, json={"name": "Lan", **BANK})
        assert res.status_code == 400 and "Lan đã đồng ý cho ghi số này" in res.json()["detail"]
        lan = client.post("/api/members", headers=head, json={"name": "Lan", **BANK, "bank_ok": "given"}).json()
        assert lan["account_no"] == BANK["account_no"]
        # everything but the number may still be saved without the tick
        assert client.put(f"/api/members/{lan['id']}", headers=head, json={"name": "Lan Anh", **BANK}).status_code == 200
        assert client.put(f"/api/members/{lan['id']}", headers=head, json={"name": "Lan Anh", **BANK, "account_no": "0000000001"}).status_code == 400
        lines = str(client.get("/api/money-log", headers=head).json())
        assert "Lan đã đồng ý cho ghi" in lines


# ---------- DL4, DL5 ----------
def test_what_the_group_keeps_and_a_copy_of_it():
    host, phone = "phone-host-copy-001", "phone-lan-copy-0001"
    with TestClient(app) as client:
        g = _group(client, "CLB Bản Sao", host)
        ids = _people(client, g["token"], "Hoàng", "Lan", "Minh")
        client.put(f"/api/members/{ids['Lan']}", headers=_h(host, g["token"]), json={"name": "Lan", **BANK, "bank_ok": "given"})
        _evening(client, g["token"], ids, "Hoàng")
        client.post("/api/matches", headers=_h(host, g["token"]), json={"mode": "singles", "team_a": [ids["Lan"]], "team_b": [ids["Minh"]], "sets": [[21, 10]]})
        token = _join(client, g, phone)
        me = client.get("/api/my-data", params={"member_id": ids["Lan"]}, headers=_h(phone, token)).json()
        assert me["me"]["name"] == "Lan" and me["me"]["bank"]["last4"] == "0000" and me["me"]["bank"]["by"] == "Trưởng nhóm"
        assert me["me"]["sessions"] == 1 and me["consent"]["given"] and me["host"] is None
        assert BANK["account_no"] not in str(me)
        res = client.get("/api/my-data/export.csv", params={"member_id": ids["Lan"]}, headers=_h(phone, token))
        assert res.status_code == 200 and res.content.startswith(b"\xef\xbb\xbf")
        rows = list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))
        text = str(rows)
        for part in ("BUỔI CHƠI", "CHUYỂN TIỀN", "TRẬN ĐẤU", "ĐỒNG Ý TRÊN MÁY NÀY", "Buổi thử", "30000"):
            assert part in text, part
        assert "QUỸ NHÓM" not in text  # this phone does not hold Lan's fund page
        other = _group(client, "CLB Khác", "phone-other-group-1")
        assert client.get("/api/my-data/export.csv", params={"member_id": ids["Lan"]}, headers=_h("phone-other-group-1", other["token"])).status_code == 404


def test_a_phone_that_only_picked_the_name_asks_the_leader():
    host, phone = "phone-host-wish-001", "phone-lan-wish-0001"
    with TestClient(app) as client:
        g = _group(client, "CLB Xin Xoá", host)
        ids = _people(client, g["token"], "Hoàng", "Lan")
        lead = _h(host, g["token"])
        client.put(f"/api/members/{ids['Lan']}", headers=lead, json={"name": "Lan", **BANK, "bank_ok": "given"})
        mine = _h(phone, _join(client, g, phone))
        assert client.post("/api/my-data/bank/remove", headers=mine, json={"member_id": ids["Lan"]}).json() == {"asked": True, "done": False}
        assert client.post("/api/my-data/name", headers=mine, json={"member_id": ids["Lan"], "name": "Lan Anh"}).json()["asked"] is True
        with db_cursor() as cur:
            cur.execute("SELECT name, account_no FROM members WHERE id = ?", (ids["Lan"],))
            assert tuple(cur.fetchone()) == ("Lan", BANK["account_no"])  # asked, not done
        asked = client.get("/api/my-data", headers=lead).json()["host"]["wishes"]
        assert {w["kind"] for w in asked} == {"bank", "name"} and all(w["known"] == "no" for w in asked)
        assert client.post(f"/api/group/wishes/{asked[0]['id']}", headers=mine, json={"ok": True}).status_code == 403
        for w in asked:
            assert client.post(f"/api/group/wishes/{w['id']}", headers=lead, json={"ok": True}).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT name, account_no FROM members WHERE id = ?", (ids["Lan"],))
            assert tuple(cur.fetchone()) == ("Lan Anh", "")
        assert client.post(f"/api/group/wishes/{asked[0]['id']}", headers=lead, json={"ok": True}).status_code == 404


def test_leaving_waits_for_the_money_then_takes_the_name_everywhere():
    host, phone = "phone-host-leave-01", "phone-lan-leave-001"
    with TestClient(app) as client:
        g = _group(client, "CLB Rời Đi", host)
        ids = _people(client, g["token"], "Hoàng", "Lan", "Lan Chi")
        lead = _h(host, g["token"])
        sid = _evening(client, g["token"], ids, "Hoàng")
        mine = _h(phone, _join(client, g, phone, "Lan"))
        no = client.post("/api/my-data/leave", headers=mine, json={"member_id": ids["Lan"]})
        assert no.status_code == 409 and "chưa chuyển xong" in no.json()["detail"] and "30.000đ" in no.json()["detail"]
        full = client.get(f"/api/sessions/{sid}", headers=lead).json()
        for st in full["settlements"]:
            client.patch(f"/api/settlements/{st['id']}", headers=lead, json={"is_paid": True})
        assert client.post("/api/my-data/leave", headers=mine, json={"member_id": ids["Lan"]}).json()["asked"] is True
        wish = client.get("/api/my-data", headers=lead).json()["host"]["wishes"][0]
        assert wish["kind"] == "gone"
        assert client.post(f"/api/group/wishes/{wish['id']}", headers=lead, json={"ok": True}).status_code == 200
        after = client.get(f"/api/sessions/{sid}", headers=lead).json()
        assert "Thành viên đã rời" in str(after) and '"Lan"' not in str(after).replace("'", '"')
        assert [s["amount"] for s in after["settlements"]] == [s["amount"] for s in full["settlements"]]
        assert "Lan Chi" in str(after)  # somebody else's name is not touched
        with db_cursor() as cur:
            cur.execute("SELECT name, is_active, gender FROM members WHERE id = ?", (ids["Lan"],))
            assert tuple(cur.fetchone()) == ("Thành viên đã rời", 0, "")


def test_the_money_book_forgets_a_name_that_is_nobody_elses():
    host = "phone-host-book-001"
    with TestClient(app) as client:
        g = _group(client, "CLB Sổ Cũ", host)
        ids = _people(client, g["token"], "Hoàng", "Tuấn")
        lead = _h(host, g["token"])
        client.put(f"/api/members/{ids['Tuấn']}", headers=lead, json={"name": "Tuấn", **BANK, "bank_ok": "given"})
        assert "Tuấn" in str(client.get("/api/money-log", headers=lead).json())
        assert client.post("/api/my-data/leave", headers=lead, json={"member_id": ids["Tuấn"]}).json() == {"asked": False, "done": True}
        assert "Tuấn" not in str(client.get("/api/money-log", headers=lead).json())
        with db_cursor() as cur:
            for table, column in (("money_log", "lines"), ("money_snapshots", "data"), ("members", "name"), ("members", "account_no")):
                cur.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE {column} LIKE '%Tuấn%'" + (" AND group_id = ?" if table != "money_snapshots" else " AND ? > 0"), (g["group"]["id"],))
                assert cur.fetchone()["n"] == 0, (table, column)


# ---------- yêu cầu khác, DL6 ----------
def test_a_request_is_answered_in_time_and_the_book_can_be_handed_in():
    phone, other = "phone-asks-data-001", "phone-asks-data-002"
    with TestClient(app) as client:
        _agree(client, phone, age="child", guardian_ok=True, guardian="Mẹ Hà")
        assert client.post("/api/my-data/requests", headers=_h(phone), json={"kind": "party", "text": "xoá ảnh"}).status_code == 400
        sent = client.post("/api/my-data/requests", headers=_h(phone), json={"kind": "erase", "text": "Xoá ảnh cũ giúp mình"}).json()["requests"][0]
        assert sent["status"] == "open" and sent["until"] == dr.deadlines("erase", now_vn().date())["first"]
        assert client.get("/api/my-data", headers=_h(other)).json()["requests"] == []
        assert client.get("/api/admin/data-requests").status_code in (401, 403)
        box = client.get("/api/admin/data-requests", headers=ADMIN).json()
        item = next(i for i in box["items"] if i["id"] == sent["id"])
        assert item["can_extend"] and box["waiting"] >= 1 and box["consents"] >= 1
        more = f"/api/admin/data-requests/{sent['id']}/more"
        assert client.post(more, headers=ADMIN, json={"text": "Cần tìm lại ảnh trong bản lưu"}).status_code == 200
        assert client.post(more, headers=ADMIN, json={"text": "Thêm lần nữa"}).status_code == 409
        seen = client.get("/api/my-data", headers=_h(phone)).json()["requests"][0]
        assert seen["status"] == "more" and seen["until"] == dr.extended("erase", dr.deadlines("erase", now_vn().date())["due"]) and seen["unread"]
        assert client.post(f"/api/admin/data-requests/{sent['id']}/reply", headers=ADMIN, json={"text": "Đã xoá rồi nhé."}).status_code == 200
        done = client.post(f"/api/my-data/requests/{sent['id']}/read", headers=_h(phone)).json()["requests"][0]
        assert done["status"] == "done" and done["reply"] == "Đã xoá rồi nhé." and not done["unread"]
        book = client.get("/api/admin/consents.csv", headers=ADMIN).content.decode("utf-8-sig")
        assert "Mẹ Hà" in book and "Tôi là ba, mẹ hoặc người giám hộ" in book and phone not in book


def test_old_proofs_go_after_two_years():
    phone = "phone-long-gone-001"
    with TestClient(app) as client:
        _agree(client, phone)
        client.post("/api/my-data/withdraw", headers=_h(phone))
        with db_cursor() as cur:
            routes_data.sweep(cur)
            cur.execute("SELECT COUNT(*) AS n FROM consents WHERE device_hash = ?", (consents.device_hash(phone),))
            assert cur.fetchone()["n"] == 2
            routes_data.sweep(cur, date(2099, 1, 1))
            cur.execute("SELECT COUNT(*) AS n FROM consents WHERE device_hash = ?", (consents.device_hash(phone),))
            assert cur.fetchone()["n"] == 0


# ---------- DL7 ----------
def _jpeg():
    from test_stories import _jpeg as make

    return base64.b64encode(make()).decode()


def test_the_person_in_the_photo_can_speak_up():
    host, minh, lan = "phone-host-tin-0001", "phone-minh-tin-0001", "phone-lan-tin-00001"
    with TestClient(app) as client:
        g = _group(client, "CLB Báo Tin", host)
        ids = _people(client, g["token"], "Hoàng", "Minh", "Lan")
        lead, poster, me = _h(host, g["token"]), _h(minh, _join(client, g, minh, "Minh")), _h(lan, _join(client, g, lan, "Lan"))
        sid = client.post("/api/stories", headers=poster, json={"member_id": ids["Minh"], "caption": "Lan té", "photo": _jpeg()}).json()["id"]
        seen = lambda who: [s["id"] for p in client.get("/api/stories", headers=who).json()["people"] for s in p["stories"]]
        assert client.post(f"/api/stories/{sid}/view", headers=me, json={"member_id": ids["Lan"]}).status_code == 200
        assert client.get("/api/stories", headers=poster).json()["people"][0]["stories"][0]["viewers"] == ["Lan"]
        assert client.post(f"/api/stories/{sid}/report", headers=poster, json={"kind": "me"}).status_code == 400
        assert client.post(f"/api/stories/{sid}/report", headers=me, json={"kind": "xyz"}).status_code == 400
        # any other reason: gone from this phone only
        assert client.post(f"/api/stories/{sid}/report", headers=lead, json={"kind": "bad"}).json()["hidden_for_all"] is False
        assert seen(lead) == [] and seen(me) == [sid]
        assert client.post(f"/api/stories/{sid}/report", headers=me, json={"kind": "me"}).json()["hidden_for_all"] is True
        assert seen(me) == [] and seen(poster) == [sid]
        mine = client.get("/api/stories", headers=poster).json()["people"][0]["stories"][0]
        assert mine["hidden"] is True and mine["viewers"] == []  # one name here would tell who spoke up
        assert client.get(f"/api/stories/{sid}/photo", headers=me).status_code == 404
        assert client.get(f"/api/stories/{sid}/photo", headers=lead).status_code == 200
        box = client.get("/api/my-data", headers=lead).json()["host"]["stories"]
        assert box[0]["id"] == sid and dr.REPORT_REASONS["me"] in box[0]["reasons"] and "phone" not in str(box)
        assert client.post(f"/api/group/reported-stories/{sid}", headers=me, json={"keep": True}).status_code == 403
        assert client.post(f"/api/group/reported-stories/{sid}", headers=lead, json={"keep": True}).json()["stories"] == []
        with db_cursor() as cur:
            cur.execute("SELECT hidden_at, kept_at FROM group_stories WHERE id = ?", (sid,))
            row = cur.fetchone()
            assert row["hidden_at"] is None and row["kept_at"]
        assert client.post(f"/api/group/reported-stories/{sid}", headers=lead, json={"keep": False}).status_code == 200
        assert seen(poster) == []


def test_a_group_backup_carries_none_of_it():
    import sqlite3

    host = "phone-host-backup-1"
    with TestClient(app) as client:
        g = _group(client, "CLB Sao Lưu Dữ Liệu", host)
        client.post("/api/my-data/requests", headers=_h(host, g["token"]), json={"kind": "view", "text": "Cho mình xem"})
        raw = client.get("/api/group/backup", headers=_h(host, g["token"])).content
        path = os.path.join(tempfile.mkdtemp(), "b.db")
        open(path, "wb").write(raw)
        con = sqlite3.connect(path)
        for table in ("consents", "data_requests", "member_wishes"):
            assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
        con.close()


# ---------- GD1–GD5 (25/12/2026): terms and choices in one place ----------
def test_pressing_the_first_button_writes_down_the_terms_too():
    key = "phone-reads-terms-01"
    with TestClient(app) as client:
        _agree(client, key, terms="25/12/2026")
        _agree(client, "phone-old-version-01")  # a page from before today sends no terms
        with db_cursor() as cur:
            cur.execute("SELECT purpose, version FROM consents WHERE purpose = 'terms'")
            assert [tuple(r) for r in cur.fetchall()] == [("terms", "25/12/2026")]
            cur.execute("SELECT DISTINCT version FROM consents WHERE purpose = 'core'")
            assert dr.VERSION in [r["version"] for r in cur.fetchall()]


def test_every_optional_thing_has_its_words_and_one_way_of_asking():
    import seo_pages

    js, page = (open(f"static/{f}", encoding="utf-8").read() for f in ("app.js", "mydata.js"))
    assert re.search(r'LEGAL_DATE = "([^"]+)"', page).group(1) == seo_pages.LEGAL_UPDATED
    for purpose in ("push", "gear", "taste", "level"):
        assert purpose in dr.TEXTS[dr.VERSION] and purpose in dr.PURPOSES
        assert f'askOption("{purpose}")' in js
    assert 'askOption("body")' in js and "body" not in dr.PURPOSES  # the diary never leaves the phone
    # nothing is chosen for the person: every switch on the page mirrors what is stored
    assert "D.agree" in page and "agree: true" not in page
    # a fixed table must not say a thing is kept on the phone when the server keeps it
    assert 'pill(tasteLink().key ? "kept" : "phone"' in page
    for url in ("/dieu-khoan", "/quyen-rieng-tu"):
        with TestClient(app) as client:
            assert "<main>" in client.get(url).text
