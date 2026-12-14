"""Đợt 4.1–4.2: a per-sheet deadline to give a place up, "Mình vẫn đi" confirmations,
waiting players moving up in order, and the owner-only reliability book."""

import json
import os
import tempfile
from datetime import datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-reliability-")

import pytest
from fastapi.testclient import TestClient

import api.routes_signups as routes
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import VN_TZ


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    # Deposits are free for everyone here (the PRO gate has its own tests).
    monkeypatch.setattr(routes, "pro_settings", lambda: {"enabled": False})
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name="CLB Tin cậy"):
    res = client.post("/api/groups", json={"name": name}).json()
    token = res["token"]
    host = client.post(
        "/api/members", headers=_auth(token), json={"name": "Host", "bank_id": "VCB", "account_no": "0123456789"}
    ).json()["id"]
    return token, res["group"], host


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _sheet(client, token, hours_ahead, **extra):
    start = datetime.now(VN_TZ) + timedelta(hours=hours_ahead)
    body = {"title": "Cầu tối", "date": start.strftime("%Y-%m-%d"), "time": start.strftime("%H:%M"), "slots": 2, **extra}
    res = client.post("/api/signups", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _join(client, sheet, name, device):
    res = client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": name, "device_key": device})
    assert res.status_code == 201, res.text
    return res.json()["entry_id"]


def _cancel(client, sheet, entry_id, device):
    res = client.post(f"/api/public/signups/{sheet['token']}/entries/{entry_id}/cancel", json={"device_key": device})
    assert res.status_code == 200, res.text
    return res.json()


def _marks(sheet_id):
    with db_cursor() as cur:
        cur.execute("SELECT name, kind FROM reliability_marks WHERE signup_id = ? ORDER BY id", (sheet_id,))
        return [(r["name"], r["kind"]) for r in cur.fetchall()]


def test_early_and_late_give_ups_are_written_differently():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        soon = _sheet(client, token, 3, cancel_hours=6)
        later = _sheet(client, token, 30, cancel_hours=24)
        assert client.get(f"/api/public/signups/{soon['token']}").json()["notice_hours"] == 6
        assert client.get(f"/api/public/signups/{later['token']}").json()["notice_hours"] == 24

        a = _join(client, soon, "An", "device-an-0001")
        b = _join(client, later, "Bình", "device-binh-001")
        late = _cancel(client, soon, a, "device-an-0001")
        early = _cancel(client, later, b, "device-binh-001")
        assert late["gave_up"]["late"] is True and early["gave_up"]["late"] is False
        assert _marks(soon["id"]) == [("An", "late_cancel")]
        assert _marks(later["id"]) == [("Bình", "early_cancel")]

        # Leaving the waiting list is not a promise broken: nothing written.
        _join(client, soon, "Chi", "device-chi-0001")
        _join(client, soon, "Dũng", "device-dung-001")
        e = _join(client, soon, "Em", "device-em-00001")
        _cancel(client, soon, e, "device-em-00001")
        assert _marks(soon["id"]) == [("An", "late_cancel")]

        # A 7-hour deadline on a sheet 8 hours away: giving up now is still early.
        roomy = _sheet(client, token, 8, cancel_hours=7)
        g = _join(client, roomy, "Giang", "device-giang-01")
        assert _cancel(client, roomy, g, "device-giang-01")["gave_up"]["late"] is False


def test_waiting_players_move_up_in_order_and_no_place_is_lost():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        sheet = _sheet(client, token, 48, slots=2)
        ids = {n: _join(client, sheet, n, f"device-{i}-xxxxxxx") for i, n in enumerate(["An", "Bình", "Chi", "Dũng", "Em"])}
        view = _cancel(client, sheet, ids["An"], "device-0-xxxxxxx")
        assert [e["name"] for e in view["going"]] == ["Bình", "Chi"]
        assert view["gave_up"]["moved_up"] == ["Chi"]
        view = _cancel(client, sheet, ids["Bình"], "device-1-xxxxxxx")
        assert [e["name"] for e in view["going"]] == ["Chi", "Dũng"]
        assert [e["name"] for e in view["waitlist"]] == ["Em"]
        # Two people pressing at the same moment: each request runs whole, so every name
        # still has exactly one place in the order they signed up.
        f = _join(client, sheet, "Phúc", "device-f-xxxxxxx")
        g = _join(client, sheet, "Giang", "device-g-xxxxxxx")
        view = client.get(f"/api/public/signups/{sheet['token']}").json()
        assert [e["name"] for e in view["waitlist"]] == ["Em", "Phúc", "Giang"]
        assert {f, g} <= {e["id"] for e in view["waitlist"]}


def test_still_going_confirmation():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        sheet = _sheet(client, token, 20, slots=1)
        a = _join(client, sheet, "An", "device-an-0001")
        b = _join(client, sheet, "Bình", "device-binh-001")
        url = f"/api/public/signups/{sheet['token']}/entries"
        assert client.post(f"{url}/{a}/confirm", json={"device_key": "device-other-01"}).status_code == 403
        assert client.post(f"{url}/{b}/confirm", json={"device_key": "device-binh-001"}).status_code == 409
        res = client.post(f"{url}/{a}/confirm", json={"device_key": "device-an-0001"})
        assert res.status_code == 200
        assert res.json()["confirmed_count"] == 1
        assert res.json()["mine"] == [{"id": a, "confirmed": True, "paid": False, "needs_deposit": False}]
        mine = client.post(f"/api/public/signups/{sheet['token']}/mine", json={"device_key": "device-binh-001"}).json()
        assert mine["mine"] == []  # waiting players have nothing to confirm
        group = client.get("/api/signups", headers=_auth(token)).json()[0]
        assert group["confirmed_count"] == 1 and group["going"][0]["confirmed"] is True
        # The public list never says who confirmed.
        public = client.get(f"/api/public/signups/{sheet['token']}").json()
        assert "confirmed" not in public["going"][0]


def test_book_is_for_the_owner_only_and_no_show_waits_for_the_start():
    with TestClient(app) as client:
        token, group, _ = _group(client)
        member = _member_token(client, token, group["invite_code"], "Máy Lan")
        past = _sheet(client, token, -2, slots=3)
        a = _join(client, past, "An", "device-an-0001")
        _join(client, past, "Bình", "device-binh-001")
        future = _sheet(client, token, 30, slots=3)
        fa = _join(client, future, "An", "device-an-0001")

        url = f"/api/signups/{past['id']}/entries/{a}/no-show"
        assert client.post(url, headers=_auth(member), json={"no_show": True}).status_code == 403
        assert (
            client.post(f"/api/signups/{future['id']}/entries/{fa}/no-show", headers=_auth(token), json={"no_show": True}).status_code
            == 409
        )
        res = client.post(url, headers=_auth(token), json={"no_show": True})
        assert res.status_code == 200
        entry = next(e for e in res.json()["going"] if e["id"] == a)
        assert entry["no_show"] is True
        assert entry["trust"] == {"late": 0, "no_show": 1, "early": 0, "kept": 0, "promised": 1}
        binh = next(e for e in res.json()["going"] if e["name"] == "Bình")
        assert binh["trust"]["kept"] == 1 and binh["trust"]["promised"] == 1

        owner_list = client.get("/api/signups", headers=_auth(token)).json()
        member_list = client.get("/api/signups", headers=_auth(member)).json()
        owner_future = next(s for s in owner_list if s["id"] == future["id"])
        assert owner_future["going"][0]["trust"]["no_show"] == 1
        assert [m["kind"] for m in owner_future["marks"]] == ["no_show"]
        text = json.dumps(member_list) + json.dumps(client.get(f"/api/public/signups/{future['token']}").json())
        assert "trust" not in text and "no_show" not in text and "marks" not in text

        # Un-marking takes it back completely.
        res = client.post(url, headers=_auth(token), json={"no_show": False}).json()
        assert next(e for e in res["going"] if e["id"] == a)["trust"]["no_show"] == 0


def test_owner_can_take_a_mark_back_with_a_reason():
    with TestClient(app) as client:
        token, group, _ = _group(client)
        member = _member_token(client, token, group["invite_code"], "Máy Chi")
        soon = _sheet(client, token, 2, slots=4)
        a = _join(client, soon, "An", "device-an-0001")
        _cancel(client, soon, a, "device-an-0001")
        b = _join(client, soon, "Bình", "device-binh-001")
        # The owner removes Bình who told them in the chat after the deadline: written down.
        client.delete(f"/api/signups/{soon['id']}/entries/{b}", headers=_auth(token), params={"late": 1})
        c = _join(client, soon, "Chi", "device-chi-0001")
        # A member's phone removing someone never writes in the book.
        client.delete(f"/api/signups/{soon['id']}/entries/{c}", headers=_auth(member), params={"late": 1})
        assert _marks(soon["id"]) == [("An", "late_cancel"), ("Bình", "late_cancel")]

        later = _sheet(client, token, 40, slots=4)
        _join(client, later, "An", "device-an-0001")
        view = next(s for s in client.get("/api/signups", headers=_auth(token)).json() if s["id"] == later["id"])
        mark = view["marks"][0]
        assert mark["name"] == "An" and mark["kind"] == "late_cancel"
        assert client.post(f"/api/reliability/marks/{mark['id']}/remove", headers=_auth(member), json={"note": "x"}).status_code == 403
        assert client.post(f"/api/reliability/marks/{mark['id']}/remove", headers=_auth(token), json={"note": "Ốm"}).status_code == 200
        view = next(s for s in client.get("/api/signups", headers=_auth(token)).json() if s["id"] == later["id"])
        assert view["going"][0]["trust"]["late"] == 0 and view["marks"] == []
        with db_cursor() as cur:
            cur.execute("SELECT removed_note FROM reliability_marks WHERE id = ?", (mark["id"],))
            assert cur.fetchone()["removed_note"] == "Ốm"
        # Another group cannot touch it.
        other, _, _ = _group(client, "CLB Khác")
        assert client.post(f"/api/reliability/marks/{mark['id']}/remove", headers=_auth(other), json={}).status_code == 404


def test_deposit_only_after_two_strikes():
    with TestClient(app) as client:
        token, _, host = _group(client)
        for hours in (2, 3):
            sheet = _sheet(client, token, hours, slots=4)
            _cancel(client, sheet, _join(client, sheet, "An", "device-an-0001"), "device-an-0001")
        rule = _sheet(client, token, 50, slots=4, deposit=50000, deposit_member_id=host, deposit_strikes=2)
        a = _join(client, rule, "An", "device-an-0002")
        b = _join(client, rule, "Bình", "device-binh-001")
        public = client.get(f"/api/public/signups/{rule['token']}").json()
        assert public["deposit_strikes"] == 2
        # Nobody else can see who owes a deposit (or who paid one).
        assert all("paid" not in e and "pay_code" not in e for e in public["going"])
        mine_a = client.post(f"/api/public/signups/{rule['token']}/mine", json={"device_key": "device-an-0002"}).json()["mine"]
        mine_b = client.post(f"/api/public/signups/{rule['token']}/mine", json={"device_key": "device-binh-001"}).json()["mine"]
        assert mine_a[0]["id"] == a and mine_a[0]["needs_deposit"] is True
        assert mine_b[0]["id"] == b and mine_b[0]["needs_deposit"] is False
        owner = next(s for s in client.get("/api/signups", headers=_auth(token)).json() if s["id"] == rule["id"])
        assert {e["name"]: e["needs_deposit"] for e in owner["going"]} == {"An": True, "Bình": False}
        # Next week's sheet keeps the deadline and the rule.
        nxt = client.post(f"/api/signups/{rule['id']}/next", headers=_auth(token)).json()
        assert nxt["deposit_strikes"] == 2 and nxt["cancel_hours"] == rule["cancel_hours"]
        # Everyone pays when the rule is off (as before).
        res = client.patch(f"/api/signups/{rule['id']}", headers=_auth(token), json={"deposit_strikes": 0}).json()
        assert all(e["needs_deposit"] for e in res["going"])


@pytest.mark.parametrize("age_days", [29, 31])
def test_no_show_expires_after_30_days_in_book_deposit_and_marks(age_days):
    with TestClient(app) as client:
        token, group, host = _group(client)
        missed = _sheet(client, token, -2)
        entry_id = _join(client, missed, "An", "device-an-0001")
        res = client.post(
            f"/api/signups/{missed['id']}/entries/{entry_id}/no-show",
            headers=_auth(token),
            json={"no_show": True},
        )
        assert res.status_code == 200, res.text
        aged_at = (datetime.now(VN_TZ) - timedelta(days=age_days)).strftime("%Y-%m-%d %H:%M:%S")
        with db_cursor() as cur:
            cur.execute("UPDATE reliability_marks SET created_at = ? WHERE signup_id = ?", (aged_at, missed["id"]))
            cur.execute("UPDATE signups SET starts_at = ? WHERE id = ?", (aged_at[:16], missed["id"]))

        # A kept evening makes an expired absence leave a meaningful 1/1 ratio.
        kept = _sheet(client, token, -1)
        _join(client, kept, "An", "device-an-0001")
        rule = _sheet(client, token, 50, deposit=50000, deposit_member_id=host, deposit_strikes=1)
        _join(client, rule, "An", "device-an-0001")
        active = age_days == 29
        expected = {"late": 0, "no_show": int(active), "early": 0, "kept": 1, "promised": 1 + int(active)}
        with db_cursor() as cur:
            trust = routes._trust_book(cur, group["id"], {"an"})["an"]
            assert trust == expected
            assert routes._strikes(trust) == int(active)
            assert [m["kind"] for m in routes._marks_for(cur, group["id"], {"an"})] == (["no_show"] if active else [])

        owner = next(s for s in client.get("/api/signups", headers=_auth(token)).json() if s["id"] == rule["id"])
        assert owner["going"][0]["trust"] == expected
        assert owner["going"][0]["needs_deposit"] is active
        assert [m["kind"] for m in owner["marks"]] == (["no_show"] if active else [])
        mine = client.post(
            f"/api/public/signups/{rule['token']}/mine", json={"device_key": "device-an-0001"}
        ).json()["mine"][0]
        assert mine["needs_deposit"] is active  # (pay_code only appears once the recipient has SePay connected)


def test_early_cancel_still_counts_after_60_days():
    with TestClient(app) as client:
        token, group, _ = _group(client)
        sheet = _sheet(client, token, 30)
        entry_id = _join(client, sheet, "An", "device-an-0001")
        _cancel(client, sheet, entry_id, "device-an-0001")
        assert _marks(sheet["id"]) == [("An", "early_cancel")]
        aged_at = (datetime.now(VN_TZ) - timedelta(days=60)).strftime("%Y-%m-%d %H:%M:%S")
        with db_cursor() as cur:
            cur.execute("UPDATE reliability_marks SET created_at = ? WHERE signup_id = ?", (aged_at, sheet["id"]))
            trust = routes._trust_book(cur, group["id"], {"an"})["an"]
            assert trust == {"late": 0, "no_show": 0, "early": 1, "kept": 0, "promised": 0}
            assert routes._strikes(trust) == 0
