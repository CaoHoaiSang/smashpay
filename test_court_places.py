"""Đợt 3 — Chọn sân · Sân trống (mẫu SS1–SS3, 20/12/2026).

SS1: a sheet is linked to a partner court picked from the suggestions under "Sân / địa chỉ";
the next week's sheet keeps it; a hidden court or the switch off links nothing. SS1c: "Tạo lịch ·
gửi yêu cầu đặt Sân N" sends the request for the sheet's own court with the sheet, and once the
court keeps it the session gets the court's price. SS2: the people waiting see only empty hours at
the sheet's own court that share the group's hours. SS3: Khám phá → Sân trống lists every visible
court's empty hours for a day and a part of it, with the court's place for "Gần"."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-court-places-")

from fastapi.testclient import TestClient

import court_offers as co
from main import app
from monetization import today_vn
from test_courts import APP, BOARD, _admin, _auth, _court, _group_with_waiting, _link, env  # noqa: F401  (fixture)


class PlaceRulesTest(unittest.TestCase):
    def test_place_matches_words_accents_and_half_typed(self):
        self.assertEqual(co.place_matches("cau giay", "Sân cầu lông Cầu Giấy", "Số 12 ngõ 165"), 2)
        self.assertEqual(co.place_matches("cầu gi", "Sân cầu lông Cầu Giấy", ""), 2)
        self.assertEqual(co.place_matches("tran quoc", "CLB Xanh", "88 Trần Quốc Hoàn", "Cầu Giấy"), 1)
        self.assertEqual(co.place_matches("phu tho", "Sân cầu lông Cầu Giấy", "Số 12"), 0)
        self.assertEqual(co.place_matches("", "Sân A", ""), 0)

    def test_overlap_keeps_hours_shared_with_the_group(self):
        now = datetime(2026, 12, 23, 12, 0)
        day = "2026-12-23"
        slots = [
            {"id": 1, "day": day, "court": "Sân 5", "start": "19:00", "end": "21:00", "status": "open", "price": 90000},
            {"id": 2, "day": day, "court": "Sân 7", "start": "19:30", "end": "21:30", "status": "open", "price": 98000},
            {"id": 3, "day": day, "court": "Sân 1", "start": "17:00", "end": "18:00", "status": "open", "price": 80000},
            {"id": 4, "day": day, "court": "Sân 2", "start": "20:30", "end": "22:30", "status": "open", "price": 80000},
            {"id": 5, "day": day, "court": "Sân 3", "start": "19:00", "end": "21:00", "status": "full", "price": 80000},
        ]
        out = co.overlap_offers(slots, day, "19:00", "21:00", now)
        self.assertEqual([(s["id"], s["shift"]) for s in out], [(1, 0), (2, 30)])
        # No end on the sheet: two hours.
        self.assertEqual([s["id"] for s in co.overlap_offers(slots, day, "19:00", "", now)], [1, 2])

    def test_search_by_part_of_day_or_near_a_time(self):
        now = datetime(2026, 12, 23, 12, 0)
        day = "2026-12-23"
        slots = [
            {"id": 1, "day": day, "court": "Sân 5", "start": "19:00", "end": "21:00", "status": "open", "price": 90000},
            {"id": 2, "day": day, "court": "Sân 1", "start": "06:00", "end": "07:00", "status": "open", "price": 80000},
            {"id": 3, "day": day, "court": "Sân 2", "start": "14:00", "end": "16:00", "status": "open", "price": 80000},
            {"id": 4, "day": day, "court": "Sân 4", "start": "12:30", "end": "13:30", "status": "open", "price": 80000, "hide_at": "2026-12-23 11:00:00"},
        ]
        self.assertEqual([s["id"] for s in co.search_slots(slots, day, now, "evening")], [1])
        self.assertEqual([s["id"] for s in co.search_slots(slots, day, now, "afternoon")], [3])
        self.assertEqual([s["id"] for s in co.search_slots(slots, day, now, "morning")], [])  # 06:00 already past
        self.assertEqual([s["id"] for s in co.search_slots(slots, day, now, "", "18:30")], [1])
        self.assertEqual([s["id"] for s in co.search_slots(slots, day, now)], [3, 1])


def _post(client, ctoken, day, cells, discount=0):
    return client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": cells, "discount_pct": discount}).json()


def _rename(client, pid, name):
    """Tests share one DB: a court with its own name is found among the others."""
    body = {"name": name, "legal_name": "HKD Nguyễn Văn Sân", "tax_code": "0101234567", "address": "12 ngõ 165 Cầu Giấy",
            "courts": 8, "contract_on": "2026-12-20", "plan": "per_use", "price_board": BOARD}
    assert client.put(f"/api/admin/courts/{pid}", headers=_admin(), json=body).status_code == 200


def test_places_link_and_next_week(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=920)
        _rename(client, pid, "Nhà thi đấu Quỳnh Mai")
        found = client.get("/api/courts/places?q=quynh m", headers=_auth(token)).json()
        assert found["enabled"] and pid in [p["id"] for p in found["places"]]
        assert client.get("/api/courts/places?q=c", headers=_auth(token)).json()["places"] == []
        # Created with the court: linked; repeat sheets keep it.
        made = client.post(
            "/api/signups",
            headers=_auth(token),
            json={"title": "Tuần", "date": day, "time": "19:00", "end_time": "21:00", "venue": "Sân cầu lông Cầu Giấy", "partner_id": pid, "repeat_weekly": True},
        ).json()
        assert made["partner"]["id"] == pid and made["partner"]["name"] == "Nhà thi đấu Quỳnh Mai"
        nxt = client.post(f"/api/signups/{made['id']}/next", headers=_auth(token)).json()
        assert nxt["partner"]["id"] == pid
        # The public page never says which court a group linked.
        pub = client.get(f"/api/public/signups/{made['token']}").json()
        assert "partner" not in pub
        # Unlink with 0; an unknown court links nothing.
        assert client.patch(f"/api/signups/{made['id']}", headers=_auth(token), json={"partner_id": 0}).json()["partner"] is None
        assert client.patch(f"/api/signups/{made['id']}", headers=_auth(token), json={"partner_id": 999999}).json()["partner"] is None
        # A paused court cannot be linked.
        client.post(f"/api/admin/courts/{pid}/pause", headers=_admin())
        assert client.patch(f"/api/signups/{made['id']}", headers=_auth(token), json={"partner_id": pid}).json()["partner"] is None
        assert pid not in [p["id"] for p in client.get("/api/courts/places?q=cau giay", headers=_auth(token)).json()["places"]]


def test_waiting_people_see_only_their_own_court(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=921)
        other_pid, other_token = _court(client, env, account=922)
        _post(client, other_token, day, [["Sân 1", 19], ["Sân 1", 20]])
        env["account"] = 921  # the first court's owner posts its own hours
        _post(client, ctoken, day, [["Sân 5", 19], ["Sân 5", 20], ["Sân 3", 17]])
        # Not linked: nothing, and the court is not guessed from the typed venue.
        out = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()
        assert out["offers"] == [] and out["venue"] is None
        _link(client, token, sheet, pid)
        out = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()
        assert out["venue"]["id"] == pid
        assert [(o["court"], o["start"], o["shift"]) for o in out["offers"]] == [("Sân 5", "19:00", 0)]
        assert all(o["partner"]["id"] == pid for o in out["offers"])


def test_search_lists_courts_with_their_place(env):
    with TestClient(app) as client:
        pid, ctoken = _court(client, env, account=923)
        body = {"name": "Sân cầu lông Cầu Giấy", "legal_name": "HKD Nguyễn Văn Sân", "tax_code": "0101234567", "address": "12 ngõ 165 Cầu Giấy",
                "area": "Cầu Giấy", "courts": 8, "contract_on": "2026-12-20", "plan": "per_use",
                "price_board": [{"from": "05:00", "to": "17:00", "price": 80000, "days": "all"}, {"from": "17:00", "to": "23:00", "price": 140000, "days": "all"}],
                "lat": 21.0333, "lng": 105.7990}
        assert client.put(f"/api/admin/courts/{pid}", headers=_admin(), json=body).json()["lat"] == 21.0333
        assert client.put(f"/api/admin/courts/{pid}", headers=_admin(), json={**body, "lat": 50}).status_code == 422
        day = (today_vn() + timedelta(days=2)).isoformat()
        _post(client, ctoken, day, [["Sân 5", 19], ["Sân 5", 20], ["Sân 2", 8]], discount=30)
        # No group needed.
        evening = client.get(f"/api/courts/search?day={day}&part=evening").json()
        mine = [s for s in evening["slots"] if s["partner"]["id"] == pid]
        assert [(s["court"], s["start"], s["end"], s["price"], s["list_price"]) for s in mine] == [("Sân 5", "19:00", "21:00", 98000, 140000)]
        assert mine[0]["partner"]["lat"] == 21.0333 and mine[0]["partner"]["area"] == "Cầu Giấy"
        assert "Cầu Giấy" in evening["areas"]
        assert "account_no" not in str(mine[0]) and "phone" not in mine[0]["partner"]
        morning = client.get(f"/api/courts/search?day={day}&part=morning").json()
        assert [s["court"] for s in morning["slots"] if s["partner"]["id"] == pid] == ["Sân 2"]
        near = client.get(f"/api/courts/search?day={day}&at=19:30").json()
        assert [s["court"] for s in near["slots"] if s["partner"]["id"] == pid] == ["Sân 5"]
        far = (today_vn() + timedelta(days=9)).isoformat()
        assert client.get(f"/api/courts/search?day={far}").status_code == 400


def test_switch_off_search_and_places(env, monkeypatch):
    from api import routes_courts

    monkeypatch.setattr(routes_courts, "feature_on", lambda name: False)
    with TestClient(app) as client:
        assert client.get("/api/courts/search").json() == {"enabled": False, "slots": [], "areas": []}
        created = client.post("/api/groups", json={"name": "Nhóm tắt"}).json()
        assert client.get("/api/courts/places?q=cau giay", headers=_auth(created["token"])).json() == {"enabled": False, "places": []}


def test_sheet_sends_its_own_court_request_and_the_session_gets_the_price(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=924)
        slot = _post(client, ctoken, day, [["Sân 5", 19], ["Sân 5", 20]], discount=36)["slots"][0]
        made = client.post(
            "/api/signups",
            headers=_auth(token),
            json={"title": "Có sân", "date": day, "time": "19:00", "end_time": "21:00", "venue": "Sân cầu lông Cầu Giấy", "partner_id": pid, "courts": 1, "slots": 4},
        ).json()
        env["account"] = 731
        ask = {"slot_id": slot["id"], "signup_id": made["id"], "name": "Hoàng", "phone": "0912345678", "share_ok": True, "main": True}
        # Another sheet (not linked to this court) cannot send it as its own court.
        assert client.post("/api/courts/holds", headers=_auth(token), json={**ask, "signup_id": sheet["id"]}).status_code == 409
        hold = client.post("/api/courts/holds", headers=_auth(token), json=ask).json()
        assert hold["main"] is True and hold["status"] == "requested"
        out = client.get(f"/api/courts/offers?signup_id={made['id']}", headers=_auth(token)).json()
        assert out["booking"]["status"] == "requested" and out["booking"]["court"] == "Sân 5"
        env["account"] = 924
        client.post(f"/api/court/{ctoken}/holds/{hold['id']}/confirm", headers=APP, json={})
        env["account"] = 731
        held = client.get(f"/api/courts/holds/mine?signup_id={made['id']}").json()["holds"][0]
        assert held["status"] == "held"
        # Never "Mở thêm chỗ" for the sheet's own court.
        assert client.post(f"/api/signups/{made['id']}/court-add", headers=_auth(token), json={"hold_id": hold["id"]}).status_code == 409
        for i, name in enumerate(["Lan", "Minh"]):
            client.post(f"/api/public/signups/{made['token']}/entries", json={"name": name, "device_key": f"dev-main-{i}-0000"})
        session = client.post(f"/api/signups/{made['id']}/session", headers=_auth(token)).json()["session"]
        courts = [e for e in session["expenses"] if e["category"] == "court"]
        assert [(e["title"], e["total_amount"]) for e in courts] == [("Tiền sân · Sân 5 · Sân cầu lông Cầu Giấy", 180000)]
        assert not session["session"].get("price_plan", {}).get("courts")
