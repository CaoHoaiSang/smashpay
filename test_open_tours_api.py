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


@pytest.fixture(autouse=True)
def _open_tour_fees_on(monkeypatch):
    # Soát tiền 20/12/2026 (D17): paid open tournaments sit behind features.open_tour_fees
    # (off by default); these tests are about the fee flow itself.
    import monetization

    real = monetization.feature_on
    monkeypatch.setattr(routes, "feature_on", lambda name: True if name == "open_tour_fees" else real(name))


ADMIN_KEY = "open-tour-admin-key-2026"
DAY = (today_vn() + timedelta(days=14)).isoformat()
SEPAY_ID = [70000]


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    # A big free cap unless a test lowers it.
    monkeypatch.setattr(routes, "pro_settings", lambda: {"enabled": True, "tour_free_entries": 100, "tour_price": 199000})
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
    monkeypatch.setattr(routes, "pro_settings", lambda: {"enabled": True, "tour_free_entries": 3, "tour_price": 199000})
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


def test_fees_marked_when_the_money_arrives(monkeypatch):
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Lệ Phí Tự Ghi")
        tour = _tour(client, token, ids["Tú"])
        link, doubles, singles = tour["token"], tour["events"][0]["id"], tour["events"][1]["id"]
        _register(client, link, doubles, "Vy", "Bảo", device="phone-club-12345")
        _register(client, link, singles, "Vy", device="phone-club-12345")
        other = _register(client, link, singles, "Nga", device="phone-nga-12345").json()["entry_id"]
        public = client.get(f"/api/public/open-tours/{link}").json()
        assert all("pay_code" not in e for ev in public["events"] for e in ev["entries"])

        import api.routes_autopay as routes_autopay

        monkeypatch.setattr(routes_autopay, "feature_on", lambda name: name == "autopay")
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


def _fill(client, link, event_id, n, prefix, device_base="dev"):
    for i in range(n):
        res = _register(client, link, event_id, f"{prefix} {i + 1}", f"{prefix} bạn {i + 1}", device=f"{device_base}-{i:04d}-xxxx")
        assert res.status_code == 201, res.text


def _no_fee_tour(client, token, receiver, **extra):
    return _tour(
        client,
        token,
        receiver,
        events=[{"name": "Đôi nam", "kind": "doubles", "fee": 0}, {"name": "Đôi nam nữ", "kind": "doubles", "fee": 0}],
        **extra,
    )


def _score(client, token, tour_id, event_id, no, a, b):
    return client.put(f"/api/open-tours/{tour_id}/events/{event_id}/matches/{no}", headers=_auth(token), json={"score_a": a, "score_b": b})


def test_groups_then_knockout():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Vòng Bảng")
        tour = _no_fee_tour(client, token, ids["Tú"])
        ev = tour["events"][0]["id"]
        _fill(client, tour["token"], ev, 8, "Nam")
        bad = client.post(f"/api/open-tours/{tour['id']}/events/{ev}/draw", headers=_auth(token), json={"format": "groups", "groups": 3, "advance": 2})
        assert bad.status_code == 400  # 8 teams cannot make 3 groups of 3
        res = client.post(f"/api/open-tours/{tour['id']}/events/{ev}/draw", headers=_auth(token), json={"format": "groups", "groups": 2, "advance": 2})
        assert res.status_code == 200, res.text
        b = res.json()["events"][0]["bracket"]
        assert b["format"] == "groups" and b["advance"] == 2
        assert [g["name"] for g in b["groups"]] == ["A", "B"]
        assert all(len(g["rows"]) == 4 and len(g["matches"]) == 6 for g in b["groups"])
        assert b["progress"] == {"done": 0, "total": 12 + 2 + 1 + 1}  # 12 group, 2 semis, final, third place
        semis = [m for m in b["matches"] if m["stage"] == "ko"]
        assert {m["a_hint"] for m in semis} | {m["b_hint"] for m in semis} == {"Nhất bảng A", "Nhì bảng A", "Nhất bảng B", "Nhì bảng B"}
        tid = tour["id"]
        # Knockout matches wait for the groups.
        assert _score(client, token, tid, ev, semis[0]["no"], 21, 15).status_code == 409
        group_a = b["groups"][0]["matches"]
        for m in group_a:
            assert _score(client, token, tid, ev, m["no"], 21, 12).status_code == 200
        view = client.get(f"/api/open-tours/{tid}", headers=_auth(token)).json()["events"][0]["bracket"]
        ga = view["groups"][0]
        assert ga["done"] and [r["qualified"] for r in ga["rows"]] == [True, True, False, False]
        filled = {m.get("a_src"): m["a_name"] for m in view["matches"]} | {m.get("b_src"): m["b_name"] for m in view["matches"]}
        assert filled["A1"] == ga["rows"][0]["name"] and filled["A2"] == ga["rows"][1]["name"]
        for m in view["groups"][1]["matches"]:
            assert _score(client, token, tid, ev, m["no"], 18, 21).status_code == 200
        semi = next(m for m in client.get(f"/api/open-tours/{tid}", headers=_auth(token)).json()["events"][0]["bracket"]["matches"] if m["stage"] == "ko")
        assert _score(client, token, tid, ev, semi["no"], 21, 19).status_code == 200
        # A group result cannot change under a played knockout match, nor can the draw be undone.
        locked = _score(client, token, tid, ev, group_a[0]["no"], 10, 21)
        assert locked.status_code == 409 and str(semi["no"]) in locked.json()["detail"]
        assert client.delete(f"/api/open-tours/{tid}/events/{ev}/draw", headers=_auth(token)).status_code == 409
        assert client.delete(f"/api/open-tours/{tid}/events/{ev}/matches/{semi['no']}", headers=_auth(token)).status_code == 200
        assert _score(client, token, tid, ev, group_a[0]["no"], 10, 21).status_code == 200
        # The public page shows the same groups without anyone's contact.
        pub = client.get(f"/api/public/open-tours/{tour['token']}").json()
        assert pub["events"][0]["bracket"]["groups"][0]["rows"]


def test_court_schedule_and_csv_export():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Lịch Sân")
        tour = _no_fee_tour(client, token, ids["Tú"], courts=3, match_minutes=25)
        tid, link = tour["id"], tour["token"]
        men, mixed = tour["events"][0]["id"], tour["events"][1]["id"]
        _fill(client, link, men, 8, "Nam", "m")
        _fill(client, link, mixed, 6, "Mix", "x")
        # One player in both events: never on two courts at once.
        _register(client, link, mixed, "Nam 1", "Chi Mai", device="shared-0000-xxxx", contact="=HYPERLINK(1)")
        assert client.post(f"/api/open-tours/{tid}/events/{men}/draw", headers=_auth(token), json={"format": "groups", "groups": 2}).status_code == 200
        assert client.post(f"/api/open-tours/{tid}/events/{mixed}/draw", headers=_auth(token), json={}).status_code == 200
        view = client.get(f"/api/open-tours/{tid}", headers=_auth(token)).json()
        assert view["courts"] == 3 and view["match_minutes"] == 25
        rows = view["schedule"]
        assert len(rows) == 16 + 7  # Đôi nam: 12 group + 2 semis + final + third; Đôi nam nữ: 7 teams -> 6 + third
        assert [r["order"] for r in rows] == list(range(1, len(rows) + 1))
        slots = {}
        for r in rows:
            assert 1 <= r["court"] <= 3
            h, m = divmod(7 * 60 + 30 + r["turn"] * 25, 60)
            assert r["time"] == f"{h:02d}:{m:02d}"
            slots.setdefault(r["turn"], []).append(r)
        for same in slots.values():
            assert len(same) <= 3 and len({x["court"] for x in same}) == len(same)
            names = [x["a_name"] for x in same if x["a_name"]] + [x["b_name"] for x in same if x["b_name"]]
            assert sum("Nam 1" in n.split(" & ") for n in names) <= 1
        for ev in view["events"]:  # the time slot never replaces the bracket position
            ko = [m for m in ev["bracket"]["matches"] if m["stage"] != "third"]
            assert len({(m["round"], m["slot"]) for m in ko}) == len(ko)
            assert all("turn" in m and "court" in m for m in ko)
        men_rows = [r for r in rows if r["event_id"] == men]
        last_group = max(r["turn"] for r in men_rows if r["round_name"].startswith("Bảng"))
        assert all(r["turn"] > last_group for r in men_rows if not r["round_name"].startswith("Bảng"))
        # Excel export: BOM, Vietnamese headers, contact only here, formulas neutralised.
        res = client.get(f"/api/open-tours/{tid}/export.csv", headers=_auth(token))
        assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
        assert res.headers["content-disposition"].startswith('attachment; filename="danh-sach-vdv-')
        text = res.content.decode("utf-8")
        assert text.startswith("\ufeffNội dung,STT,VĐV 1")
        assert "'=HYPERLINK(1)" in text and "Chi Mai" in text
        assert len(text.strip().splitlines()) == 1 + 8 + 7
        sched = client.get(f"/api/open-tours/{tid}/export.csv?what=schedule", headers=_auth(token)).content.decode("utf-8")
        assert len(sched.strip().splitlines()) == 1 + len(rows) and "Nhất bảng A" in sched
        # Turning the courts off removes the plan.
        assert client.patch(f"/api/open-tours/{tid}", headers=_auth(token), json={"courts": 0}).status_code == 200
        assert client.get(f"/api/open-tours/{tid}", headers=_auth(token)).json()["schedule"] == []


def test_csv_needs_the_organiser():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Xuất File")
        other, _ = _group(client, "CLB Khác")
        tour = _no_fee_tour(client, token, ids["Tú"])
        assert client.get(f"/api/open-tours/{tour['id']}/export.csv").status_code == 401
        assert client.get(f"/api/open-tours/{tour['id']}/export.csv", headers=_auth(other)).status_code == 404
        assert client.get(f"/api/open-tours/{tour['id']}/export.csv?what=x", headers=_auth(token)).status_code == 422


def test_sponsors_labelled_and_limited():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Tài Trợ")
        sponsor = {"name": "Shop Vợt An Phú", "url": "https://example.com/shop", "note": "Giảm 10% cho VĐV"}
        tour = _no_fee_tour(client, token, ids["Tú"], sponsors=[sponsor])
        assert tour["sponsors"] == [sponsor] and tour["sponsor_limit"] == 1
        body = {k: tour[k] for k in ("title", "venue", "note", "points", "third_place")}
        body.update(
            date=tour["starts_on"],
            time=tour["start_time"],
            receiver_member_id=ids["Tú"],
            events=[{"id": e["id"], "name": e["name"], "kind": e["kind"], "fee": e["fee"], "max_entries": e["max_entries"]} for e in tour["events"]],
        )
        two = client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={**body, "sponsors": [sponsor, {"name": "Nước Suối X"}]})
        assert two.status_code == 402  # free tournaments show one sponsor
        bad = client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={**body, "sponsors": [{"name": "X", "url": "javascript:alert(1)"}]})
        assert bad.status_code == 400
        # Unlocked by the site owner: up to six.
        with db_cursor() as cur:
            cur.execute("UPDATE open_tours SET unlocked = 1 WHERE id = ?", (tour["id"],))
        ok = client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={**body, "sponsors": [sponsor, {"name": "Nước Suối X"}]})
        assert ok.status_code == 200, ok.text
        pub = client.get(f"/api/public/open-tours/{tour['token']}").json()
        assert [x["name"] for x in pub["sponsors"]] == ["Shop Vợt An Phú", "Nước Suối X"]
        assert pub["sponsors"][1]["url"] == ""
        # Locked again: the public page keeps to the free limit.
        with db_cursor() as cur:
            cur.execute("UPDATE open_tours SET unlocked = 0 WHERE id = ?", (tour["id"],))
        assert len(client.get(f"/api/public/open-tours/{tour['token']}").json()["sponsors"]) == 1


# ---------- Referee link /?trongtai= ----------

REF_A = "ref-phone-aaaa-1111"
REF_B = "ref-phone-bbbb-2222"


def _ref_tour(client, courts=3):
    """Đôi nam (4 pairs, one is Nam 1) and Đôi nam nữ (4 pairs, Nam 1 again), both drawn."""
    token, ids = _group(client, f"CLB Trọng Tài {courts}")
    tour = _no_fee_tour(client, token, ids["Tú"], courts=courts)
    tid, link = tour["id"], tour["token"]
    men, mixed = tour["events"][0]["id"], tour["events"][1]["id"]
    _fill(client, link, men, 4, "Nam", "rm")
    _register(client, link, mixed, "Nam 1", "Chi Mai", device="rx-shared-0000", contact="0909 111 222")
    _fill(client, link, mixed, 3, "Mix", "rx")
    for ev in (men, mixed):
        assert client.post(f"/api/open-tours/{tid}/events/{ev}/draw", headers=_auth(token), json={}).status_code == 200
    ref = client.post(f"/api/open-tours/{tid}/referee", headers=_auth(token), json={}).json()["ref_token"]
    return token, tour, men, mixed, ref


def _ref_get(client, ref, device=REF_A):
    return client.get(f"/api/ref/open-tours/{ref}", headers={"X-Device-Key": device})


def _ref_call(client, ref, ev, no, court, name="Trọng tài Hùng", device=REF_A):
    return client.post(f"/api/ref/open-tours/{ref}/events/{ev}/matches/{no}/call", json={"court": court, "referee": name, "device_key": device})


def _ref_score(client, ref, ev, no, a, b, name="Trọng tài Hùng", device=REF_A):
    return client.put(f"/api/ref/open-tours/{ref}/events/{ev}/matches/{no}", json={"score_a": a, "score_b": b, "referee": name, "device_key": device})


def _row(view, ev, no):
    return next(r for r in view["matches"] if r["event_id"] == ev and r["no"] == no)


def test_referee_link_is_separate_and_can_be_changed_or_turned_off():
    with TestClient(app) as client:
        token, tour, men, _mixed, ref = _ref_tour(client)
        tid = tour["id"]
        assert len(ref) == 10 and ref != tour["token"]
        # Same link again unless asked for a new one.
        assert client.post(f"/api/open-tours/{tid}/referee", headers=_auth(token), json={}).json()["ref_token"] == ref
        # Players never see the referee link; the public link is not a referee link.
        assert "ref_token" not in client.get(f"/api/public/open-tours/{tour['token']}").json()
        assert client.get(f"/api/ref/open-tours/{tour['token']}").status_code == 404
        assert client.get("/api/ref/open-tours/bad!token").status_code == 404
        other, _ = _group(client, "CLB Người Ngoài")
        assert client.post(f"/api/open-tours/{tid}/referee", headers=_auth(other), json={}).status_code == 404
        assert client.post(f"/api/open-tours/{tid}/referee", json={}).status_code == 401
        res = _ref_get(client, ref)
        assert res.status_code == 200
        view = res.json()
        assert view["courts"] == 3 and view["edit_window"] == routes.REF_EDIT_SECONDS
        assert [m["order"] for m in view["matches"] if m["order"] is not None] == sorted(m["order"] for m in view["matches"] if m["order"] is not None)
        # No contacts, no device keys, no internal tokens.
        text = res.text
        assert "0909 111 222" not in text and "rx-shared" not in text and "rm-0000" not in text and tour["token"] not in text
        # A new link stops the old one; turning it off stops both.
        new = client.post(f"/api/open-tours/{tid}/referee", headers=_auth(token), json={"rotate": True}).json()["ref_token"]
        assert new != ref and _ref_get(client, ref).status_code == 404 and _ref_get(client, new).status_code == 200
        off = client.delete(f"/api/open-tours/{tid}/referee", headers=_auth(token))
        assert off.status_code == 200 and off.json()["ref_token"] == ""
        assert _ref_get(client, new).status_code == 404
        assert _ref_call(client, new, men, 1, 1).status_code == 404


def test_referee_calls_matches_without_double_booking_courts_or_players():
    with TestClient(app) as client:
        token, tour, men, mixed, ref = _ref_tour(client, courts=3)
        view = _ref_get(client, ref).json()
        semis = [r for r in view["matches"] if r["event_id"] == men and r["stage"] == "ko"]
        final = next(r for r in view["matches"] if r["event_id"] == men and r["stage"] == "final")
        nam1 = next(r for r in semis if "Nam 1 &" in r["a_name"] or "Nam 1 &" in r["b_name"])
        other = next(r for r in semis if r is not nam1)
        mixed_nam1 = next(r for r in view["matches"] if r["event_id"] == mixed and r["ready"] and ("Nam 1 &" in r["a_name"] or "Nam 1 &" in r["b_name"]))
        # A name is needed so the organiser knows who called it.
        assert _ref_call(client, ref, men, nam1["no"], 1, name="  ").status_code == 400
        res = _ref_call(client, ref, men, nam1["no"], 1)
        assert res.status_code == 200, res.text
        row = _row(res.json(), men, nam1["no"])
        assert row["called_court"] == 1 and row["called_by"] == "Trọng tài Hùng" and row["called_at"]
        # Court 1 is taken; court 4 does not exist; the final has no teams yet.
        busy = _ref_call(client, ref, men, other["no"], 1)
        assert busy.status_code == 409 and f"trận {nam1['no']}" in busy.json()["detail"]
        assert _ref_call(client, ref, men, other["no"], 4).status_code == 400
        assert _ref_call(client, ref, men, final["no"], 2).status_code == 409
        # Nam 1 plays both events: not on two courts at once.
        clash = _ref_call(client, ref, mixed, mixed_nam1["no"], 2)
        assert clash.status_code == 409 and "Nam 1 đang đánh ở sân 1" in clash.json()["detail"]
        assert _row(_ref_get(client, ref).json(), mixed, mixed_nam1["no"])["busy"] == {"court": 1, "who": "Nam 1"}
        # Two referees calling the same match: the second hears where it went; moving is explicit.
        twice = _ref_call(client, ref, men, nam1["no"], 3, name="Trọng tài Lan", device=REF_B)
        assert twice.status_code == 409 and "sân 1 (Trọng tài Hùng)" in twice.json()["detail"]
        moved = client.post(
            f"/api/ref/open-tours/{ref}/events/{men}/matches/{nam1['no']}/call",
            json={"court": 3, "referee": "Trọng tài Hùng", "device_key": REF_A, "move": True},
        )
        assert _row(moved.json(), men, nam1["no"])["called_court"] == 3
        assert _ref_call(client, ref, men, nam1["no"], 3).status_code == 200  # same court again: fine
        assert _ref_call(client, ref, men, other["no"], 1).status_code == 200
        # Players see the court on the public page; only the organiser sees who called it.
        pub = client.get(f"/api/public/open-tours/{tour['token']}").json()
        pub_match = next(m for m in pub["events"][0]["bracket"]["matches"] if m["no"] == nam1["no"])
        assert pub_match["called_court"] == 3 and "called_by" not in pub_match
        assert next(r for r in pub["schedule"] if r["event_id"] == men and r["no"] == nam1["no"])["called_court"] == 3
        mine = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        assert next(m for m in mine["events"][0]["bracket"]["matches"] if m["no"] == nam1["no"])["called_by"] == "Trọng tài Hùng"
        # Uncall frees the players.
        un = client.post(f"/api/ref/open-tours/{ref}/events/{men}/matches/{nam1['no']}/uncall", json={"device_key": REF_A})
        assert un.status_code == 200 and _row(un.json(), men, nam1["no"])["called_court"] is None
        assert _ref_call(client, ref, mixed, mixed_nam1["no"], 2).status_code == 200


def test_referee_scores_and_may_fix_only_their_own_recent_score(monkeypatch):
    with TestClient(app) as client:
        token, tour, men, _mixed, ref = _ref_tour(client)
        tid = tour["id"]
        view = _ref_get(client, ref).json()
        s1, s2 = [r for r in view["matches"] if r["event_id"] == men and r["stage"] == "ko"]
        final = next(r for r in view["matches"] if r["event_id"] == men and r["stage"] == "final")
        assert _ref_call(client, ref, men, s1["no"], 2).status_code == 200
        assert _ref_score(client, ref, men, s1["no"], 15, 15).status_code == 400
        assert _ref_score(client, ref, men, final["no"], 21, 10).status_code == 409  # no teams yet
        res = _ref_score(client, ref, men, s1["no"], 21, 17)
        assert res.status_code == 200, res.text
        row = _row(res.json(), men, s1["no"])
        assert (row["score_a"], row["score_b"]) == (21, 17) and row["scored_by"] == "Trọng tài Hùng"
        assert row["called_court"] is None and 0 < row["edit_seconds"] <= routes.REF_EDIT_SECONDS
        assert "dev" not in json.dumps(row) and REF_A not in res.text
        # The winner moved on to the final.
        assert _row(res.json(), men, final["no"])["a_name"] or _row(res.json(), men, final["no"])["b_name"]
        # Same phone may fix it; another phone may not, and sees no countdown.
        assert _ref_score(client, ref, men, s1["no"], 21, 18).status_code == 200
        assert "edit_seconds" not in _row(_ref_get(client, ref, REF_B).json(), men, s1["no"])
        blocked = _ref_score(client, ref, men, s1["no"], 10, 21, device=REF_B)
        assert blocked.status_code == 403 and "21–18" in blocked.json()["detail"]
        # After the window only the organiser can change it.
        monkeypatch.setattr(routes, "REF_EDIT_SECONDS", -1)
        assert _ref_score(client, ref, men, s1["no"], 21, 19).status_code == 403
        assert "edit_seconds" not in _row(_ref_get(client, ref).json(), men, s1["no"])
        monkeypatch.setattr(routes, "REF_EDIT_SECONDS", 600)
        # The organiser's score is theirs: a referee cannot overwrite it, and the call ends.
        assert _ref_call(client, ref, men, s2["no"], 1).status_code == 200
        assert _score(client, token, tid, men, s2["no"], 21, 9).status_code == 200
        row2 = _row(_ref_get(client, ref).json(), men, s2["no"])
        assert row2["scored_by"] == "Ban tổ chức" and row2["called_court"] is None
        assert _ref_score(client, ref, men, s2["no"], 9, 21).status_code == 403
        mine = client.get(f"/api/open-tours/{tid}", headers=_auth(token)).json()
        by = {m["no"]: m.get("scored_by") for m in mine["events"][0]["bracket"]["matches"]}
        assert by[s1["no"]] == "Trọng tài Hùng" and by[s2["no"]] == "Ban tổ chức"
        # Clearing a score lets a referee enter it again.
        assert client.delete(f"/api/open-tours/{tid}/events/{men}/matches/{s2['no']}", headers=_auth(token)).status_code == 200
        assert _ref_score(client, ref, men, s2["no"], 21, 11, device=REF_B).status_code == 200
        # A finished tournament is locked for referees.
        assert client.patch(f"/api/open-tours/{tid}", headers=_auth(token), json={"status": "finished"}).status_code == 200
        assert _ref_score(client, ref, men, final["no"], 21, 15).status_code == 409
        assert _ref_call(client, ref, men, final["no"], 1).status_code == 409
        with db_cursor() as cur:
            # Usage events are plain counts (20/12/2026), never tied to the group.
            cur.execute(
                "SELECT COUNT(*) AS n FROM monetization_events WHERE event_type = 'open_tour_ref' AND group_id = ?",
                (tour_group(cur, tour["token"]),),
            )
            assert cur.fetchone()["n"] == 0
            cur.execute("SELECT target_id, COUNT(*) AS n FROM monetization_events WHERE event_type = 'open_tour_ref' GROUP BY target_id")
            got = {r["target_id"]: r["n"] for r in cur.fetchall()}
            assert got.get("link", 0) >= 1 and got.get("score", 0) >= 2
