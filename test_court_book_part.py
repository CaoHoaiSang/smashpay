"""Cách A (chủ web chọn 20/12/2026): a group books only its own hours inside a longer free window
the court posted; the rest stays open for other groups, and joins back when the group lets go."""

import unittest
from datetime import datetime

from fastapi.testclient import TestClient

import court_offers as co
from database import db_cursor
from main import app
from test_court_places import _post
from test_courts import APP, _auth, _court, _group_with_waiting, _link, env  # noqa: F401  (fixture)


class BookWindowTest(unittest.TestCase):
    def test_the_groups_hours_move_inside_the_window_as_little_as_possible(self):
        self.assertEqual(co.book_window("06:00", "10:00", "07:00", "09:00"), ("07:00", "09:00"))
        self.assertEqual(co.book_window("18:00", "22:00", "17:00", "19:00"), ("18:00", "20:00"))  # starts at the window
        self.assertEqual(co.book_window("18:00", "22:00", "21:30", "23:30"), ("20:00", "22:00"))  # ends at the window
        self.assertEqual(co.book_window("19:30", "21:30", "19:00", "21:00"), ("19:30", "21:30"))  # not longer: whole
        self.assertEqual(co.book_window("06:00", "08:00", "07:00", "09:00"), ("06:00", "08:00"))
        self.assertEqual(co.book_window("17:00", "22:00", "19:00", ""), ("19:00", "21:00"))  # no end: two hours
        self.assertEqual(co.book_window("22:00", "01:00", "22:00", "23:00"), ("22:00", "01:00"))  # past midnight: whole
        self.assertEqual(co.book_window("18:00", "22:00", "", ""), ("18:00", "22:00"))

    def test_split_and_hide_time(self):
        self.assertEqual(co.split_rest("06:00", "10:00", "07:00", "09:00"), [("06:00", "07:00"), ("09:00", "10:00")])
        self.assertEqual(co.split_rest("06:00", "10:00", "06:00", "08:00"), [("08:00", "10:00")])
        self.assertEqual(co.split_rest("06:00", "08:00", "06:00", "08:00"), [])
        self.assertEqual(co.split_rest("06:00", "08:00", "05:00", "07:00"), [])  # not inside: never split
        # Hidden 30 minutes before its start, the piece hides 30 minutes before its own start.
        self.assertEqual(co.moved_hide_at("2026-12-23 17:30:00", "2026-12-23", "18:00", "20:00"), "2026-12-23 19:30:00")
        self.assertEqual(co.moved_hide_at("", "2026-12-23", "18:00", "20:00"), "")

    def test_offers_and_search_carry_the_booked_hours(self):
        now = datetime(2026, 12, 23, 12, 0)
        day = "2026-12-23"
        slots = [
            {"id": 1, "day": day, "court": "Sân 1", "start": "18:00", "end": "22:00", "status": "open", "price": 80000},
            {"id": 2, "day": day, "court": "Sân 2", "start": "16:00", "end": "20:00", "status": "open", "price": 80000},
            {"id": 3, "day": day, "court": "Sân 3", "start": "19:00", "end": "19:30", "status": "open", "price": 80000},  # a sliver
        ]
        out = co.overlap_offers(slots, day, "19:00", "21:00", now)
        self.assertEqual([(s["id"], s["book_start"], s["book_end"], s["shift"]) for s in out], [(1, "19:00", "21:00", 0), (2, "18:00", "20:00", -60)])
        # Sân trống "Tối": a window reaching an hour into the evening shows, booked from 17:00.
        found = co.search_slots(slots, day, now, "evening")
        self.assertEqual([(s["id"], s["book_start"], s["book_end"]) for s in found], [(2, "17:00", "19:00"), (1, "18:00", "20:00")])
        # "Quanh 20:00" until 22:00: a window around that time, with the group's own end.
        near = co.search_slots(slots, day, now, "", "20:00", until="22:00")
        self.assertEqual([(s["id"], s["book_start"], s["book_end"]) for s in near], [(1, "20:00", "22:00")])


def _slots(pid):
    with db_cursor() as cur:
        cur.execute("SELECT id, court, start, end, status FROM court_slots WHERE partner_id = ? AND status != 'gone' ORDER BY start", (pid,))
        return [(r["court"], r["start"], r["end"], r["status"]) for r in cur.fetchall()]


def _ask(client, token, slot_id, signup_id):
    body = {"slot_id": slot_id, "signup_id": signup_id, "name": "Hoàng", "phone": "0912345678", "share_ok": True}
    r = client.post("/api/courts/holds", headers=_auth(token), json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_group_books_its_hours_and_the_rest_stays_open(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)  # 19:00–21:00
        pid, ctoken = _court(client, env, account=940)
        slot = _post(client, ctoken, day, [["Sân 5", h] for h in (18, 19, 20, 21)])["slots"][0]
        assert (slot["start"], slot["end"]) == ("18:00", "22:00")
        _link(client, token, sheet, pid)
        offer = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()["offers"][0]
        assert (offer["start"], offer["end"], offer["book_start"], offer["book_end"]) == ("18:00", "22:00", "19:00", "21:00")
        assert offer["amount"] == co.amount_for(offer["price"], "19:00", "21:00") and offer["hours"] == 2
        env["account"] = 741
        hold = _ask(client, token, slot["id"], sheet["id"])
        assert (hold["start"], hold["end"]) == ("19:00", "21:00")
        # Asked, not yet answered: the window is still whole.
        assert _slots(pid) == [("Sân 5", "18:00", "22:00", "open")]
        env["account"] = 940
        assert client.post(f"/api/court/{ctoken}/holds/{hold['id']}/confirm", headers=APP, json={}).status_code == 200
        assert _slots(pid) == [("Sân 5", "18:00", "19:00", "open"), ("Sân 5", "19:00", "21:00", "held"), ("Sân 5", "21:00", "22:00", "open")]
        # Other groups see the open pieces in Sân trống.
        found = client.get(f"/api/courts/search?day={day}&part=evening").json()["slots"]
        assert {(o["start"], o["end"]) for o in found if o["partner"]["id"] == pid} == {("18:00", "19:00"), ("21:00", "22:00")}
        # The group lets go: the window is whole again.
        env["account"] = 741
        assert client.post(f"/api/courts/holds/{hold['id']}/cancel", headers=APP).status_code == 200
        assert _slots(pid) == [("Sân 5", "18:00", "22:00", "open")]


def test_a_no_marks_only_the_asked_hours_full(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=941)
        slot = _post(client, ctoken, day, [["Sân 6", h] for h in (18, 19, 20, 21)])["slots"][0]
        _link(client, token, sheet, pid)
        env["account"] = 742
        hold = _ask(client, token, slot["id"], sheet["id"])
        env["account"] = 941
        assert client.post(f"/api/court/{ctoken}/holds/{hold['id']}/decline", headers=APP, json={}).status_code == 200
        assert _slots(pid) == [("Sân 6", "18:00", "19:00", "open"), ("Sân 6", "19:00", "21:00", "full"), ("Sân 6", "21:00", "22:00", "open")]


def test_a_request_for_other_hours_moves_to_its_piece(env):
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)  # 19:00–21:00
        token2 = client.post("/api/groups", json={"name": "CLB Muộn"}).json()["token"]
        late = client.post(
            "/api/signups", headers=_auth(token2), json={"title": "Cầu muộn", "date": day, "time": "21:00", "end_time": "22:00", "slots": 4}
        ).json()
        pid, ctoken = _court(client, env, account=943)
        slot = _post(client, ctoken, day, [["Sân 7", h] for h in (18, 19, 20, 21)])["slots"][0]
        _link(client, token, sheet, pid)
        _link(client, token2, late, pid)
        env["account"] = 743
        first = _ask(client, token, slot["id"], sheet["id"])
        env["account"] = 744
        second = _ask(client, token2, slot["id"], late["id"])
        assert (second["start"], second["end"]) == ("21:00", "22:00")
        env["account"] = 943
        client.post(f"/api/court/{ctoken}/holds/{first['id']}/confirm", headers=APP, json={})
        # The 21:00 request was not for the confirmed hours: still waiting, on its own piece.
        env["account"] = 744
        mine = client.get(f"/api/courts/holds/mine?signup_id={late['id']}").json()["holds"][0]
        assert mine["status"] == "requested"
        env["account"] = 943
        assert client.post(f"/api/court/{ctoken}/holds/{second['id']}/confirm", headers=APP, json={}).status_code == 200
        assert _slots(pid) == [("Sân 7", "18:00", "19:00", "open"), ("Sân 7", "19:00", "21:00", "held"), ("Sân 7", "21:00", "22:00", "held")]
        # Both let go: one window again.
        env["account"] = 743
        client.post(f"/api/courts/holds/{first['id']}/cancel", headers=APP)
        env["account"] = 744
        client.post(f"/api/courts/holds/{second['id']}/cancel", headers=APP)
        assert _slots(pid) == [("Sân 7", "18:00", "22:00", "open")]
