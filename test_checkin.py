"""Đợt 8.6 Điểm danh bằng QR tại sân."""

import os
import tempfile
import unittest
from datetime import datetime

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-checkin-")

import pytest
from fastapi.testclient import TestClient

from api import routes_checkin
from api.deps import reset_limiters
from api.routes_checkin import checkin_window
from database import init_db
from main import app


class WindowTest(unittest.TestCase):
    def test_window_follows_the_play_times(self):
        begin, finish = checkin_window("2026-12-15", "19:00", "21:00")
        self.assertEqual((begin, finish), (datetime(2026, 12, 15, 18, 0), datetime(2026, 12, 15, 22, 0)))
        begin, finish = checkin_window("2026-12-15", "21:00", "00:30")  # past midnight
        self.assertEqual(finish, datetime(2026, 12, 16, 1, 30))
        begin, finish = checkin_window("2026-12-15", "19:00", "")  # no end: start + 3 h
        self.assertEqual(finish, datetime(2026, 12, 15, 23, 0))
        begin, finish = checkin_window("2026-12-15")  # no times: that day until 02:00
        self.assertEqual((begin, finish), (datetime(2026, 12, 15, 0, 0), datetime(2026, 12, 16, 2, 0)))


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _at(monkeypatch, moment):
    monkeypatch.setattr(routes_checkin, "_now", lambda: moment)


def test_scan_marks_once_only_inside_the_session_time(monkeypatch):
    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Điểm Danh"}).json()["token"]
        ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
        session = client.post(
            "/api/sessions",
            headers=_auth(host),
            json={"title": "Tối thứ 3", "played_at": "2026-12-15", "start_time": "19:00", "end_time": "21:00", "participant_ids": [ids["An"], ids["Bình"]]},
        ).json()["session"]
        assert session["start_time"] == "19:00" and session["end_time"] == "21:00"
        sid = session["id"]
        court = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(host),
            json={"category": "court", "title": "Sân", "total_amount": 300000, "split_type": "equal_split", "payer_id": ids["An"], "participant_ids": [ids["An"], ids["Bình"]]},
        )
        assert court.status_code == 201, court.text

        opened = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={"origin": "http://localhost:8765"}).json()
        token = opened["token"]
        assert opened["url"] == f"http://localhost:8765/?diemdanh={token}" and opened["svg"].startswith("<svg")
        phone_a = {"X-Device-Key": "phone-chi-123456"}
        phone_b = {"X-Device-Key": "phone-other-654321"}

        # Too early (17:30, the code opens at 18:00): refused, no names listed.
        _at(monkeypatch, datetime(2026, 12, 15, 17, 30))
        early = client.get(f"/api/public/checkin/{token}", headers=phone_a).json()
        assert early["window"]["state"] == "early" and early["names"] == []
        assert client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["Chi"]}).status_code == 403

        _at(monkeypatch, datetime(2026, 12, 15, 19, 5))
        names = client.get(f"/api/public/checkin/{token}", headers=phone_a).json()["names"]
        assert {n["name"] for n in names} == {"An", "Bình", "Chi"} and not any("contact" in n or "balance" in n for n in names)
        first = client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["Chi"]})
        assert first.status_code == 200 and first.json()["mine"]["name"] == "Chi" and first.json()["already"] is False
        # Same phone again (even picking someone else): not counted twice.
        again = client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["An"]}).json()
        assert again["already"] is True and again["mine"]["name"] == "Chi" and again["count"] == 1
        # Same name from another phone: refused.
        assert client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"name": "chi"}).status_code == 409

        full = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()
        assert ids["Chi"] in [p["id"] for p in full["participants"]]
        assert str(ids["Chi"]) in full["checkins"]
        # The court cost that covered everyone now covers Chi too: 3 × 100k, total unchanged.
        consumed = {m["name"]: m["consumed"] for m in full["summary"]["member_summaries"]}
        assert consumed == {"An": 100000, "Bình": 100000, "Chi": 100000}

        # A name typed at the court becomes a guest of the group.
        typed = client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"name": "Dũng"}).json()
        assert typed["mine"]["name"] == "Dũng"
        members = client.get("/api/members", headers=_auth(host)).json()
        assert any(m["name"] == "Dũng" and int(m["is_regular"]) == 0 for m in members)

        # After 22:00 the code is closed.
        _at(monkeypatch, datetime(2026, 12, 15, 22, 1))
        late = client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-late-999999"}, json={"member_id": ids["An"]})
        assert late.status_code == 403 and "hết giờ" in late.json()["detail"]

        # The group sees who came; only the host gets the QR. Changing it kills the old link.
        seen = client.get(f"/api/sessions/{sid}/checkin", headers=_auth(host)).json()
        assert [c["name"] for c in seen["checkins"]] == ["Chi", "Dũng"]
        rotated = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={"rotate": True}).json()
        assert rotated["token"] != token
        assert client.get(f"/api/public/checkin/{token}").status_code == 404

        # The host takes Dũng out by hand: his check-in goes too.
        stamp = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()["session"]["updated_at"]
        client.put(f"/api/sessions/{sid}", headers=_auth(host), json={"participant_ids": [ids["An"], ids["Bình"], ids["Chi"]], "base_updated_at": stamp})
        assert [c["name"] for c in client.get(f"/api/sessions/{sid}/checkin", headers=_auth(host)).json()["checkins"]] == ["Chi"]

        # Bad times are refused; another group cannot open this session's QR.
        bad = client.put(f"/api/sessions/{sid}", headers=_auth(host), json={"start_time": "7h30"})
        assert bad.status_code == 400
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.post(f"/api/sessions/{sid}/checkin", headers=_auth(other), json={}).status_code == 404


def test_people_who_checked_in_cannot_be_marked_absent():
    from datetime import timedelta

    from monetization import VN_TZ

    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Sổ Tin Cậy"}).json()["token"]
        start = datetime.now(VN_TZ).replace(tzinfo=None) - timedelta(minutes=30)
        sheet = client.post(
            "/api/signups",
            headers=_auth(host),
            json={"title": "Cầu tối", "date": start.strftime("%Y-%m-%d"), "time": start.strftime("%H:%M"), "slots": 3},
        ).json()
        entries = {}
        for name, device in (("An", "device-an-0001"), ("Bình", "device-binh-001")):
            entries[name] = client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": name, "device_key": device}).json()["entry_id"]
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(host)).json()
        sid = made["session"]["session"]["id"]
        assert made["session"]["session"]["start_time"] == start.strftime("%H:%M")
        token = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={}).json()["token"]
        an_id = next(p["id"] for p in made["session"]["participants"] if p["name"] == "An")
        assert client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-an-0001"}, json={"member_id": an_id}).status_code == 200

        view = next(s for s in client.get("/api/signups", headers=_auth(host)).json() if s["id"] == sheet["id"])
        flags = {e["name"]: e["checked_in"] for e in view["going"]}
        assert flags == {"An": True, "Bình": False} and view["checkins"] == 1
        blocked = client.post(f"/api/signups/{sheet['id']}/entries/{entries['An']}/no-show", headers=_auth(host), json={"no_show": True})
        assert blocked.status_code == 409 and "điểm danh" in blocked.json()["detail"]
        assert client.post(f"/api/signups/{sheet['id']}/entries/{entries['Bình']}/no-show", headers=_auth(host), json={"no_show": True}).status_code == 200


if __name__ == "__main__":
    unittest.main()
