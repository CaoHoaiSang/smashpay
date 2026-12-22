"""Đợt 3 — Shop gần sân + KiotViet (mẫu SH1–SH4). Pure rules (shop_offers.py) and the flow through
the API: the switch closes every door; the shop page opens only for the approved owner's login;
the KiotViet secret is sealed and never comes back; stock older than 30 minutes is not shown;
holds expire, the shop sees the phone only when the holder agreed, nobody pays SmashPay."""
import json
import os
import tempfile
import unittest
from datetime import datetime, time, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-shops-")

import pytest
from fastapi.testclient import TestClient

import shop_offers as so
from api import kiotviet, routes_shops
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "shops-admin-key-1234567890"
APP = {"X-SmashPay-App": "1"}
SECRET = "kv-secret-value-9988"
KV = {
    "data": [
        {"id": 101, "code": "TC3", "name": "Cầu lông Thành Công 3 sao", "basePrice": 240000, "unit": "ống",
         "inventories": [{"branchId": 1, "onHand": 20, "reserved": 0}, {"branchId": 2, "onHand": 4, "reserved": 0}]},
        {"id": 102, "code": "K11", "name": "Ống cầu Kumpoo K11", "basePrice": 265000, "inventories": [{"branchId": 1, "onHand": 6}]},
        {"id": 103, "code": "QC", "name": "Quấn cán vợt Yonex", "basePrice": 35000, "inventories": [{"branchId": 1, "onHand": 40}]},
        {"id": 104, "code": "X", "name": "", "basePrice": 1000},
    ],
    "total": 4,
}


class PureRulesTest(unittest.TestCase):
    def test_parse_and_kinds(self):
        rows = so.parse_products(KV)
        self.assertEqual([r["name"] for r in rows], ["Cầu lông Thành Công 3 sao", "Ống cầu Kumpoo K11", "Quấn cán vợt Yonex"])
        self.assertEqual(rows[0]["on_hand"], 24)
        self.assertEqual(so.parse_products(KV, branch_id=2)[0]["on_hand"], 4)
        self.assertEqual([r["kind"] for r in rows], ["shuttle", "shuttle", "grip"])
        self.assertEqual(so.guess_kind("Đan cước vợt"), "service")

    def test_fresh_and_lapse(self):
        now = datetime(2026, 12, 20, 17, 40)
        self.assertTrue(so.fresh("2026-12-20 17:35:00", now))
        self.assertFalse(so.fresh("2026-12-20 17:05:00", now))
        self.assertEqual(so.hold_lapse("pending", "2026-12-20 16:30:00", "2026-12-20", "18:30", now), "expired")
        self.assertIsNone(so.hold_lapse("pending", "2026-12-20 17:00:00", "2026-12-20", "18:30", now))
        self.assertEqual(so.hold_lapse("held", "", "2026-12-20", "17:00", now), "lapsed")
        self.assertEqual(so.pick_choices(now, "21:00"), ["19:00", "19:30", "20:00", "20:30"])
        self.assertEqual(so.mask_phone("0912345123"), "09•• ••• 123")


@pytest.fixture
def env(monkeypatch):
    from cryptography.fernet import Fernet

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    monkeypatch.setenv("SMASHPAY_PARTNER_SECRET_KEY", Fernet.generate_key().decode())
    init_db()
    reset_limiters()
    state = {"account": None, "calls": []}
    monkeypatch.setattr(routes_shops, "login_account_id", lambda request: state["account"])
    monkeypatch.setattr(routes_shops, "feature_on", lambda name: name == "shop_partners")
    # A fixed afternoon, so there are pick-up times left whenever the tests run.
    monkeypatch.setattr(routes_shops, "now_vn", lambda: datetime.combine(today_vn(), time(15, 0)))

    def fake_fetch(retailer, client_id, secret):
        state["calls"].append((retailer, client_id, secret))
        if secret != SECRET:
            raise kiotviet.KiotVietError("KiotViet không nhận Client ID / mã bảo mật / tên gian hàng này.")
        return KV

    monkeypatch.setattr(kiotviet, "fetch", fake_fetch)
    yield state
    reset_limiters()


def _admin():
    return {"X-Admin-Key": ADMIN_KEY}


def _shop(client, env, account=700):
    made = client.post("/api/admin/shops", headers=_admin(), json={"name": "Shop cầu lông Hải Yến", "address": "12 Trần Thái Tông", "area": "Cầu Giấy",
                                                                   "near_note": "~400 m từ Sân Cầu Giấy", "open_until": "21:00"}).json()
    assert made["status"] == "pending" and not made["visible"]
    token = made["token"]
    env["account"] = None
    assert client.get(f"/api/shop/{token}").json()["owner"] is False
    env["account"] = account
    assert client.post(f"/api/shop/{token}/claim", headers=APP).json()["asked"] is True
    res = client.post(f"/api/admin/shops/{made['id']}/approve", headers=_admin())
    assert res.status_code == 409 and "tên pháp lý" in res.json()["detail"]
    client.post(f"/api/admin/shops/{made['id']}/owner_ok", headers=_admin())
    body = {"name": "Shop cầu lông Hải Yến", "legal_name": "HKD Trần Hải Yến", "tax_code": "0109998887", "address": "12 Trần Thái Tông",
            "area": "Cầu Giấy", "near_note": "~400 m từ Sân Cầu Giấy", "open_until": "23:59", "plan": "month", "plan_price": 300000,
            "plan_until": (today_vn() + timedelta(days=20)).isoformat(), "contract_on": today_vn().isoformat()}
    assert client.put(f"/api/admin/shops/{made['id']}", headers=_admin(), json=body).status_code == 200
    assert client.post(f"/api/admin/shops/{made['id']}/approve", headers=_admin()).json()["visible"] is True
    return made["id"], token


def test_switch_off_closes_every_door(env, monkeypatch):
    monkeypatch.setattr(routes_shops, "feature_on", lambda name: False)
    with TestClient(app) as client:
        g = client.post("/api/groups", json={"name": "Nhóm Kho Cầu"}).json()
        assert client.get("/api/shops/near", headers={"Authorization": f"Bearer {g['token']}"}).json() == {"enabled": False, "shops": []}
        assert client.get("/api/shop/x").status_code == 403
        env["account"] = 3
        res = client.post("/api/shops/holds", headers={"Authorization": f"Bearer {g['token']}", **APP},
                          json={"item_id": 1, "count": 1, "pick_before": "20:00", "name": "A", "phone": "0912345123"})
        assert res.status_code == 403


def test_connect_hold_and_pick(env):
    with TestClient(app) as client:
        pid, token = _shop(client, env)
        # SH1: a wrong secret is refused, the right one is sealed and never shown again.
        bad = client.put(f"/api/shop/{token}/kiotviet", headers=APP, json={"retailer": "haiyensport", "client_id": "3f2a00001111222233337f3a", "client_secret": "nope-nope-nope"})
        assert bad.status_code == 400
        page = client.put(f"/api/shop/{token}/kiotviet", headers=APP, json={"retailer": "haiyensport", "client_id": "3f2a00001111222233337f3a", "client_secret": SECRET}).json()
        assert SECRET not in json.dumps(page) and page["kiotviet"]["client_hint"] == "3f2a••••7f3a"
        with db_cursor() as cur:
            cur.execute("SELECT secret_sealed FROM shop_links WHERE partner_id = ?", (pid,))
            assert SECRET not in cur.fetchone()["secret_sealed"]
        shown = {i["name"]: i["shown"] for i in page["items"]}
        assert shown == {"Cầu lông Thành Công 3 sao": True, "Ống cầu Kumpoo K11": True, "Quấn cán vợt Yonex": False}
        # Another login with the link sees nothing.
        env["account"] = 701
        assert client.get(f"/api/shop/{token}").json()["owner"] is False
        # SH3: the group sees the shop with fresh stock, cheapest tube first.
        g = client.post("/api/groups", json={"name": "Cầu tối thứ 4"}).json()
        auth = {"Authorization": f"Bearer {g['token']}", **APP}
        near = client.get("/api/shops/near", headers=auth).json()
        assert near["enabled"] and near["shops"][0]["items"][0]["price"] == 240000 and near["shops"][0]["items"][0]["on_hand"] == 24
        item = near["shops"][0]["items"][0]["id"]
        pick = near["shops"][0]["picks"][0]
        # SH4: needs a login; the shop sees the phone only when agreed.
        env["account"] = None
        assert client.post("/api/shops/holds", headers=auth, json={"item_id": item, "count": 2, "pick_before": pick, "name": "Hoàng", "phone": "0912345123"}).status_code == 403
        env["account"] = 800
        too_many = client.post("/api/shops/holds", headers=auth, json={"item_id": item, "count": 30, "pick_before": pick, "name": "Hoàng", "phone": "0912345123"})
        assert too_many.status_code == 422
        mine = client.post("/api/shops/holds", headers=auth, json={"item_id": item, "count": 2, "pick_before": pick, "name": "Hoàng", "phone": "0912345123", "share_ok": False}).json()
        assert mine["holds"][0]["status"] == "pending" and mine["holds"][0]["phone"] == "09•• ••• 123" and mine["holds"][0]["total"] == 480000
        again = client.post("/api/shops/holds", headers=auth, json={"item_id": item, "count": 1, "pick_before": pick, "name": "Hoàng", "phone": "0912345123"})
        assert again.status_code == 409
        env["account"] = 700
        page = client.get(f"/api/shop/{token}").json()
        hold = page["holds"][0]
        assert hold["phone"] == "" and hold["group_name"] == "Cầu tối thứ 4" and hold["confirm_left"] > 50
        page = client.post(f"/api/shop/{token}/holds/{hold['id']}/confirm", headers=APP).json()
        assert page["holds"][0]["status"] == "held"
        env["account"] = 800
        done = client.post(f"/api/shops/holds/{hold['id']}/picked", headers=APP).json()
        assert done["holds"][0]["status"] == "done"
        # Stale stock (no read for 31 minutes) hides the shop.
        with db_cursor() as cur:
            old = (routes_shops.now_vn() - timedelta(minutes=31)).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute("UPDATE shop_links SET last_ok_at = ? WHERE partner_id = ?", (old, pid))
        assert client.get("/api/shops/near", headers=auth).json()["shops"] == []
        # Disconnect forgets the secret.
        env["account"] = 700
        client.delete(f"/api/shop/{token}/kiotviet", headers=APP)
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM shop_links WHERE partner_id = ?", (pid,))
            assert cur.fetchone()["n"] == 0


def test_unconfirmed_hold_expires(env):
    with TestClient(app) as client:
        pid, token = _shop(client, env, account=710)
        client.put(f"/api/shop/{token}/kiotviet", headers=APP, json={"retailer": "haiyensport", "client_id": "aaaa00001111222233337f3a", "client_secret": SECRET})
        g = client.post("/api/groups", json={"name": "Nhóm Giữ Hết Hạn"}).json()
        auth = {"Authorization": f"Bearer {g['token']}", **APP}
        shop = next(s for s in client.get("/api/shops/near", headers=auth).json()["shops"] if s["id"] == pid)
        env["account"] = 811
        held = client.post("/api/shops/holds", headers=auth, json={"item_id": shop["items"][0]["id"], "count": 1, "pick_before": shop["picks"][0], "name": "Lan", "phone": "0987654321", "share_ok": True}).json()
        hid = held["holds"][0]["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE shop_holds SET created_at = ? WHERE id = ?", ((routes_shops.now_vn() - timedelta(minutes=61)).strftime("%Y-%m-%d %H:%M:%S"), hid))
        assert client.get("/api/shops/holds/mine").json()["holds"][0]["status"] == "expired"
        env["account"] = 710
        assert client.post(f"/api/shop/{token}/holds/{hid}/confirm", headers=APP).status_code == 409
