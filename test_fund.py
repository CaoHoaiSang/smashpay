"""Group fund (quỹ nhóm): deposits, paying a session from the fund, undo, PRO gate."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-fund-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import load_monetization_config, reset_monetization_config, save_monetization_config


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, names=("Hoàng", "Lan", "Minh", "Tú")):
    token = client.post("/api/groups", json={"name": "CLB Quỹ"}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _session(client, token, ids, payer, amount=400000, title="Cầu thứ 6"):
    people = list(ids.values())
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": title, "played_at": "2026-12-11", "participant_ids": people}
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids[payer], "total_amount": amount, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    return sid


def _balances(fund):
    return {m["name"]: m["balance"] for m in fund["members"]}


def _assert_books_balance(fund):
    assert fund["cash"] == sum(m["balance"] for m in fund["members"])


def test_deposits_holder_pays_session_and_undo():
    with TestClient(app) as client:
        token, ids = _group(client)
        empty = client.get("/api/fund", headers=_auth(token)).json()
        assert empty["has_fund"] is False and empty["cash"] == 0 and empty["can_edit"] is True

        for name in ("Hoàng", "Lan", "Minh", "Tú"):
            r = client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": 200000, "note": "Quỹ tháng 12"})
            assert r.status_code == 201, r.text
        fund = client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 200000}).json()
        assert fund["cash"] == 800000 and fund["holder"]["name"] == "Hoàng" and fund["monthly_amount"] == 200000
        _assert_books_balance(fund)

        # Hoàng (the holder) paid the court out of the fund; Lan bought drinks herself.
        sid = _session(client, token, ids, "Hoàng", 400000)
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "drink", "title": "Nước", "split_type": "equal_split", "payer_id": ids["Lan"], "total_amount": 40000, "participant_ids": list(ids.values())},
        )
        status = client.get(f"/api/sessions/{sid}/fund", headers=_auth(token)).json()
        assert status["applied"] is False and status["balanced"] is True and status["cash_change"] == -400000
        preview = {c["name"]: c["change"] for c in status["changes"]}
        assert preview == {"Hoàng": -110000, "Lan": -70000, "Minh": -110000, "Tú": -110000}

        applied = client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        assert applied.status_code == 200, applied.text
        body = applied.json()
        assert body["fund"]["applied"] is True and body["fund"]["outdated"] is False
        assert body["session"]["session"]["status"] == "settled"
        assert all(s["is_paid"] for s in body["session"]["settlements"])

        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 400000
        assert _balances(fund) == {"Hoàng": 90000, "Lan": 130000, "Minh": 90000, "Tú": 90000}
        _assert_books_balance(fund)
        session_row = next(h for h in fund["history"] if h["type"] == "session")
        assert session_row["cash"] == -400000 and session_row["people"] == 4

        # Re-applying is idempotent.
        client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        assert client.get("/api/fund", headers=_auth(token)).json()["cash"] == 400000

        # Costs change afterwards: the status says so, and re-applying follows the new split.
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "shuttle", "title": "Cầu", "split_type": "equal_split", "payer_id": ids["Hoàng"], "total_amount": 80000, "participant_ids": list(ids.values())},
        )
        assert client.get(f"/api/sessions/{sid}/fund", headers=_auth(token)).json()["outdated"] is True
        client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 320000 and _balances(fund)["Minh"] == 70000
        _assert_books_balance(fund)

        # Undo: balances back to the deposits and the transfers are open again.
        undone = client.delete(f"/api/sessions/{sid}/fund", headers=_auth(token)).json()
        assert undone["fund"]["applied"] is False
        assert undone["session"]["session"]["status"] == "open"
        assert not any(s["is_paid"] for s in undone["session"]["settlements"])
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 800000 and set(_balances(fund).values()) == {200000}


def test_outlook_warns_before_the_fund_runs_out():
    with TestClient(app) as client:
        token, ids = _group(client)
        for name, amount in (("Hoàng", 300000), ("Lan", 200000), ("Minh", 150000), ("Tú", 100000)):
            client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": amount})
        fund = client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 0}).json()
        # No session paid through the fund yet: no forecast, nobody nagged.
        assert fund["outlook"]["sessions_counted"] == 0 and fund["outlook"]["sessions_left"] is None
        assert fund["running_low"] == 0 and fund["outlook"]["low"] is False

        sid = _session(client, token, ids, "Hoàng", 400000, title="Buổi 1")
        assert client.post(f"/api/sessions/{sid}/fund", headers=_auth(token)).status_code == 200
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 350000
        assert fund["outlook"]["avg_session_cost"] == 400000
        assert fund["outlook"]["sessions_left"] == 0 and fund["outlook"]["low"] is True
        rows = {m["name"]: m for m in fund["members"]}
        assert {n: r["status"] for n, r in rows.items()} == {"Hoàng": "ok", "Lan": "ok", "Minh": "low", "Tú": "low"}
        assert rows["Minh"]["avg_cost"] == 100000 and rows["Minh"]["need"] == 50000
        assert rows["Minh"]["suggest"] == 350000 and rows["Tú"]["suggest"] == 400000
        assert fund["running_low"] == 2

        # With a usual amount set, that is what the reminder asks for.
        fund = client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 200000}).json()
        assert {m["name"]: m["suggest"] for m in fund["members"]} == {"Tú": 200000, "Minh": 200000, "Lan": 0, "Hoàng": 0}

        sid2 = _session(client, token, ids, "Hoàng", 400000, title="Buổi 2")
        client.post(f"/api/sessions/{sid2}/fund", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        rows = {m["name"]: m for m in fund["members"]}
        assert rows["Tú"]["status"] == "owing" and rows["Tú"]["need"] == 200000
        assert rows["Lan"]["status"] == "low" and fund["owing"] == 2
        _assert_books_balance(fund)

        # Topping up clears the warning for that person.
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Tú"], "amount": 200000})
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert {m["name"]: m["status"] for m in fund["members"]}["Tú"] == "ok"


def test_without_holder_payers_get_credit_and_cash_is_unchanged():
    with TestClient(app) as client:
        token, ids = _group(client, names=("An", "Bình"))
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["An"], "amount": 100000})
        sid = _session(client, token, ids, "Bình", 100000)
        client.post(f"/api/sessions/{sid}/fund", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 100000
        assert _balances(fund) == {"An": 50000, "Bình": 50000}
        _assert_books_balance(fund)

        # Withdraw (give money back) and delete a wrong entry.
        fund = client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Bình"], "kind": "withdraw", "amount": 50000}).json()
        assert fund["cash"] == 50000 and _balances(fund)["Bình"] == 0
        wrong = next(h for h in fund["history"] if h["type"] == "withdraw")
        fund = client.delete(f"/api/fund/entries/{wrong['id']}", headers=_auth(token)).json()
        assert fund["cash"] == 100000
        session_rows = [h for h in fund["history"] if h["type"] == "session"]
        assert session_rows and client.delete("/api/fund/entries/999999", headers=_auth(token)).status_code == 404

        # Deleting the session takes its fund rows with it.
        client.delete(f"/api/sessions/{sid}", headers=_auth(token))
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == 100000 and _balances(fund) == {"An": 100000, "Bình": 0}


def test_fund_is_per_group_and_validated():
    with TestClient(app) as client:
        token, ids = _group(client)
        other, other_ids = _group(client, names=("Khác",))
        assert client.post("/api/fund/entries", headers=_auth(other), json={"member_id": ids["Hoàng"], "amount": 1000}).status_code == 400
        assert client.put("/api/fund/settings", headers=_auth(other), json={"holder_member_id": ids["Lan"]}).status_code == 400
        assert client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "amount": 0}).status_code == 422
        assert client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "amount": 5, "kind": "gift"}).status_code == 422
        assert client.get("/api/fund").status_code == 401
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "amount": 1000})
        assert client.get("/api/fund", headers=_auth(other)).json()["cash"] == 0
        sid = _session(client, token, ids, "Hoàng")
        assert client.post(f"/api/sessions/{sid}/fund", headers=_auth(other)).status_code == 404
        empty_sid = client.post(
            "/api/sessions", headers=_auth(token), json={"title": "Trống", "played_at": "2026-12-11", "participant_ids": list(ids.values())}
        ).json()["session"]["id"]
        assert client.post(f"/api/sessions/{empty_sid}/fund", headers=_auth(token)).status_code == 400


def test_owner_can_make_the_fund_a_pro_benefit():
    with TestClient(app) as client:
        token, ids = _group(client)
        with db_cursor() as cur:
            cur.execute("SELECT value FROM app_settings WHERE key = 'monetization_config'")
            stored = cur.fetchone()
        cfg = load_monetization_config()
        try:
            pro = dict(cfg["pro"], enabled=True, fund_pro_only=True)
            save_monetization_config({**cfg, "pro": pro})
            fund = client.get("/api/fund", headers=_auth(token)).json()
            assert fund["pro_only"] is True and fund["can_edit"] is False
            blocked = client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "amount": 1000})
            assert blocked.status_code == 402
            # A PRO group (trial included) can use it.
            with db_cursor() as cur:
                cur.execute("UPDATE groups SET plan = 'pro', pro_until = '2099-01-01' WHERE invite_code IS NOT NULL")
            assert client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "amount": 1000}).status_code == 201
        finally:
            with db_cursor() as cur:
                cur.execute("UPDATE groups SET plan = 'free', pro_until = NULL")
                if stored:
                    cur.execute("UPDATE app_settings SET value = ? WHERE key = 'monetization_config'", (stored["value"],))
            if not stored:
                reset_monetization_config()


def test_monthly_report_has_the_fund_section():
    with TestClient(app) as client:
        token, ids = _group(client)
        client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"]})
        # November: Hoàng and Lan put money in before the month of the report.
        for name in ("Hoàng", "Lan"):
            client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": 100000, "entry_date": "2026-11-20"})
        # December: two more deposits, one withdrawal, one session paid by the holder from the fund.
        for name in ("Minh", "Tú"):
            client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[name], "amount": 200000, "entry_date": "2026-12-01", "note": "Quỹ T12"})
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Lan"], "kind": "withdraw", "amount": 50000, "entry_date": "2026-12-05"})
        sid = _session(client, token, ids, "Hoàng", 400000)
        assert client.post(f"/api/sessions/{sid}/fund", headers=_auth(token)).status_code == 200
        # A deposit next month is not part of December.
        client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids["Tú"], "amount": 999000, "entry_date": "2027-01-02"})

        with db_cursor() as cur:
            cur.execute("SELECT id FROM groups WHERE name = 'CLB Quỹ' ORDER BY id DESC LIMIT 1")
            group_id = cur.fetchone()["id"]
            cur.execute("UPDATE groups SET plan = 'pro', pro_until = '2099-12-31' WHERE id = ?", (group_id,))
        res = client.get("/api/group/report.csv", headers=_auth(token), params={"month": "2026-12"})
        assert res.status_code == 200, res.text
        lines = res.content.decode("utf-8-sig").splitlines()
        assert "QUỸ NHÓM" in lines
        assert "Tiền quỹ đầu tháng,200000" in lines
        # 200k + 400k deposits - 50k withdrawal - 400k court paid from the fund.
        assert "Tiền quỹ cuối tháng,150000" in lines
        assert "2026-12-01,Minh,Nộp quỹ,200000,Quỹ T12" in lines
        assert "2026-12-05,Lan,Rút quỹ,-50000," in lines
        # The holder's own share is charged too, so the four balances drop by 400k in all.
        assert "2026-12-11,Cầu thứ 6,400000,400000" in lines, "\n".join(lines)
        # paid_at is a UTC timestamp, so only the label is checked (not the day it falls on).
        assert any(l.startswith("2026-12-11,Cầu thứ 6,Lan,Hoàng,100000,Trừ quỹ nhóm,") for l in lines)
        # Each pays 100k of the court; Hoàng's 400k went out of the fund, not his pocket.
        assert "Lan,100000,0,50000,-100000,-50000" in lines
        assert "Tú,0,200000,0,-100000,100000" in lines
        assert not any("999000" in line for line in lines)
        members = [l for l in lines[lines.index("SỐ DƯ QUỸ THEO THÀNH VIÊN (âm = còn phải nộp)") + 2:] if l]
        assert sum(int(l.split(",")[-1]) for l in members) == 150000
