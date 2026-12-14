"""Đợt 5.5: Tìm kèo cho người lạ — off by default; listing, ask to join, host approves."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-keo-")

from keo import fold, host_record, matches, record_text, seats_left


class KeoPureTest(unittest.TestCase):
    def test_fold_and_match(self):
        self.assertEqual(fold("Sân  Tao Đàn"), "san tao dan")
        self.assertTrue(matches("tao dan", "Sân Tao Đàn, Q.1"))
        self.assertTrue(matches("", "x"))
        self.assertFalse(matches("phu tho", "Sân Tao Đàn"))

    def test_host_record_counts_past_sheets_that_became_an_evening(self):
        today = date(2027, 3, 10)
        sheets = [
            {"day": "2027-03-01", "session_id": 4},  # turned into a session
            {"day": "2027-03-03", "session_id": None},  # played that day anyway
            {"day": "2027-03-05", "session_id": None},  # nothing happened
            {"day": "2027-03-12", "session_id": None},  # still to come: not counted
            {"day": "2026-01-01", "session_id": None},  # too old
        ]
        rec = host_record(sheets, {"2027-03-03"}, today)
        self.assertEqual(rec, {"kept": 2, "total": 3})
        self.assertEqual(record_text(rec), "Đúng hẹn 2/3 buổi gần đây")
        self.assertIn("mới", record_text({"kept": 0, "total": 0}))
        self.assertIsNone(seats_left(0, 9))
        self.assertEqual(seats_left(8, 9), 0)




def test_keo_flow(monkeypatch):
    from fastapi.testclient import TestClient

    import api.routes_keo as routes_keo
    from main import app

    auth = lambda t: {"Authorization": f"Bearer {t}"}
    on = {"value": False}
    monkeypatch.setattr(routes_keo, "feature_on", lambda name: on["value"] and name == "open_discovery")
    routes_keo.reset_keo_limiters()
    day = (date.today() + timedelta(days=3)).isoformat()
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Tìm Kèo"}).json()["token"]
        sheet = client.post(
            "/api/signups", headers=auth(owner),
            json={"title": "Kèo tối", "date": day, "time": "19:00", "venue": "Sân Tao Đàn", "slots": 2, "guest_fee": 60000},
        ).json()
        sid = sheet["id"]

        # Off: nothing is listed, hosts cannot list.
        assert client.get("/api/keo").status_code == 403
        assert client.put(f"/api/signups/{sid}/keo", headers=auth(owner), json={"listed": True}).status_code == 403
        assert client.get("/api/keo/host", headers=auth(owner)).json()["enabled"] is False

        on["value"] = True
        listed = client.put(f"/api/signups/{sid}/keo", headers=auth(owner), json={"listed": True})
        assert listed.status_code == 200 and listed.json()["sheets"][str(sid)]["listed"] is True
        client.post(f"/api/signups/{sid}/entries", headers=auth(owner), json={"name": "Minh", "device_key": "dev-minh-0001"})

        items = client.get("/api/keo", params={"q": "tao dan"}).json()["items"]
        item = next(i for i in items if i["title"] == "Kèo tối")
        assert item["seats_left"] == 1 and item["guest_fee"] == 60000 and item["host"]["text"]
        text = str(item)
        assert "Minh" not in text and "dev-minh" not in text and sheet["token"] not in text
        assert not [i for i in client.get("/api/keo", params={"q": "phu tho"}).json()["items"] if i["title"] == "Kèo tối"]

        # A stranger asks; a member's phone cannot see or approve requests.
        key = "stranger-device-01"
        ask = client.post(
            f"/api/keo/{item['keo_token']}/requests",
            json={"name": "Lan Anh", "device_key": key, "gender": "f", "level": "TB", "note": "Đánh đôi được", "contact": "0912345678"},
        )
        assert ask.status_code == 201 and ask.json()["request"]["status"] == "pending"
        again = client.post(f"/api/keo/{item['keo_token']}/requests", json={"name": "Lan Anh", "device_key": key})
        assert again.json()["duplicate"] is True
        mine = client.post("/api/keo/requests/mine", json={"device_key": key}).json()["requests"]
        assert mine[0]["status"] == "pending" and "token" not in mine[0]

        host = client.get("/api/keo/host", headers=auth(owner)).json()
        pending = host["sheets"][str(sid)]["pending"]
        assert pending[0]["contact"] == "0912345678" and "device_key" not in pending[0]
        rid = pending[0]["id"]

        ok = client.post(f"/api/keo/host/requests/{rid}/approve", headers=auth(owner))
        assert ok.status_code == 200
        mine = client.post("/api/keo/requests/mine", json={"device_key": key}).json()["requests"]
        assert mine[0]["status"] == "approved" and mine[0]["token"] == sheet["token"]
        public = client.post(f"/api/public/signups/{sheet['token']}/mine", json={"device_key": key}).json()
        assert len(public["mine"]) == 1  # the phone owns its place, so it can give it up later
        names = [e["name"] for e in client.get(f"/api/public/signups/{sheet['token']}").json()["going"]]
        assert names == ["Minh", "Lan Anh"]
        # Full now: the listing disappears.
        assert not [i for i in client.get("/api/keo").json()["items"] if i["title"] == "Kèo tối"]

        # Decline + block: that phone cannot ask this group again.
        client.patch(f"/api/signups/{sid}", headers=auth(owner), json={"slots": 5})
        spam = "spam-device-0001"
        rid2 = client.post(f"/api/keo/{item['keo_token']}/requests", json={"name": "Spam", "device_key": spam}).json()["request"]["id"]
        assert client.post(f"/api/keo/host/requests/{rid2}/decline", headers=auth(owner), json={"block": True}).status_code == 200
        assert client.post("/api/keo/requests/mine", json={"device_key": spam}).json()["requests"][0]["status"] == "declined"
        assert client.post(f"/api/keo/{item['keo_token']}/requests", json={"name": "Spam 2", "device_key": spam}).status_code == 409

        # Another group cannot answer this group's requests.
        other = client.post("/api/groups", json={"name": "CLB Khác Kèo"}).json()["token"]
        rid3 = client.post(f"/api/keo/{item['keo_token']}/requests", json={"name": "Hoa", "device_key": "hoa-device-0001"}).json()["request"]["id"]
        assert client.post(f"/api/keo/host/requests/{rid3}/approve", headers=auth(other)).status_code == 404

        # Three networks report it → hidden; unlisting declines what is pending.
        for ip in ("1.1.1.1", "2.2.2.2", "3.3.3.3"):
            monkeypatch.setattr(routes_keo, "_client_ip", lambda request, ip=ip: ip)
            assert client.post(f"/api/keo/{item['keo_token']}/report", json={"reason": "fake"}).status_code == 200
        assert not [i for i in client.get("/api/keo").json()["items"] if i["title"] == "Kèo tối"]
        off = client.put(f"/api/signups/{sid}/keo", headers=auth(owner), json={"listed": False}).json()
        assert off["sheets"][str(sid)]["listed"] is False and not off["sheets"][str(sid)]["pending"]


if __name__ == "__main__":
    unittest.main()
