"""Trang trả tiền /?tra=<token>: GET /api/public/pay/{token}, "Mình đã chuyển" reports."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-pay-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from api.routes_pay_link import transfer_note
from database import init_db
from main import app

DEV_A = "a" * 24
DEV_B = "b" * 24


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _evening(client, name="CLB Trả Tiền"):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {}
    for n in ("Lan", "Minh", "Hà", "Tuấn"):
        body = {"name": n}
        if n == "Lan":
            body.update({"bank_id": "VCB", "account_no": "0011001234567", "account_name": "NGUYEN THI LAN"})
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    people = list(ids.values())
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": "Cầu tối T5", "played_at": "2026-12-10", "participant_ids": people}
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Lan"], "total_amount": 400_000, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    return token, ids, sid, link


def test_short_transfer_note():
    assert transfer_note("2026-12-13", "Thảo") == "CL 1312 Thao"


def test_pay_page_shows_only_counts_and_your_own_transfer():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client)
        # The same link comes back on the next call.
        assert client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"] == link
        page = client.get(f"/api/public/pay/{link}").json()
        assert page["group_name"] == "CLB Trả Tiền" and page["session"]["title"] == "Cầu tối T5"
        assert (page["people"], page["done"], page["per_person"]) == (4, 1, 100_000)  # Lan owes nothing
        assert [n["name"] for n in page["names"]] == sorted(n["name"] for n in page["names"])
        assert page["me"] is None
        text = str(page)
        assert "0011001234567" not in text  # no account until you pick your own name
        assert "amount" not in text

        mine = client.get(f"/api/public/pay/{link}?me={ids['Minh']}").json()["me"]
        assert mine["name"] == "Minh" and mine["consumed"] == 100_000
        assert len(mine["pays"]) == 1
        pay = mine["pays"][0]
        assert (pay["to_name"], pay["amount"], pay["account_no"]) == ("Lan", 100_000, "0011001234567")
        assert pay["note"] == "CL 1012 Minh" and pay["claim"] is None
        lan = client.get(f"/api/public/pay/{link}?me={ids['Lan']}").json()["me"]
        assert lan["pays"] == [] and (lan["receive_count"], lan["receive_open"]) == (3, 300_000)

        assert client.get("/api/public/pay/NOTALINK00").status_code == 404
        assert client.get("/api/public/pay/short").status_code == 404


def test_report_waits_for_the_group_then_marks_paid():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client)
        claim = {"from_member_id": ids["Minh"], "to_member_id": ids["Lan"], "device_key": DEV_A}
        res = client.post(f"/api/public/pay/{link}/claims", json=claim)
        assert res.status_code == 201, res.text
        pay = res.json()["me"]["pays"][0]
        assert pay["claim"]["mine"] is True and pay["is_paid"] is False  # a report never pays by itself

        # Another phone sees the report but cannot take it back.
        other = client.get(f"/api/public/pay/{link}?me={ids['Minh']}", headers={"X-Device-Key": DEV_B}).json()
        cid = other["me"]["pays"][0]["claim"]["id"]
        assert other["me"]["pays"][0]["claim"]["mine"] is False
        assert client.post(f"/api/public/pay/{link}/claims/{cid}/cancel", json={"device_key": DEV_B}).status_code == 404

        client.post(f"/api/public/pay/{link}/claims", json=claim)
        assert client.post(f"/api/public/pay/{link}/claims", json=claim).status_code == 409  # 2 waiting at most

        # The app shows it on the transfer; a group device confirms.
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        st = next(s for s in full["settlements"] if s["from_member_id"] == ids["Minh"])
        assert st["claim"]["id"] == cid
        other_group = client.post("/api/groups", json={"name": "Nhóm lạ"}).json()["token"]
        assert client.post(f"/api/settlement-claims/{cid}/confirm", headers=_auth(other_group)).status_code == 404
        done = client.post(f"/api/settlement-claims/{cid}/confirm", headers=_auth(token))
        assert done.status_code == 200, done.text
        st = next(s for s in done.json()["settlements"] if s["from_member_id"] == ids["Minh"])
        assert st["is_paid"] and st["paid_at"].endswith("Z") and st["claim"] is None
        assert client.get(f"/api/public/pay/{link}").json()["done"] == 2
        assert client.post(f"/api/public/pay/{link}/claims", json=claim).status_code == 409  # already paid


def test_dismiss_and_cancel():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client)
        claim = {"from_member_id": ids["Hà"], "to_member_id": ids["Lan"], "device_key": DEV_A}
        first = client.post(f"/api/public/pay/{link}/claims", json=claim).json()["me"]["pays"][0]["claim"]["id"]
        res = client.post(f"/api/public/pay/{link}/claims/{first}/cancel?me={ids['Hà']}", json={"device_key": DEV_A})
        assert res.status_code == 200 and res.json()["me"]["pays"][0]["claim"] is None
        second = client.post(f"/api/public/pay/{link}/claims", json=claim).json()["me"]["pays"][0]["claim"]["id"]
        out = client.post(f"/api/settlement-claims/{second}/dismiss", headers=_auth(token)).json()
        st = next(s for s in out["settlements"] if s["from_member_id"] == ids["Hà"])
        assert not st["is_paid"] and st["claim"] is None


def test_ref_source_is_kept_for_the_stats():
    with TestClient(app) as client:
        _token, _ids, _sid, link = _evening(client)
        ref = client.get(f"/api/public/pay/{link}").json()["ref_code"]
        assert ref
        res = client.post("/api/groups", json={"name": "Nhóm mới từ trang trả tiền", "ref": ref, "ref_src": "pay"})
        assert res.status_code == 201
        from database import db_cursor

        with db_cursor() as cur:
            cur.execute("SELECT ref_source, referred_by FROM groups WHERE name = ?", ("Nhóm mới từ trang trả tiền",))
            row = cur.fetchone()
        assert row["ref_source"] == "pay" and row["referred_by"]
