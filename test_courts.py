"""Đợt 3 — Sân trống giờ chót (mẫu ST1–ST9, thiết kế lại sau lượt rà 20/12/2026).
Pure rules (court_offers.py) and the whole flow through the API, with the review's fixes:
S1 nothing shows before the site owner switches a court on; a new court cannot ask for the
whole price; S2 "Mình đã chuyển" never expires by itself; S3 the court's link alone opens
nothing; S4 one waiting request, two upcoming holds; S5 the struck price is the approved board;
S6 the rules are copied onto the hold."""

import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-courts-")

import pytest
from fastapi.testclient import TestClient

import court_offers as co
from api import routes_courts
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "courts-admin-key-1234567890"
APP = {"X-SmashPay-App": "1"}
BOARD = [{"from": "05:00", "to": "17:00", "price": 80000, "days": "all"}, {"from": "17:00", "to": "23:00", "price": 140000, "days": "all"}]


class PureRulesTest(unittest.TestCase):
    def test_board_price_and_discount(self):
        board = co.clean_board(BOARD + [{"from": "x", "to": "y", "price": 1}])
        self.assertEqual(len(board), 2)
        self.assertEqual(co.board_price(board, date(2026, 12, 26), "19:00"), 140000)
        self.assertEqual(co.board_price(board, date(2026, 12, 26), "06:00"), 80000)
        self.assertEqual(co.board_price(board, date(2026, 12, 26), "23:30"), 0)
        self.assertIsNone(co.check_price(140000, 90000))
        self.assertIn("không được cao hơn", co.check_price(140000, 150000))
        self.assertIn("bảng giá", co.check_price(0, 90000))
        self.assertEqual(co.discount_pct(140000, 90000), 36)

    def test_cells_merge_into_runs(self):
        cells = [("Sân 1", 6), ("Sân 1", 7), ("Sân 1", 9), ("Sân 2", 6), ("Sân 1", 8)]
        self.assertEqual(co.merge_cells(cells), [("Sân 1", 6, 10), ("Sân 2", 6, 7)])

    def test_new_court_never_takes_the_whole_price(self):
        full = co.clean_booking({"pay_mode": "full"})
        self.assertEqual(co.payment(full, 180000, new_court=False)["deposit"], 180000)
        capped = co.payment(full, 180000, new_court=True)
        self.assertEqual((capped["mode"], capped["deposit"], capped["note"]), ("deposit", 54000, "new_full"))
        half = co.clean_booking({"pay_mode": "deposit", "deposit_pct": 50})
        self.assertEqual(co.payment(half, 180000, new_court=True)["deposit"], 54000)
        venue = co.clean_booking({"pay_mode": "venue"})
        self.assertEqual(co.payment(venue, 180000, False)["deposit"], 0)
        self.assertEqual(co.payment(venue, 180000, False, player_strikes=2)["deposit"], 54000)

    def test_a_paid_claim_never_expires_by_itself(self):
        now = datetime(2026, 12, 26, 18, 0)
        asked = (now - timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S")
        self.assertEqual(co.swept({"status": "requested", "requested_at": asked}, now), "expired")
        due = (now - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
        self.assertEqual(co.swept({"status": "confirmed", "pay_deadline": due}, now), "expired")
        claimed = {"status": "paid_claimed", "claimed_at": asked, "day": "2026-12-26", "start": "19:00", "end": "21:00"}
        self.assertIsNone(co.swept(claimed, now))
        self.assertIsNone(co.swept(claimed, now + timedelta(days=3)))
        self.assertTrue(co.claim_stale(claimed, now + timedelta(minutes=40)))

    def test_player_limits_and_strikes(self):
        now = datetime(2026, 12, 26, 12, 0)
        self.assertIsNone(co.limits([], now))
        self.assertIn("chờ sân trả lời", co.limits([{"status": "requested"}], now))
        upcoming = [{"status": "held", "day": "2026-12-27", "start": "19:00"}] * 2
        self.assertIn("tối đa 2", co.limits(upcoming, now))
        self.assertEqual(co.strikes([{"status": "no_show", "day": "2026-12-20"}] * 2, date(2026, 12, 26)), 2)

    def test_refund_follows_the_copied_rules_and_phone_rules(self):
        pol = {"refund": True, "cancel_hours": 24}
        self.assertTrue(co.refund_due(pol, "2026-12-27", "19:00", datetime(2026, 12, 26, 18, 0)))
        self.assertFalse(co.refund_due(pol, "2026-12-27", "19:00", datetime(2026, 12, 26, 20, 0)))
        self.assertEqual(co.clean_phone("+84 912 345 123"), "0912345123")
        self.assertEqual(co.clean_phone("12345"), "")
        self.assertEqual(co.mask_phone("0912345123"), "09•• ••• 123")
        text = co.message_text("Sân Cầu Giấy", "Hoàng", "Sân 5", "2026-12-26", "19:00", "21:00", "G4821", 90000, "GIU 4821")
        self.assertIn("mã giữ G4821", text)
        self.assertIn("90.000đ", text)
        self.assertNotIn("http", text)


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    state = {"account": None}
    monkeypatch.setattr(routes_courts, "login_account_id", lambda request: state["account"])
    monkeypatch.setattr(routes_courts, "feature_on", lambda name: name == "court_partners")
    yield state
    reset_limiters()


def _admin():
    return {"X-Admin-Key": ADMIN_KEY}


def _auth(token):
    return {"Authorization": f"Bearer {token}", **APP}


def _group_with_waiting(client, start="19:00", slots=4):
    created = client.post("/api/groups", json={"name": "CLB Sân Thêm"}).json()
    token = created["token"]
    day = (today_vn() + timedelta(days=1)).isoformat()
    sheet = client.post(
        "/api/signups",
        headers=_auth(token),
        json={"title": "Cầu tối", "date": day, "time": start, "end_time": "21:00", "venue": "Sân Cầu Giấy", "slots": slots, "courts": 1},
    ).json()
    for i, name in enumerate(["An", "Bình", "Chi", "Dũng", "Em", "Phương"]):
        client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": name, "device_key": f"dev-court-{i}-000"})
    return token, created["group"]["id"], sheet, day


def _link(client, token, sheet, pid):
    """SS1: the sheet is played at this partner court (picked from the suggestions)."""
    out = client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"partner_id": pid}).json()
    assert out["partner"]["id"] == pid
    return out


def _court(client, env, account=900):
    made = client.post(
        "/api/admin/courts",
        headers=_admin(),
        json={"name": "Sân cầu lông Cầu Giấy", "address": "12 ngõ 165 Cầu Giấy", "courts": 8, "price_board": BOARD},
    ).json()
    assert made["status"] == "pending" and not made["visible"]
    token = made["token"]
    # S3: the link alone opens nothing.
    env["account"] = None
    page = client.get(f"/api/court/{token}").json()
    assert page == {"owner": False, "name": "Sân cầu lông Cầu Giấy", "logged_in": False, "asked": False}
    env["account"] = account
    assert client.post(f"/api/court/{token}/claim", headers=APP).json()["asked"] is True
    assert client.get(f"/api/court/{token}").json()["owner"] is False
    # S1: switching on needs the paperwork.
    res = client.post(f"/api/admin/courts/{made['id']}/approve", headers=_admin())
    assert res.status_code == 409 and "tên pháp lý" in res.json()["detail"]
    assert client.post(f"/api/admin/courts/{made['id']}/owner_ok", headers=_admin()).status_code == 200
    body = {"name": "Sân cầu lông Cầu Giấy", "legal_name": "HKD Nguyễn Văn Sân", "tax_code": "0101234567", "address": "12 ngõ 165 Cầu Giấy",
            "courts": 8, "contract_on": "2026-12-20", "plan": "per_use", "price_board": BOARD}
    assert client.put(f"/api/admin/courts/{made['id']}", headers=_admin(), json=body).status_code == 200
    assert client.post(f"/api/admin/courts/{made['id']}/approve", headers=_admin()).json()["visible"] is True
    return made["id"], token


def test_switch_off_closes_every_door(env, monkeypatch):
    monkeypatch.setattr(routes_courts, "feature_on", lambda name: False)
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        assert client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json() == {"enabled": False, "offers": []}
        assert client.get("/api/court/whatever").status_code == 403
        env["account"] = 5
        res = client.post("/api/courts/holds", headers=_auth(token), json={"slot_id": 1, "signup_id": sheet["id"], "name": "A", "phone": "0912345123", "share_ok": True})
        assert res.status_code == 403
        made = client.post("/api/admin/courts", headers=_admin(), json={"name": "Sân X"}).json()
        res = client.post(f"/api/admin/courts/{made['id']}/approve", headers=_admin())
        assert res.status_code == 409 and "Công tắc" in res.json()["detail"]


def test_hold_flow_with_deposit_and_seats_for_the_people_waiting(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=900)
        # The court takes a 50% deposit to its own account.
        booking = {"pay_mode": "deposit", "deposit_pct": 50, "pay_minutes": 15, "cancel_hours": 24, "refund": True,
                   "zalo_on": True, "zalo": "0912345678", "bank_id": "VCB", "account_no": "0011223344", "account_name": "San Cau Giay"}
        page = client.put(f"/api/court/{ctoken}/booking", headers=APP, json=booking).json()
        assert page["visible"] is False and page["bank"]["status"] == "pending"  # S1: new account hidden until checked
        client.post(f"/api/admin/courts/{pid}/bank_ok", headers=_admin())
        _link(client, token, sheet, pid)
        # S5: the court chooses the hours and a discount; the struck price is the board's.
        posted = client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": [["Sân 5", 19], ["Sân 5", 20]], "discount_pct": 36}).json()
        assert posted["posted"] == 1
        slot = posted["slots"][0]
        assert (slot["start"], slot["end"], slot["list_price"], slot["price"], slot["amount"]) == ("19:00", "21:00", 140000, 90000, 180000)

        offers = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()["offers"]
        assert [o["id"] for o in offers] == [slot["id"]] and offers[0]["shift"] == 0
        assert offers[0]["partner"]["tax_code"] == "0101234567"

        env["account"] = 700  # the host's login
        ask = {"slot_id": slot["id"], "signup_id": sheet["id"], "name": "Hoàng", "phone": "0912 345 123", "share_ok": False}
        assert client.post("/api/courts/holds", headers=_auth(token), json=ask).status_code == 400
        hold = client.post("/api/courts/holds", headers=_auth(token), json={**ask, "share_ok": True}).json()
        # A new court may not take more than 30% up front.
        assert (hold["status"], hold["deposit"], hold["at_venue"]) == ("requested", 54000, 126000)
        assert "bank" not in hold
        assert client.post("/api/courts/holds", headers=_auth(token), json={**ask, "share_ok": True}).status_code == 409  # S4

        env["account"] = 900
        court = client.get(f"/api/court/{ctoken}").json()
        assert court["holds"][0]["phone"] == "0912345123" and court["holds"][0]["group"] == "CLB Sân Thêm"
        court = client.post(f"/api/court/{ctoken}/holds/{hold['id']}/confirm", headers=APP, json={}).json()
        assert court["holds"][0]["status"] == "confirmed"

        env["account"] = 700
        mine = client.get("/api/courts/holds/mine").json()["holds"][0]
        assert mine["bank"]["account_no"] == "0011223344" and mine["pay_left"] > 0
        paid = client.post(f"/api/courts/holds/{hold['id']}/paid", headers=APP).json()
        assert paid["status"] == "paid_claimed" and "54.000đ" in paid["message"]
        # Not held yet (the court has not seen the money): no seats open.
        res = client.post(f"/api/signups/{sheet['id']}/court-add", headers=_auth(token), json={"hold_id": hold["id"]})
        assert res.status_code == 409
        # S2: long after the deposit window, the claim is still there.
        with db_cursor() as cur:
            cur.execute("UPDATE court_holds SET pay_deadline = '2000-01-01 00:00:00', claimed_at = '2000-01-01 00:00:00' WHERE id = ?", (hold["id"],))
        assert client.get("/api/courts/holds/mine").json()["holds"][0]["status"] == "paid_claimed"
        assert client.post(f"/api/courts/holds/{hold['id']}/report", headers=APP).status_code == 200
        stale = client.get("/api/admin/courts", headers=_admin()).json()["stale"]
        assert [h["code"] for h in stale] == [hold["code"]] and "0912345123" not in str(stale)

        env["account"] = 900
        res = client.post(f"/api/court/{ctoken}/holds/{hold['id']}/not_received", headers=APP, json={"reason": ""})
        assert res.status_code == 400
        client.post(f"/api/court/{ctoken}/holds/{hold['id']}/received", headers=APP, json={})

        env["account"] = 700
        before = client.get("/api/signups", headers=_auth(token)).json()[0]
        assert len(before["going"]) == 4 and len(before["waitlist"]) == 2
        added = client.post(f"/api/signups/{sheet['id']}/court-add", headers=_auth(token), json={"hold_id": hold["id"]}).json()
        assert set(added["moved"]) == {"Em", "Phương"}
        after = client.get("/api/signups", headers=_auth(token)).json()[0]
        assert after["slots"] == 8 and len(after["waitlist"]) == 0
        assert client.post(f"/api/signups/{sheet['id']}/court-add", headers=_auth(token), json={"hold_id": hold["id"]}).status_code == 409

        # The evening made from the sheet carries the partner court as its own expense.
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()
        titles = [(e["category"], e["title"], e["total_amount"]) for e in made["session"]["expenses"]]
        assert ("court", "Sân thêm · Sân 5 · Sân cầu lông Cầu Giấy", 180000) in titles


def test_the_court_page_needs_the_approved_login_and_another_login_sees_no_phone(env):
    with TestClient(app) as client:
        pid, ctoken = _court(client, env, account=901)
        env["account"] = 902
        page = client.get(f"/api/court/{ctoken}").json()
        assert page["owner"] is False and "holds" not in page
        assert client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": today_vn().isoformat(), "cells": [["Sân 1", 22]]}).status_code == 403
        assert client.post(f"/api/court/{ctoken}/claim", headers=APP).status_code == 409
        # Rotating the link: the old one stops at once.
        client.post(f"/api/admin/courts/{pid}/rotate", headers=_admin())
        assert client.get(f"/api/court/{ctoken}").status_code == 404


def test_a_price_above_the_board_is_never_posted(env):
    with TestClient(app) as client:
        pid, ctoken = _court(client, env, account=903)
        day = (today_vn() + timedelta(days=1)).isoformat()
        out = client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": [["Sân 1", 23]]}).json()
        assert out["posted"] == 0 and out["skipped"] == ["Sân 1 23:00"]  # no board price after 23:00
        out = client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": [["Sân 1", 6], ["Sân 1", 7]]}).json()
        assert out["posted"] == 1 and out["slots"][0]["price"] == 80000
        # The board lowered afterwards: the slot above it comes down (S5).
        body = {"name": "Sân cầu lông Cầu Giấy", "legal_name": "HKD Nguyễn Văn Sân", "tax_code": "0101234567", "contract_on": "2026-12-20",
                "price_board": [{"from": "05:00", "to": "23:00", "price": 70000, "days": "all"}]}
        client.put(f"/api/admin/courts/{pid}", headers=_admin(), json=body)
        assert client.get(f"/api/court/{ctoken}").json()["slots"] == []


def test_a_court_that_falls_through_leaves_the_sheet_price(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=910)
        _link(client, token, sheet, pid)
        posted = client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": [["Sân 2", 19]]}).json()
        slot = posted["slots"][0]
        offer = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()["offers"][0]
        # ST2b: what the court asks is known before anything is sent.
        assert offer["pay"]["mode"] == "venue" and offer["pay"]["deposit"] == 0
        env["account"] = 711
        hold = client.post("/api/courts/holds", headers=_auth(token), json={"slot_id": slot["id"], "signup_id": sheet["id"], "name": "Lan", "phone": "0903456789", "share_ok": True}).json()
        env["account"] = 910
        client.post(f"/api/court/{ctoken}/holds/{hold['id']}/confirm", headers=APP, json={})
        env["account"] = 711
        assert client.get("/api/courts/holds/mine").json()["holds"][0]["status"] == "held"  # pays at the court
        client.post(f"/api/signups/{sheet['id']}/court-add", headers=_auth(token), json={"hold_id": hold["id"]})
        with db_cursor() as cur:
            cur.execute("SELECT price_plan, courts FROM signups WHERE id = ?", (sheet["id"],))
            row = cur.fetchone()
        assert len(json.loads(row["price_plan"])["extra_courts"]) == 1
        env["account"] = 910
        client.post(f"/api/court/{ctoken}/holds/{hold['id']}/cancel", headers=APP, json={"reason": "Sân hỏng đèn"})
        with db_cursor() as cur:
            cur.execute("SELECT price_plan, courts FROM signups WHERE id = ?", (sheet["id"],))
            after = cur.fetchone()
        assert json.loads(after["price_plan"])["extra_courts"] == [] and after["courts"] == row["courts"]
        env["account"] = 711
        mine = client.get("/api/courts/holds/mine").json()["holds"][0]
        assert mine["status"] == "cancelled" and "Sân hỏng đèn" in mine["close_reason"]
