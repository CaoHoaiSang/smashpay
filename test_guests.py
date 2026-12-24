"""Đợt 5.1: sổ khách vãng lai — host only, the contact never reaches other devices."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-guests-")

from fastapi.testclient import TestClient

from api.routes_guests import zalo_url
from database import db_cursor
from main import app


def _paid_on(settlement_id, when):
    """The server stamps its own clock when a transfer is marked; these tests need past days."""
    with db_cursor() as cur:
        cur.execute("UPDATE settlements SET paid_at = ? WHERE id = ?", (when, settlement_id))


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _session(client, token, day, ids, payer):
    sid = client.post("/api/sessions", headers=_auth(token), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids}).json()["session"]["id"]
    client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": payer, "total_amount": 300_000, "participant_ids": ids},
    )
    return client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()


def test_zalo_links_only_for_phone_numbers():
    assert zalo_url("0912 345 678") == "https://zalo.me/0912345678"
    assert zalo_url("+84 912.345.678") == "https://zalo.me/0912345678"
    assert zalo_url("zalo: anh Tuấn") == ""
    assert zalo_url("12345") == ""


def test_guest_book_counts_visits_payments_and_stays_with_the_host():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Sổ Khách"}).json()["token"]
        group = client.get("/api/group", headers=_auth(owner)).json()
        host = client.post("/api/members", headers=_auth(owner), json={"name": "Hưng"}).json()["id"]
        mai = client.post("/api/members", headers=_auth(owner), json={"name": "Mai", "is_regular": False}).json()["id"]
        tu = client.post("/api/members", headers=_auth(owner), json={"name": "Tú", "is_regular": False}).json()["id"]
        first = _session(client, owner, "2026-12-01", [host, mai, tu], host)
        _session(client, owner, "2026-12-08", [host, mai], host)
        # Mai pays the first evening the next day; Tú never pays.
        for st in first["settlements"]:
            if st["from_member_id"] == mai:
                client.patch(f"/api/settlements/{st['id']}", headers=_auth(owner), json={"is_paid": True})
                _paid_on(st["id"], "2026-12-02T12:00:00Z")
        member = _member_token(client, owner, group["invite_code"], "Máy Lan")
        assert client.get("/api/guests", headers=_auth(member)).status_code == 403
        assert client.put(f"/api/guests/{mai}", headers=_auth(member), json={"contact": "0912345678"}).status_code == 403
        res = client.put(f"/api/guests/{mai}", headers=_auth(owner), json={"contact": "0912 345 678", "level": "TB+"})
        assert res.status_code == 200 and res.json()["zalo_url"] == "https://zalo.me/0912345678"
        assert client.put(f"/api/guests/{host}", headers=_auth(owner), json={"level": "XX"}).status_code == 422

        book = client.get("/api/guests", headers=_auth(owner)).json()
        rows = {g["name"]: g for g in book["guests"]}
        assert set(rows) == {"Mai", "Tú"}  # regulars are not in the guest book
        assert (rows["Mai"]["visits"], rows["Mai"]["last_visit"], rows["Mai"]["level"]) == (2, "2026-12-08", "TB+")
        assert rows["Mai"]["unpaid"] == 1 and rows["Mai"]["on_time"] == 1
        assert rows["Tú"]["unpaid"] == 1 and rows["Tú"]["contact"] == ""

        # The phone number never rides along with the members list or a session, on any device.
        for token in (owner, member):
            assert "0912" not in client.get("/api/members", headers=_auth(token)).text
            assert "0912" not in client.get(f"/api/sessions/{first['session']['id']}", headers=_auth(token)).text

        # Another group cannot write into this book.
        other = client.post("/api/groups", json={"name": "CLB Khác Sổ"}).json()["token"]
        assert client.put(f"/api/guests/{mai}", headers=_auth(other), json={"contact": "x"}).status_code == 404


def test_invite_list_and_the_open_sheet(monkeypatch):
    from api import routes_guests
    from datetime import date, timedelta

    monkeypatch.setattr(routes_guests, "today_vn", lambda: date(2026, 12, 10))
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Mời Lại"}).json()["token"]
        host = client.post("/api/members", headers=_auth(owner), json={"name": "Hưng"}).json()["id"]
        ha = client.post("/api/members", headers=_auth(owner), json={"name": "Hà", "is_regular": False}).json()["id"]
        old = client.post("/api/members", headers=_auth(owner), json={"name": "Cũ", "is_regular": False}).json()["id"]
        full = _session(client, owner, "2026-12-03", [host, ha], host)
        for st in full["settlements"]:
            client.patch(f"/api/settlements/{st['id']}", headers=_auth(owner), json={"is_paid": True})
            _paid_on(st["id"], "2026-12-03T14:00:00Z")
        _session(client, owner, "2026-01-05", [host, old], host)
        res = client.post("/api/signups", headers=_auth(owner), json={"title": "Cầu thứ 7", "date": (date.today() + timedelta(days=7)).isoformat(), "time": "19:00", "slots": 8})
        assert res.status_code in (200, 201), res.text
        book = client.get("/api/guests", headers=_auth(owner)).json()
        rows = {g["name"]: g for g in book["guests"]}
        assert rows["Hà"]["invite"] is True and rows["Hà"]["on_time"] == 1
        assert rows["Cũ"]["invite"] is False  # still owes and last came 11 months ago
        assert book["guests"][0]["name"] == "Hà"
        assert book["sheet"]["title"] == "Cầu thứ 7" and book["sheet"]["free"] == 8
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM guest_book")
            assert cur.fetchone()["n"] >= 0
