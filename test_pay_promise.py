"""Hẹn ngày chuyển on the public pay page (/?tra=) and in the app (12/2026)."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-pay-promise-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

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


def _evening(client, name):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    lan = client.post(
        "/api/members",
        headers=_auth(token),
        json={"name": "Lan", "bank_id": "VCB", "account_no": "0011001234567", "account_name": "NGUYEN THI LAN"},
    ).json()["id"]
    minh = client.post("/api/members", headers=_auth(token), json={"name": "Minh"}).json()["id"]
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Cầu tối", "played_at": (today_vn() - timedelta(days=1)).isoformat(), "participant_ids": [lan, minh]},
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": lan,
              "total_amount": 200_000, "participant_ids": [lan, minh]},
    )
    assert res.status_code == 201, res.text
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    return token, sid, link, lan, minh


def _promise(client, link, frm, to, due, device=DEV_A):
    return client.post(
        f"/api/public/pay/{link}/promise",
        json={"from_member_id": frm, "to_member_id": to, "due_on": due, "device_key": device},
    )


def test_debtor_picks_a_day_receiver_sees_it_in_the_app():
    with TestClient(app) as client:
        token, sid, link, lan, minh = _evening(client, "CLB Hẹn Ngày")
        page = client.get(f"/api/public/pay/{link}?me={minh}", headers={"X-Device-Key": DEV_A}).json()
        options = page["promise_options"]
        assert options[0]["key"] == "tonight" and options[0]["due_on"] == today_vn().isoformat()
        assert page["me"]["pays"][0]["promise"] is None

        friday = next(o for o in options if o["key"] == "friday")
        res = _promise(client, link, minh, lan, friday["due_on"])
        assert res.status_code == 200, res.text
        pr = res.json()["me"]["pays"][0]["promise"]
        assert pr["due_on"] == friday["due_on"] and pr["mine"] is True and pr["late"] is False

        # Another phone sees the day but cannot change it.
        other = client.get(f"/api/public/pay/{link}?me={minh}", headers={"X-Device-Key": DEV_B}).json()
        assert other["me"]["pays"][0]["promise"]["mine"] is False
        assert _promise(client, link, minh, lan, options[0]["due_on"], device=DEV_B).status_code == 409

        # The page for someone else never shows it.
        assert client.get(f"/api/public/pay/{link}?me={lan}").json()["me"]["pays"] == []

        # In the app: on the transfer and in Công nợ.
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert st["promise"]["due_on"] == friday["due_on"]
        debts = client.get("/api/debts", headers=_auth(token)).json()["pairs"]
        assert debts[0]["promise"]["due_on"] == friday["due_on"]
        assert debts[0]["items"][0]["promise"]["due_on"] == friday["due_on"]

        # Same phone moves it, then drops it.
        assert _promise(client, link, minh, lan, options[0]["due_on"]).json()["me"]["pays"][0]["promise"]["today"] is True
        assert client.post(
            f"/api/public/pay/{link}/promise/cancel",
            json={"from_member_id": minh, "to_member_id": lan, "device_key": DEV_B},
        ).status_code == 404
        dropped = client.post(
            f"/api/public/pay/{link}/promise/cancel",
            json={"from_member_id": minh, "to_member_id": lan, "device_key": DEV_A},
        )
        assert dropped.status_code == 200 and dropped.json()["me"]["pays"][0]["promise"] is None
        assert client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]["promise"] is None


def test_bad_days_and_paid_transfers_are_refused():
    with TestClient(app) as client:
        token, sid, link, lan, minh = _evening(client, "CLB Hẹn Sai")
        today = today_vn()
        assert _promise(client, link, minh, lan, (today - timedelta(days=1)).isoformat()).status_code == 400
        assert _promise(client, link, minh, lan, (today + timedelta(days=46)).isoformat()).status_code == 400
        assert _promise(client, link, minh, lan, "16/12/2026").status_code == 422
        assert _promise(client, link, lan, minh, today.isoformat()).status_code == 404  # no such transfer

        assert _promise(client, link, minh, lan, (today + timedelta(days=45)).isoformat()).status_code == 200
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert client.patch(f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        # Paid: the promise no longer shows anywhere and cannot be set again.
        assert client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]["promise"] is None
        assert client.get(f"/api/public/pay/{link}?me={minh}").json()["me"]["pays"][0]["promise"] is None
        assert _promise(client, link, minh, lan, today.isoformat()).status_code == 409


def test_a_passed_day_is_marked_late_not_removed():
    with TestClient(app) as client:
        token, sid, link, lan, minh = _evening(client, "CLB Quá Hẹn")
        assert _promise(client, link, minh, lan, today_vn().isoformat()).status_code == 200
        with db_cursor() as cur:
            cur.execute(
                "UPDATE pay_promises SET due_on = ? WHERE session_id = ?",
                ((today_vn() - timedelta(days=2)).isoformat(), sid),
            )
        st = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"][0]
        assert st["promise"]["late"] is True
