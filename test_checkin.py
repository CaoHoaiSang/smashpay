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


def _code(client, host, sid):
    """The code the host's screen shows right now (it changes every 30 seconds)."""
    url = client.get(f"/api/sessions/{sid}/checkin", headers=_auth(host)).json()["url"]
    return url.split("&k=")[1]


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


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
        assert opened["url"].startswith(f"http://localhost:8765/?diemdanh={token}&k=") and opened["svg"].startswith("<svg")
        assert opened["code_seconds"] == 30 and 1 <= opened["refresh_in"] <= 30
        phone_a = {"X-Device-Key": "phone-chi-123456"}
        phone_b = {"X-Device-Key": "phone-other-654321"}

        # Too early (17:30, the code opens at 18:00): refused, no names listed.
        _at(monkeypatch, datetime(2026, 12, 15, 17, 30))
        early = client.get(f"/api/public/checkin/{token}", headers=phone_a).json()
        assert early["window"]["state"] == "early" and early["names"] == []
        assert client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["Chi"]}).status_code == 403

        _at(monkeypatch, datetime(2026, 12, 15, 19, 5))
        k = _code(client, host, sid)
        names = client.get(f"/api/public/checkin/{token}?k={k}", headers=phone_a).json()["names"]
        assert {n["name"] for n in names} == {"An", "Bình", "Chi"} and not any("contact" in n or "balance" in n for n in names)
        first = client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["Chi"], "k": k})
        assert first.status_code == 200 and first.json()["mine"]["name"] == "Chi" and first.json()["already"] is False
        # Same phone again (even picking someone else): not counted twice.
        again = client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["An"], "k": k}).json()
        assert again["already"] is True and again["mine"]["name"] == "Chi" and again["count"] == 1
        # Same name from another phone: refused.
        assert client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"name": "chi", "k": k}).status_code == 409

        full = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()
        assert ids["Chi"] in [p["id"] for p in full["participants"]]
        assert str(ids["Chi"]) in full["checkins"]
        # The court cost that covered everyone now covers Chi too: 3 × 100k, total unchanged.
        consumed = {m["name"]: m["consumed"] for m in full["summary"]["member_summaries"]}
        assert consumed == {"An": 100000, "Bình": 100000, "Chi": 100000}

        # A name typed at the court becomes a guest of the group.
        typed = client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"name": "Dũng", "k": k}).json()
        assert typed["mine"]["name"] == "Dũng"
        members = client.get("/api/members", headers=_auth(host)).json()
        assert any(m["name"] == "Dũng" and int(m["is_regular"]) == 0 for m in members)

        # After 22:00 the code is closed.
        _at(monkeypatch, datetime(2026, 12, 15, 22, 1))
        late = client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-late-999999"}, json={"member_id": ids["An"], "k": k})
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
        opened = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={}).json()
        token, k = opened["token"], opened["url"].split("&k=")[1]
        an_id = next(p["id"] for p in made["session"]["participants"] if p["name"] == "An")
        assert client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-an-0001"}, json={"member_id": an_id, "k": k}).status_code == 200

        view = next(s for s in client.get("/api/signups", headers=_auth(host)).json() if s["id"] == sheet["id"])
        flags = {e["name"]: e["checked_in"] for e in view["going"]}
        assert flags == {"An": True, "Bình": False} and view["checkins"] == 1
        blocked = client.post(f"/api/signups/{sheet['id']}/entries/{entries['An']}/no-show", headers=_auth(host), json={"no_show": True})
        assert blocked.status_code == 409 and "điểm danh" in blocked.json()["detail"]
        assert client.post(f"/api/signups/{sheet['id']}/entries/{entries['Bình']}/no-show", headers=_auth(host), json={"no_show": True}).status_code == 200


def test_the_code_changes_every_30_seconds(monkeypatch):
    """A photo of the QR sent to the group chat stops working within a minute; a phone that
    scanned in time keeps ~10 minutes to pick its name, and that pass works on that phone only."""
    from api import routes_groups

    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Mã Đổi"}).json()["token"]
        ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
        sid = client.post(
            "/api/sessions",
            headers=_auth(host),
            json={"title": "Tối thứ 5", "played_at": "2026-12-17", "start_time": "19:00", "end_time": "21:00", "participant_ids": [ids["An"]]},
        ).json()["session"]["id"]
        _at(monkeypatch, datetime(2026, 12, 17, 19, 0, 5))
        token = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={}).json()["token"]
        k1 = _code(client, host, sid)
        phone_a = {"X-Device-Key": "phone-a-11111111"}
        phone_b = {"X-Device-Key": "phone-b-22222222"}

        # The old kind of link (no code) shows no names and cannot check in.
        plain = client.get(f"/api/public/checkin/{token}", headers=phone_a).json()
        assert plain["scan"] is True and plain["names"] == []
        assert client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["An"]}).status_code == 403

        # 35 seconds later the screen shows a new code; the one just scanned still counts.
        _at(monkeypatch, datetime(2026, 12, 17, 19, 0, 40))
        k2 = _code(client, host, sid)
        assert k2 != k1
        seen = client.get(f"/api/public/checkin/{token}?k={k1}", headers=phone_a).json()
        assert seen["names"] and seen["ticket"]
        ticket = seen["ticket"]

        # Two codes later the photo is dead…
        _at(monkeypatch, datetime(2026, 12, 17, 19, 1, 10))
        stale = client.get(f"/api/public/checkin/{token}?k={k1}", headers=phone_b).json()
        assert stale["scan"] is True and stale["names"] == []
        dead = client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"member_id": ids["Bình"], "k": k1})
        assert dead.status_code == 403 and "quét lại" in dead.json()["detail"]
        # …and the pass of phone A does not work on phone B.
        assert client.post(f"/api/public/checkin/{token}", headers=phone_b, json={"member_id": ids["Bình"], "ticket": ticket}).status_code == 403

        # Phone A took its time (8 minutes) and still checks in with its pass.
        _at(monkeypatch, datetime(2026, 12, 17, 19, 8, 40))
        again = client.get(f"/api/public/checkin/{token}", headers={**phone_a, "X-Checkin-Ticket": ticket}).json()
        assert again["names"] and again["ticket"] == ticket
        done = client.post(f"/api/public/checkin/{token}", headers=phone_a, json={"member_id": ids["Bình"], "ticket": ticket})
        assert done.status_code == 200 and done.json()["mine"]["name"] == "Bình"

        # A pass from 19:00 is over by 19:12.
        phone_c = {"X-Device-Key": "phone-c-33333333"}
        _at(monkeypatch, datetime(2026, 12, 17, 19, 0, 50))
        late_ticket = client.get(f"/api/public/checkin/{token}?k={_code(client, host, sid)}", headers=phone_c).json()["ticket"]
        _at(monkeypatch, datetime(2026, 12, 17, 19, 12))
        assert client.post(f"/api/public/checkin/{token}", headers=phone_c, json={"member_id": ids["Chi"], "ticket": late_ticket}).status_code == 403

        # "Đổi mã" changes the link and the key behind the codes.
        rotated = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={"rotate": True}).json()
        assert rotated["token"] != token
        # The key never leaves the server and is cleared from the group's backup copy.
        assert "checkin_secret" not in str(rotated) and "checkin_secret" in routes_groups._BACKUP_SECRET_COLUMNS
        assert all("secret" not in key for key in client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()["session"])


def test_host_sees_a_check_in_made_for_someone_else(monkeypatch):
    with TestClient(app) as client:
        made = client.post("/api/groups", json={"name": "CLB Điểm Hộ"}).json()
        host = made["token"]
        invite = client.get("/api/group", headers=_auth(host)).json()["invite_code"]
        member = _member_token(client, host, invite, "Máy Bình")
        ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
        phone_a = {"X-Device-Key": "phone-an-44444444"}
        phone_c = {"X-Device-Key": "phone-chi-5555555"}

        def session(day, people):
            sid = client.post(
                "/api/sessions",
                headers=_auth(host),
                json={"title": f"Buổi {day}", "played_at": f"2026-12-{day}", "start_time": "19:00", "participant_ids": people},
            ).json()["session"]["id"]
            token = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={}).json()["token"]
            return sid, token

        def check_in(token, sid, phone, **choice):
            return client.post(f"/api/public/checkin/{token}", headers=phone, json={**choice, "k": _code(client, host, sid)})

        # Day 1: An's phone checks in An — nothing to flag.
        _at(monkeypatch, datetime(2026, 12, 15, 19, 10))
        sid1, token1 = session(15, [ids["An"]])
        assert check_in(token1, sid1, phone_a, member_id=ids["An"]).status_code == 200
        assert "flag" not in client.get(f"/api/sessions/{sid1}/checkin", headers=_auth(host)).json()["checkins"][0]

        # Day 2: An's phone marks Bình, and another phone marks An.
        _at(monkeypatch, datetime(2026, 12, 17, 19, 10))
        sid2, token2 = session(17, [ids["An"]])
        court = client.post(
            f"/api/sessions/{sid2}/expenses",
            headers=_auth(host),
            json={"category": "court", "title": "Sân", "total_amount": 200000, "split_type": "equal_split", "payer_id": ids["An"], "participant_ids": [ids["An"]]},
        )
        assert court.status_code == 201
        assert check_in(token2, sid2, phone_a, member_id=ids["Bình"]).status_code == 200
        assert check_in(token2, sid2, phone_c, member_id=ids["An"]).status_code == 200
        rows = {c["name"]: c for c in client.get(f"/api/sessions/{sid2}/checkin", headers=_auth(host)).json()["checkins"]}
        assert rows["Bình"]["flag"]["kind"] == "name" and "tên An" in rows["Bình"]["flag"]["text"]
        assert rows["An"]["flag"]["kind"] == "device"
        assert rows["Bình"]["joined"] is True and rows["An"]["joined"] is False
        # Other phones of the group see who came, never which phone is whose.
        assert all("flag" not in c and "joined" not in c for c in client.get(f"/api/sessions/{sid2}/checkin", headers=_auth(member)).json()["checkins"])

        # Only the host can undo a check-in.
        assert client.delete(f"/api/sessions/{sid2}/checkin/{ids['Bình']}", headers=_auth(member)).status_code == 403
        undone = client.delete(f"/api/sessions/{sid2}/checkin/{ids['Bình']}?origin=http://localhost:8765", headers=_auth(host))
        assert undone.status_code == 200 and undone.json()["removed"] == {"name": "Bình", "left_session": True}
        full = client.get(f"/api/sessions/{sid2}", headers=_auth(host)).json()
        assert ids["Bình"] not in [p["id"] for p in full["participants"]]
        consumed = {m["name"]: m["consumed"] for m in full["summary"]["member_summaries"]}
        assert consumed == {"An": 200000}
        # The phone can scan again (for the right name).
        assert check_in(token2, sid2, phone_a, name="Bình").json()["already"] is False

        # An was already in the session before scanning: undoing the scan keeps An in it.
        assert client.delete(f"/api/sessions/{sid2}/checkin/{ids['An']}", headers=_auth(host)).json()["removed"]["left_session"] is False
        assert ids["An"] in [p["id"] for p in client.get(f"/api/sessions/{sid2}", headers=_auth(host)).json()["participants"]]
        assert client.delete(f"/api/sessions/{sid2}/checkin/{ids['An']}", headers=_auth(host)).status_code == 404

        # Someone who paid for something in the session is taken out at Sửa buổi, not here.
        stamp = client.get(f"/api/sessions/{sid2}", headers=_auth(host)).json()["session"]["updated_at"]
        water = client.post(
            f"/api/sessions/{sid2}/expenses",
            headers=_auth(host),
            json={"category": "drink", "title": "Nước", "total_amount": 40000, "split_type": "equal_split", "payer_id": ids["Bình"], "participant_ids": [ids["An"], ids["Bình"]], "base_updated_at": stamp},
        )
        assert water.status_code == 201, water.text
        assert client.delete(f"/api/sessions/{sid2}/checkin/{ids['Bình']}", headers=_auth(host)).status_code == 409


if __name__ == "__main__":
    unittest.main()


def test_after_chot_check_in_only_marks_people_already_in_the_evening(monkeypatch):
    """19/12/2026 review: a check-in after "Chốt" added a new person to the shares that were
    already sent. Now it only marks someone already in the evening."""
    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Chốt Điểm Danh"}).json()["token"]
        ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
        sid = client.post(
            "/api/sessions",
            headers=_auth(host),
            json={"title": "Tối thứ 5", "played_at": "2026-12-17", "start_time": "19:00", "end_time": "21:00", "participant_ids": [ids["An"], ids["Bình"]]},
        ).json()["session"]["id"]
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(host),
            json={"category": "court", "title": "Sân", "total_amount": 200000, "split_type": "equal_split", "payer_id": ids["An"], "participant_ids": [ids["An"], ids["Bình"]]},
        )
        token = client.post(f"/api/sessions/{sid}/checkin", headers=_auth(host), json={}).json()["token"]
        stamp = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()["session"]["updated_at"]
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(host), json={"closed": True, "base_updated_at": stamp}).status_code == 200
        _at(monkeypatch, datetime(2026, 12, 17, 20, 0))
        k = _code(client, host, sid)
        late = client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-chi-777777"}, json={"member_id": ids["Chi"], "k": k})
        assert late.status_code == 409 and "chốt" in late.json()["detail"]
        typed = client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-new-888888"}, json={"name": "Dũng", "k": k})
        assert typed.status_code == 409
        ok = client.post(f"/api/public/checkin/{token}", headers={"X-Device-Key": "phone-binh-999999"}, json={"member_id": ids["Bình"], "k": k})
        assert ok.status_code == 200
        full = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()
        assert sorted(p["id"] for p in full["participants"]) == sorted([ids["An"], ids["Bình"]])
        assert not any(m["name"] == "Dũng" for m in client.get("/api/members", headers=_auth(host)).json())
