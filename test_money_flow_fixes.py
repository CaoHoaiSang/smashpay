"""Lỗi tiền tìm ra khi chạy thử từng tình huống (21/12/2026): trừ quỹ người đã chuyển khoản,
mở lại chi phí, giá khách lẻ đồng, "vừa đổi" cạnh số tài khoản nhập lần đầu, ~X/người."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-money-flow-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from calculator import calculate_session_summary
from database import db_cursor, init_db
from main import app
from monetization import today_vn

NAMES = ("Hoàng", "Lan", "Minh", "Tú")


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, names=NAMES):
    created = client.post("/api/groups", json={"name": "CLB Dòng Tiền"}).json()
    token = created["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids, created["group"]


def _member_phone(client, owner, group):
    sent = client.post("/api/groups/requests", json={"code": group["invite_code"], "display_name": "Máy Minh"}).json()
    req = client.get("/api/group/requests", headers=_auth(owner)).json()[0]
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _evening(client, token, ids, payer, amount=400000, day=None, **extra):
    people = list(ids.values())
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Buổi tối", "played_at": (day or today_vn()).isoformat(), "participant_ids": people, **extra},
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids[payer], "total_amount": amount, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    return sid


def _open(client, token, sid):
    return client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()


def _mark(client, token, sid, name):
    row = next(s for s in _open(client, token, sid)["settlements"] if s["from_name"] == name)
    res = client.patch(f"/api/settlements/{row['id']}", headers=_auth(token), json={"is_paid": True})
    assert res.status_code == 200, res.text
    return row


def _fund(client, token, ids, holder):
    for name in ids:
        assert client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": 300000}).status_code == 201
    return client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids[holder]}).json()


def _balances(fund):
    assert fund["cash"] == sum(m["balance"] for m in fund["members"])
    return {m["name"]: m["balance"] for m in fund["members"]}


# ---------- Trừ quỹ ----------


def test_the_fund_does_not_charge_someone_who_already_transferred_to_the_treasurer():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        before = _fund(client, token, ids, "Hoàng")
        sid = _evening(client, token, ids, "Hoàng")
        _mark(client, token, sid, "Minh")  # 100.000đ by bank transfer to Hoàng, who holds the fund

        plan = client.get(f"/api/sessions/{sid}/fund", headers=_auth(token)).json()
        assert plan["paid_by_hand"] == 1
        # Hoàng's own share, Lan and Tú; Minh is not in the list.
        assert {c["name"]: c["change"] for c in plan["changes"]} == {"Hoàng": -100000, "Lan": -100000, "Tú": -100000}
        # 400.000đ left the fund for the court, Minh's 100.000đ came back to the holder.
        assert plan["cash_change"] == -300000

        res = client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        assert res.status_code == 200, res.text
        assert res.json()["fund"]["outdated"] is False, "nothing changed since: do not ask to run it again"
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert _balances(fund) == {"Hoàng": 200000, "Lan": 200000, "Minh": 300000, "Tú": 200000}
        assert fund["cash"] == before["cash"] - 300000

        undone = client.delete(f"/api/sessions/{sid}/fund", headers=_auth(token)).json()
        paid = {s["from_name"]: bool(s["is_paid"]) for s in undone["session"]["settlements"]}
        assert paid == {"Lan": False, "Minh": True, "Tú": False}, "what Minh paid by hand stays paid"
        assert _balances(client.get("/api/fund", headers=_auth(token)).json()) == _balances(before)


def test_a_transfer_between_two_players_leaves_the_fund_alone():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        _fund(client, token, ids, "Hoàng")
        sid = _evening(client, token, ids, "Lan")  # Lan fronted it, Hoàng holds the fund
        _mark(client, token, sid, "Minh")
        client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        # Lan is owed 300.000đ, got 100.000đ from Minh in her account: 200.000đ through the fund.
        assert _balances(fund) == {"Hoàng": 200000, "Lan": 500000, "Minh": 300000, "Tú": 200000}
        assert fund["cash"] == 1200000


def test_the_treasurer_who_paid_somebody_by_hand_used_the_funds_cash():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        _fund(client, token, ids, "Hoàng")
        sid = _evening(client, token, ids, "Lan")
        _mark(client, token, sid, "Hoàng")
        client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert _balances(fund) == {"Hoàng": 200000, "Lan": 500000, "Minh": 200000, "Tú": 200000}
        assert fund["cash"] == 1100000


def test_applying_twice_still_gives_the_same_books():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        _fund(client, token, ids, "Hoàng")
        sid = _evening(client, token, ids, "Hoàng")
        _mark(client, token, sid, "Minh")
        for _ in range(2):
            assert client.post(f"/api/sessions/{sid}/fund", headers=_auth(token)).status_code == 200
        assert _balances(client.get("/api/fund", headers=_auth(token)).json())["Minh"] == 300000


# ---------- Mở lại chi phí ----------


def test_an_evening_opened_again_says_so_and_only_a_host_opens_it():
    with TestClient(app) as client:
        token, ids, group = _group(client)
        sid = _evening(client, token, ids, "Hoàng", day=today_vn() - timedelta(days=1))
        assert _open(client, token, sid)["session"]["closed_at"] is None, "never closed"
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True}).json()["session"]["closed_at"]
        # '' (opened again) is not NULL (never closed): the page must not close it by itself again.
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": False}).json()["session"]["closed_at"] == ""
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True}).json()["session"]["closed_at"]

        # An evening from before "Chốt" existed can be opened the same way — by a host.
        old = _evening(client, token, ids, "Hoàng", day=today_vn() - timedelta(days=2))
        member = _member_phone(client, token, group)
        assert client.post(f"/api/sessions/{old}/close", headers=_auth(member), json={"closed": False}).status_code == 403
        assert client.post(f"/api/sessions/{old}/close", headers=_auth(token), json={"closed": False}).json()["session"]["closed_at"] == ""


# ---------- Giá khách: người chơi cố định trả bằng nhau ----------


def _six(total, exact):
    people = [{"id": i, "name": f"P{i}"} for i in range(1, 6)] + [{"id": 6, "name": "Khách", "is_guest": 1}]
    court = {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": total, "participant_ids": [1, 2, 3, 4, 5, 6]}
    return calculate_session_summary(people, [court], guest_fee=80000, guest_exact=exact)


def test_regulars_with_the_same_bills_pay_the_same_next_to_an_exact_guest_price():
    summary = _six(700000, 2)
    shares = {r["name"]: r["consumed"] for r in summary["member_summaries"]}
    assert shares.pop("Khách") == 80000
    assert set(shares.values()) == {124000}
    odd = [r["consumed"] for r in _six(700003, 2)["member_summaries"] if r["name"] != "Khách"]
    assert sum(odd) == 620003 and max(odd) - min(odd) <= 1


def test_older_evenings_keep_the_numbers_people_were_told():
    old = sorted(r["consumed"] for r in _six(700000, 1)["member_summaries"] if r["name"] != "Khách")
    assert sum(old) == 620000 and old == sorted(r["consumed"] for r in _six(700000, True)["member_summaries"] if r["name"] != "Khách")


# ---------- Số tài khoản: "vừa đổi" chỉ khi có đổi ----------

BANK_A = {"bank_id": "VCB", "account_no": "0011002233", "account_name": "TRAN VAN HOANG"}
BANK_B = {"bank_id": "ACB", "account_no": "99887766", "account_name": "TRAN VAN HOANG"}
NO_BANK = {"bank_id": "", "account_no": "", "account_name": ""}


def _changed_note(client, token, ids):
    sid = _evening(client, token, ids, "Hoàng")
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    page = client.get(f"/api/public/pay/{link}?me={ids['Lan']}", headers={"X-Device-Key": "may-cua-lan-0001"}).json()
    return page["me"]["pays"][0]["account_changed"]


def _set_bank(client, token, member_id, bank):
    res = client.put(f"/api/members/{member_id}", headers=_auth(token), json={"name": "Hoàng", **bank})
    assert res.status_code == 200, res.text
    return res.json()


def test_the_first_account_ever_is_not_a_change():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        assert _set_bank(client, token, ids["Hoàng"], BANK_A)["bank_first"] == 1
        assert _changed_note(client, token, ids) == ""
        _set_bank(client, token, ids["Hoàng"], BANK_B)
        assert _changed_note(client, token, ids) == today_vn().isoformat()


def test_clearing_the_account_first_does_not_hide_a_change():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        _set_bank(client, token, ids["Hoàng"], BANK_A)
        _set_bank(client, token, ids["Hoàng"], NO_BANK)
        assert _set_bank(client, token, ids["Hoàng"], BANK_B)["bank_first"] == 0
        assert _changed_note(client, token, ids) == today_vn().isoformat()


# ---------- ~X/người trên trang trả tiền ----------


def test_the_pay_page_gives_a_share_per_person_only_when_shares_are_alike():
    with TestClient(app) as client:
        token, ids, _ = _group(client)
        sid = _evening(client, token, ids, "Hoàng")
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        assert client.get(f"/api/public/pay/{link}").json()["per_person"] == 100000
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "drink", "title": "Nước", "split_type": "equal_split", "payer_id": ids["Hoàng"], "total_amount": 40000, "participant_ids": [ids["Lan"], ids["Minh"]]},
        )
        assert client.get(f"/api/public/pay/{link}").json()["per_person"] == 0


# ---------- Khoản quỹ chờ xác nhận: nút "Đúng" không bấm hụt ----------


def test_the_fund_says_when_this_phone_cannot_answer_yes_yet():
    with TestClient(app) as client:
        token, ids, group = _group(client)
        phone = {**_auth(_member_phone(client, token, group)), "X-Device-Key": "may-cua-minh-0001"}
        assert client.post("/api/fund/me", headers=phone, json={"member_id": ids["Minh"], "device_key": "may-cua-minh-0001"}).status_code == 200
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Minh"], "amount": 200000})
        todo = client.get("/api/fund", headers=phone).json()["todo"]
        assert [t["can_agree"] for t in todo] == [False]
        assert client.post(f"/api/fund/entries/{todo[0]['id']}/confirm", headers=phone, json={}).status_code == 403


def test_group_features_say_which_switches_the_group_set_itself():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        assert client.get("/api/group/features", headers=_auth(token)).json()["chosen"] == []
        saved = client.put("/api/group/features", headers=_auth(token), json={"features": {"guest_fee": False}}).json()
        assert saved["chosen"] == ["guest_fee"]


def test_new_columns_can_be_added_twice():
    init_db()
    with db_cursor() as cur:
        cur.execute("PRAGMA table_info(members)")
        assert "bank_first" in {r["name"] for r in cur.fetchall()}
