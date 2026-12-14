"""Đợt 5.8: khuyến mãi PRO và đối tác — owner only, partners labelled and never for PRO."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-offers-")

import offers
from monetization import active_promo, normalize_editable_config, pro_plans

TODAY = date(2027, 1, 20)
PROMO = {"title": "Ưu đãi Tết", "percent": 30, "starts_on": "2027-01-15", "ends_on": "2027-02-15"}


class PromoPriceTests(unittest.TestCase):
    def test_discount_only_inside_the_dates(self):
        pro = {"price_month": 29000, "price_year": 249000, "promos": [PROMO]}
        plans = {p["id"]: p for p in pro_plans(pro, TODAY)}
        self.assertEqual((plans["month"]["price"], plans["month"]["full_price"]), (20000, 29000))
        self.assertEqual(plans["year"]["price"], 174000)
        self.assertNotIn("full_price", pro_plans(pro, date(2027, 2, 16))[0])
        self.assertIsNone(active_promo(pro, date(2027, 1, 14)))

    def test_bad_promos_are_refused_on_save(self):
        for bad in (
            {**PROMO, "percent": 95},
            {**PROMO, "ends_on": "2027-01-01"},
            {**PROMO, "ends_on": "2027-06-30"},
            {**PROMO, "starts_on": ""},
        ):
            with self.assertRaises(ValueError):
                normalize_editable_config({"pro": {"promos": [bad]}}, strict=True)
        with self.assertRaises(ValueError):
            normalize_editable_config({"partners": [{"name": "Shop", "title": "Giảm 10%", "url": "javascript:alert(1)"}]}, strict=True)


class OfferNoticeTests(unittest.TestCase):
    def test_promo_and_partner_notices(self):
        n = offers.promo_notice(PROMO)
        self.assertIn("30%", n["title"])
        self.assertEqual((n["cta"]["action"], n["badge"]), ("pro", "Ưu đãi"))
        self.assertIsNone(offers.promo_notice(None))
        p = offers.partner_notice({"id": "abc", "name": "Shop Cầu", "title": "Giảm 10% đan cước", "body": "", "url": "https://shop.example", "code": "SP10", "starts_on": ""})
        self.assertEqual(p["badge"], "Đối tác")
        self.assertEqual(p["cta"], {"label": "Xem ưu đãi", "action": "link", "arg": "https://shop.example"})
        self.assertIn("SP10", p["body"])

    def test_twenty_fifth_evening(self):
        days = [(TODAY - timedelta(days=60 - 2 * i)).isoformat() for i in range(25)]
        reached = date.fromisoformat(days[-1])
        self.assertEqual(offers.sessions_suggestion(days, reached)["id"], "goi-y-pro-25-buoi")
        self.assertIsNone(offers.sessions_suggestion(days, reached + timedelta(days=10)))
        self.assertIsNone(offers.sessions_suggestion(days[:24], reached))

    def test_three_sheets_in_a_row_with_a_no_show(self):
        flaked = [{"id": 9, "flaked": True, "deposit": 0}, {"id": 8, "flaked": True, "deposit": 0}, {"id": 7, "flaked": True, "deposit": 0}]
        self.assertEqual(offers.noshow_suggestion(flaked)["id"], "goi-y-pro-bung-keo-9")
        self.assertIsNone(offers.noshow_suggestion([*flaked[:2], {"id": 7, "flaked": False, "deposit": 0}]))
        self.assertIsNone(offers.noshow_suggestion([{**flaked[0], "deposit": 50000}, *flaked[1:]]))
        self.assertIsNone(offers.noshow_suggestion(flaked[:2]))

    def test_referral_welcome_has_no_group_name(self):
        out = offers.referral_welcome([{"id": 5, "created_at": f"{TODAY.isoformat()} 20:00:00", "name": "CLB Bí Mật"}], TODAY, {"need": 3, "days": 30})
        self.assertEqual(out[0]["id"], "nhom-moi-nho-ban-5")
        self.assertNotIn("Bí Mật", str(out))
        self.assertEqual(offers.referral_welcome([{"id": 5, "created_at": "2026-01-01 08:00:00"}], TODAY, {}), [])


def test_owner_sees_offers_members_and_pro_groups_do_not(monkeypatch):
    from fastapi.testclient import TestClient

    import api.routes_notices as rn
    import notices
    from main import app
    from monetization import today_vn

    today = today_vn()
    promo = {"title": "Ưu đãi Tết", "percent": 30, "starts_on": today.isoformat(), "ends_on": (today + timedelta(days=5)).isoformat()}
    pro_cfg = {"enabled": True, "price_month": 29000, "price_year": 249000, "promos": [promo], "nudges": True, "deposit_pro_only": True}
    partner = {"id": "shop", "enabled": True, "name": "Shop Cầu", "title": "Giảm 10% đan cước", "body": "", "url": "https://shop.example", "code": "", "starts_on": "", "ends_on": ""}
    monkeypatch.setattr(rn, "pro_settings", lambda: pro_cfg)
    monkeypatch.setattr(rn, "live_partner_offers", lambda day=None: [partner])
    monkeypatch.setattr(notices, "HOLDOUT_PERCENT", 0)
    auth = lambda t: {"Authorization": f"Bearer {t}"}
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Ưu Đãi"}).json()
        owner = created["token"]
        ids = [n["id"] for n in client.get("/api/notices", headers=auth(owner)).json()["notices"]]
        assert f"uu-dai-pro-{today.isoformat()}" in ids and "doi-tac-shop-luon" in ids

        code = client.get("/api/group/referral", headers=auth(owner)).json()["ref_code"]
        client.post("/api/groups", json={"name": "CLB Mới", "ref": code})
        welcome = [n for n in client.get("/api/notices", headers=auth(owner)).json()["notices"] if n["id"].startswith("nhom-moi-nho-ban-")]
        assert welcome and "CLB Mới" not in str(welcome)

        # A member's phone gets none of it.
        from test_monetization import _member_token

        invite = client.get("/api/group", headers=auth(owner)).json()["invite_code"]
        member = _member_token(client, owner, invite, "Máy Lan")
        member_ids = [n["id"] for n in client.get("/api/notices", headers=auth(member)).json()["notices"]]
        assert not any(i.startswith(("uu-dai-pro", "doi-tac-", "nhom-moi-nho-ban")) for i in member_ids)

        # A paid PRO group: no promo, no partner offers.
        from database import db_cursor

        with db_cursor() as cur:
            cur.execute(
                "UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?",
                ((today + timedelta(days=60)).isoformat(), client.get("/api/group", headers=auth(owner)).json()["id"]),
            )
        ids = [n["id"] for n in client.get("/api/notices", headers=auth(owner)).json()["notices"]]
        assert not any(i.startswith(("uu-dai-pro", "doi-tac-")) for i in ids)


if __name__ == "__main__":
    unittest.main()
