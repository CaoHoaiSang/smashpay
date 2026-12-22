"""Đợt 2 (19/12/2026): Hộ chiếu trình độ, Thử thách tháng có nhà tài trợ, Mua chung cầu theo thùng,
Báo cáo thị trường ẩn danh."""

import os
import tempfile
import unittest
from datetime import date, datetime

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-wave2-")

import pytest
from fastapi.testclient import TestClient

import api.routes_challenge as challenge_routes
import api.routes_group_buy as buy_routes
import api.routes_market as market_routes
import api.routes_passport as passport_routes
import api.routes_signups as signup_routes
import challenge as chl
import group_buy as gb
import level_passport as lp
import market_report as mr
from api.deps import reset_limiters
from api.routes_groups import _BACKUP_EMPTY_TABLES, _BACKUP_SECRET_COLUMNS
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "wave2-test-admin-key"
APP = {"X-SmashPay-App": "1"}


# ---------------- pure functions ----------------


class PassportMathTests(unittest.TestCase):
    def test_two_sources_that_agree_are_sure_and_disagreeing_ones_give_a_range(self):
        both = lp.combine("TB+", {"level": "TB+"}, "TB+")
        self.assertEqual((both["level"], both["sure"], both["agree"], both["label"]), ("TB+", True, 3, "TB+"))
        apart = lp.combine("TB+", {"level": "TB"}, "K")
        self.assertEqual((apart["level"], apart["low"], apart["high"], apart["sure"], apart["label"]), ("", "TB", "TB+", False, "TB – TB+"))
        one = lp.combine("", {"level": "TBK"})
        self.assertEqual((one["label"], one["sure"], one["sources"]), ("TBK", False, 1))
        self.assertEqual(lp.combine("", None, "K")["label"], "")  # their own pick alone is not a passport

    def test_the_seed_follows_the_groups_own_scale_until_five_matches(self):
        self.assertEqual(lp.seed_rating("TB+", "TB"), 1100)
        self.assertEqual(lp.seed_rating("TB", "TBK"), 800)
        self.assertEqual(lp.pairing_rating(1024, 2, "TB+", "TB"), 1124)
        self.assertEqual(lp.pairing_rating(1024, 5, "TB+", "TB"), 1024)
        self.assertEqual(lp.pairing_rating(990, 0, "", "TB"), 990)


class ChallengeMathTests(unittest.TestCase):
    def _r(self, sid, gid, day, mine=True, devices=4):
        return {"session_id": sid, "group_id": gid, "day": date(2027, 4, day), "mine": mine, "devices": {f"d{sid}-{i}" for i in range(devices)}}

    def test_each_evening_says_why_it_counts_or_not(self):
        rows = [
            self._r(1, 10, 1),
            self._r(2, 10, 2, mine=False),
            self._r(3, 10, 3, devices=2),
            self._r(4, 20, 3),
            self._r(5, 20, 3),  # same day as 4
            self._r(6, 30, 4),  # a third group
            self._r(7, 10, 5),
        ]
        out = chl.count(rows)
        self.assertEqual(out["count"], 3)
        self.assertEqual([s["status"] for s in out["sessions"]], ["counted", "no_checkin", "need_checkins", "counted", "same_day", "other_group", "counted"])

    def test_the_same_four_phones_every_time_goes_to_the_owner(self):
        same = {"a", "b", "c", "d"}
        rows = [{"session_id": i, "group_id": 1, "day": date(2027, 4, i), "mine": True, "devices": same} for i in range(1, 4)]
        found = chl.checks({"count": 3, "goal": 3, "prior": 5, "repeated": chl.repeated_sets(chl.count(rows)["sessions"]), "shared_devices": 0})
        self.assertFalse(chl.ready(found))
        self.assertEqual([c["key"] for c in found if not c["ok"]], ["same_phones"])

    def test_codes_are_cleaned_and_paperwork_comes_first(self):
        self.assertEqual(chl.clean_codes("AB-12\n  CDE-345 \nx\nCDE-345\nbad code!\n"), ["AB-12", "CDE-345"])
        missing = [c["key"] for c in chl.open_checks({"month": "2027-04"}, 0, date(2027, 4, 1)) if not c["ok"]]
        self.assertEqual(missing, ["contract", "notice", "codes", "terms"])


class GroupBuyMathTests(unittest.TestCase):
    def test_a_type_ships_only_when_a_box_is_full(self):
        items = [{"id": 1, "box_tubes": 50}, {"id": 2, "box_tubes": 50}]
        orders = [
            {"item_id": 1, "tubes": 30, "status": "ordered"},
            {"item_id": 1, "tubes": 25, "status": "ordered"},
            {"item_id": 2, "tubes": 10, "status": "ordered"},
            {"item_id": 2, "tubes": 45, "status": "cancelled"},
        ]
        self.assertEqual(gb.full(items, orders), {1: True, 2: False})
        self.assertEqual(gb.totals(orders)[1], {"tubes": 55, "groups": 2})
        self.assertEqual(gb.fee([{**o, "status": "confirmed"} for o in orders[:2]], {1: 230000}, 3), 379500)

    def test_phone_numbers_and_closing_time(self):
        self.assertEqual(gb.clean_phone("+84 912 345 678"), "0912345678")
        self.assertEqual(gb.clean_phone("12345"), "")
        self.assertEqual(gb.mask_phone("0912345678"), "09•• ••• 678")
        self.assertTrue(gb.closed("2027-04-02 20:00", datetime(2027, 4, 2, 20, 0)))
        self.assertFalse(gb.closed("2027-04-02 20:00", datetime(2027, 4, 2, 19, 59)))


class MarketMathTests(unittest.TestCase):
    def test_small_cells_are_hidden_and_each_group_counts_once(self):
        prices = [{"cluster": c, "brand_key": "tc", "brand": "Thành Công", "price": 220000 + c * 1000} for c in range(10)]
        prices += [{"cluster": 0, "brand_key": "tc", "brand": "Thành Công", "price": 900000}] * 20  # one big group cannot set the price
        prices += [{"cluster": c, "brand_key": "yonex", "brand": "Yonex", "price": 500000} for c in range(3)]
        out = mr.brand_prices(prices, 10)
        tc = next(p for p in out if p["brand"] == "Thành Công")
        self.assertEqual((tc["groups"], tc["hidden"]), (10, False))
        self.assertLess(tc["median"], 240000)
        yonex = next(p for p in out if p["brand"] == "Yonex")
        self.assertTrue(yonex["hidden"])
        self.assertNotIn("median", yonex)
        share = mr.brand_share([{"cluster": c, "brand_key": "tc", "brand": "Thành Công"} for c in range(10)] + [{"cluster": c, "brand_key": "y", "brand": "Yonex"} for c in range(2)], 10)
        self.assertEqual([b["brand"] for b in share["brands"]], ["Thành Công", mr.OTHER])
        text = mr.to_csv(mr.build("2027-04", prices, [], [], 10, 10))
        self.assertIn("Thành Công", text)
        self.assertNotIn("Yonex", text)


# ---------------- API ----------------


@pytest.fixture()
def fresh(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    yield monkeypatch
    reset_limiters()


def _auth(token, device=None):
    h = {"Authorization": f"Bearer {token}"}
    if device:
        h["X-Device-Key"] = device
    return h


def _group(client, name, members):
    made = client.post("/api/groups", json={"name": name}).json()
    token = made["token"]
    ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in members]
    return token, made["group"]["id"], ids


def _account(name, group_id=None, member_id=None):
    with db_cursor() as cur:
        cur.execute("INSERT INTO accounts (name, created_at) VALUES (?, '2026-11-03 10:00:00')", (name,))
        acc = cur.lastrowid
        if group_id:
            cur.execute(
                "INSERT INTO name_claims (group_id, account_id, member_id, status, created_at, decided_at) VALUES (?, ?, ?, 'approved', '2026-11-03', '2026-11-04 10:00:00')",
                (group_id, acc, member_id),
            )
    return acc


def _session(client, token, day, ids):
    return client.post("/api/sessions", headers=_auth(token), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids}).json()["session"]["id"]


def _checkins(sid, pairs, day):
    with db_cursor() as cur:
        for mid, phone in pairs:
            cur.execute(
                "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, ?, 0, '')",
                (sid, mid, phone, f"{day} 20:00:00"),
            )


def test_passport_travels_only_when_ticked_and_shared_and_feeds_pairing(fresh):
    with TestClient(app) as client:
        a_tok, a_id, (an, binh) = _group(client, "CLB Nhà Hộ Chiếu", ["An", "Bình"])
        for i in range(6):  # different scores: the same score within 2 minutes is one match
            assert client.post("/api/matches", headers=_auth(a_tok), json={"side_a": [an], "side_b": [binh], "set_scores": [[21, 10 + i]], "points": 21}).status_code in (200, 201)
        acc = _account("Người Hộ Chiếu", a_id, an)
        for mod in (passport_routes, signup_routes):
            fresh.setattr(mod, "login_account_id", lambda request: acc)

        mine = client.get("/api/profile/passport").json()
        assert mine["elo"]["matches"] == 6 and mine["label"] == "TB+" and mine["share"] is False and mine["sure"] is False
        assert client.put("/api/profile/passport", json={"share": True}).status_code == 403  # no app header
        assert client.put("/api/profile/passport", headers=APP, json={"share": True}).json()["share"] is True

        b_tok, b_id, (host,) = _group(client, "CLB Khách Hộ Chiếu", ["Chủ"])
        sheet = client.post("/api/signups", headers=_auth(b_tok), json={"title": "Cầu tối", "date": date.today().isoformat(), "time": "19:00", "slots": 10}).json()
        token = sheet["token"]
        client.post(f"/api/public/signups/{token}/entries", json={"name": "Minh", "device_key": "minh-phone-0001", "passport": True})
        client.post(f"/api/public/signups/{token}/entries", json={"name": "Lan", "device_key": "lan-phone-00001"})
        public = client.get(f"/api/public/signups/{token}").json()
        assert "passport" not in str(public)
        view = next(s for s in client.get("/api/signups", headers=_auth(b_tok)).json() if s["token"] == token)
        minh = next(e for e in view["going"] if e["name"] == "Minh")
        lan = next(e for e in view["going"] if e["name"] == "Lan")
        assert minh["passport"]["label"] == "TB+" and minh["level"] == "TB+" and minh["level_from"] == "passport"
        assert lan["passport"] is None
        detail = client.get(f"/api/signups/{view['id']}/entries/{minh['id']}/passport", headers=_auth(b_tok)).json()
        assert detail["for_date"].startswith(date.today().isoformat())
        assert (detail["seed"], detail["matches"]) == (1100, 6) and "Nhà Hộ Chiếu" not in str(detail) and "group_id" not in detail

        made = client.post(f"/api/signups/{view['id']}/session", headers=_auth(b_tok)).json()
        sid = made["session"]["session"]["id"]
        with db_cursor() as cur:
            cur.execute("SELECT id, passport_account, passport_level FROM members WHERE group_id = ? AND name = 'Minh'", (b_id,))
            row = cur.fetchone()
        minh_id = int(row["id"])
        assert (row["passport_account"], row["passport_level"]) == (acc, "TB+")
        plan = client.post("/api/matches/pairing", headers=_auth(b_tok), json={"player_ids": [minh_id, host], "mode": "singles"}).json()
        court = plan["courts"][0]
        rated = {p["id"]: p for p in court["side_a"] + court["side_b"]}
        assert rated[minh_id]["rating"] == 1100 and rated[minh_id]["passport"] == "TB+"

        # Votes of the visited group count toward the passport: two sources agree → sure.
        with db_cursor() as cur:
            for i in range(3):
                cur.execute(
                    "INSERT INTO level_votes (session_id, guest_member_id, voter_member_id, device_hash, shown_level, vote, implied, created_at) VALUES (?, ?, ?, ?, 'TB+', 'right', 'TB+', '2026-12-01')",
                    (sid, minh_id, 9000 + i, f"voter-{i}"),
                )
        again = client.get("/api/profile/passport").json()
        assert (again["crowd"]["votes"], again["crowd"]["groups"], again["sure"]) == (3, 1, True)

        assert client.put("/api/profile/passport", headers=APP, json={"share": False}).status_code == 200
        view = next(s for s in client.get("/api/signups", headers=_auth(b_tok)).json() if s["id"] == view["id"])
        assert all(e.get("passport") is None for e in view["going"])
        assert client.get(f"/api/signups/{view['id']}/entries/{minh['id']}/passport", headers=_auth(b_tok)).status_code == 404
    assert "passport_account" in _BACKUP_SECRET_COLUMNS


def test_votes_from_a_group_sharing_the_home_groups_phones_do_not_count(fresh):
    with TestClient(app) as client:
        a_tok, a_id, a_ids = _group(client, "CLB Gốc Phiếu", ["An", "Bình", "Chi", "Dũng"])
        c_tok, c_id, c_ids = _group(client, "CLB Bạn Phiếu", ["Mai", "Bình", "Chi", "Dũng"])
        day = date.today().isoformat()
        phones = [f"same-ph-{i}" for i in range(4)]
        for tok, ids in ((a_tok, a_ids), (c_tok, c_ids)):
            sid = _session(client, tok, day, ids)
            _checkins(sid, list(zip(ids, phones)), day)
        acc = _account("Người Gian", a_id, a_ids[0])
        fresh.setattr(passport_routes, "login_account_id", lambda request: acc)
        with db_cursor() as cur:
            cur.execute("UPDATE members SET passport_account = ? WHERE id = ?", (acc, c_ids[0]))
            cur.execute("SELECT id FROM sessions WHERE group_id = ? LIMIT 1", (c_id,))
            sid = cur.fetchone()["id"]
            for i in range(3):
                cur.execute(
                    "INSERT INTO level_votes (session_id, guest_member_id, voter_member_id, device_hash, shown_level, vote, implied, created_at) VALUES (?, ?, ?, ?, 'TB', 'higher', 'K', '2026-12-01')",
                    (sid, c_ids[0], 9100 + i, f"pal-{i}"),
                )
        crowd = client.get("/api/profile/passport").json()["crowd"]
        assert crowd["votes"] == 0 and crowd["level"] == ""


def _challenge_group(client, name, phones_for):
    """A group with 4 evenings in March and 8 in April; phones_for(i) -> [(member index, phone)]."""
    tok, gid, ids = _group(client, name, ["An", "Bình", "Chi", "Dũng", "Em", "Phương"])
    for d in (3, 10, 17, 24):
        # Rà 20/12/2026 (F06): evenings before the month count only with the player's own QR check-in.
        day = f"2027-03-{d:02d}"
        sid = _session(client, tok, day, ids[:4])
        _checkins(sid, [(ids[m], f"{name}-mar-{m}") for m in range(4)], day)
    for i in range(8):
        day = f"2027-04-{i + 1:02d}"
        pairs = phones_for(i)
        sid = _session(client, tok, day, [ids[m] for m, _ in pairs])
        _checkins(sid, [(ids[m], p) for m, p in pairs], day)
    return tok, gid, ids


def test_monthly_challenge_counts_qr_evenings_and_gives_codes_or_asks_the_owner(fresh):
    fresh.setattr(challenge_routes, "today_vn", lambda: date(2027, 4, 20))
    admin = {"X-Admin-Key": ADMIN_KEY}
    with TestClient(app) as client:
        # Different people each evening: passes every check.
        tag = "chg-vary"
        _, g1, ids1 = _challenge_group(client, "CLB Thử Thách Một", lambda i: [(0, f"{tag}-0")] + [(1 + (i + k) % 5, f"{tag}-{1 + (i + k) % 5}") for k in range(3)])
        # The same four phones every evening: goes to the owner.
        tag2 = "chg-same"
        _, g2, ids2 = _challenge_group(client, "CLB Thử Thách Hai", lambda i: [(m, f"{tag2}-{m}") for m in range(4)])
        acc1 = _account("Người Một", g1, ids1[0])
        acc2 = _account("Người Hai", g2, ids2[0])
        acc3 = _account("Người Mới")

        body = {"month": "2027-04", "goal": 8, "sponsor": "Phượng Hoàng", "prize": "Mã giảm 100.000đ", "valid_until": "2027-05-31"}
        saved = client.put("/api/admin/challenges", headers=admin, json=body).json()
        cid = saved["id"]
        assert client.post(f"/api/admin/challenges/{cid}/status", headers=admin, json={"status": "open"}).status_code == 409
        client.post(f"/api/admin/challenges/{cid}/codes", headers=admin, json={"codes": "PHG-0001\nPHG-0002"})
        client.put("/api/admin/challenges", headers=admin, json={**body, "contract_on": "2027-03-20", "notice_no": "123/TB-SCT", "terms_url": "https://example.com/the-le"})
        assert client.post(f"/api/admin/challenges/{cid}/status", headers=admin, json={"status": "open"}).status_code == 200

        fresh.setattr(challenge_routes, "login_account_id", lambda request: None)
        anon = client.get("/api/challenge").json()
        assert anon["challenge"]["goal"] == 8 and anon["entry"] is None
        assert client.post(f"/api/challenge/{cid}/join", headers=APP).status_code == 403

        fresh.setattr(challenge_routes, "login_account_id", lambda request: acc3)
        assert client.post(f"/api/challenge/{cid}/join", headers=APP).status_code == 403  # holds no name, no evenings before

        fresh.setattr(challenge_routes, "login_account_id", lambda request: acc1)
        joined = client.post(f"/api/challenge/{cid}/join", headers=APP).json()
        assert joined["entry"]["status"] == "given" and joined["entry"]["count"] == 8
        assert joined["codes"][0]["code"] == "PHG-0001"

        fresh.setattr(challenge_routes, "login_account_id", lambda request: acc2)
        held = client.post(f"/api/challenge/{cid}/join", headers=APP).json()
        assert held["entry"]["status"] == "review" and held["codes"] == []
        listed = client.get("/api/admin/challenges", headers=admin).json()["challenges"]
        listed = next(c for c in listed if c["id"] == cid)
        review = listed["review"][0]
        assert [c["key"] for c in review["checks"] if not c["ok"]] == ["same_phones"]
        assert "Người Hai" not in str(listed)
        assert client.post(f"/api/admin/challenges/entries/{review['id']}/give", headers=admin).status_code == 200
        assert client.get("/api/challenge").json()["codes"][0]["code"] == "PHG-0002"

        fresh.setattr(challenge_routes, "login_account_id", lambda request: acc3)
        out = client.post(f"/api/challenge/{cid}/join", headers=APP)
        assert out.status_code == 409 and "hết suất" in out.json()["detail"]


def test_group_buy_needs_the_switch_consent_and_ships_full_boxes_only(fresh):
    admin = {"X-Admin-Key": ADMIN_KEY}
    with TestClient(app) as client:
        a_tok, a_id, _ = _group(client, "CLB Mua Chung Một", ["Hoàng"])
        b_tok, b_id, _ = _group(client, "CLB Mua Chung Hai", ["Lan"])
        fresh.setattr(buy_routes, "feature_on", lambda name: False)
        assert client.get("/api/group-buy", headers=_auth(a_tok)).json() == {"enabled": False}
        fresh.setattr(buy_routes, "feature_on", lambda name: name == "group_buy")

        rnd = client.put(
            "/api/admin/group-buy/rounds",
            headers=admin,
            json={"seller": "Minh Phát", "fee_pct": 3, "close_at": "2099-12-26 20:00", "items": [{"brand": "Thành Công 3 sao", "price_per_tube": 230000, "box_tubes": 50}, {"brand": "Kumpoo K11", "price_per_tube": 255000, "box_tubes": 50}]},
        ).json()
        rid = rnd["id"]
        tc, kp = [i["id"] for i in rnd["items"]]
        assert client.post(f"/api/admin/group-buy/rounds/{rid}/open", headers=admin).status_code == 409  # no legal seller details
        client.put("/api/admin/group-buy/rounds", headers=admin, json={"id": rid, "seller": "Minh Phát", "seller_legal": "Công ty TNHH Minh Phát", "seller_tax": "0101234567", "fee_pct": 3, "close_at": "2099-12-26 20:00", "items": [{"id": tc, "brand": "Thành Công 3 sao", "price_per_tube": 230000, "box_tubes": 50}, {"id": kp, "brand": "Kumpoo K11", "price_per_tube": 255000, "box_tubes": 50}]})
        assert client.post(f"/api/admin/group-buy/rounds/{rid}/open", headers=admin).status_code == 200

        order = {"round_id": rid, "item_id": tc, "tubes": 30, "venue": "Sân Cầu Giấy", "recipient": "Hoàng", "phone": "0912 345 678", "consent": False}
        assert client.post("/api/group-buy/orders", headers=_auth(a_tok), json=order).status_code == 400
        assert client.post("/api/group-buy/orders", headers=_auth(a_tok), json={**order, "consent": True, "phone": "123"}).status_code == 400
        placed = client.post("/api/group-buy/orders", headers=_auth(a_tok), json={**order, "consent": True})
        assert placed.status_code == 201
        assert placed.json()["round"]["order"]["phone"] == "09•• ••• 678"
        client.post("/api/group-buy/orders", headers=_auth(b_tok), json={**order, "item_id": tc, "tubes": 25, "recipient": "Lan", "phone": "0987654321", "consent": True})
        client.post("/api/group-buy/orders", headers=_auth(b_tok), json={**order, "item_id": kp, "tubes": 10, "recipient": "Lan", "phone": "0987654321", "consent": True})
        mine_b = client.get("/api/group-buy", headers=_auth(b_tok)).json()["round"]
        assert mine_b["order"]["item_id"] == kp and mine_b["order"]["tubes"] == 10  # one order per group: changed, not added
        client.post("/api/group-buy/orders", headers=_auth(b_tok), json={**order, "item_id": tc, "tubes": 25, "recipient": "Lan", "phone": "0987654321", "consent": True})

        closed = client.post(f"/api/admin/group-buy/rounds/{rid}/close", headers=admin).json()
        assert {o["group_id"]: o["status"] for o in closed["orders"]} == {a_id: "confirmed", b_id: "confirmed"}
        assert closed["fee"] == round(55 * 230000 * 0.03)
        assert any(o["phone"] == "0912345678" for o in closed["orders"])  # the site owner sends the list

        client.post(f"/api/admin/group-buy/rounds/{rid}/delivered", headers=admin)
        oid = client.get("/api/group-buy", headers=_auth(a_tok)).json()["round"]["order"]["id"]
        got = client.post(f"/api/group-buy/orders/{oid}/received", headers=_auth(a_tok)).json()
        assert got["prefill"] == {"brand": "Thành Công 3 sao", "tubes": 30, "per_tube": 12, "price_per_tube": 230000, "bought_on": got["prefill"]["bought_on"]}

        fresh.setattr(buy_routes, "today_vn", lambda: date(2100, 3, 1))
        client.get("/api/admin/group-buy", headers=admin)
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM group_buy_orders WHERE round_id = ? AND phone != ''", (rid,))
            assert cur.fetchone()["n"] == 0
    assert "group_buy_orders" in _BACKUP_EMPTY_TABLES


def test_the_site_owner_can_switch_group_buy_on_from_the_admin_page(fresh):
    import monetization

    admin = {"X-Admin-Key": ADMIN_KEY}
    with TestClient(app) as client:
        cfg = client.get("/api/admin/monetization", headers=admin).json()["config"]
        cfg["features"] = {**cfg.get("features", {}), "group_buy": True}
        assert client.put("/api/admin/monetization", headers=admin, json=cfg).status_code == 200
        assert monetization.feature_on("group_buy") is True
        cfg["features"]["group_buy"] = False
        client.put("/api/admin/monetization", headers=admin, json=cfg)
        assert monetization.feature_on("group_buy") is False


def test_market_report_reads_only_sharing_groups_and_hides_small_cells(fresh, monkeypatch):
    from api import routes_market

    admin = {"X-Admin-Key": ADMIN_KEY}
    month = "2026-11"
    with TestClient(app) as client:
        # Off (the default) until a lawyer has read it: nothing is read, nothing can be downloaded.
        assert client.get(f"/api/admin/market-report?month={month}", headers=admin).json()["off"] is True
        assert client.get(f"/api/admin/market-report.csv?month={month}", headers=admin).status_code == 409
        assert client.get(f"/api/admin/market-report/print?month={month}", headers=admin).status_code == 409
        monkeypatch.setattr(routes_market, "feature_on", lambda name: name == "market_report")
        made = []
        for i in range(11):
            tok, gid, ids = _group(client, f"CLB Thị Trường {i}", ["An", "Bình"])
            made.append((tok, gid))
            with db_cursor() as cur:
                cur.execute(
                    "INSERT INTO shuttle_batches (group_id, bought_on, brand, tubes, per_tube, price_per_tube) VALUES (?, ?, ?, 2, 12, ?)",
                    (gid, f"{month}-05", "Thành Công 3 sao" if i % 2 == 0 else "thành công 3 SAO", 220000 + i * 1000),
                )
                if i < 3:
                    cur.execute(
                        "INSERT INTO shuttle_batches (group_id, bought_on, brand, tubes, per_tube, price_per_tube) VALUES (?, ?, 'Yonex AS-02', 1, 12, 560000)",
                        (gid, f"{month}-06"),
                    )
        # Rà 20/12/2026 (E5): off until the group turns it on — the first ten turn it on, the last one does not.
        assert client.get("/api/group/features", headers=_auth(made[0][0])).json()["features"]["share_data"] is False
        for tok, _gid in made[:-1]:
            assert client.put("/api/group/features", headers=_auth(tok), json={"features": {"share_data": True}}).json()["features"]["share_data"] is True
        tok, gid = made[-1]
        assert client.get("/api/admin/market-report", params={"month": month}).status_code in (401, 403)
        rep = client.get("/api/admin/market-report", headers=admin, params={"month": month}).json()
        tc = next(p for p in rep["prices"] if p["brand"].lower().startswith("thành công"))
        assert tc["groups"] >= 10 and not tc["hidden"]
        yonex = next(p for p in rep["prices"] if p["brand"] == "Yonex AS-02")
        assert yonex["hidden"] and "median" not in yonex
        csv_text = client.get("/api/admin/market-report.csv", headers=admin, params={"month": month}).text
        assert "Yonex" not in csv_text and "CLB" not in csv_text
        page = client.get("/api/admin/market-report/print", headers=admin, params={"month": month})
        assert page.status_code == 200 and "Báo cáo thị trường" in page.text and "CLB" not in page.text
