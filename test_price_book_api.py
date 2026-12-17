"""Bảng giá của nhóm and one session's own prices (HTTP)."""

import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-price-book-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _group(client, name="CLB Bảng Giá"):
    created = client.post("/api/groups", json={"name": name})
    assert created.status_code in (200, 201), created.text
    token = created.json()["token"]
    member_id = client.post("/api/members", headers=_auth(token), json={"name": "Lan"}).json()["id"]
    return token, member_id


RATES = {"normal": 120000, "peak": 150000, "peak_from": "17:00", "peak_to": "21:00"}
BOOK = {
    "courts": 2,
    "shuttle_mode": "buy",
    "shuttle_price": 25000,
    "shuttle_count": 6,
    "parking": 5000,
    "parking_mode": "court",
}
ITEMS = [
    {"name": "Nước suối", "amount": 10000, "kind": "drink"},
    {"name": "Sting", "amount": 15000, "kind": "drink"},
]
SAVED_RATES = {**RATES, "weekend_peak": False}


def _item_rows(items):
    return [(item["name"], item["amount"], item["kind"]) for item in items]


def test_new_group_guesses_buy_until_the_stock_has_tubes():
    with TestClient(app) as client:
        token, payer = _group(client)
        fresh = client.get("/api/group/price-book", headers=_auth(token))
        assert fresh.status_code == 200, fresh.text
        body = fresh.json()
        assert body["saved"] is False
        assert body["book"]["shuttle_mode"] == "buy"
        assert body["can_edit"] is True

        bought = client.post(
            "/api/shuttles/batches",
            headers=_auth(token),
            json={"tubes": 1, "price_per_tube": 240000, "payer_id": payer},
        )
        assert bought.status_code == 201, bought.text
        stocked = client.get("/api/group/price-book", headers=_auth(token)).json()
        assert stocked["saved"] is False
        assert stocked["book"]["shuttle_mode"] == "stock"
        assert stocked["can_edit"] is True


def test_host_saves_rates_book_and_drinks_and_a_later_save_keeps_the_drinks():
    with TestClient(app) as client:
        token, _payer = _group(client)
        saved = client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": RATES, "book": BOOK, "items": ITEMS},
        )
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["saved"] is True
        assert body["can_edit"] is True
        assert body["book"] == BOOK
        assert body["rates"] == SAVED_RATES
        assert _item_rows(body["items"]) == [("Nước suối", 10000, "drink"), ("Sting", 15000, "drink")]

        again = client.get("/api/group/price-book", headers=_auth(token)).json()
        assert again["saved"] is True
        assert again["book"] == BOOK
        assert again["rates"] == SAVED_RATES
        assert _item_rows(again["items"]) == _item_rows(body["items"])

        rates = client.get("/api/group/court-rates", headers=_auth(token)).json()
        assert rates["rates"] == SAVED_RATES
        presets = client.get("/api/item-presets", headers=_auth(token)).json()
        assert _item_rows(presets["items"]) == [("Nước suối", 10000, "drink"), ("Sting", 15000, "drink")]

        second = client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": RATES, "book": BOOK},
        )
        assert second.status_code == 200, second.text
        assert _item_rows(second.json()["items"]) == [("Nước suối", 10000, "drink"), ("Sting", 15000, "drink")]
        assert _item_rows(client.get("/api/item-presets", headers=_auth(token)).json()["items"]) == [
            ("Nước suối", 10000, "drink"),
            ("Sting", 15000, "drink"),
        ]


def test_a_rejected_save_changes_nothing():
    with TestClient(app) as client:
        token, _payer = _group(client)
        assert client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": RATES, "book": BOOK, "items": ITEMS},
        ).status_code == 200
        before = client.get("/api/group/price-book", headers=_auth(token)).json()

        peak = client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": {"normal": 100000, "peak": 180000}, "book": {"courts": 4, "shuttle_price": 10000}},
        )
        assert peak.status_code == 400, peak.text

        courts = client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": RATES, "book": {"courts": 0}},
        )
        assert courts.status_code == 400, courts.text

        after = client.get("/api/group/price-book", headers=_auth(token)).json()
        assert after["book"] == before["book"]
        assert after["rates"] == before["rates"]
        assert after["items"] == before["items"]
        assert after["saved"] is True
        assert client.get("/api/group/court-rates", headers=_auth(token)).json()["rates"] == SAVED_RATES


def test_a_member_can_read_the_book_but_cannot_change_it():
    with TestClient(app) as client:
        token, _payer = _group(client)
        assert client.put(
            "/api/group/price-book",
            headers=_auth(token),
            json={"rates": RATES, "book": BOOK, "items": ITEMS},
        ).status_code == 200
        invite = client.get("/api/group", headers=_auth(token)).json()["invite_code"]
        member = _member_token(client, token, invite, "Bạn chơi")

        seen = client.get("/api/group/price-book", headers=_auth(member))
        assert seen.status_code == 200, seen.text
        body = seen.json()
        assert body["can_edit"] is False
        assert body["saved"] is True
        assert body["book"] == BOOK

        denied = client.put(
            "/api/group/price-book",
            headers=_auth(member),
            json={"rates": {"normal": 90000}, "book": {"courts": 9}},
        )
        assert denied.status_code == 403
        assert client.get("/api/group/price-book", headers=_auth(token)).json()["book"] == BOOK


def test_groups_do_not_share_a_price_book():
    with TestClient(app) as client:
        token_a, _payer = _group(client, "CLB A")
        token_b, _other = _group(client, "CLB B")
        assert client.put(
            "/api/group/price-book",
            headers=_auth(token_a),
            json={"rates": RATES, "book": BOOK, "items": ITEMS},
        ).status_code == 200

        other = client.get("/api/group/price-book", headers=_auth(token_b)).json()
        assert other["saved"] is False
        assert other["book"]["shuttle_mode"] == "buy"
        assert other["book"] != BOOK
        assert other["rates"] != SAVED_RATES
        assert other["items"] == []

        own = {**BOOK, "courts": 4, "shuttle_price": 18000, "shuttle_mode": "included"}
        assert client.put(
            "/api/group/price-book",
            headers=_auth(token_b),
            json={"rates": {"normal": 80000}, "book": own},
        ).status_code == 200

        group_a = client.get("/api/group/price-book", headers=_auth(token_a)).json()
        group_b = client.get("/api/group/price-book", headers=_auth(token_b)).json()
        assert group_a["book"] == BOOK
        assert group_a["rates"] == SAVED_RATES
        assert _item_rows(group_a["items"]) == [("Nước suối", 10000, "drink"), ("Sting", 15000, "drink")]
        assert group_b["book"]["courts"] == 4
        assert group_b["book"]["shuttle_price"] == 18000
        assert group_b["book"]["shuttle_mode"] == "included"
        assert group_b["rates"]["normal"] == 80000
        assert group_b["items"] == []


def _session_row(payload):
    """The session row inside a session payload (GET / POST return that payload)."""
    if isinstance(payload, dict) and "price_plan" in payload:
        return payload
    inner = payload.get("session") if isinstance(payload, dict) else None
    if isinstance(inner, dict) and "price_plan" in inner:
        return inner
    if isinstance(inner, dict):
        return _session_row(inner)
    raise AssertionError(payload)


def test_a_session_keeps_its_own_cleaned_prices():
    with TestClient(app) as client:
        token, member_id = _group(client)
        other, _payer = _group(client, "CLB Khác")
        created = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={
                "title": "Tối thứ 6",
                "played_at": "2026-12-18",
                "participant_ids": [member_id],
                "price_plan": {"court_price": 140000, "courts": 3, "bogus": 1, "shuttle_mode": "nope"},
            },
        )
        assert created.status_code == 201, created.text
        session_id = _session_row(created.json())["id"]
        assert _session_row(created.json())["price_plan"] == {"court_price": 140000, "courts": 3}

        loaded = client.get(f"/api/sessions/{session_id}", headers=_auth(token))
        assert loaded.status_code == 200, loaded.text
        assert _session_row(loaded.json())["price_plan"] == {"court_price": 140000, "courts": 3}

        updated = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(token),
            json={"plan": {"court_price": 150000}, "parking_fee": 3000},
        )
        assert updated.status_code == 200, updated.text
        row = _session_row(updated.json())
        # Same shape as the other session endpoints: {"session": {...}, "expenses": …}.
        assert updated.json()["session"]["price_plan"] == {"court_price": 150000}
        assert row["price_plan"] == {"court_price": 150000}
        assert row["parking_fee"] == 3000
        assert _session_row(client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json())["parking_fee"] == 3000

        cleared = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(token),
            json={"plan": {}},
        )
        assert cleared.status_code == 200, cleared.text
        assert _session_row(cleared.json())["price_plan"] == {}
        assert _session_row(client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json())["price_plan"] == {}

        stale = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(token),
            json={"plan": {"courts": 4}, "base_updated_at": "2000-01-01 00:00:00"},
        )
        assert stale.status_code == 409, stale.text
        assert _session_row(client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json())["price_plan"] == {}

        foreign = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(other),
            json={"plan": {"court_price": 10000}},
        )
        assert foreign.status_code == 404

        with db_cursor() as cur:
            cur.execute(
                "UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?",
                ("2026-01-01", "2026-01-01", session_id),
            )
        locked = client.put(
            f"/api/sessions/{session_id}/price-plan",
            headers=_auth(token),
            json={"plan": {"courts": 5}, "parking_fee": 1000},
        )
        assert locked.status_code == 423, locked.text
        still = _session_row(client.get(f"/api/sessions/{session_id}", headers=_auth(token)).json())
        assert still["price_plan"] == {}
        assert still["parking_fee"] == 3000
