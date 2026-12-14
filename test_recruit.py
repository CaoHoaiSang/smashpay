"""Đợt 3.2–3.4: recruit fields on a signup sheet, male / female drop-in prices, level range,
exact guest prices for new sessions, and the host's profit or gap (owner only)."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-recruit-")

import pytest
from fastapi.testclient import TestClient

import host_pnl
from api.deps import reset_limiters
from api.routes_signups import off_level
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


def _group(client, name="CLB Tuyển", members=("Host",)):
    res = client.post("/api/groups", json={"name": name}).json()
    token = res["token"]
    ids = {m: client.post("/api/members", headers=_auth(token), json={"name": m}).json()["id"] for m in members}
    return token, res["group"], ids


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


RECRUIT = {
    "title": "Kèo tối thứ 6",
    "date": "2026-12-18",
    "time": "19:00",
    "venue": "Sân Phú Thọ",
    "slots": 8,
    "guest_fee": 60000,
    "fee_female": 50000,
    "level_min": "TB",
    "level_max": "TBK",
    "courts": 2,
    "includes": "sân + cầu + nước",
    "shuttle": "Thành Công",
}


def test_off_level_follows_the_scale():
    assert off_level("TBY", "TB", "TBK") is True
    assert off_level("K", "TB", "TBK") is True
    assert off_level("TB+", "TB", "TBK") is False
    assert off_level("", "TB", "TBK") is False  # no level given: never flagged
    assert off_level("Y", "", "") is False  # the sheet wants any level
    assert off_level("Y", "TB", "") is True  # only a lower bound
    assert off_level("TB+", "TBK", "TB") is False  # bounds given the wrong way round
    assert off_level("K", "TBK", "TB") is True


def test_recruit_sheet_public_view_hides_who_is_which_level():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        sheet = client.post("/api/signups", headers=_auth(token), json=RECRUIT).json()
        for key in ("fee_female", "level_min", "level_max", "courts", "includes", "shuttle"):
            assert sheet[key] == RECRUIT[key]
        link = sheet["token"]
        client.post(f"/api/public/signups/{link}/entries", json={"name": "Vy", "device_key": "dev-vy-12345", "gender": "f", "level": "TB+"})
        client.post(f"/api/public/signups/{link}/entries", json={"name": "Tú", "device_key": "dev-tu-12345", "gender": "m", "level": "Y"})
        client.post(f"/api/public/signups/{link}/entries", json={"name": "Nam", "device_key": "dev-nam-1234"})
        public = client.get(f"/api/public/signups/{link}").json()
        assert public["fee_female"] == 50000 and public["courts"] == 2 and public["shuttle"] == "Thành Công"
        for entry in public["going"]:
            assert "gender" not in entry and "level" not in entry and "off_level" not in entry
        group = next(s for s in client.get("/api/signups", headers=_auth(token)).json() if s["id"] == sheet["id"])
        rows = {e["name"]: e for e in group["going"]}
        assert rows["Vy"]["gender"] == "f" and rows["Vy"]["level"] == "TB+" and rows["Vy"]["off_level"] is False
        assert rows["Tú"]["off_level"] is True
        assert rows["Nam"]["level"] == "" and rows["Nam"]["off_level"] is False
        assert group["off_level"] == 1


def test_unknown_gender_or_level_is_refused_and_patch_updates_the_post():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        sheet = client.post("/api/signups", headers=_auth(token), json=RECRUIT).json()
        bad = client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "X", "level": "PRO"})
        assert bad.status_code == 422
        res = client.patch(
            f"/api/signups/{sheet['id']}",
            headers=_auth(token),
            json={"guest_fee": 70000, "fee_female": 0, "level_min": "", "level_max": "", "shuttle": "Yonex AS30"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["guest_fee"] == 70000 and body["fee_female"] == 0 and body["level_min"] == ""
        assert body["shuttle"] == "Yonex AS30" and body["courts"] == 2  # untouched fields stay


def test_weekly_copy_keeps_the_recruit_fields():
    with TestClient(app) as client:
        token, _, _ = _group(client)
        sheet = client.post("/api/signups", headers=_auth(token), json={**RECRUIT, "repeat_weekly": True}).json()
        nxt = client.post(f"/api/signups/{sheet['id']}/next", headers=_auth(token)).json()
        for key in ("fee_female", "level_min", "level_max", "courts", "includes", "shuttle"):
            assert nxt[key] == RECRUIT[key]


def test_sheet_to_session_charges_each_player_their_price_and_the_host_keeps_the_rest():
    with TestClient(app) as client:
        token, _, ids = _group(client)
        host = ids["Host"]
        sheet = client.post("/api/signups", headers=_auth(token), json=RECRUIT).json()
        link = sheet["token"]
        players = [("An", "m"), ("Bình", "m"), ("Cường", "m"), ("Dũng", "m"), ("Hoa", "f"), ("Lan", "f")]
        for name, gender in players:
            client.post(f"/api/public/signups/{link}/entries", json={"name": name, "device_key": f"dev-{name}-0001", "gender": gender})
        made = client.post(f"/api/signups/{sheet['id']}/session", headers=_auth(token)).json()
        session = made["session"]["session"]
        assert session["guest_fee"] == 60000 and session["guest_fee_female"] == 50000 and session["guest_exact"] == 1
        members = {m["name"]: m for m in client.get("/api/members", headers=_auth(token)).json()}
        assert members["Hoa"]["gender"] == "f" and members["An"]["gender"] == "m"
        sid = session["id"]
        # The host books two courts and buys the shuttles, and does not play.
        player_ids = [members[n]["id"] for n, _ in players]
        for cat, amount in (("court", 240000), ("shuttle", 60000)):
            res = client.post(
                f"/api/sessions/{sid}/expenses",
                headers=_auth(token),
                json={"category": cat, "title": cat, "split_type": "equal_split", "payer_id": host, "total_amount": amount, "participant_ids": player_ids},
            )
            assert res.status_code == 201, res.text
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        owed = {st["from_name"]: st["amount"] for st in full["settlements"] if st["to_member_id"] == host}
        assert owed == {"An": 60000, "Bình": 60000, "Cường": 60000, "Dũng": 60000, "Hoa": 50000, "Lan": 50000}

        # Four players pay: what the host collected minus the court and shuttles.
        paid_ids = [st["id"] for st in full["settlements"] if st["from_name"] in ("An", "Bình", "Hoa", "Lan")]
        client.post("/api/settlements/mark-paid", headers=_auth(token), json={"settlement_ids": paid_ids})
        res = client.get("/api/host/pnl", headers=_auth(token), params={"member_id": host, "month": "2026-12"})
        assert res.status_code == 200, res.text
        pnl = res.json()
        row = next(r for r in pnl["sessions"] if r["session_id"] == sid)
        assert row["total_spent"] == 300000 and row["spent"] == 300000
        assert row["collected"] == 220000 and row["pnl"] == 220000 - 300000
        assert row["pending"] == 120000 and row["projected"] == 40000
        assert pnl["count"] == 1 and pnl["projected"] == 40000 and "2026-12" in pnl["months"]


def test_old_sessions_keep_the_capped_split():
    with TestClient(app) as client:
        token, _, ids = _group(client, members=("An", "Khách 1", "Khách 2"))
        for name in ("Khách 1", "Khách 2"):
            client.put(f"/api/members/{ids[name]}", headers=_auth(token), json={"name": name, "is_regular": False})
        body = {"title": "Buổi cũ", "played_at": "2026-11-01", "guest_fee": 200000, "participant_ids": list(ids.values())}
        sid = client.post("/api/sessions", headers=_auth(token), json=body).json()["session"]["id"]
        client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 300000, "participant_ids": list(ids.values())},
        )
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET guest_exact = 0 WHERE id = ?", (sid,))
        rows = {m["name"]: m for m in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["summary"]["member_summaries"]}
        assert rows["Khách 1"]["consumed"] + rows["Khách 2"]["consumed"] == 300000
        assert rows["An"]["consumed"] == 0


def test_host_pnl_is_for_the_owner_and_this_group_only():
    with TestClient(app) as client:
        token, group, ids = _group(client)
        other_token, _, other_ids = _group(client, name="Nhóm khác", members=("Người lạ",))
        member = _member_token(client, token, group["invite_code"], "Máy bạn")
        assert client.get("/api/host/pnl", headers=_auth(member), params={"member_id": ids["Host"]}).status_code == 403
        assert client.get("/api/host/pnl", headers=_auth(token), params={"member_id": other_ids["Người lạ"]}).status_code == 404
        assert client.get("/api/host/pnl", headers=_auth(token), params={"member_id": ids["Host"], "month": "2026-13"}).status_code == 400
        empty = client.get("/api/host/pnl", headers=_auth(token), params={"member_id": ids["Host"]}).json()
        assert empty["count"] == 0 and empty["pnl"] == 0


def test_session_pnl_counts_deposits_and_skips_sessions_without_the_host():
    full = {
        "session": {"id": 5, "title": "T6", "played_at": "2026-12-18", "status": "open"},
        "summary": {"total_spent": 300000, "member_summaries": [{"member_id": 1, "paid": 300000}, {"member_id": 2, "paid": 0}]},
        "settlements": [
            {"from_member_id": 2, "to_member_id": 1, "amount": 40000, "is_paid": 1},
            {"from_member_id": 3, "to_member_id": 1, "amount": 60000, "is_paid": 0},
        ],
        "prepayments": [{"from_member_id": 2, "to_member_id": 1, "amount": 20000}],
        "participants": [{}, {}],
    }
    row = host_pnl.session_pnl(full, 1)
    assert row["collected"] == 60000 and row["deposits"] == 20000
    assert row["pnl"] == -240000 and row["pending"] == 60000 and row["projected"] == -180000
    assert host_pnl.session_pnl(full, 2) is None  # owes money, paid nothing: not a host here
    month = host_pnl.month_pnl([row, None])
    assert month["count"] == 1 and month["loss_sessions"] == 1
