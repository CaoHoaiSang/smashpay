"""Đợt 8.10: đăng ký kèm người đi cùng, giá sân theo khung giờ. (Công tắc SePay:
test_autopay_api.py; giờ trên sân: test_recap.py; nhãn trình cạnh Elo: test_guest_levels.py.)"""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-810-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_friends_take_a_seat_each_and_their_share_goes_to_the_registrant():
    day = (today_vn() + timedelta(days=5)).isoformat()
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Đi Cùng"}).json()["token"]
        sheet = client.post("/api/signups", headers=_auth(token), json={"title": "Kèo bạn bè", "date": day, "time": "19:00", "slots": 4}).json()
        pub = f"/api/public/signups/{sheet['token']}"
        client.post(f"{pub}/entries", json={"name": "Minh", "device_key": "phone-minh-0001"})
        res = client.post(f"{pub}/entries", json={"name": "Hoa", "device_key": "phone-hoa-00001", "companions": ["Tuấn", "", ""]})
        assert res.status_code == 201, res.text
        body = res.json()
        assert len(body["companion_ids"]) == 3 and body["companions_going"] == 2  # 4 seats: Minh, Hoa, Tuấn, 1 friend
        going = [(e["name"], e.get("with")) for e in body["going"]]
        assert going == [("Minh", None), ("Hoa", None), ("Tuấn", "Hoa"), ("Bạn của Hoa", "Hoa")]
        assert [(e["name"], e.get("with")) for e in body["waitlist"]] == [("Bạn của Hoa 2", "Hoa")]
        assert "phone-hoa" not in str(body)
        too_many = client.post(f"{pub}/entries", json={"name": "Lan", "device_key": "phone-lan-00001", "companions": ["a", "b", "c", "d"]})
        assert too_many.status_code == 422

        # Another phone cannot give up Hoa's friends; Hoa's phone can drop one friend alone.
        friend = next(e for e in body["going"] if e["name"] == "Bạn của Hoa")
        assert client.post(f"{pub}/entries/{friend['id']}/cancel", json={"device_key": "phone-minh-0001"}).status_code == 403
        alone = client.post(f"{pub}/entries/{friend['id']}/cancel", json={"device_key": "phone-hoa-00001"}).json()
        assert [e["name"] for e in alone["going"]] == ["Minh", "Hoa", "Tuấn", "Bạn của Hoa 2"]  # moved up
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM reliability_marks WHERE signup_id = ?", (sheet["id"],))
            assert cur.fetchone()["n"] == 0  # a friend's place given back is not a mark on anyone

        # The sheet becomes an evening: friends are guests whose share Hoa pays.
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()["session"]
        sid = made["session"]["id"]
        people = {p["name"]: p for p in made["participants"]}
        assert people["Tuấn"]["payer_member_id"] == people["Hoa"]["id"]
        assert people["Bạn của Hoa 2"]["payer_member_id"] == people["Hoa"]["id"]
        assert people["Minh"]["payer_member_id"] is None
        ids = [p["id"] for p in made["participants"]]
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": people["Minh"]["id"], "total_amount": 400000, "participant_ids": ids},
        )
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        owed = {(s["from_name"], s["to_name"]): s["amount"] for s in full["settlements"]}
        assert owed == {("Hoa", "Minh"): 300000}  # Hoa's own share + two friends'


def test_giving_up_takes_your_friends_with_you_and_counts_once():
    day = (today_vn() + timedelta(days=5)).isoformat()
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Nhường Cả Nhóm"}).json()["token"]
        sheet = client.post("/api/signups", headers=_auth(token), json={"title": "Kèo", "date": day, "time": "19:00", "slots": 2}).json()
        pub = f"/api/public/signups/{sheet['token']}"
        hoa = client.post(f"{pub}/entries", json={"name": "Hoa", "device_key": "phone-hoa-00002", "companions": ["Tuấn"]}).json()
        client.post(f"{pub}/entries", json={"name": "Chi", "device_key": "phone-chi-00002"})
        gone = client.post(f"{pub}/entries/{hoa['entry_id']}/cancel", json={"device_key": "phone-hoa-00002"}).json()
        assert [e["name"] for e in gone["going"]] == ["Chi"] and gone["gave_up"]["moved_up"] == ["Chi"]
        with db_cursor() as cur:
            cur.execute("SELECT name FROM reliability_marks WHERE signup_id = ?", (sheet["id"],))
            assert [r["name"] for r in cur.fetchall()] == ["Hoa"]


def test_court_cost_splits_an_evening_across_the_peak_window():
    from datetime import date

    from court_rates import clean_plan, clean_rates, court_cost, plan_price

    rates = {"normal": 100000, "peak": 150000, "peak_from": "17:00", "peak_to": "21:00", "weekend_peak": True}
    wed, sat = date(2027, 1, 13), date(2027, 1, 16)
    assert court_cost(rates, wed, "19:00", 2, 2) == {"total": 600000, "peak_hours": 2.0, "normal_hours": 0.0, "timed": True}
    mixed = court_cost(rates, wed, "16:00", 2, 1)  # 1 h normal + 1 h peak
    assert mixed["total"] == 250000 and mixed["peak_hours"] == 1.0
    assert court_cost(rates, wed, "20:30", 1, 1)["total"] == 125000  # 30 min peak + 30 min after
    assert court_cost(rates, sat, "08:00", 2, 1)["total"] == 300000  # weekend: all day
    untimed = court_cost(rates, wed, "", 2, 1)
    assert untimed == {"total": 200000, "peak_hours": 0.0, "normal_hours": 2.0, "timed": False}  # no time: no guessing
    late = {"normal": 100000, "peak": 80000, "peak_from": "22:00", "peak_to": "06:00"}  # cheaper late window past midnight
    assert court_cost(late, wed, "21:00", 2, 1)["total"] == 180000
    assert clean_rates({"normal": 0, "peak": 150000}) == {}
    assert clean_rates({"normal": 100000, "peak": 150000})["peak"] == 0  # no window: dropped
    plan = clean_plan({"courts": 2, "hours": 2, "tubes": 1, "tube_price": 270000, "people": 12, "buffer": 5000, "female_off": 10000})
    assert plan_price(plan, 600000) == {"price": 80000, "price_female": 70000}  # (600k+270k)/12 = 72.5k +5k → 80k
    assert clean_plan({"courts": 2}) == {}


def test_weekly_sheet_follows_the_saved_court_prices():
    day = (today_vn() + timedelta(days=2)).isoformat()
    plan = {"courts": 2, "hours": 2, "tubes": 1, "tube_price": 270000, "people": 12, "buffer": 5000, "female_off": 0}
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Giờ Vàng"}).json()
        token = owner["token"]
        bad = client.put("/api/group/court-rates", headers=_auth(token), json={"normal": 100000, "peak": 150000})
        assert bad.status_code == 400
        saved = client.put(
            "/api/group/court-rates", headers=_auth(token), json={"normal": 100000, "peak": 150000, "peak_from": "17:00", "peak_to": "21:00"}
        ).json()["rates"]
        assert saved["peak"] == 150000
        planned = client.post(
            "/api/signups",
            headers=_auth(token),
            json={"title": "Tối thứ", "date": day, "time": "19:00", "slots": 12, "guest_fee": 80000, "repeat_weekly": True, "price_plan": plan},
        ).json()
        by_hand = client.post(
            "/api/signups", headers=_auth(token), json={"title": "Giá tay", "date": day, "time": "19:00", "slots": 12, "guest_fee": 70000, "repeat_weekly": True}
        ).json()
        # The court raises the peak price: next week's sheet follows, the hand-priced one does not.
        client.put(
            "/api/group/court-rates", headers=_auth(token), json={"normal": 100000, "peak": 200000, "peak_from": "17:00", "peak_to": "21:00"}
        )
        nxt = client.post(f"/api/signups/{planned['id']}/next", headers=_auth(token)).json()
        assert nxt["guest_fee"] == 95000  # (2×2×200k + 270k) / 12 = 89.2k + 5k → 95k
        assert client.post(f"/api/signups/{by_hand['id']}/next", headers=_auth(token)).json()["guest_fee"] == 70000
        member = client.post("/api/groups/requests", json={"code": owner["group"]["invite_code"], "display_name": "Máy Chi"}).json()
        req = next(r for r in client.get("/api/group/requests", headers=_auth(token)).json() if r["display_name"] == "Máy Chi")
        client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(token))
        m_token = client.get("/api/groups/requests/status", params={"claim": member["claim_code"]}).json()["token"]
        assert client.get("/api/group/court-rates", headers=_auth(m_token)).json()["rates"]["peak"] == 200000
        assert client.put("/api/group/court-rates", headers=_auth(m_token), json={"normal": 1}).status_code == 403
