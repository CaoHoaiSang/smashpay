"""Giải mở có lệ phí: organiser API, public link /?giai=, free cap + unlock, draw and scores,
fees marked by SePay."""

import json
import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-opentour-")

import pytest
from fastapi.testclient import TestClient

import api.routes_open_tours as routes
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "open-tour-admin-key-2026"
DAY = (today_vn() + timedelta(days=14)).isoformat()
SEPAY_ID = [70000]


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    # A big free cap unless a test lowers it.
    monkeypatch.setattr(routes, "pro_settings", lambda: {"tour_free_entries": 100, "tour_price": 199000})
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {}
    for n, acc in (("Tú", "0011223344"), ("Lan", "")):
        body = {"name": n, "bank_id": "VCB" if acc else "", "account_no": acc, "account_name": "TRAN TU" if acc else ""}
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    return token, ids


def _tour(client, token, receiver, **extra):
    body = {
        "title": "Giải Phong Trào Mùa Đông",
        "date": DAY,
        "time": "07:30",
        "venue": "Nhà thi đấu Quận 10",
        "receiver_member_id": receiver,
        "third_place": True,
        "events": [
            {"name": "Đôi nam", "kind": "doubles", "fee": 200000, "max_entries": 4},
            {"name": "Đơn nữ", "kind": "singles", "fee": 100000},
        ],
        **extra,
    }
    res = client.post("/api/open-tours", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _register(client, link, event_id, p1, p2="", device="phone-aaaa-1111", **extra):
    body = {"event_id": event_id, "player1": p1, "player2": p2, "device_key": device, **extra}
    return client.post(f"/api/public/open-tours/{link}/entries", json=body)


def test_public_registration_hides_contacts_and_keeps_order():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Ban Tổ Chức")
        tour = _tour(client, token, ids["Tú"])
        link = tour["token"]
        doubles, singles = tour["events"][0]["id"], tour["events"][1]["id"]
        assert len(link) == 10 and tour["reg_open"] is True

        # Doubles needs both names; singles drops a second name.
        assert _register(client, link, doubles, "Hùng").status_code == 400
        first = _register(client, link, doubles, "Hùng", "Dũng", club="CLB Phú Thọ", contact="0909123456")
        assert first.status_code == 201, first.text
        dup = _register(client, link, doubles, " dung ", "HÙNG", device="other-phone-2222").json()
        assert dup["duplicate"] is True and dup["entry_id"] == first.json()["entry_id"]
        for i, pair in enumerate((("An", "Bình"), ("Cường", "Đạt"), ("Em", "Phúc"), ("Giang", "Hải"))):
            assert _register(client, link, doubles, *pair, device=f"phone-{i}-abcdef").status_code == 201
        single = _register(client, link, singles, "Mai", "bỏ qua").json()

        public = client.get(f"/api/public/open-tours/{link.lower()}").json()
        text = json.dumps(public, ensure_ascii=False)
        assert "0909123456" not in text and "phone-aaaa" not in text and "device" not in text
        assert "id" not in public and "cap" not in public
        ev = public["events"][0]
        assert [e["name"] for e in ev["entries"]] == ["Hùng & Dũng", "An & Bình", "Cường & Đạt", "Em & Phúc", "Giang & Hải"]
        assert [e["waiting"] for e in ev["entries"]] == [False] * 4 + [True]
        assert ev["entries"][0]["club"] == "CLB Phú Thọ" and ev["count"] == 4 and ev["waiting"] == 1
        assert public["events"][1]["entries"][0]["player2"] == ""
        assert public["receiver"]["account_no"] == "0011223344"

        # The organiser sees the contact; another group sees nothing.
        mine = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        assert mine["events"][0]["entries"][0]["contact"] == "0909123456"
        other, _ = _group(client, "CLB Khác")
        assert client.get(f"/api/open-tours/{tour['id']}", headers=_auth(other)).status_code == 404
        assert client.delete(f"/api/open-tours/{tour['id']}", headers=_auth(other)).status_code == 404
        assert client.get("/api/open-tours", headers=_auth(other)).json() == []

        # Only the same phone withdraws, and not after paying.
        entry = single["entry_id"]
        wrong = client.post(f"/api/public/open-tours/{link}/entries/{entry}/cancel", json={"device_key": "someone-else"})
        assert wrong.status_code == 403
        paid_id = first.json()["entry_id"]
        client.post(f"/api/open-tours/{tour['id']}/entries/{paid_id}/paid", headers=_auth(token), json={"paid": True})
        locked = client.post(f"/api/public/open-tours/{link}/entries/{paid_id}/cancel", json={"device_key": "phone-aaaa-1111"})
        assert locked.status_code == 409
        ok = client.post(f"/api/public/open-tours/{link}/entries/{entry}/cancel", json={"device_key": "phone-aaaa-1111"})
        assert ok.status_code == 200 and ok.json()["events"][1]["entries"] == []

        # Closed registration: public 409, the organiser can still add by hand.
        client.patch(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={"status": "closed"})
        assert _register(client, link, singles, "Muộn").status_code == 409
        manual = client.post(
            f"/api/open-tours/{tour['id']}/entries", headers=_auth(token), json={"event_id": singles, "player1": "Ngọc"}
        )
        assert manual.status_code == 201


def test_fee_needs_a_receiver_with_an_account_and_edits_follow_rules():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Sửa Giải")
        body = {"title": "Giải", "date": DAY, "events": [{"name": "Đôi nam", "fee": 150000}]}
        assert client.post("/api/open-tours", headers=_auth(token), json=body).status_code == 400
        no_acc = {**body, "receiver_member_id": ids["Lan"]}
        assert client.post("/api/open-tours", headers=_auth(token), json=no_acc).status_code == 400
        past = {**body, "receiver_member_id": ids["Tú"], "date": (today_vn() - timedelta(days=1)).isoformat()}
        assert client.post("/api/open-tours", headers=_auth(token), json=past).status_code == 400
        twice = {**body, "receiver_member_id": ids["Tú"], "events": [{"name": "Đôi nam"}, {"name": "đôi  NAM"}]}
        assert client.post("/api/open-tours", headers=_auth(token), json=twice).status_code == 400

        tour = _tour(client, token, ids["Tú"])
        link, doubles = tour["token"], tour["events"][0]["id"]
        a = _register(client, link, doubles, "A", "B").json()["entry_id"]
        b = _register(client, link, doubles, "C", "D", device="phone-b-123456").json()["entry_id"]
        client.post(f"/api/open-tours/{tour['id']}/entries/{a}/paid", headers=_auth(token), json={"paid": True})

        events = [
            {"id": doubles, "name": "Đôi nam", "kind": "doubles", "fee": 250000, "max_entries": 8},
            {"id": tour["events"][1]["id"], "name": "Đơn nữ", "kind": "singles", "fee": 100000},
            {"name": "Đôi nam nữ", "kind": "doubles", "fee": 200000},
        ]
        edit = {"title": "Giải Mùa Đông 2026", "date": DAY, "receiver_member_id": ids["Tú"], "events": events}
        res = client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=edit)
        assert res.status_code == 200, res.text
        view = res.json()
        assert [e["name"] for e in view["events"]] == ["Đôi nam", "Đơn nữ", "Đôi nam nữ"]
        fees = {e["id"]: e["fee"] for e in view["events"][0]["entries"]}
        assert fees == {a: 200000, b: 250000}  # paid keeps its fee, unpaid follows the new one

        # An event with entries can neither be dropped nor switched to singles.
        drop = {**edit, "events": events[1:]}
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=drop).status_code == 409
        switch = {**edit, "events": [{**events[0], "kind": "singles"}, *events[1:]]}
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=switch).status_code == 409


def test_free_cap_then_unlock_by_the_site_owner(monkeypatch):
    monkeypatch.setattr(routes, "pro_settings", lambda: {"tour_free_entries": 3, "tour_price": 199000})
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Giải Lớn")
        tour = _tour(client, token, ids["Tú"])
        link, singles = tour["token"], tour["events"][1]["id"]
        for i, name in enumerate(("Lan", "Mai", "Đào")):
            assert _register(client, link, singles, name, device=f"phone-{i}-cap").status_code == 201
        assert _register(client, link, singles, "Cúc").status_code == 409
        assert client.get(f"/api/public/open-tours/{link}").json()["reg_open"] is False
        manual = client.post(f"/api/open-tours/{tour['id']}/entries", headers=_auth(token), json={"event_id": singles, "player1": "Cúc"})
        assert manual.status_code == 402
        view = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        assert view["cap"]["blocked"] is True and view["unlock"]["request"] is None
        assert view["unlock"]["note"] == f"GIAI {link}"

        req = client.post(f"/api/open-tours/{tour['id']}/unlock-request", headers=_auth(token)).json()["unlock"]["request"]
        assert req["price"] == 199000 and req["transfer_note"] == f"GIAI {link}"
        again = client.post(f"/api/open-tours/{tour['id']}/unlock-request", headers=_auth(token)).json()["unlock"]["request"]
        assert again["id"] == req["id"]
        # The owner's PRO card does not mistake it for a pending PRO upgrade.
        assert client.get("/api/group/pro", headers=_auth(token)).json()["pending"] is None

        admin = {"X-Admin-Key": ADMIN_KEY}
        listed = client.get("/api/admin/pro", headers=admin).json()["requests"]
        card = next(r for r in listed if r["id"] == req["id"])
        assert card["plan_id"] == f"tour:{tour['id']}" and card["tour"]["unlocked"] is False
        assert client.post(f"/api/admin/open-tours/{tour['id']}/unlock", json={"request_id": req["id"]}).status_code in (401, 403)
        done = client.post(f"/api/admin/open-tours/{tour['id']}/unlock", headers=admin, json={"request_id": req["id"]})
        assert done.status_code == 200, done.text
        assert _register(client, link, singles, "Cúc").status_code == 201
        view = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        assert view["unlocked"] is True and view["cap"]["blocked"] is False
        assert client.post(f"/api/open-tours/{tour['id']}/unlock-request", headers=_auth(token)).status_code == 409


def test_draw_seeds_scores_and_public_bracket():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Bốc Thăm")
        tour = _tour(client, token, ids["Tú"])
        tid, link, doubles = tour["id"], tour["token"], tour["events"][0]["id"]
        made = []
        for i, pair in enumerate((("A", "B"), ("C", "D"), ("E", "F"), ("G", "H"), ("I", "K"))):
            made.append(_register(client, link, doubles, *pair, device=f"phone-{i}-draw").json()["entry_id"])
        # Only paid pairs are drawn: 3 of the 4 places paid, plus the waiting pair moves up.
        for eid in (made[0], made[2], made[3], made[4]):
            client.post(f"/api/open-tours/{tid}/entries/{eid}/paid", headers=_auth(token), json={"paid": True})
        client.put(f"/api/open-tours/{tid}/entries/{made[3]}", headers=_auth(token), json={"seed": 1})
        res = client.post(f"/api/open-tours/{tid}/events/{doubles}/draw", headers=_auth(token), json={"only_paid": True})
        assert res.status_code == 200, res.text
        ev = res.json()["events"][0]
        bracket = ev["bracket"]
        assert ev["drawn"] is True and bracket["teams"] == 4 and bracket["progress"]["total"] == 4  # 2 semis, third, final
        names = {m["a_name"] for m in bracket["matches"]} | {m["b_name"] for m in bracket["matches"]}
        assert "C & D" not in names and "I & K" in names

        # Drawn: no new entries, no removal, no seed change.
        assert _register(client, link, doubles, "Muộn", "Trễ").status_code == 409
        assert client.delete(f"/api/open-tours/{tid}/entries/{made[0]}", headers=_auth(token)).status_code == 409
        assert client.put(f"/api/open-tours/{tid}/entries/{made[0]}", headers=_auth(token), json={"seed": 2}).status_code == 409

        semis = [m for m in bracket["matches"] if m["round"] == 1]
        final = next(m for m in bracket["matches"] if m["stage"] == "final")
        base = f"/api/open-tours/{tid}/events/{doubles}/matches"
        assert client.put(f"{base}/{final['no']}", headers=_auth(token), json={"score_a": 21, "score_b": 15}).status_code == 409
        assert client.put(f"{base}/{semis[0]['no']}", headers=_auth(token), json={"score_a": 21, "score_b": 21}).status_code == 400
        for m in semis:
            assert client.put(f"{base}/{m['no']}", headers=_auth(token), json={"score_a": 21, "score_b": 17}).status_code == 200
        view = client.put(f"{base}/{final['no']}", headers=_auth(token), json={"score_a": 22, "score_b": 20}).json()
        champion = view["events"][0]["bracket"]["champion"]
        assert champion and champion["name"] == semis[0]["a_name"]
        # A semi-final can't change under a scored final; the draw can't be undone with scores.
        assert client.delete(f"{base}/{semis[0]['no']}", headers=_auth(token)).status_code == 409
        assert client.delete(f"/api/open-tours/{tid}/events/{doubles}/draw", headers=_auth(token)).status_code == 409

        public = client.get(f"/api/public/open-tours/{link}").json()["events"][0]["bracket"]
        assert public["champion"]["name"] == champion["name"]
        assert any(p["label"] == "Á quân" for p in public["placements"])

        client.patch(f"/api/open-tours/{tid}", headers=_auth(token), json={"status": "finished"})
        assert client.delete(f"{base}/{final['no']}", headers=_auth(token)).status_code == 409


def test_undo_draw_before_any_score():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Bốc Lại")
        tour = _tour(client, token, ids["Tú"], events=[{"name": "Đơn nam", "kind": "singles", "fee": 0}])
        tid, link, ev = tour["id"], tour["token"], tour["events"][0]["id"]
        for i, n in enumerate(("Một", "Hai", "Ba")):
            _register(client, link, ev, n, device=f"phone-{i}-undo")
        drawn = client.post(f"/api/open-tours/{tid}/events/{ev}/draw", headers=_auth(token), json={"only_paid": True}).json()
        assert drawn["events"][0]["bracket"]["teams"] == 3  # free event: nobody needs to pay
        undone = client.delete(f"/api/open-tours/{tid}/events/{ev}/draw", headers=_auth(token)).json()
        assert undone["events"][0]["drawn"] is False
        assert client.post(f"/api/open-tours/{tid}/events/{ev}/draw", headers=_auth(token), json={}).status_code == 200


def _send(client, hook, content, amount):
    SEPAY_ID[0] += 1
    body = {"id": SEPAY_ID[0], "gateway": "Vietcombank", "transactionDate": "2026-12-12 21:30:00", "accountNumber": "0011223344",
            "code": None, "content": content, "transferType": "in", "transferAmount": amount, "accumulated": 1,
            "referenceCode": f"FT{SEPAY_ID[0]}", "description": content}
    path = "/api/hooks/sepay/" + hook["webhook_url"].rsplit("/", 1)[1]
    return client.post(path, content=json.dumps(body), headers={"Authorization": f"Apikey {hook['api_key']}", "Content-Type": "application/json"})


def test_fees_marked_when_the_money_arrives():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Lệ Phí Tự Ghi")
        tour = _tour(client, token, ids["Tú"])
        link, doubles, singles = tour["token"], tour["events"][0]["id"], tour["events"][1]["id"]
        _register(client, link, doubles, "Vy", "Bảo", device="phone-club-12345")
        _register(client, link, singles, "Vy", device="phone-club-12345")
        other = _register(client, link, singles, "Nga", device="phone-nga-12345").json()["entry_id"]
        public = client.get(f"/api/public/open-tours/{link}").json()
        assert all("pay_code" not in e for ev in public["events"] for e in ev["entries"])

        res = client.post("/api/autopay/hooks", headers=_auth(token), json={"member_id": ids["Tú"]})
        hook = next(h for h in res.json()["hooks"] if h["member_id"] == ids["Tú"])
        public = client.get(f"/api/public/open-tours/{link}").json()
        code = public["events"][0]["entries"][0]["pay_code"]
        assert code.startswith("SP")

        _send(client, hook, f"{code} LP VY BAO", 150000)  # not enough for the 200k pair
        assert client.get(f"/api/public/open-tours/{link}").json()["events"][0]["entries"][0]["paid"] is False
        _send(client, hook, f"{code} LP VY BAO", 300000)  # pair + Vy's singles from the same phone
        public = client.get(f"/api/public/open-tours/{link}").json()
        paid = {e["name"]: e["paid"] for ev in public["events"] for e in ev["entries"]}
        assert paid == {"Vy & Bảo": True, "Vy": True, "Nga": False}
        assert "pay_code" not in public["events"][0]["entries"][0]
        with db_cursor() as cur:
            cur.execute("SELECT result FROM bank_events WHERE group_id = ? ORDER BY id", (tour_group(cur, link),))
            assert [r["result"] for r in cur.fetchall()] == ["partial", "matched"]
            cur.execute("SELECT paid_amount FROM open_tour_entries WHERE id = ?", (other,))
            assert cur.fetchone()["paid_amount"] == 0


def tour_group(cur, link):
    cur.execute("SELECT group_id FROM open_tours WHERE token = ?", (link,))
    return cur.fetchone()["group_id"]
