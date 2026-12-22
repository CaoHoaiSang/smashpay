"""Soát tiền 20/12/2026: the serious holes found when listing every way money could go wrong
(the list itself is kept private). Each test is the attack, and the app now refuses it."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-holes-")

import pytest
from fastapi.testclient import TestClient

import api.pay_marks as pay_marks
import api.routes_open_tours as routes_open_tours
import monetization
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

DAY = (today_vn() + timedelta(days=10)).isoformat()
PHONE = "member-phone-key-holes-0001"


@pytest.fixture(autouse=True)
def _fresh():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token, device=None):
    h = {"Authorization": f"Bearer {token}"}
    if device:
        h["X-Device-Key"] = device
    return h


def _member_token(client, owner, invite, label):
    sent = client.post("/api/groups/requests", json={"code": invite, "display_name": label}).json()
    req = next(r for r in client.get("/api/group/requests", headers=_auth(owner)).json() if r["display_name"] == label)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _deputy(client, owner, invite, label="Máy Phó"):
    token = _member_token(client, owner, invite, label)
    key = next(d["device_key"] for d in client.get("/api/group/devices", headers=_auth(owner)).json() if d["label"] == label)
    assert client.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200
    return token


def _group(client, name):
    created = client.post("/api/groups", json={"name": name}).json()
    token = created["token"]
    ids = {}
    for n, acc in (("Hoàng", "0011223344"), ("Lan", ""), ("Minh", ""), ("Tú", "0099887766")):
        body = {"name": n, "bank_id": "VCB" if acc else "", "account_no": acc, "account_name": "TEN TK" if acc else ""}
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    invite = client.get("/api/group", headers=_auth(token)).json()["invite_code"]
    return token, ids, invite


def _evening(client, token, ids, court=400000):
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Tối", "played_at": today_vn().isoformat(), "participant_ids": [ids["Hoàng"], ids["Lan"]]},
    ).json()["session"]["id"]
    client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={
            "category": "court",
            "title": "Sân",
            "split_type": "equal_split",
            "payer_id": ids["Hoàng"],
            "total_amount": court,
            "participant_ids": [ids["Hoàng"], ids["Lan"]],
        },
    )
    return sid


def _deposit_sheet(client, token, ids):
    assert client.post("/api/group/pro-trial", headers=_auth(token)).status_code == 200
    sheet = client.post(
        "/api/signups",
        headers=_auth(token),
        json={"title": "Cầu cọc", "date": DAY, "time": "19:00", "slots": 4, "deposit": 50000, "deposit_member_id": ids["Hoàng"]},
    ).json()
    client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "Khách A", "device_key": "guest-phone-holes-1"})
    eid = client.get(f"/api/public/signups/{sheet['token']}").json()["going"][0]["id"]
    return sheet, eid


def _fees_on(monkeypatch, on=True):
    real = monetization.feature_on
    monkeypatch.setattr(routes_open_tours, "feature_on", lambda name: on if name == "open_tour_fees" else real(name))


def _paid_tour(client, token, ids):
    tour = client.post(
        "/api/open-tours",
        headers=_auth(token),
        json={
            "title": "Giải thử",
            "date": DAY,
            "receiver_member_id": ids["Hoàng"],
            "events": [{"name": "Đơn nam", "kind": "singles", "fee": 100000}],
        },
    )
    assert tour.status_code == 201, tour.text
    tour = tour.json()
    ev = tour["events"][0]["id"]
    client.post(f"/api/public/open-tours/{tour['token']}/entries", json={"event_id": ev, "player1": "VĐV A", "device_key": "tour-phone-holes-1"})
    entry = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()["events"][0]["entries"][0]["id"]
    return tour, entry


# ---------- A13: changing costs after someone paid keeps what they paid ----------


def test_paid_transfer_stays_paid_and_only_the_difference_is_asked():
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Nhóm Sửa Sau Khi Trả")
        sid = _evening(client, token, ids)
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        st = full["settlements"][0]
        assert st["amount"] == 200000
        assert client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        exp = full["expenses"][0]
        body = {
            "category": "court",
            "title": "Sân",
            "split_type": "equal_split",
            "payer_id": ids["Hoàng"],
            "total_amount": 500000,
            "participant_ids": [ids["Hoàng"], ids["Lan"]],
            "base_updated_at": full["session"]["updated_at"],
        }
        assert client.put(f"/api/expenses/{exp['id']}", headers=_auth(token), json=body).status_code == 200
        after = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        rows = sorted((s["from_member_id"], s["to_member_id"], s["amount"], s["is_paid"]) for s in after["settlements"])
        assert rows == sorted([(ids["Lan"], ids["Hoàng"], 200000, 1), (ids["Lan"], ids["Hoàng"], 50000, 0)])
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert (card["debtors"], card["paid_debtors"]) == (1, 0)

        # Cheaper now: the one who received too much sends the rest back.
        body.update(total_amount=300000, base_updated_at=after["session"]["updated_at"])
        assert client.put(f"/api/expenses/{exp['id']}", headers=_auth(token), json=body).status_code == 200
        after = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        rows = sorted((s["from_member_id"], s["to_member_id"], s["amount"], s["is_paid"]) for s in after["settlements"])
        assert rows == sorted([(ids["Lan"], ids["Hoàng"], 200000, 1), (ids["Hoàng"], ids["Lan"], 50000, 0)])
        assert after["session"]["status"] == "open"


# ---------- M01: a group with money still open is not deleted ----------


def test_group_with_open_money_and_other_phones_is_not_deleted():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Còn Nợ")
        _member_token(client, token, invite, "Máy Lan")
        sid = _evening(client, token, ids)
        res = client.request("DELETE", "/api/group", headers=_auth(token), json={"confirm_name": "Nhóm Còn Nợ"})
        assert res.status_code == 409
        assert "lượt chuyển chưa trả" in res.json()["detail"]
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        res = client.request("DELETE", "/api/group", headers=_auth(token), json={"confirm_name": "Nhóm Còn Nợ"})
        assert res.status_code == 200, res.text


def test_a_group_only_its_leader_uses_is_not_deleted_with_money_open_either():
    """People pay through the pay link and read the Sổ quỹ link without a phone in the group."""
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Nhóm Thử")
        sid = _evening(client, token, ids)
        res = client.request("DELETE", "/api/group", headers=_auth(token), json={"confirm_name": "Nhóm Thử"})
        assert res.status_code == 409
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        res = client.request("DELETE", "/api/group", headers=_auth(token), json={"confirm_name": "Nhóm Thử"})
        assert res.status_code == 200, res.text

        token, ids, _ = _group(client, "Nhóm Thử Cọc")
        sheet, eid = _deposit_sheet(client, token, ids)
        assert client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(token), json={"paid": True}).status_code == 200
        res = client.request("DELETE", "/api/group", headers=_auth(token), json={"confirm_name": "Nhóm Thử Cọc"})
        assert res.status_code == 409
        assert "đã cọc" in res.json()["detail"]


# ---------- B39, B40, B41: deposits ----------


def test_only_the_receiver_or_hosts_mark_a_deposit_and_a_paid_name_stays():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Cọc")
        sheet, eid = _deposit_sheet(client, token, ids)
        member = _member_token(client, token, invite, "Máy TV")
        res = client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(member), json={"paid": True})
        assert res.status_code == 403
        assert client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(token), json={"paid": True}).status_code == 200
        assert client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(member), json={"paid": False}).status_code == 403
        res = client.delete(f"/api/signups/{sheet['id']}/entries/{eid}", headers=_auth(token))
        assert res.status_code == 409
        assert client.delete(f"/api/signups/{sheet['id']}", headers=_auth(token)).status_code == 409
        # Refunded: untick, then the name can go.
        assert client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(token), json={"paid": False}).status_code == 200
        assert client.delete(f"/api/signups/{sheet['id']}/entries/{eid}", headers=_auth(token)).status_code == 200


def test_a_member_phone_cannot_drop_a_deposit_from_a_session():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Cọc Buổi")
        sheet, eid = _deposit_sheet(client, token, ids)
        client.post(f"/api/signups/{sheet['id']}/entries/{eid}/paid", headers=_auth(token), json={"paid": True})
        sid = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()["session"]["session"]["id"]
        pid = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["prepayments"][0]["id"]
        member = _member_token(client, token, invite, "Máy TV")
        assert client.delete(f"/api/sessions/{sid}/prepayments/{pid}", headers=_auth(member)).status_code == 403
        assert client.delete(f"/api/sessions/{sid}/prepayments/{pid}", headers=_auth(token)).status_code == 200


# ---------- B48, B49, D17: open tournament fees ----------


def test_only_the_receiver_or_hosts_mark_a_fee_and_a_paid_entry_stays(monkeypatch):
    _fees_on(monkeypatch)
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Giải")
        tour, entry = _paid_tour(client, token, ids)
        member = _member_token(client, token, invite, "Máy TV")
        url = f"/api/open-tours/{tour['id']}/entries/{entry}/paid"
        assert client.post(url, headers=_auth(member), json={"paid": True}).status_code == 403
        assert client.post(url, headers=_auth(token), json={"paid": True}).status_code == 200
        assert client.post(url, headers=_auth(member), json={"paid": False}).status_code == 403
        assert client.delete(f"/api/open-tours/{tour['id']}/entries/{entry}", headers=_auth(token)).status_code == 409
        assert client.delete(f"/api/open-tours/{tour['id']}", headers=_auth(token)).status_code == 409


def test_fees_through_the_app_wait_for_the_switch(monkeypatch):
    _fees_on(monkeypatch, False)
    with TestClient(app) as client:
        token, ids, _ = _group(client, "Nhóm Giải Tắt")
        body = {"title": "Giải", "date": DAY, "receiver_member_id": ids["Hoàng"], "events": [{"name": "Đơn", "kind": "singles", "fee": 100000}]}
        assert client.post("/api/open-tours", headers=_auth(token), json=body).status_code == 403
        body["events"][0]["fee"] = 0
        assert client.post("/api/open-tours", headers=_auth(token), json=body).status_code == 201

        _fees_on(monkeypatch, True)
        tour, _entry = _paid_tour(client, token, ids)
        _fees_on(monkeypatch, False)
        ev = tour["events"][0]
        edit = {"title": "Giải đổi tên", "date": DAY, "receiver_member_id": ids["Hoàng"], "events": [{"id": ev["id"], "name": "Đơn nam", "kind": "singles", "fee": 100000}]}
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=edit).status_code == 200
        edit["events"][0]["fee"] = 150000
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=edit).status_code == 403
        edit["events"][0]["fee"] = 100000
        edit["events"].append({"name": "Đôi nam", "kind": "doubles", "fee": 50000})
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=edit).status_code == 403


# ---------- A49: shuttle purchases ----------


def test_a_member_phone_only_writes_a_purchase_it_paid_itself(monkeypatch):
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Kho")
        member = _member_token(client, token, invite, "Máy Minh")
        body = {"brand": "Yonex", "tubes": 2, "per_tube": 12, "price_per_tube": 240000, "payer_id": ids["Minh"]}
        assert client.post("/api/shuttles/batches", headers=_auth(member), json=body).status_code == 403
        # Logged in, and the Trưởng nhóm approved that this login is Minh.
        monkeypatch.setattr(pay_marks, "verified_member", lambda cur, group_id, account_id: ids["Minh"])
        assert client.post("/api/shuttles/batches", headers=_auth(member), json=body).status_code == 201
        other = {**body, "payer_id": ids["Lan"]}
        assert client.post("/api/shuttles/batches", headers=_auth(member), json=other).status_code == 403
        assert client.post("/api/shuttles/batches", headers=_auth(token), json=other).status_code == 201
        assert client.put("/api/group/member-costs", headers=_auth(token), json={"on": False}).status_code == 200
        res = client.post("/api/shuttles/batches", headers=_auth(member), json=body)
        assert res.status_code == 403
        assert "Trưởng nhóm" in res.json()["detail"]


# ---------- B02: the treasurer's name on the Sổ quỹ link ----------


def test_picking_the_treasurers_name_does_not_make_a_phone_the_treasurer():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Quỹ")
        assert client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 0}).status_code == 200
        member = _member_token(client, token, invite, "Máy gian")
        pick = client.post("/api/fund/me", headers=_auth(member, PHONE), json={"member_id": ids["Hoàng"], "device_key": PHONE})
        assert pick.status_code == 200, pick.text
        view = client.get("/api/fund", headers=_auth(member, PHONE)).json()
        assert view["can_write"] is False
        assert view["holder_unverified"] is True
        assert view.get("private_view") is True
        write = client.post("/api/fund/entries", headers=_auth(member, PHONE), json={"member_id": ids["Tú"], "amount": 500000, "note": "nộp"})
        assert write.status_code == 403
        assert client.post(f"/api/fund/viewers/{ids['Hoàng']}/vouch", headers=_auth(member, PHONE)).status_code == 403

        # The Trưởng nhóm knows it is Hoàng's phone.
        assert client.post(f"/api/fund/viewers/{ids['Hoàng']}/vouch", headers=_auth(token)).status_code == 200
        view = client.get("/api/fund", headers=_auth(member, PHONE)).json()
        assert view["can_write"] is True
        write = client.post("/api/fund/entries", headers=_auth(member, PHONE), json={"member_id": ids["Tú"], "amount": 500000, "note": "nộp"})
        assert write.status_code == 201, write.text
        # "Mở lại" forgets the phone, and the trust with it.
        assert client.delete(f"/api/fund/viewers/{ids['Hoàng']}", headers=_auth(token)).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM fund_viewers WHERE member_id = ?", (ids["Hoàng"],))
            assert cur.fetchone()["n"] == 0


# ---------- M02: a Phó nhóm and the accounts money goes to ----------


def test_a_deputy_cannot_move_the_treasurers_account_and_the_leader_sees_other_changes():
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm STK")
        deputy = _deputy(client, token, invite)
        assert client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 0}).status_code == 200
        res = client.put(f"/api/members/{ids['Hoàng']}", headers=_auth(deputy), json={"name": "Hoàng", "bank_id": "TCB", "account_no": "9999999999", "account_name": "KE GIAN"})
        assert res.status_code == 403
        assert "thủ quỹ" in res.json()["detail"]

        # An account already there is the Trưởng nhóm's to replace (22/12/2026); a first one the
        # deputy may type, and the Trưởng nhóm sees who typed it.
        assert client.put(f"/api/members/{ids['Tú']}", headers=_auth(deputy), json={"name": "Tú", "bank_id": "TCB", "account_no": "8888888888", "account_name": "TU"}).status_code == 403
        res = client.put(f"/api/members/{ids['Lan']}", headers=_auth(deputy), json={"name": "Lan", "bank_id": "TCB", "account_no": "8888888888", "account_name": "LAN"})
        assert res.status_code == 200, res.text
        assert res.json()["bank_changed_deputy"] == 1
        res = client.put(f"/api/members/{ids['Lan']}", headers=_auth(token), json={"name": "Lan", "bank_id": "TCB", "account_no": "8888888889", "account_name": "LAN"})
        assert res.json()["bank_changed_deputy"] == 0
        res = client.put(f"/api/members/{ids['Tú']}", headers=_auth(token), json={"name": "Tú", "bank_id": "TCB", "account_no": "7777777777", "account_name": "TU"})
        assert res.status_code == 200
        assert res.json()["bank_changed_deputy"] == 0
        # The Trưởng nhóm changes the treasurer's account if it is really needed.
        res = client.put(f"/api/members/{ids['Hoàng']}", headers=_auth(token), json={"name": "Hoàng", "bank_id": "TCB", "account_no": "1234567890", "account_name": "HOANG"})
        assert res.status_code == 200


# ---------- C34 (checked, not a hole): the device list holds no secret ----------


def test_the_device_list_gives_a_deputy_no_key_a_phone_uses():
    """The `device_key` a host sees names a device in the group (to remove it or change its
    role); the key a phone sends for check-in, the fund or the pay link is made on the phone
    and never sent to this list."""
    with TestClient(app) as client:
        token, ids, invite = _group(client, "Nhóm Máy")
        deputy = _deputy(client, token, invite)
        member = _member_token(client, token, invite, "Máy Lan")
        client.post("/api/fund/me", headers=_auth(member, PHONE), json={"member_id": ids["Lan"], "device_key": PHONE})
        listed = client.get("/api/group/devices", headers=_auth(deputy)).json()
        assert PHONE not in str(listed)
