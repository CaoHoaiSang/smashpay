"""Sign-up sheets for the next session: group side, public link, waiting list, convert."""

import os
from datetime import date
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-signups-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
import api.routes_signups as routes_signups
from api.routes_signups import name_key
from database import init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    # The sheets below are dated 18–20/12/2026: keep "today" before them, or a weekly sheet whose
    # evening has passed rolls on to next week and the tests break once the real date gets there.
    # (A test that needs another day sets its own.)
    monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2026, 12, 12))
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name="CLB Đăng Ký", members=("Hoàng", "Lan")):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {m: client.post("/api/members", headers=_auth(token), json={"name": m}).json()["id"] for m in members}
    return token, ids


def _sheet(client, token, **extra):
    body = {"title": "Cầu tối thứ 6", "date": "2026-12-18", "time": "19:00", "venue": "Sân Quận 10", "slots": 3, **extra}
    res = client.post("/api/signups", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def test_name_key_ignores_accents_case_and_spaces():
    assert name_key("  Nguyễn   Đức  ") == "nguyen duc"
    assert name_key("HOÀNG") == name_key("hoang")


def test_public_link_waitlist_and_own_cancel():
    with TestClient(app) as client:
        token, _ = _group(client)
        sheet = _sheet(client, token, guest_fee=70000, note="Mang nước nhé")
        link = sheet["token"]
        assert len(link) == 10 and sheet["starts_at"] == "2026-12-18 19:00"

        public = client.get(f"/api/public/signups/{link.lower()}").json()
        assert public["group_name"] == "CLB Đăng Ký" and public["going"] == []
        assert "invite_code" not in str(public) and "id" not in public

        names = ["Hoàng", "Tú", "Vy", "Nam"]
        results = [
            client.post(f"/api/public/signups/{link}/entries", json={"name": n, "device_key": f"device-{n}-123"}).json()
            for n in names
        ]
        assert [r["place"] for r in results[:3]] == [1, 2, 3]
        assert results[3]["place"] == 0 and results[3]["waitlist_place"] == 1
        # The same name typed again (accents/case) is not added twice.
        again = client.post(f"/api/public/signups/{link}/entries", json={"name": "  hoang ", "device_key": "x" * 10}).json()
        assert again["duplicate"] is True and len(again["going"]) == 3

        # Only the phone that signed up can cancel; then the waiting list moves up.
        tu = results[1]["entry_id"]
        bad = client.post(f"/api/public/signups/{link}/entries/{tu}/cancel", json={"device_key": "someone-else"})
        assert bad.status_code == 403
        ok = client.post(f"/api/public/signups/{link}/entries/{tu}/cancel", json={"device_key": "device-Tú-123"}).json()
        assert [e["name"] for e in ok["going"]] == ["Hoàng", "Vy", "Nam"] and ok["waitlist"] == []

        # Closing stops new names; unknown links are 404.
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"status": "closed"}).status_code == 200
        closed = client.post(f"/api/public/signups/{link}/entries", json={"name": "Muộn"})
        assert closed.status_code == 409
        assert client.get("/api/public/signups/NOPE").status_code == 404
        assert client.get("/api/public/signups/../../etc").status_code == 404


def test_public_signups_are_throttled_per_ip():
    with TestClient(app) as client:
        token, _ = _group(client)
        link = _sheet(client, token, slots=0)["token"]
        codes = [
            client.post(f"/api/public/signups/{link}/entries", json={"name": f"Người {i}"}).status_code for i in range(21)
        ]
        assert codes[:20] == [201] * 20 and codes[20] == 429


def test_group_manages_list_and_turns_it_into_a_session():
    with TestClient(app) as client:
        token, ids = _group(client, members=("Hoàng", "Lan", "Minh"))
        other_token, _ = _group(client, name="CLB Khác")
        sheet = _sheet(client, token, slots=3, guest_fee=60000)
        link = sheet["token"]
        for name in ("hoàng", "Khách Vy", "Lan", "Người Chờ"):
            client.post(f"/api/public/signups/{link}/entries", json={"name": name})
        # The organiser adds someone who answered in the chat, and removes one.
        view = client.post(f"/api/signups/{sheet['id']}/entries", headers=_auth(token), json={"name": "Minh"}).json()
        assert [e["name"] for e in view["waitlist"]] == ["Người Chờ", "Minh"]
        lan = next(e for e in view["going"] if e["name"] == "Lan")
        view = client.delete(f"/api/signups/{sheet['id']}/entries/{lan['id']}", headers=_auth(token)).json()
        assert [e["name"] for e in view["going"]] == ["hoàng", "Khách Vy", "Người Chờ"]

        # Other groups cannot see or touch the sheet.
        assert client.get("/api/signups", headers=_auth(other_token)).json() == []
        assert client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(other_token)).status_code == 404

        listed = client.get("/api/signups", headers=_auth(token)).json()
        assert [s["id"] for s in listed] == [sheet["id"]]

        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token))
        assert made.status_code == 200, made.text
        body = made.json()
        session = body["session"]
        assert sorted(body["new_members"]) == ["Khách Vy", "Người Chờ"]
        names = sorted(p["name"] for p in session["participants"])
        assert names == ["Hoàng", "Khách Vy", "Người Chờ"]  # matched the existing "Hoàng"
        assert session["session"]["played_at"] == "2026-12-18" and session["session"]["guest_fee"] == 60000
        guests = {p["name"]: p["is_guest"] for p in session["participants"]}
        assert guests == {"Hoàng": 0, "Khách Vy": 1, "Người Chờ": 1}
        after = client.get("/api/signups", headers=_auth(token)).json()[0]
        assert after["status"] == "closed" and after["session_id"] == session["session"]["id"]

        assert client.delete(f"/api/signups/{sheet['id']}", headers=_auth(token)).json() == {"ok": True}
        assert client.get(f"/api/public/signups/{link}").status_code == 404


def test_signup_validation():
    with TestClient(app) as client:
        token, _ = _group(client)
        bad_date = client.post("/api/signups", headers=_auth(token), json={"title": "x", "date": "18/12/2026"})
        assert bad_date.status_code == 422
        assert client.post("/api/signups", json={"title": "x", "date": "2026-12-18"}).status_code == 401
        link = _sheet(client, token)["token"]
        assert client.post(f"/api/public/signups/{link}/entries", json={"name": "   "}).status_code == 400
        assert client.post(f"/api/public/signups/{link}/entries", json={"name": "x" * 41}).status_code == 422
        empty = _sheet(client, token, title="Trống")
        assert client.post(f"/api/signups/{empty['id']}/session", headers=_auth(token)).status_code == 400


def test_weekly_sheet_rolls_forward_and_old_link_follows(monkeypatch):
    import api.routes_signups as routes
    from datetime import date

    with TestClient(app) as client:
        token, _ = _group(client, name="CLB Hằng Tuần")
        monkeypatch.setattr(routes, "today_vn", lambda: date(2026, 12, 12))
        sheet = _sheet(client, token, title="Cầu lông Thứ 6, 18/12", repeat_weekly=True)
        assert sheet["repeat_weekly"] is True and sheet["next"] is None
        link = sheet["token"]
        client.post(f"/api/public/signups/{link}/entries", json={"name": "Tú", "device_key": "device-tu-0001"})

        # Before the evening the link shows this week's sheet, and nothing new is made.
        assert client.get(f"/api/public/signups/{link}").json()["starts_at"] == "2026-12-18 19:00"
        assert len(client.get("/api/signups", headers=_auth(token)).json()) == 1

        # Two weeks later: the old link opens the nearest evening still to come, with an
        # empty list, the same weekday and time, and the date in the title moved along.
        monkeypatch.setattr(routes, "today_vn", lambda: date(2026, 12, 28))
        public = client.get(f"/api/public/signups/{link}").json()
        assert public["starts_at"] == "2027-01-01 19:00" and public["title"] == "Cầu lông Thứ 6, 01/01"
        assert public["token"] != link and public["going"] == [] and public["repeat_weekly"] is True
        added = client.post(f"/api/public/signups/{link}/entries", json={"name": "Vy", "device_key": "device-vy-0001"}).json()
        assert added["token"] == public["token"] and [e["name"] for e in added["going"]] == ["Vy"]
        # Asking again does not open another week.
        assert client.get(f"/api/public/signups/{link}").json()["token"] == public["token"]
        listed = client.get("/api/signups", headers=_auth(token)).json()
        assert [s["starts_at"][:10] for s in listed] == ["2027-01-01"]


def test_converting_a_weekly_sheet_opens_next_week_and_manual_copy():
    with TestClient(app) as client:
        token, _ = _group(client, name="CLB Tuần Sau")
        sheet = _sheet(client, token, repeat_weekly=True)
        client.post(f"/api/signups/{sheet['id']}/entries", headers=_auth(token), json={"name": "Hoàng"})
        res = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token))
        assert res.status_code == 200, res.text
        nxt = res.json()["next"]
        assert nxt["starts_at"] == "2026-12-25 19:00" and nxt["repeat_weekly"] is True and nxt["going"] == []
        listed = {s["id"]: s for s in client.get("/api/signups", headers=_auth(token)).json()}
        assert listed[sheet["id"]]["next"]["id"] == nxt["id"]

        # A one-off sheet can be copied to next week by hand; asking twice gives the same copy.
        one_off = _sheet(client, token, date="2026-12-20")
        first = client.post(f"/api/signups/{one_off['id']}/next", headers=_auth(token))
        again = client.post(f"/api/signups/{one_off['id']}/next", headers=_auth(token))
        assert first.status_code == 201 and first.json()["id"] == again.json()["id"]
        assert first.json()["starts_at"] == "2026-12-27 19:00" and first.json()["repeat_weekly"] is False

        # Turning the repeat off is a plain update.
        off = client.patch(f"/api/signups/{nxt['id']}", headers=_auth(token), json={"repeat_weekly": False}).json()
        assert off["repeat_weekly"] is False


def test_waiting_names_move_up_and_are_marked():
    with TestClient(app) as client:
        token, _ids = _group(client)
        sheet = _sheet(client, token, slots=2)
        link = sheet["token"]
        entries = {}
        for n in ("An", "Bình", "Chi", "Dũng"):
            entries[n] = client.post(f"/api/public/signups/{link}/entries", json={"name": n, "device_key": f"device-{n}-123"}).json()["entry_id"]
        view = client.get(f"/api/public/signups/{link}").json()
        assert [e["name"] for e in view["waitlist"]] == ["Chi", "Dũng"]
        assert not any(e["promoted"] for e in view["going"])

        # A player cancels on their own phone: the first waiting name gets the place.
        after = client.post(f"/api/public/signups/{link}/entries/{entries['An']}/cancel", json={"device_key": "device-An-123"}).json()
        assert [(e["name"], e["promoted"]) for e in after["going"]] == [("Bình", False), ("Chi", True)]
        assert [e["name"] for e in after["waitlist"]] == ["Dũng"]

        # More places from the organiser: the rest of the waiting list moves up too.
        group_view = client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"slots": 4}).json()
        assert [(e["name"], e["promoted"]) for e in group_view["going"]] == [("Bình", False), ("Chi", True), ("Dũng", True)]
        assert group_view["waitlist"] == []

        # The organiser removes someone: a later waiting name moves up as well.
        client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"slots": 2})
        client.post(f"/api/public/signups/{link}/entries", json={"name": "Em", "device_key": "device-Em-123"})
        removed = client.delete(f"/api/signups/{sheet['id']}/entries/{entries['Bình']}", headers=_auth(token)).json()
        assert [e["name"] for e in removed["going"]] == ["Chi", "Dũng"]
        assert [e["name"] for e in removed["waitlist"]] == ["Em"]


def test_calendar_file_for_the_evening():
    from api.routes_signups import calendar_ics

    with TestClient(app) as client:
        token, _ids = _group(client)
        sheet = _sheet(client, token, note="Mang nước, giày sạch; ai thiếu vợt báo nhé")
        res = client.get(f"/api/public/signups/{sheet['token']}/calendar.ics")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/calendar")
        body = res.content.decode("utf-8")
        assert body.startswith("BEGIN:VCALENDAR\r\n") and body.endswith("END:VCALENDAR\r\n")
        assert "DTSTART:20261218T120000Z" in body and "DTEND:20261218T140000Z" in body  # 19:00 in Vietnam
        assert "TRIGGER:-PT2H" in body
        assert all(len(line.encode("utf-8")) <= 75 for line in body.split("\r\n"))
        unfolded = body.replace("\r\n ", "")
        assert r"Mang nước\, giày sạch\; ai thiếu vợt báo nhé" in unfolded
        assert f"/?dk={sheet['token']}" in unfolded
        assert client.get("/api/public/signups/NOPE123456/calendar.ics").status_code == 404

    all_day = calendar_ics({"token": "ABC", "starts_at": "2026-12-20", "title": "Cầu CN", "venue": "", "group_name": "", "note": ""}, "https://x/?dk=ABC")
    assert "DTSTART;VALUE=DATE:20261220" in all_day and "DTEND;VALUE=DATE:20261221" in all_day and "VALARM" not in all_day



def test_sheet_end_time_goes_to_link_next_week_session_and_calendar():
    from api.routes_signups import calendar_ics

    with TestClient(app) as client:
        token, _ids = _group(client, name="CLB Giờ Kết Thúc")
        # An end time needs a start time, a real clock and a different hour.
        for body, status in (
            ({"time": "", "end_time": "21:00"}, 400),
            ({"end_time": "19:00"}, 400),
            ({"end_time": "25:00"}, 400),
            ({"end_time": "9pm"}, 422),
        ):
            res = client.post(
                "/api/signups",
                headers=_auth(token),
                json={"title": "Cầu", "date": "2026-12-18", "time": "19:00", **body},
            )
            assert res.status_code == status, (body, res.text)

        sheet = _sheet(client, token, end_time="21:30")
        assert sheet["end_time"] == "21:30"
        public = client.get(f"/api/public/signups/{sheet['token']}").json()
        assert public["starts_at"] == "2026-12-18 19:00" and public["end_time"] == "21:30"

        # The phone calendar ends at the end time (21:30 in Vietnam = 14:30 UTC).
        body = client.get(f"/api/public/signups/{sheet['token']}/calendar.ics").content.decode("utf-8")
        assert "DTSTART:20261218T120000Z" in body and "DTEND:20261218T143000Z" in body

        # Next week's copy keeps it, and so does the sheet it was copied from.
        nxt = client.post(f"/api/signups/{sheet['id']}/next", headers=_auth(token)).json()
        assert nxt["starts_at"] == "2026-12-25 19:00" and nxt["end_time"] == "21:30"
        listed = {s["id"]: s for s in client.get("/api/signups", headers=_auth(token)).json()}
        assert listed[sheet["id"]]["end_time"] == "21:30"

        # The evening made from the list has both times.
        client.post(f"/api/signups/{sheet['id']}/entries", headers=_auth(token), json={"name": "Hoàng"})
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token))
        assert made.status_code == 200, made.text
        session = made.json()["session"]["session"]
        assert session["start_time"] == "19:00" and session["end_time"] == "21:30"

        # A sheet made without an end time (as before 17/12/2026) still works: 2 hours, no end.
        plain = _sheet(client, token, date="2026-12-19")
        assert plain["end_time"] == ""
        client.post(f"/api/signups/{plain['id']}/entries", headers=_auth(token), json={"name": "Lan"})
        made = client.post(f"/api/signups/{plain['id']}/session", headers=_auth(token)).json()
        assert made["session"]["session"]["end_time"] == ""

    late = calendar_ics(
        {"token": "ABC", "starts_at": "2026-12-18 22:00", "end_time": "00:30", "title": "Cầu khuya", "venue": "", "group_name": "", "note": ""},
        "https://x/?dk=ABC",
    )
    assert "DTSTART:20261218T150000Z" in late and "DTEND:20261218T173000Z" in late  # past midnight


# ---------- Cọc giữ chỗ (deposit per place, PRO) ----------

SELLING_PRO = {"enabled": True, "price_month": 29000, "price_year": 249000, "deposit_pro_only": True}


def _make_pro(token, client):
    from datetime import timedelta

    from database import db_cursor
    from monetization import today_vn

    group_id = client.get("/api/group", headers=_auth(token)).json()["id"]
    with db_cursor() as cur:
        cur.execute(
            "UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?",
            ((today_vn() + timedelta(days=10)).isoformat(), group_id),
        )


def _deposit_group(client):
    token = client.post("/api/groups", json={"name": "CLB Cọc"}).json()["token"]
    hoang = client.post(
        "/api/members",
        headers=_auth(token),
        json={"name": "Hoàng", "bank_id": "VCB", "account_no": "0123456789", "account_name": "NGUYEN HOANG"},
    ).json()["id"]
    lan = client.post("/api/members", headers=_auth(token), json={"name": "Lan"}).json()["id"]
    return token, hoang, lan


def test_deposit_needs_pro_and_a_receiver_with_an_account(monkeypatch):
    import api.routes_signups as routes

    monkeypatch.setattr(routes, "pro_settings", lambda: dict(SELLING_PRO))
    with TestClient(app) as client:
        token, hoang, lan = _deposit_group(client)
        body = {"title": "Cầu tối thứ 6", "date": "2026-12-18", "time": "19:00", "slots": 4, "deposit": 50000, "deposit_member_id": hoang}
        free = client.post("/api/signups", headers=_auth(token), json=body)
        assert free.status_code == 402
        # A free group can still make a sheet without a deposit.
        assert client.post("/api/signups", headers=_auth(token), json={**body, "deposit": 0}).status_code == 201

        _make_pro(token, client)
        assert client.post("/api/signups", headers=_auth(token), json={**body, "deposit_member_id": lan}).status_code == 400
        assert client.post("/api/signups", headers=_auth(token), json={**body, "deposit_member_id": None}).status_code == 400
        other_token, other_hoang, _ = _deposit_group(client)
        assert client.post("/api/signups", headers=_auth(token), json={**body, "deposit_member_id": other_hoang}).status_code == 400
        sheet = client.post("/api/signups", headers=_auth(token), json=body)
        assert sheet.status_code == 201, sheet.text
        assert sheet.json()["deposit"] == 50000 and sheet.json()["deposit_member_id"] == hoang

        # With the PRO switch off in the owner's settings, everyone may ask a deposit.
        monkeypatch.setattr(routes, "pro_settings", lambda: {**SELLING_PRO, "deposit_pro_only": False})
        assert client.post("/api/signups", headers=_auth(other_token), json={**body, "deposit_member_id": other_hoang}).status_code == 201


def test_deposit_flow_from_link_to_session(monkeypatch):
    import api.routes_signups as routes

    monkeypatch.setattr(routes, "pro_settings", lambda: dict(SELLING_PRO))
    with TestClient(app) as client:
        token, hoang, lan = _deposit_group(client)
        _make_pro(token, client)
        sheet = client.post(
            "/api/signups",
            headers=_auth(token),
            # a date still ahead: a weekly sheet whose day has passed moves on to next week
            json={"title": "Cầu tối", "date": "2027-12-17", "time": "19:00", "slots": 3, "deposit": 50000, "deposit_member_id": hoang, "repeat_weekly": True},
        ).json()
        link = sheet["token"]
        public = client.get(f"/api/public/signups/{link}").json()
        assert public["deposit"] == 50000
        assert public["deposit_to"]["account_no"] == "0123456789" and public["deposit_to"]["name"] == "Hoàng"

        ids = {}
        for n in ("Hoàng", "Lan", "Tú"):
            ids[n] = client.post(f"/api/public/signups/{link}/entries", json={"name": n, "device_key": f"device-{n}-777"}).json()["entry_id"]
        for n in ("Lan", "Tú"):
            res = client.post(f"/api/signups/{sheet['id']}/entries/{ids[n]}/paid", headers=_auth(token), json={"paid": True})
            assert res.status_code == 200
        view = res.json()
        assert view["deposit_paid"] == 2
        assert [e["paid"] for e in client.get(f"/api/public/signups/{link}").json()["going"]] == [False, True, True]

        # A player who paid cannot cancel on their own phone: the organiser hands the deposit back.
        blocked = client.post(f"/api/public/signups/{link}/entries/{ids['Tú']}/cancel", json={"device_key": "device-Tú-777"})
        assert blocked.status_code == 409
        # Untick by mistake and tick again.
        assert client.post(f"/api/signups/{sheet['id']}/entries/{ids['Tú']}/paid", headers=_auth(token), json={"paid": False}).json()["deposit_paid"] == 1
        client.post(f"/api/signups/{sheet['id']}/entries/{ids['Tú']}/paid", headers=_auth(token), json={"paid": True})

        nxt = client.post(f"/api/signups/{sheet['id']}/next", headers=_auth(token)).json()
        assert nxt["deposit"] == 50000 and nxt["deposit_member_id"] == hoang

        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()
        assert made["deposits"] == {"count": 2, "total": 100000}
        session = made["session"]
        sid = session["session"]["id"]
        assert [(p["from_name"], p["to_name"], p["amount"]) for p in session["prepayments"]] == [("Lan", "Hoàng", 50000), ("Tú", "Hoàng", 50000)]

        # Court 300k paid by Hoàng: Lan and Tú each owe 100k, minus the 50k deposit.
        expense = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": hoang, "total_amount": 300000,
                  "participant_ids": [p["id"] for p in session["participants"]]},
        )
        assert expense.status_code == 201, expense.text
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert full["summary"]["total_spent"] == 300000
        owed = sorted((s["from_name"], s["to_name"], s["amount"]) for s in full["settlements"])
        assert owed == [("Lan", "Hoàng", 50000), ("Tú", "Hoàng", 50000)]
        rows = {m["name"]: m for m in full["summary"]["member_summaries"]}
        assert rows["Lan"]["prepaid_out"] == 50000 and rows["Hoàng"]["prepaid_in"] == 100000

        # The sheet is a session now: ticks go to the session instead.
        assert client.post(f"/api/signups/{sheet['id']}/entries/{ids['Lan']}/paid", headers=_auth(token), json={"paid": False}).status_code == 409

        # Remove a deposit recorded by mistake: Lan owes the full 100k again.
        lan_deposit = next(p["id"] for p in full["prepayments"] if p["from_name"] == "Lan")
        other_token, _, _ = _deposit_group(client)
        assert client.delete(f"/api/sessions/{sid}/prepayments/{lan_deposit}", headers=_auth(other_token)).status_code == 404
        after = client.delete(f"/api/sessions/{sid}/prepayments/{lan_deposit}", headers=_auth(token))
        assert after.status_code == 200
        owed = sorted((s["from_name"], s["to_name"], s["amount"]) for s in after.json()["settlements"])
        assert owed == [("Lan", "Hoàng", 100000), ("Tú", "Hoàng", 50000)]
        assert client.delete(f"/api/sessions/{sid}/prepayments/{lan_deposit}", headers=_auth(token)).status_code == 404


def test_fund_holder_collecting_deposits_counts_them_as_cash():
    from api.routes_fund import session_fund_plan

    full = {
        "summary": {
            "member_summaries": [
                # Hoàng (holder) paid the 300k court and collected Lan's 50k deposit.
                {"member_id": 1, "net": 200000 - 50000, "paid": 300000, "prepaid_in": 50000, "paid_by_name": ""},
                {"member_id": 2, "net": -100000 + 50000, "paid": 0, "prepaid_out": 50000, "paid_by_name": ""},
                {"member_id": 3, "net": -100000, "paid": 0, "paid_by_name": ""},
            ]
        }
    }
    changes, cash, balanced = session_fund_plan(full, 1)
    assert balanced
    # Holder: −share only; Lan: −100k share +50k deposit; Tú: −100k; cash: −300k court +50k deposit.
    assert changes == {1: -100000, 2: -50000, 3: -100000}
    assert cash == -250000
    assert sum(changes.values()) == cash


def test_deposit_switch_defaults_to_pro_only():
    from monetization import normalize_editable_config

    assert normalize_editable_config({"pro": {"enabled": True, "price_month": 29000}})["pro"]["deposit_pro_only"] is True
    assert normalize_editable_config({"pro": {"enabled": True, "deposit_pro_only": False}})["pro"]["deposit_pro_only"] is False


def test_giving_a_place_up_hands_it_on_and_says_if_it_was_late():
    from datetime import datetime, timedelta

    from api.routes_signups import GIVE_UP_NOTICE_HOURS, hours_before_start
    from monetization import VN_TZ

    now = datetime(2026, 12, 18, 12, 0, tzinfo=VN_TZ)
    assert hours_before_start("2026-12-18 19:00", now) == 7
    assert hours_before_start("2026-12-18 11:30", now) == -0.5
    assert hours_before_start("2026-12-18", now) is None

    with TestClient(app) as client:
        token, _ids = _group(client, name="CLB Nhường Chỗ")
        soon = datetime.now(VN_TZ) + timedelta(hours=2)
        later = datetime.now(VN_TZ) + timedelta(days=3)

        def sheet_at(when):
            return _sheet(client, token, slots=1, date=when.strftime("%Y-%m-%d"), time=when.strftime("%H:%M"))

        def join(link, name):
            body = {"name": name, "device_key": f"device-{name}-123"}
            return client.post(f"/api/public/signups/{link}/entries", json=body).json()["entry_id"]

        def give_up(link, entry, name):
            body = {"device_key": f"device-{name}-123"}
            res = client.post(f"/api/public/signups/{link}/entries/{entry}/cancel", json=body)
            assert res.status_code == 200, res.text
            return res.json()

        # Days ahead: given up early, the first waiting player takes the place.
        early = sheet_at(later)["token"]
        an = join(early, "An")
        join(early, "Bình")
        view = client.get(f"/api/public/signups/{early}").json()
        assert view["notice_hours"] == GIVE_UP_NOTICE_HOURS
        res = give_up(early, an, "An")
        assert res["gave_up"] == {"was_going": True, "late": False, "moved_up": ["Bình"]}
        assert [e["name"] for e in res["going"]] == ["Bình"]

        # Two hours before: still allowed, flagged as late; nobody waiting, nobody moves up.
        close = sheet_at(soon)["token"]
        chi = join(close, "Chi")
        res = give_up(close, chi, "Chi")
        assert res["gave_up"] == {"was_going": True, "late": False if GIVE_UP_NOTICE_HOURS <= 2 else True, "moved_up": []}
        assert res["going"] == []

        # Leaving the waiting list is not giving a place up.
        dung = join(early, "Dũng")
        res = give_up(early, dung, "Dũng")
        assert res["gave_up"] == {"was_going": False, "late": False, "moved_up": []}

        # A sheet with no time is never late.
        no_time = _sheet(client, token, slots=1, date=later.strftime("%Y-%m-%d"), time="")["token"]
        em = join(no_time, "Em")
        assert give_up(no_time, em, "Em")["gave_up"]["late"] is False


def test_group_vibe_is_shown_on_the_link_and_copied_to_next_week():
    with TestClient(app) as client:
        token, _ids = _group(client, name="CLB Không Khí")
        # a date still ahead: a weekly sheet whose day has passed moves on to next week by itself
        sheet = _sheet(client, token, date="2027-12-17", level="mid", tags=["rackets", "welcome", "bogus", "welcome"], repeat_weekly=True)
        assert sheet["level"] == "mid" and sheet["tags"] == ["welcome", "rackets"]
        public = client.get(f"/api/public/signups/{sheet['token']}").json()
        assert public["level"] == "mid" and public["tags"] == ["welcome", "rackets"]

        # Unknown levels are refused; tags are cleaned, not refused.
        bad = client.post("/api/signups", headers=_auth(token), json={"title": "X", "date": "2026-12-19", "level": "pro"})
        assert bad.status_code == 422

        # The organiser changes the vibe later; leaving a field out keeps it.
        changed = client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"tags": ["balanced"]}).json()
        assert changed["level"] == "mid" and changed["tags"] == ["balanced"]
        cleared = client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"level": "", "tags": []}).json()
        assert cleared["level"] == "" and cleared["tags"] == []
        client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"level": "new", "tags": ["welcome"]})

        # Next week's copy keeps it.
        nxt = client.post(f"/api/signups/{sheet['id']}/next", headers=_auth(token)).json()
        assert nxt["level"] == "new" and nxt["tags"] == ["welcome"]

        # A sheet made without a vibe says nothing.
        plain = _sheet(client, token)
        assert plain["level"] == "" and plain["tags"] == []
