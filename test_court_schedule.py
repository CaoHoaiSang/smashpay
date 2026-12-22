"""Đợt 3 — Lịch của sân + Tự đăng giờ trống (mẫu ST7, ST8, 20/12/2026).

ST7: the court links its Google Sheets schedule (sealed, never sent back), the app reads it and
keeps only free / taken; a file can be uploaded instead; "Đúng rồi" before anything is posted.
ST8: free hours are posted `lead` hours before they start at the board price less the discount,
never under the floor; an hour that turns taken takes its post down; a schedule not read for
30 minutes takes every app post down; "Sân đã kín" twice in a week pauses the posting."""

import base64
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-court-schedule-")

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

import court_auto as ca
from api import routes_court_schedule as rcs
from database import db_cursor
from main import app
from monetization import today_vn
from test_court_sheet import build_xlsx
from test_courts import APP, _admin, _court, env  # noqa: F401  (fixture)

LINK = "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789/edit#gid=0"


class AutoRulesTest(unittest.TestCase):
    def test_chunks_of_two_hours(self):
        self.assertEqual(ca.chunks([17, 18, 19, 20, 21]), [(17, 19), (19, 21), (21, 22)])
        self.assertEqual(ca.chunks([17, 19, 20]), [(17, 18), (19, 21)])
        self.assertEqual(ca.chunks([]), [])

    def test_price_floor_and_board(self):
        auto = ca.clean_auto({"discount": 30, "floor": 80000})
        self.assertEqual(ca.price_for(140000, auto), 98000)
        self.assertEqual(ca.price_for(100000, auto), 80000)  # 70k is under the floor
        self.assertEqual(ca.price_for(60000, auto), 60000)  # never above the board
        self.assertEqual(ca.price_for(0, auto), 0)

    def test_clean_auto_keeps_known_values_only(self):
        a = ca.clean_auto({"on": True, "from": "17:30", "to": "22:00", "lead": 5, "discount": 33, "hide": 7, "floor": 80500})
        self.assertEqual((a["on"], a["from"], a["lead"], a["discount"], a["hide"], a["floor"]), (True, "17:00", 3, 30, 30, 80000))

    def test_plan_posts_due_hours_and_skips_hidden(self):
        board = [{"from": "17:00", "to": "23:00", "price": 140000, "days": "all"}]
        auto = ca.clean_auto({"on": True, "lead": 3, "discount": 30})
        day = date(2026, 12, 23)
        free = {"Sân 5": [19, 20], "Sân 2": [17, 20, 21]}
        out = ca.plan(free, day, datetime(2026, 12, 23, 16, 40), auto, board)
        got = [(x["court"], x["start"], x["end"], x["price"], x["post_at"], x["due"]) for x in out]
        # Sân 2 17:00 hides at 16:30: gone. 19:00 posts at 16:00 (due), 20:00 at 17:00 (later).
        self.assertEqual(got, [("Sân 5", "19:00", "21:00", 98000, "16:00", True), ("Sân 2", "20:00", "22:00", 98000, "17:00", False)])

    def test_stale_and_still_free(self):
        now = datetime(2026, 12, 23, 18, 0)
        self.assertFalse(ca.stale("2026-12-23 17:40:00", now))
        self.assertTrue(ca.stale("2026-12-23 17:20:00", now))
        self.assertTrue(ca.stale("", now))
        self.assertTrue(ca.still_free({"court": "Sân 5", "start": "19:00", "end": "21:00"}, {"Sân 5": [19, 20]}))
        self.assertFalse(ca.still_free({"court": "Sân 5", "start": "19:00", "end": "21:00"}, {"Sân 5": [19]}))


def _sheet_bytes(day: date, taken=None):
    """A court's schedule: a date line, then hours 17h–21h across, Sân 1–3 down."""
    taken = taken or {}
    cells = {(0, 0): f"Thứ 4 {day.day}/{day.month}", (1, 0): "Sân"}
    for i, h in enumerate(["17h", "18h", "19h", "20h", "21h"]):
        cells[(1, i + 1)] = h
    for c in range(3):
        cells[(c + 2, 0)] = f"Sân {c + 1}"
    for (court, hour), who in taken.items():
        cells[(court + 1, hour - 16)] = who
    return build_xlsx([{"name": "Tháng 12", "cells": cells}])


def _setup(client, env, monkeypatch, account):
    monkeypatch.setenv("SMASHPAY_PARTNER_SECRET_KEY", Fernet.generate_key().decode())
    pid, ctoken = _court(client, env, account=account)
    return pid, ctoken


def _clock(monkeypatch, hour, minute=0):
    """The schedule code's clock, fixed: the tests must not depend on when they run."""
    clock = {"now": datetime.combine(today_vn(), datetime.min.time()) + timedelta(hours=hour, minutes=minute)}
    monkeypatch.setattr(rcs, "now_vn", lambda: clock["now"])
    monkeypatch.setattr(rcs, "_now_text", lambda: clock["now"].strftime("%Y-%m-%d %H:%M:%S"))
    return clock


def test_sheet_link_read_confirm_and_post(env, monkeypatch):
    today = today_vn()
    feed = {"bytes": _sheet_bytes(today, {(1, 17): "Anh Minh 0912345678", (2, 19): "Chị Lan"})}
    monkeypatch.setattr(rcs, "fetch_sheet", lambda sid, gid: feed["bytes"])
    clock = _clock(monkeypatch, 16, 10)
    with TestClient(app) as client:
        pid, ctoken = _setup(client, env, monkeypatch, 930)
        bad = client.put(f"/api/court/{ctoken}/schedule", headers=APP, json={"source": "sheets", "link": "https://evil.example/x"})
        assert bad.status_code == 400
        page = client.put(f"/api/court/{ctoken}/schedule", headers=APP, json={"source": "sheets", "link": LINK}).json()
        sch = page["schedule"]
        assert sch["connected"] and sch["error"] == "" and not sch["confirmed"]
        assert sch["today"]["courts"] == ["Sân 1", "Sân 2", "Sân 3"]
        assert sch["today"]["free"]["Sân 1"] == [18, 19, 20, 21] and sch["today"]["free"]["Sân 2"] == [17, 18, 20, 21]
        text = json.dumps(page, ensure_ascii=False)
        assert "docs.google.com" not in text and "Anh Minh" not in text and "0912345678" not in text and "Chị Lan" not in text
        with db_cursor() as cur:
            row = cur.execute("SELECT * FROM court_schedules WHERE partner_id = ?", (pid,)).fetchone()
        assert "docs.google.com" not in row["link_sealed"] and "Anh Minh" not in row["grids"]
        # Tự đăng needs "Đúng rồi" first.
        rules = {"on": True, "start": "17:00", "end": "22:00", "lead": 3, "discount": 30, "floor": 0, "hide": 30}
        assert client.put(f"/api/court/{ctoken}/auto", headers=APP, json=rules).status_code == 409
        assert client.post(f"/api/court/{ctoken}/schedule/confirm", headers=APP).json()["schedule"]["confirmed"]
        page = client.put(f"/api/court/{ctoken}/auto", headers=APP, json=rules).json()
        assert page["schedule"]["auto"]["on"] is True
        # A run at 16:10 posts what is due (start − 3h ≤ now), at the board price less 30%.
        with db_cursor() as cur:
            rcs.run_auto(cur, pid, clock["now"])
            posted = [dict(r) for r in cur.execute("SELECT * FROM court_slots WHERE partner_id = ? AND auto = 1 AND status = 'open' ORDER BY court, start", (pid,)).fetchall()]
        assert [(s["court"], s["start"], s["end"], s["price"]) for s in posted] == [
            ("Sân 1", "18:00", "20:00", 98000),
            ("Sân 2", "17:00", "19:00", 98000),
            ("Sân 3", "17:00", "19:00", 98000),
            ("Sân 3", "19:00", "21:00", 98000),
        ]
        # Someone books Sân 3 at 19h in the sheet: that post comes down at the next read.
        feed["bytes"] = _sheet_bytes(today, {(1, 17): "Anh Minh", (2, 19): "Chị Lan", (3, 19): "Khách mới"})
        clock["now"] += timedelta(minutes=5)
        rcs.read_now(pid)
        with db_cursor() as cur:
            rcs.run_auto(cur, pid, clock["now"])
            left = {(r["court"], r["start"]): r["status"] for r in cur.execute("SELECT * FROM court_slots WHERE partner_id = ? AND auto = 1", (pid,)).fetchall()}
        assert left[("Sân 3", "19:00")] == "full" and left[("Sân 1", "18:00")] == "open"
        # Not read for over 30 minutes: every app post comes down, nothing new goes up.
        clock["now"] += timedelta(minutes=31)  # Google stopped answering: ok_at stays at 16:15
        with db_cursor() as cur:
            rcs.run_auto(cur, pid, clock["now"])
            n = cur.execute("SELECT COUNT(*) AS n FROM court_slots WHERE partner_id = ? AND auto = 1 AND status = 'open'", (pid,)).fetchone()["n"]
        assert n == 0


def test_marked_full_twice_pauses(env, monkeypatch):
    today = today_vn()
    monkeypatch.setattr(rcs, "fetch_sheet", lambda sid, gid: _sheet_bytes(today))
    clock = _clock(monkeypatch, 14)
    with TestClient(app) as client:
        pid, ctoken = _setup(client, env, monkeypatch, 931)
        client.put(f"/api/court/{ctoken}/schedule", headers=APP, json={"source": "sheets", "link": LINK})
        client.post(f"/api/court/{ctoken}/schedule/confirm", headers=APP)
        client.put(f"/api/court/{ctoken}/auto", headers=APP, json={"on": True, "start": "17:00", "end": "22:00", "lead": 6, "discount": 20, "hide": 30})
        with db_cursor() as cur:
            rcs.run_auto(cur, pid, clock["now"])
            ids = [r["id"] for r in cur.execute("SELECT id FROM court_slots WHERE partner_id = ? AND auto = 1 AND status = 'open' ORDER BY id", (pid,)).fetchall()]
        assert len(ids) >= 2
        client.post(f"/api/court/{ctoken}/slots/{ids[0]}/full", headers=APP)
        page = client.post(f"/api/court/{ctoken}/slots/{ids[1]}/full", headers=APP).json()
        assert page["schedule"]["paused"] == "full"
        with db_cursor() as cur:
            n = cur.execute("SELECT COUNT(*) AS n FROM court_slots WHERE partner_id = ? AND auto = 1 AND status = 'open'", (pid,)).fetchone()["n"]
        assert n == 0
        # Switching it on again clears the pause.
        page = client.put(f"/api/court/{ctoken}/auto", headers=APP, json={"on": True, "start": "17:00", "end": "22:00", "lead": 6, "discount": 20, "hide": 30}).json()
        assert page["schedule"]["paused"] == ""


def test_upload_file_marks_busy_hours_for_posting(env, monkeypatch):
    today = today_vn()
    with TestClient(app) as client:
        pid, ctoken = _setup(client, env, monkeypatch, 932)
        csv = f"Ngày {today.day}/{today.month}/{today.year};;;\nSân;17h;18h;19h\nSân 1;;Anh Tú;\nSân 2;;;\n".encode("utf-8")
        page = client.post(f"/api/court/{ctoken}/schedule/upload", headers=APP, json={"name": "lich.csv", "data": base64.b64encode(csv).decode()}).json()
        sch = page["schedule"]
        assert sch["source"] == "file" and sch["busy"][today.isoformat()]["Sân 1"] == [18] and sch["busy"][today.isoformat()]["Sân 2"] == []
        assert "Anh Tú" not in json.dumps(page, ensure_ascii=False)
        # A file is right only when it was read: no Tự đăng from it.
        client.post(f"/api/court/{ctoken}/schedule/confirm", headers=APP)
        assert client.put(f"/api/court/{ctoken}/auto", headers=APP, json={"on": True}).status_code == 409
        bad = client.post(f"/api/court/{ctoken}/schedule/upload", headers=APP, json={"name": "x.xlsx", "data": base64.b64encode(b"not a sheet").decode()})
        assert bad.status_code == 400


def test_notebook_court_is_asked_at_four(env, monkeypatch):
    with TestClient(app) as client:
        pid, ctoken = _setup(client, env, monkeypatch, 933)
        client.put(f"/api/court/{ctoken}/schedule", headers=APP, json={"source": "manual"})
        sent = []
        monkeypatch.setattr(rcs, "notify_court", lambda *a, **k: sent.append(a) or 1)
        day = today_vn()
        rcs.tick(datetime.combine(day, datetime.min.time()) + timedelta(hours=15, minutes=50))
        assert not [a for a in sent if a[0] == pid]
        rcs.tick(datetime.combine(day, datetime.min.time()) + timedelta(hours=16, minutes=5))
        rcs.tick(datetime.combine(day, datetime.min.time()) + timedelta(hours=16, minutes=6))
        mine = [a for a in sent if a[0] == pid]
        assert len(mine) == 1 and "&dang=1" in mine[0][3]


def test_owner_only_and_push_off(env, monkeypatch):
    with TestClient(app) as client:
        pid, ctoken = _setup(client, env, monkeypatch, 934)
        env["account"] = 999
        assert client.get(f"/api/court/{ctoken}/schedule").status_code == 403
        env["account"] = 934
        res = client.post(f"/api/court/{ctoken}/push", headers=APP, json={"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "x" * 30, "auth": "y" * 10}})
        assert res.status_code in (400, 503)
