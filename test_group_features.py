"""Nhóm dùng những gì: ten switches, guessed until the group saves them."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-features-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

STORED_OFF = ("guest_fee", "fund", "passes", "deposit", "autopay", "tournaments")
RATES = {"normal": 120000, "peak": 150000, "peak_from": "17:00", "peak_to": "21:00"}


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name="CLB Công Tắc"):
    created = client.post("/api/groups", json={"name": name})
    assert created.status_code == 201, created.text
    token = created.json()["token"]
    member = client.post("/api/members", headers=_auth(token), json={"name": "Lan"}).json()["id"]
    return token, member, created.json()["group"]["id"]


def _member_token(client, owner_token, invite_code):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": "Máy Thành"}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    assert client.post(f"/api/group/requests/{pending[0]['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _features(client, token):
    res = client.get("/api/group/features", headers=_auth(token))
    assert res.status_code == 200, res.text
    return res.json()


def test_a_fresh_group_guesses_ranking_and_buying_shuttles():
    with TestClient(app) as client:
        token, _member, _gid = _group(client)
        body = _features(client, token)
        assert body["saved"] is False and body["can_edit"] is True
        assert body["features"]["ranking"] is True
        assert body["features"]["buy"] is True
        assert body["features"]["stock"] is False
        assert body["features"]["parking"] is False
        for key in STORED_OFF:
            assert body["features"][key] is False
        assert client.get("/api/group", headers=_auth(token)).json()["features"] == body["features"]


def test_guesses_follow_data_the_group_already_has():
    with TestClient(app) as client:
        token, member, gid = _group(client, "CLB Đã Dùng")
        assert client.post(
            "/api/fund/entries", headers=_auth(token), json={"member_id": member, "amount": 50000},
        ).status_code == 201
        fund = _features(client, token)
        assert fund["saved"] is False and fund["features"]["fund"] is True
        assert fund["features"]["stock"] is False and fund["features"]["buy"] is True

        bought = client.post(
            "/api/shuttles/batches",
            headers=_auth(token),
            json={"tubes": 1, "price_per_tube": 240000, "payer_id": member},
        )
        assert bought.status_code == 201, bought.text
        stocked = _features(client, token)
        assert stocked["features"]["stock"] is True and stocked["features"]["buy"] is False
        assert stocked["features"]["fund"] is True
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["saved"] is False

        session = client.post("/api/sessions", headers=_auth(token), json={
            "title": "Có khách", "played_at": "2026-12-18", "participant_ids": [member], "guest_fee": 30000,
        })
        assert session.status_code == 201, session.text
        assert _features(client, token)["features"]["guest_fee"] is True

        # The other stored switches, still never saved, follow rows rather than staying off.
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO signups (group_id, token, title, starts_at, deposit) VALUES (?, 'CKTOKDEP01', 'Tối', '2026-12-20 19:00', 20000)",
                (gid,),
            )
            cur.execute(
                "INSERT INTO session_passes (group_id, member_id, to_member_id, starts_on) VALUES (?, ?, ?, '2026-12-01')",
                (gid, member, member),
            )
            cur.execute(
                "INSERT INTO bank_hooks (group_id, member_id, hook_token, api_key, created_at) VALUES (?, ?, 'hook-ck-1', 'key', '2026-12-01')",
                (gid, member),
            )
            cur.execute("INSERT INTO tournaments (group_id, title) VALUES (?, 'Giải nội bộ')", (gid,))
            cur.execute(
                "INSERT INTO open_tours (group_id, token, title, starts_on) VALUES (?, 'ot-ck-1', 'Giải mở', '2026-12-20')",
                (gid,),
            )
        followed = _features(client, token)["features"]
        assert followed["deposit"] is True
        assert followed["passes"] is True
        assert followed["autopay"] is True
        assert followed["tournaments"] is True
        assert _features(client, token)["saved"] is False


def test_saving_merges_and_a_member_cannot_save():
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Lưu"}).json()
        token = created["token"]
        invite = created["group"]["invite_code"]
        first = client.put("/api/group/features", headers=_auth(token), json={"features": {"ranking": False}})
        assert first.status_code == 200, first.text
        assert first.json()["saved"] is True
        assert first.json()["features"]["ranking"] is False
        assert first.json()["features"]["buy"] is True  # the guess is kept for keys this save did not send
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["saved"] is True

        second = client.put("/api/group/features", headers=_auth(token), json={"features": {"guest_fee": True}})
        assert second.status_code == 200, second.text
        assert second.json()["features"]["ranking"] is False
        assert second.json()["features"]["guest_fee"] is True
        assert second.json()["features"]["buy"] is True

        member = _member_token(client, token, invite)
        denied = client.put("/api/group/features", headers=_auth(member), json={"features": {"ranking": True}})
        assert denied.status_code == 403
        assert _features(client, member)["can_edit"] is False
        unknown = client.put("/api/group/features", headers=_auth(token), json={"features": {"nope": True}})
        assert unknown.status_code == 400


def test_stock_and_buy_write_the_price_book_and_groups_stay_apart():
    with TestClient(app) as client:
        token, member, _gid = _group(client, "CLB Cầu")
        other, _om, _og = _group(client, "CLB Khác")
        saved = client.put("/api/group/price-book", headers=_auth(token), json={
            "rates": RATES,
            "book": {
                "courts": 2, "shuttle_mode": "buy", "shuttle_price": 25000, "shuttle_count": 6,
                "parking": 8000, "parking_mode": "court",
            },
            "items": [{"name": "Nước suối", "amount": 10000, "kind": "drink"}],
        })
        assert saved.status_code == 200, saved.text
        rates_before = saved.json()["rates"]
        items_before = saved.json()["items"]

        both = client.put(
            "/api/group/features", headers=_auth(token), json={"features": {"stock": True, "buy": True}},
        )
        assert both.status_code == 200, both.text
        assert both.json()["features"]["stock"] is True and both.json()["features"]["buy"] is True
        book = client.get("/api/group/price-book", headers=_auth(token)).json()
        assert book["book"]["shuttle_mode"] == "both"
        assert book["book"]["parking_mode"] == "court"  # parking was already on; the mode stays
        assert book["rates"] == rates_before
        assert book["items"] == items_before

        off = client.put(
            "/api/group/features", headers=_auth(token), json={"features": {"stock": False, "buy": False}},
        )
        assert off.json()["features"]["stock"] is False and off.json()["features"]["buy"] is False
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["book"]["shuttle_mode"] == "included"

        # The other group never saved a book and has no tubes: still buying, switches not saved.
        fresh = _features(client, other)
        assert fresh["saved"] is False
        assert fresh["features"]["buy"] is True and fresh["features"]["stock"] is False
        assert fresh["features"]["ranking"] is True
        assert client.get("/api/group", headers=_auth(other)).json()["features"]["buy"] is True
        assert member


def test_parking_follows_parking_mode_and_both_is_a_real_shuttle_mode():
    with TestClient(app) as client:
        token, member, _gid = _group(client, "CLB Gửi Xe")
        turned_on = client.put("/api/group/features", headers=_auth(token), json={"features": {"parking": True}})
        assert turned_on.status_code == 200, turned_on.text
        assert turned_on.json()["features"]["parking"] is True
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["book"]["parking_mode"] == "court"

        turned_off = client.put("/api/group/features", headers=_auth(token), json={"features": {"parking": False}})
        assert turned_off.json()["features"]["parking"] is False
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["book"]["parking_mode"] == "self"

        direct = client.put("/api/group/price-book", headers=_auth(token), json={
            "rates": RATES,
            "book": {"shuttle_mode": "both", "shuttle_price": 20000, "shuttle_count": 4, "parking_mode": "payer"},
        })
        assert direct.status_code == 200, direct.text
        assert direct.json()["book"]["shuttle_mode"] == "both"
        assert _features(client, token)["features"]["stock"] is True
        assert _features(client, token)["features"]["buy"] is True
        assert _features(client, token)["features"]["parking"] is True

        session = client.post("/api/sessions", headers=_auth(token), json={
            "title": "Tối", "played_at": "2026-12-18", "participant_ids": [member],
        })
        assert session.status_code == 201, session.text
        session_id = session.json()["session"]["id"]
        plan = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(token),
            json={"plan": {"shuttle_mode": "both"}},
        )
        assert plan.status_code == 200, plan.text
        assert plan.json()["session"]["price_plan"]["shuttle_mode"] == "both"
