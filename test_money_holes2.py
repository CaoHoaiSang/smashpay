"""Soát 22/12/2026: the medium and light holes left after test_money_holes.py. Each test is what
someone could do before, and what the app answers now."""

import os
import sqlite3
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-holes2-")

import pytest
from fastapi.testclient import TestClient

import api.routes_voice as routes_voice
import monetization
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn
from test_autopay_api import _hook, _send
from test_money_holes import _auth, _deputy, _evening, _group, _member_token

PHONE = "member-phone-key-holes2-01"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    import api.routes_autopay as routes_autopay

    monkeypatch.setattr(routes_autopay, "feature_on", lambda name: name == "autopay")
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _day(n):
    return (today_vn() + timedelta(days=n)).isoformat()


# ---------- The evening's day and amounts ----------


def test_the_play_day_is_a_real_day_near_now():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Ngày thật")
        for bad in ("hôm nay nhé", "2026-13-40", "1970-01-01", _day(800)):
            res = client.post("/api/sessions", headers=_auth(token), json={"title": "Sai ngày", "played_at": bad, "participant_ids": [ids["Lan"]]})
            assert res.status_code == 400, bad
            assert "Ngày đánh" in res.json()["detail"]
        sid = _evening(client, token, ids)
        assert client.put(f"/api/sessions/{sid}", headers=_auth(token), json={"played_at": "ngày mai"}).status_code == 400
        # Planning next week's evening is what people do.
        assert client.put(f"/api/sessions/{sid}", headers=_auth(token), json={"played_at": _day(7)}).status_code == 200


def test_a_finished_evening_does_not_move_into_the_future_to_stay_open():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Né khoá")
        sid = _evening(client, token, ids)
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        res = client.put(f"/api/sessions/{sid}", headers=_auth(token), json={"played_at": _day(30)})
        assert res.status_code == 409
        assert client.put(f"/api/sessions/{sid}", headers=_auth(token), json={"played_at": _day(-1)}).status_code == 200


def test_a_day_typed_far_ahead_long_ago_still_locks():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Khoá vẫn tới")
        sid = _evening(client, token, ids)
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?", (_day(300), f"{_day(-90)} 20:00:00", sid))
        assert client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["session"]["locked"] is True


def test_member_phone_does_not_move_a_closed_evening():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Đổi ngày sau chốt")
        member = _member_token(client, token, invite, "Máy Lan")
        sid = _evening(client, token, ids)
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"played_at": _day(-1)}).status_code == 200
        stamp = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["session"]["updated_at"]
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True, "base_updated_at": stamp}).status_code == 200
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"played_at": _day(-2)}).status_code == 403
        # The app sends the same day back with every edit: that is not a move.
        assert client.put(f"/api/sessions/{sid}", headers=_auth(member), json={"played_at": _day(-1), "title": "Tối vui"}).status_code == 200


def test_a_zero_too_many_is_refused():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Thừa số 0")
        sid = _evening(client, token, ids)
        body = {"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids["Hoàng"], "participant_ids": [ids["Lan"]]}
        assert client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json={**body, "total_amount": 9_000_000_000}).status_code == 422
        assert client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json={**body, "total_amount": 5_000_000}).status_code in (200, 201)


def test_the_server_clock_says_when_it_was_paid():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Giờ máy chủ")
        sid = _evening(client, token, ids)
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        body = client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True, "paid_at": "1999-01-01T00:00:00Z"}).json()
        assert not body["settlements"][0]["paid_at"].startswith("1999")


# ---------- Who may change whose name and account ----------


def test_deputy_adds_a_first_account_but_does_not_replace_one():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Phó và số tài khoản")
        pho = _deputy(client, token, invite)
        put = lambda who, tk, acc: client.put(
            f"/api/members/{ids[who]}", headers=_auth(tk), json={"name": who, "bank_id": "VCB" if acc else "", "account_no": acc, "account_name": "TEN" if acc else ""}
        )
        assert put("Lan", pho, "1234567890").status_code == 200
        assert put("Lan", pho, "1234567899").status_code == 200  # their own typo, the same day
        with db_cursor() as cur:
            cur.execute("UPDATE members SET bank_changed_at = ? WHERE id = ?", (f"{_day(-3)} 10:00:00", ids["Lan"]))
        assert put("Lan", pho, "1111111111").status_code == 403
        res = put("Tú", pho, "1111111111")  # typed by the Trưởng nhóm
        assert res.status_code == 403 and "Trưởng nhóm" in res.json()["detail"]
        assert put("Tú", pho, "").status_code == 403
        assert put("Tú", token, "2222222222").status_code == 200


def test_member_phone_does_not_rename_the_one_who_receives_money():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Đổi tên người nhận")
        member = _member_token(client, token, invite, "Máy lạ")
        same = {"name": "Tú giả", "bank_id": "VCB", "account_no": "0099887766", "account_name": "TEN TK"}
        assert client.put(f"/api/members/{ids['Tú']}", headers=_auth(member), json=same).status_code == 403
        assert client.put(f"/api/members/{ids['Minh']}", headers=_auth(member), json={"name": "Minh Béo"}).status_code == 200
        assert client.put(f"/api/members/{ids['Tú']}", headers=_auth(token), json={**same, "name": "Tú Anh"}).status_code == 200
        log = client.get("/api/money-log", headers=_auth(token)).json()
        assert "Tú → Tú Anh" in str(log)


# ---------- Links and files that leave the group ----------


def test_backup_holds_no_owner_code_and_no_link():
    """A Phó nhóm may download the backup; the owner code in it made them a Trưởng nhóm."""
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Sao lưu sạch")
        owner_code = client.get("/api/group", headers=_auth(token)).json()["owner_code"]
        sid = _evening(client, token, ids)
        url = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).text
        fund = client.post("/api/fund/share", headers=_auth(token, PHONE), json={}).json()["share_token"]
        signup = client.post("/api/signups", headers=_auth(token), json={"title": "Buổi tới", "date": _day(3)})
        assert signup.status_code in (200, 201), signup.text
        pho = _deputy(client, token, invite)
        res = client.get("/api/group/backup", headers=_auth(pho))
        assert res.status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT pay_token FROM sessions WHERE id = ?", (sid,))
            pay = cur.fetchone()["pay_token"]
            cur.execute("SELECT token FROM signups ORDER BY id DESC LIMIT 1")
            sheet = cur.fetchone()["token"]
        assert pay and pay in url
        for secret in (owner_code, pay, fund, sheet):
            assert secret.encode() not in res.content
        fd, path = tempfile.mkstemp(suffix=".db")
        os.write(fd, res.content)
        os.close(fd)
        con = sqlite3.connect(path)
        try:
            assert con.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 4  # still the group's own book
            assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            con.close()
            os.remove(path)


def test_only_who_writes_the_fund_opens_its_link():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Link sổ quỹ")
        member = _member_token(client, token, invite, "Máy Minh")
        assert client.post("/api/fund/share", headers=_auth(member, PHONE), json={}).status_code == 403
        made = client.post("/api/fund/share", headers=_auth(token), json={}).json()["share_token"]
        assert made
        # Once open, a member phone may still read it (the "Nộp quỹ bằng mã QR" button).
        assert client.post("/api/fund/share", headers=_auth(member, PHONE), json={}).json()["share_token"] == made


def test_admin_pro_page_has_no_invite_code(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "test-admin-key-holes2")
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Không lộ mã mời")
        with db_cursor() as cur:
            cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE invite_code = ?", (_day(20), invite))
        res = client.get("/api/admin/pro", headers={"X-Admin-Key": "test-admin-key-holes2"})
        assert res.status_code == 200
        assert "Không lộ mã mời" in res.text and invite not in res.text


# ---------- The fund and SePay ----------


def test_fund_rows_have_a_real_day_and_never_take_out_more_than_there_is():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Rút quỹ")
        add = lambda **kw: client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], **kw})
        assert add(kind="deposit", amount=200000).status_code in (200, 201)
        assert add(kind="deposit", amount=1000, entry_date="2099-01-01").status_code == 400
        assert add(kind="deposit", amount=1000, entry_date="2026-02-31").status_code == 400
        res = add(kind="withdraw", amount=500000)
        assert res.status_code == 400 and "200.000đ" in res.json()["detail"]
        assert add(kind="withdraw", amount=150000).status_code in (200, 201)


def test_paying_back_a_balance_works_even_when_the_treasurer_fronted_the_cash():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Hoàn số dư")
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "kind": "deposit", "amount": 100000})
        with db_cursor() as cur:  # the others owe the fund: cash is below what Lan put in
            cur.execute("SELECT group_id FROM members WHERE id = ?", (ids["Lan"],))
            gid = cur.fetchone()["group_id"]
            cur.execute("INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date) VALUES (?, ?, 'session', -80000, '', ?)", (gid, ids["Minh"], _day(0)))
        res = client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "kind": "withdraw", "amount": 100000})
        assert res.status_code in (200, 201), res.text


def test_sepay_money_above_the_amount_goes_to_the_fund_or_is_said():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Chuyển dư")
        sid = _evening(client, token, ids)  # Lan owes Hoàng 200.000đ
        hook = _hook(client, token, ids["Hoàng"])
        code = next(s for s in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"])["pay_code"]
        assert _send(client, hook, f"{code} Lan", 250000).status_code == 200
        last = client.get("/api/autopay", headers=_auth(token)).json()
        assert "dư 50.000đ, chưa ghi vào đâu" in str(last)

        # The same when Hoàng keeps the group's fund: the 50.000đ is Lan's, in the fund.
        client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "contribution": 0})
        two = _evening(client, token, ids)
        code = next(s for s in client.get(f"/api/sessions/{two}", headers=_auth(token)).json()["settlements"])["pay_code"]
        assert _send(client, hook, f"{code} Lan", 250000).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT amount, source FROM fund_entries WHERE member_id = ? AND settlement_id IS NOT NULL", (ids["Lan"],))
            rows = [dict(r) for r in cur.fetchall()]
        assert rows == [{"amount": 50000, "source": "sepay"}]
        assert "đã cộng vào quỹ" in str(client.get("/api/autopay", headers=_auth(token)).json())


# ---------- The pay page ----------


def test_a_phone_known_as_someone_else_does_not_add_a_drink_for_you():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Món hộ")
        old = _evening(client, token, ids)
        sid = _evening(client, token, ids)
        link = lambda s: client.post(f"/api/sessions/{s}/pay-link", headers=_auth(token)).json()
        tok = lambda s: (link(s).get("token") or link(s)["url"].split("tra=")[1])[:32]
        first, second = tok(old), tok(sid)
        st = client.get(f"/api/sessions/{old}", headers=_auth(token)).json()["settlements"][0]
        # Lan's phone says "Mình đã chuyển" for the older evening: the group knows it as Lan's.
        res = client.post(
            f"/api/public/pay/{first}/claims",
            headers={"X-Device-Key": PHONE},
            json={"from_member_id": ids["Lan"], "to_member_id": st["to_member_id"], "device_key": PHONE},
        )
        assert res.status_code in (200, 201), res.text
        item = {"name": "Nước", "amount": 20000, "kind": "drink"}
        no = client.post(f"/api/public/pay/{second}/items", headers={"X-Device-Key": PHONE}, json={**item, "member_id": ids["Hoàng"]})
        assert no.status_code == 409
        yes = client.post(f"/api/public/pay/{second}/items", headers={"X-Device-Key": PHONE}, json={**item, "member_id": ids["Lan"]})
        assert yes.status_code in (200, 201), yes.text
        big = client.post(f"/api/public/pay/{second}/items", headers={"X-Device-Key": PHONE}, json={**item, "amount": 500000, "member_id": ids["Lan"]})
        assert big.status_code == 422


# ---------- Rules of the partners, privacy ----------


def test_pictures_from_a_marketplace_are_refused():
    for url in (
        "https://down-vn.img.susercontent.com/file/abc.webp",
        "https://cf.shopee.vn/file/abc",
        "https://p16-oec-va.ibyteimg.com/x.jpg",
        "https://vn-live-01.slatic.net/p/x.jpg",
    ):
        assert monetization.market_image(url) and monetization._safe_image_url(url) == ""
    assert monetization._safe_image_url("https://example.com/vot.jpg") == "https://example.com/vot.jpg"
    assert not monetization.market_image("https://notshopee.vn.example.com/a.jpg")
    assert not monetization.market_image("https://myshopee.com.example/a.jpg")


def test_a_browser_cannot_invent_shuttle_points_events():
    with TestClient(app) as client:
        res = client.post("/api/monetization/events", json={"event_type": "shuttle_points", "target_id": "redeem"})
        assert res.status_code == 400


def test_recordings_leave_the_server_only_while_the_switch_is_on(monkeypatch):
    sent = []
    monkeypatch.setattr(routes_voice, "_recognize_vi_pcm", lambda pcm: sent.append(len(pcm)) or "ba hai")
    with TestClient(app) as client:
        token, _, _ = _group(client, "Giọng nói")
        call = lambda: client.post("/api/voice/transcribe", headers={**_auth(token), "Content-Type": "application/octet-stream"}, content=b"\x00" * 4000)
        assert call().status_code == 403 and not sent
        assert "không nhận và không lưu đoạn ghi âm" in client.get("/quyen-rieng-tu").text
        monkeypatch.setattr(routes_voice, "feature_on", lambda name: name == "voice_server")
        assert call().json() == {"text": "ba hai"} and sent == [4000]


def test_privacy_page_says_who_can_read_the_pay_link():
    with TestClient(app) as client:
        page = client.get("/quyen-rieng-tu").text
        assert "Ai có link trả tiền cũng chọn được một tên trong buổi" in page
        assert "Link trả tiền và sổ quỹ chỉ hiện phần của người đã chọn tên trên máy đó" not in page
