"""Đợt 4.4–4.5 through the API: Khai xuân state, PRO month given once, lucky spin (owner
only, money unchanged), shuttle points, gated redemption with the contact wiped after delivery."""

import os
import tempfile
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-season-api-")

import pytest
from fastapi.testclient import TestClient

import api.routes_season as season_routes
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "season-test-admin-key"


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    monkeypatch.setattr(season_routes, "feature_on", lambda name: name in ("shuttle_points", "khai_xuan_pro"))
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name, players=("An", "Bình", "Chi", "Dũng")):
    res = client.post("/api/groups", json={"name": name}).json()
    token = res["token"]
    ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in players]
    return token, res["group"], ids


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _checkins(sid, ids, tag="p"):
    """Each player checked in with the session's QR on their own phone."""
    with db_cursor() as cur:
        for mid in ids:
            cur.execute(
                "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, ?, 0, '')",
                (sid, mid, f"{tag}-{mid}", "2027-01-01 20:00:00"),
            )


def _session(client, token, day, ids, amount=400000, settled=False):
    res = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids},
    )
    assert res.status_code in (200, 201), res.text
    sid = res.json()["session"]["id"]
    if amount:
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids[0], "total_amount": amount, "participant_ids": ids},
        )
    if settled:
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET status = 'settled' WHERE id = ?", (sid,))
    return sid


def test_khai_xuan_session_lixi_badge_and_one_pro_month(monkeypatch):
    monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 2, 8))
    with TestClient(app) as client:
        token, group, ids = _group(client, "CLB Khai xuân")
        _session(client, token, "2027-02-01", ids)  # Tất niên: before mùng 1
        sid = _session(client, token, "2027-02-07", ids[:3])
        _session(client, token, "2027-02-09", ids)  # second session in the season: not the Khai xuân one
        data = client.get("/api/khai-xuan", headers=_auth(token)).json()
        assert data["active"] is True and data["season"]["badge"] == "Khai xuân 2027"
        assert data["session"]["id"] == sid
        assert sorted(data["badge"]["member_ids"]) == sorted(ids[:3])
        assert set(data["lixi"]) == {str(i) for i in ids[:3]}
        assert data["gift"] == {"months": 1, "granted": True, "until": "2027-03-07", "new": True}
        g = client.get("/api/group", headers=_auth(token)).json()
        assert g["is_pro"] is True and g["pro_until"] == "2027-03-07"
        # Given once: a second look changes nothing.
        again = client.get("/api/khai-xuan", headers=_auth(token)).json()
        assert again["gift"] == {"months": 1, "granted": True, "until": "2027-03-07"}
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM group_gifts WHERE group_id = ?", (group["id"],))
            assert cur.fetchone()["n"] == 1


def test_no_gift_for_an_empty_session_or_after_the_season(monkeypatch):
    with TestClient(app) as client:
        monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 2, 10))
        token, _, ids = _group(client, "CLB Trống")
        _session(client, token, "2027-02-10", ids, amount=0)
        assert client.get("/api/khai-xuan", headers=_auth(token)).json()["gift"]["granted"] is False
        # After Rằm the session still shows (badge all year) but the gift is not handed out late.
        monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 3, 1))
        token2, _, ids2 = _group(client, "CLB Muộn")
        _session(client, token2, "2027-02-12", ids2)
        late = client.get("/api/khai-xuan", headers=_auth(token2)).json()
        assert late["active"] is False and late["session"] and late["gift"]["granted"] is False


def test_lucky_spin_is_owner_only_and_never_changes_money(monkeypatch):
    monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 2, 8))
    with TestClient(app) as client:
        token, group, ids = _group(client, "CLB Quay")
        member = _member_token(client, token, group["invite_code"], "Máy An")
        sid = _session(client, token, "2027-02-08", ids)
        other = _session(client, token, "2027-02-12", ids)
        before = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert client.post(f"/api/sessions/{sid}/lucky", headers=_auth(member)).status_code == 403
        assert client.post(f"/api/sessions/{other}/lucky", headers=_auth(token)).status_code == 409
        res = client.post(f"/api/sessions/{sid}/lucky", headers=_auth(token))
        assert res.status_code == 200
        lucky = res.json()
        assert lucky["member_id"] in ids and lucky["spins"] == 1 and lucky["name"] in lucky["line"]
        assert "prize" not in lucky  # partner prizes stay behind the owner's switch
        after = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert after["summary"] == before["summary"] and after["settlements"] == before["settlements"]
        assert client.post(f"/api/sessions/{sid}/lucky", headers=_auth(token)).json()["spins"] == 2
        state = client.get("/api/khai-xuan", headers=_auth(member)).json()
        assert state["session"]["lucky"]["spins"] == 2


def test_shuttle_points_and_a_gated_redemption(monkeypatch):
    monkeypatch.setattr(season_routes, "today_vn", lambda: date(2027, 4, 30))
    with TestClient(app) as client:
        token, group, ids = _group(client, "CLB Tích cầu")
        member = _member_token(client, token, group["invite_code"], "Máy Chi")
        start = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert start["total"] == 0 and start["gift"] == 0 and start["left"] == 6  # the welcome gift comes with a counted session
        # Week of 1/3/2027: three paid sessions, only two count; one unpaid; one with 3 people.
        for day in ("2027-03-01", "2027-03-02", "2027-03-03"):
            _checkins(_session(client, token, day, ids, settled=True), ids, day)
        _checkins(_session(client, token, "2027-03-04", ids, settled=False), ids, "u")
        _checkins(_session(client, token, "2027-03-09", ids[:3], settled=True), ids[:3], "t")
        _session(client, token, "2027-03-11", ids, settled=True)  # nobody checked in with the QR: not counted
        for day in ("2027-03-10", "2027-03-17"):
            _checkins(_session(client, token, day, ids, settled=True), ids, day)
        data = client.get("/api/shuttle-points", headers=_auth(member)).json()
        assert {r["status"] for r in data["recent"]} >= {"counted", "need_checkins", "week_full"}
        assert data["earned"] == 4 and data["total"] == 6 and data["sessions"] == 4
        assert sum(c["milli"] for c in data["contributors"]) + data["gift"] * 1000 == data["total"] * 1000
        assert {c["milli"] for c in data["contributors"]} == {1000}
        assert data["can_redeem"] == [6] and data["redeem_open"] is False

        body = {"tube": 6, "recipient": "Anh An", "phone": "0901234567", "address": "12 Lê Lợi, Q1, TP.HCM"}
        assert client.post("/api/shuttle-points/redeem", headers=_auth(token), json=body).status_code == 403
        monkeypatch.setattr(season_routes, "feature_on", lambda name: name in ("shuttle_redeem_orders", "shuttle_points", "khai_xuan_pro"))
        assert client.post("/api/shuttle-points/redeem", headers=_auth(member), json=body).status_code == 403
        # The host must be logged in and hold a name in the group (approved by the host).
        refused = client.post("/api/shuttle-points/redeem", headers=_auth(token), json=body)
        assert refused.status_code == 403 and "đăng nhập" in refused.json()["detail"]
        with db_cursor() as cur:
            cur.execute("INSERT INTO accounts (name) VALUES ('Anh An')")
            account = cur.lastrowid
            cur.execute(
                "INSERT INTO name_claims (group_id, account_id, member_id, status, created_at, decided_at) VALUES (?, ?, ?, 'approved', '2027-03-01', '2027-03-02 10:00:00')",
                (group["id"], account, ids[0]),
            )
        monkeypatch.setattr(season_routes, "login_account_id", lambda request: account)
        assert client.post("/api/shuttle-points/redeem", headers=_auth(token), json={**body, "tube": 12}).status_code == 409
        res = client.post("/api/shuttle-points/redeem", headers=_auth(token), json=body)
        assert res.status_code == 201
        assert res.json()["available"] == 0 and res.json()["redemptions"][0]["phone"] == "0901234567"
        # Other phones of the group never see the delivery details.
        seen = client.get("/api/shuttle-points", headers=_auth(member)).json()["redemptions"][0]
        assert "phone" not in seen and "address" not in seen
        assert client.post("/api/shuttle-points/redeem", headers=_auth(token), json=body).status_code == 409

        admin = {"X-Admin-Key": ADMIN_KEY}
        listed = client.get("/api/admin/redemptions", headers=admin).json()
        mine = next(r for r in listed if r["group_id"] == group["id"])
        rid = mine["id"]
        assert {c["key"] for c in mine["checks"]} >= {"sessions", "devices", "recipient", "phone", "address"}
        assert mine["ready"] is True, mine["checks"]
        assert client.post(f"/api/admin/redemptions/{rid}/deliver", headers=admin).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT * FROM shuttle_redemptions WHERE id = ?", (rid,))
            row = cur.fetchone()
            assert row["status"] == "delivered" and row["phone"] == "" and row["address"] == "" and row["recipient"] == ""
            cur.execute("SELECT tubes, per_tube, price_per_tube FROM shuttle_batches WHERE id = ?", (row["batch_id"],))
            assert tuple(cur.fetchone()) == (1, 6, 0)
        assert client.post(f"/api/admin/redemptions/{rid}/deliver", headers=admin).status_code == 404
        # Delivered points stay spent.
        assert client.get("/api/shuttle-points", headers=_auth(token)).json()["available"] == 0
        # The gift tube is used like any tube: a 0đ line in the session, money unchanged.
        sid = _session(client, token, "2027-03-24", ids, amount=0)
        used = client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json={"count": 4})
        assert used.status_code == 200, used.text
        lines = [e for e in used.json()["session"]["expenses"] if e["category"] == "shuttle"]
        assert len(lines) == 1 and lines[0]["total_amount"] == 0 and "Quà SmashPay" in lines[0]["title"]
        assert used.json()["session"]["settlements"] == []
