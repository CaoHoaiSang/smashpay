"""Ảnh sân (đợt 3, mẫu AS1–AS7 bản 3): one photo per court, an offer shows only its own court's photo,
nothing is required, photos age out, players who checked in answer once, three phones hide a photo."""

import base64
import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-court-photos-")

import pytest
from fastapi.testclient import TestClient

import court_photos as cp
from api import routes_court_photos, routes_courts
from database import db_cursor
from main import app
from monetization import today_vn
from test_courts import APP, _admin, _auth, _court, _group_with_waiting, _link, env  # noqa: F401  (fixture)


def _seg(marker, payload):
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def _jpeg(w=800, h=600):
    app1 = _seg(0xE1, b"Exif\x00\x00GPS-HANOI")
    sof = _seg(0xC0, b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    sos = _seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    return base64.b64encode(b"\xff\xd8" + app1 + sof + sos + b"\x12\x34" * 60 + b"\xff\xd9").decode()


class PureRulesTest(unittest.TestCase):
    def test_slots_and_facts(self):
        self.assertEqual(cp.court_labels(3), ["Sân 1", "Sân 2", "Sân 3"])
        self.assertEqual(cp.clean_slot("Sân  2", 3), "Sân 2")
        self.assertIsNone(cp.clean_slot("Sân 9", 3))
        self.assertEqual(cp.clean_slot("wc", 3), "wc")
        self.assertEqual(cp.clean_facts({"wc_split": 1, "drinks": False, "pool": True}), {"wc_split": True, "drinks": False})
        self.assertEqual(cp.fact_labels({"wc_split": True, "drinks": False}), ["Vệ sinh nam / nữ riêng"])

    def test_freshness(self):
        today = date(2026, 12, 20)
        self.assertEqual(cp.freshness("2026-12-01 10:00:00", today), "ok")
        self.assertEqual(cp.freshness("2026-10-02 10:00:00", today), "old")  # 79 days
        self.assertEqual(cp.freshness("2026-09-01 10:00:00", today), "expired")

    def test_an_offer_never_borrows_another_courts_photo(self):
        today = date(2026, 12, 20)
        ok = lambda pid, slot, at="2026-12-10 10:00:00": {"id": pid, "slot": slot, "status": "ok", "hidden_at": "", "taken_at": at}
        photos = [ok(1, "Sân 5"), ok(2, "hall"), ok(3, "wc")]
        own = cp.for_offer(photos, "Sân 5", today)
        self.assertEqual((own["kind"], own["main"]["id"], own["hall"]["id"]), ("court", 1, 2))
        other = cp.for_offer(photos, "Sân 7", today)
        self.assertEqual((other["kind"], other["main"]["id"]), ("hall", 2))
        self.assertEqual(cp.for_offer([ok(1, "Sân 5")], "Sân 7", today)["kind"], "none")
        hidden = cp.for_offer([{**ok(1, "Sân 5"), "hidden_at": "2026-12-19"}], "Sân 5", today)
        self.assertEqual(hidden["kind"], "none")
        self.assertEqual(cp.for_offer([ok(1, "Sân 5", "2026-09-01 10:00:00")], "Sân 5", today)["kind"], "none")
        self.assertLess(cp.rank("court"), cp.rank("hall"))
        self.assertLess(cp.rank("hall"), cp.rank("none"))

    def test_three_different_phones_after_approval_hide_a_photo(self):
        today = date(2026, 12, 20)
        r = lambda dev, at="2026-12-18 20:00:00": {"device_hash": dev, "created_at": at}
        self.assertFalse(cp.should_hide([r("a"), r("a"), r("b")], "2026-12-01", today))
        self.assertTrue(cp.should_hide([r("a"), r("b"), r("c")], "2026-12-01", today))
        self.assertFalse(cp.should_hide([r("a"), r("b"), r("c")], "2026-12-19", today))  # retaken photo
        self.assertFalse(cp.should_hide([r("a", "2026-10-01 20:00:00"), r("b"), r("c")], "", today))


@pytest.fixture()
def photos_on(env, monkeypatch):
    from database import db_cursor

    monkeypatch.setattr(routes_court_photos, "feature_on", lambda name: name == "court_partners")
    with db_cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(id), 0) AS m FROM partners")
        before = int(cur.fetchone()["m"])
    yield env
    # The test database is shared: courts made here must not show up in other tests' offers.
    with db_cursor() as cur:
        cur.execute("UPDATE partners SET status = 'paused' WHERE id > ?", (before,))


def _held_evening(client, env, ctoken, token, sheet, day, court="Sân 5"):
    """A hold the court confirmed, an evening made from the sheet, the hold day moved to yesterday."""
    posted = client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": day, "cells": [[court, 19], [court, 20]], "discount_pct": 30}).json()
    slot = next(x for x in posted["slots"] if x["court"] == court and x["status"] == "open")
    env["account"] = 700
    hold = client.post(
        "/api/courts/holds",
        headers=_auth(token),
        json={"slot_id": slot["id"], "signup_id": sheet["id"], "name": "Hoàng", "phone": "0912345123", "share_ok": True},
    ).json()
    env["account"] = 900
    client.post(f"/api/court/{ctoken}/holds/{hold['id']}/confirm", headers=APP, json={})
    session = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()["session"]["session"]
    yesterday = (today_vn() - timedelta(days=1)).isoformat()
    with db_cursor() as cur:
        cur.execute("UPDATE court_holds SET status = 'held', day = ? WHERE id = ?", (yesterday, hold["id"]))
    return hold, session


def _checkin(session, dev, flag=""):
    from api.routes_checkin import _device_hash

    with db_cursor() as cur:
        cur.execute("SELECT member_id FROM session_participants WHERE session_id = ? ORDER BY member_id", (session["id"],))
        taken = {r["member_id"] for r in cur.execute("SELECT member_id FROM session_checkins WHERE session_id = ?", (session["id"],)).fetchall()}
        cur.execute("SELECT member_id FROM session_participants WHERE session_id = ? ORDER BY member_id", (session["id"],))
        member = next(r["member_id"] for r in cur.fetchall() if r["member_id"] not in taken)
        cur.execute(
            "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, flag) VALUES (?, ?, ?, '2026-12-19 19:00:00', ?)",
            (session["id"], member, _device_hash(dev), flag),
        )


def test_owner_photos_review_offer_and_answers(photos_on):
    env = photos_on
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=900)
        _link(client, token, sheet, pid)

        # AS1: nothing yet; 8 courts and 4 optional amenity photos; only the owner's login opens it.
        page = client.get(f"/api/court/{ctoken}/photos").json()
        assert (page["have"], page["total"], len(page["amenities"])) == (0, 8, 4)
        env["account"] = 901
        assert client.get(f"/api/court/{ctoken}/photos").status_code == 403
        env["account"] = 900

        # Wrong slot, too small, not a JPEG.
        assert client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 9", "photo": _jpeg()}).status_code == 400
        assert client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 5", "photo": _jpeg(200, 150)}).status_code == 400
        gif = base64.b64encode(b"GIF89a" + b"\x00" * 200).decode()
        assert client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 5", "photo": gif}).status_code == 400

        page = client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 5", "photo": _jpeg()}).json()
        five = next(c for c in page["courts"] if c["slot"] == "Sân 5")
        assert five["waiting"] and not five["photo"] and page["have"] == 1  # a photo waiting for review counts (mẫu AS1)
        # The stored file has no EXIF / GPS block.
        with db_cursor() as cur:
            row = cur.execute("SELECT * FROM court_photos WHERE id = ?", (five["waiting"]["id"],)).fetchone()
        raw = routes_court_photos._path(row).read_bytes()
        assert b"GPS-HANOI" not in raw and b"Exif" not in raw
        client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "wc", "photo": _jpeg()})
        client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 7", "photo": _jpeg()})
        page = client.put(f"/api/court/{ctoken}/amenities", headers=APP, json={"facts": {"wc_split": True, "drinks": True, "pool": True}}).json()
        assert page["facts"] == {"wc_split": True, "drinks": True}

        # Not shown before the site owner approves.
        env["account"] = 700
        posted_day = day
        env["account"] = 900
        client.post(f"/api/court/{ctoken}/slots", headers=APP, json={"day": posted_day, "cells": [["Sân 5", 19], ["Sân 7", 19]], "discount_pct": 30})
        offers = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()["offers"]
        assert {o["court"]: o["photos"]["kind"] for o in offers} == {"Sân 5": "none", "Sân 7": "none"}

        # AS7: the site owner approves Sân 5 and the toilets, sends Sân 7 back with a reason.
        adm = client.get("/api/admin/court-photos", headers=_admin()).json()
        waiting = {p["slot"]: p["id"] for p in adm["pending"][0]["photos"]}
        assert set(waiting) == {"Sân 5", "wc", "Sân 7"}
        bad = client.post("/api/admin/court-photos/decide", headers=_admin(), json={"reject": {str(waiting["Sân 7"]): "nope"}})
        assert bad.status_code == 400
        adm = client.post(
            "/api/admin/court-photos/decide",
            headers=_admin(),
            json={"approve": [waiting["Sân 5"], waiting["wc"]], "reject": {str(waiting["Sân 7"]): "people"}},
        ).json()
        assert adm["pending"] == []
        page = client.get(f"/api/court/{ctoken}/photos").json()
        seven = next(c for c in page["courts"] if c["slot"] == "Sân 7")
        assert seven["sent_back"]["reason"] == "Có người" and page["have"] == 1

        # AS4: the offer of Sân 5 shows Sân 5 and comes first; Sân 7 has no photo of its own.
        offers = client.get(f"/api/courts/offers?signup_id={sheet['id']}", headers=_auth(token)).json()["offers"]
        assert [o["court"] for o in offers] == ["Sân 5", "Sân 7"]
        assert offers[0]["photos"]["kind"] == "court" and offers[0]["photos"]["facts"] == ["Vệ sinh nam / nữ riêng", "Bán nước"]
        assert offers[1]["photos"]["kind"] == "none" and offers[1]["photos"]["main"] is None
        main_id = offers[0]["photos"]["main"]["id"]
        img = client.get(f"/api/courts/photos/{main_id}/img")
        assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
        assert client.get(f"/api/courts/photos/{waiting['Sân 7']}/img").status_code == 404  # sent back: never public

        # AS6: the evening booked through the app; only phones that checked in by QR, once each.
        hold, session = _held_evening(client, env, ctoken, token, sheet, day)
        _checkin(session, "dev-a")
        _checkin(session, "dev-b")
        _checkin(session, "dev-c")
        _checkin(session, "dev-flagged", flag="device")
        asks = client.get("/api/courts/photo-asks", headers={**_auth(token), "X-Device-Key": "dev-a"}).json()["asks"]
        assert [a["hold_id"] for a in asks] == [hold["id"]] and asks[0]["court"] == "Sân 5"
        assert client.get("/api/courts/photo-asks", headers={**_auth(token), "X-Device-Key": "dev-stranger"}).json()["asks"] == []
        assert client.get("/api/courts/photo-asks", headers={**_auth(token), "X-Device-Key": "dev-flagged"}).json()["asks"] == []
        res = client.post(f"/api/courts/photo-checks/{hold['id']}", headers={**_auth(token), "X-Device-Key": "dev-stranger"}, json={"verdict": "diff"})
        assert res.status_code == 403
        for dev in ("dev-a", "dev-b"):
            assert client.post(
                f"/api/courts/photo-checks/{hold['id']}", headers={**_auth(token), "X-Device-Key": dev}, json={"verdict": "diff", "reasons": ["older", "wc_dirty"]}
            ).status_code == 200
        again = client.post(f"/api/courts/photo-checks/{hold['id']}", headers={**_auth(token), "X-Device-Key": "dev-a"}, json={"verdict": "diff"})
        assert again.status_code == 403
        adm = client.get("/api/admin/court-photos", headers=_admin()).json()
        assert adm["reports"][0]["count"] == 2 and adm["reports"][0]["hidden"] is False
        # The third phone hides Sân 5's photo and the toilets photo — and nothing else.
        client.post(f"/api/courts/photo-checks/{hold['id']}", headers={**_auth(token), "X-Device-Key": "dev-c"}, json={"verdict": "diff", "reasons": ["wc_dirty", "dark"]})
        adm = client.get("/api/admin/court-photos", headers=_admin()).json()
        assert adm["reports"][0]["hidden"] is True and "Nhà vệ sinh bẩn 3" in adm["reports"][0]["reasons"]
        assert client.get(f"/api/courts/photos/{main_id}/img").status_code == 404
        # The court owner never sees who answered.
        page = client.get(f"/api/court/{ctoken}").json()
        assert "dev-a" not in str(page)


def test_old_photos_and_switch_off(photos_on, monkeypatch):
    env = photos_on
    with TestClient(app) as client:
        token, gid, sheet, day = _group_with_waiting(client)
        pid, ctoken = _court(client, env, account=900)
        page = client.post(f"/api/court/{ctoken}/photos", headers=APP, json={"slot": "Sân 2", "photo": _jpeg()}).json()
        photo_id = next(c for c in page["courts"] if c["slot"] == "Sân 2")["waiting"]["id"]
        client.post("/api/admin/court-photos/decide", headers=_admin(), json={"approve": [photo_id]})
        old = (today_vn() - timedelta(days=79)).isoformat() + " 10:00:00"
        with db_cursor() as cur:
            cur.execute("UPDATE court_photos SET taken_at = ? WHERE id = ?", (old, photo_id))
        page = client.get(f"/api/court/{ctoken}").json()
        assert page["photos"]["old"][0]["slot"] == "Sân 2" and page["photos"]["old"][0]["age"] == 79
        assert client.get("/api/admin/court-photos", headers=_admin()).json()["old"][0]["days_left"] == 11
        expired = (today_vn() - timedelta(days=91)).isoformat() + " 10:00:00"
        with db_cursor() as cur:
            cur.execute("UPDATE court_photos SET taken_at = ? WHERE id = ?", (expired, photo_id))
        assert client.get(f"/api/courts/photos/{photo_id}/img").status_code == 404
        monkeypatch.setattr(routes_court_photos, "feature_on", lambda name: False)
        assert client.get("/api/courts/photo-asks", headers=_auth(token)).json() == {"enabled": False, "asks": [], "reasons": []}
