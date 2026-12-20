"""Rà phần chưa deploy 20/12/2026: every part that has never run for real is behind a switch that
is off by default, and the holes found in those parts are closed. conftest.py turns the new
switches on for the other tests; here each one is checked off as well."""

import os
import tempfile
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-switches-")

import pytest
from fastapi.testclient import TestClient

import monetization
from api import advisor_images as images
from api import advisor_products as products
from api import fund_confirm
from api import referral_gifts
from api import routes_advisor
from api import routes_challenge
from api import routes_passport
from api import routes_season
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "switch-admin-key-1234567890"
NEW = ("advisor_feed", "advisor_images", "market_report", "passport", "challenge", "referral_gift", "shuttle_points", "khai_xuan_pro")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _off(monkeypatch, *mods):
    for mod in mods:
        monkeypatch.setattr(mod, "feature_on", lambda name: False)


def _auth(token, device=None):
    h = {"Authorization": f"Bearer {token}"}
    if device:
        h["X-Device-Key"] = device
    return h


def test_new_switches_exist_and_are_off_by_default():
    with TestClient(app) as client:
        features = client.get("/api/monetization/config").json()["features"]
    for key in NEW:
        assert key in monetization.FEATURE_SWITCHES
        assert features[key] is False


def test_advisor_daily_job_reads_nothing_and_run_now_is_refused_while_off(monkeypatch):
    _off(monkeypatch, products, images, routes_advisor)
    calls = []
    monkeypatch.setattr(products, "import_research", lambda cur: calls.append("research") or 0)
    monkeypatch.setattr(products, "_discover_page", lambda *a, **k: calls.append("page"))
    monkeypatch.setattr(images, "_fetch", lambda *a, **k: calls.append("photo") or (404, b"", ""))
    summary = products.run_once("test")
    assert calls == [] and summary["feed"] is False and summary["brands"] == []
    assert images.run_once() == {"off": True}
    admin = {"X-Admin-Key": ADMIN_KEY}
    with TestClient(app) as client:
        for path in ("/api/admin/advisor-feed/run", "/api/admin/advisor-images/run", "/api/admin/advisor-tiktok/run"):
            res = client.post(path, headers=admin)
            assert res.status_code == 409 and "Công tắc" in res.json()["detail"], path


def test_brand_photos_are_not_attached_or_served_while_off(monkeypatch, tmp_path):
    monkeypatch.setattr(images, "image_map", lambda: {"x": {"src": "/api/advisor/images/aaaaaaaaaaaaaaaaaaaa.jpg"}})
    _off(monkeypatch, images)
    out = images.attach({"rackets": [{"brand": "Yonex", "model": "X"}]})
    assert "image" not in out["rackets"][0]
    assert images.file_path("aaaaaaaaaaaaaaaaaaaa.jpg") is None


def test_passport_off_hides_it_everywhere_and_sharing_off_stops_pairing(monkeypatch):
    from api import routes_matches

    _off(monkeypatch, routes_passport, routes_matches)
    monkeypatch.setattr(routes_passport, "login_account_id", lambda request: 1)
    with TestClient(app) as client:
        assert client.get("/api/profile/passport").json() == {"enabled": False}
        res = client.put("/api/profile/passport", headers={"X-SmashPay-App": "1"}, json={"share": True})
        assert res.status_code == 403
    with db_cursor() as cur:
        assert routes_passport.shared_summary(cur, 1) is None


def test_challenge_hidden_while_off_and_when_its_papers_are_removed(monkeypatch):
    admin = {"X-Admin-Key": ADMIN_KEY}
    monkeypatch.setattr(routes_challenge, "today_vn", lambda: date(2027, 6, 20))
    with TestClient(app) as client:
        body = {"month": "2027-06", "goal": 8, "sponsor": "Phượng Hoàng", "prize": "Mã giảm", "valid_until": "2027-07-31",
                "contract_on": "2027-03-20", "notice_no": "123/TB-SCT", "terms_url": "https://example.com/the-le"}
        cid = client.put("/api/admin/challenges", headers=admin, json=body).json()["id"]
        client.post(f"/api/admin/challenges/{cid}/codes", headers=admin, json={"codes": "SWT-0001\nSWT-0002"})
        _off(monkeypatch, routes_challenge)
        res = client.post(f"/api/admin/challenges/{cid}/status", headers=admin, json={"status": "open"})
        assert res.status_code == 409 and "Công tắc" in res.json()["detail"]
        monkeypatch.setattr(routes_challenge, "feature_on", lambda name: name == "challenge")
        assert client.post(f"/api/admin/challenges/{cid}/status", headers=admin, json={"status": "open"}).status_code == 200
        assert client.get("/api/challenge").json()["challenge"] is not None
        # F07: the notice number removed after opening — the challenge is gone for players.
        client.put("/api/admin/challenges", headers=admin, json={**body, "notice_no": ""})
        assert client.get("/api/challenge").json()["challenge"] is None
        client.put("/api/admin/challenges", headers=admin, json=body)
        _off(monkeypatch, routes_challenge)
        assert client.get("/api/challenge").json()["challenge"] is None


def test_referral_gift_khai_xuan_pro_and_points_off(monkeypatch):
    _off(monkeypatch, referral_gifts, routes_season)
    assert referral_gifts.gift_settings() == {"need": 0, "days": 0}
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Công Tắc Quà"}).json()["token"]
        assert client.get("/api/shuttle-points", headers=_auth(token)).json() == {"enabled": False}
    with db_cursor() as cur:
        season = {"year": 2027, "pro_gift_months": 1}
        assert routes_season._gift(cur, 1, season, {"id": 1}, [{"id": 1}, {"id": 2}], True) == {"months": 0, "granted": False}


def _member_token(client, owner, invite, label):
    sent = client.post("/api/groups/requests", json={"code": invite, "display_name": label}).json()
    req = next(r for r in client.get("/api/group/requests", headers=_auth(owner)).json() if r["display_name"] == label)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def test_a_phone_that_only_picked_a_name_cannot_say_yes_for_that_person():
    """F11: picking Tú's name on the Sổ quỹ first does not make the phone Tú's. It may still say
    "Không đúng" (raising a flag is harmless); "Đúng" needs a QR check-in, a login or the leader."""
    holder_key, tu_key = "holder-phone-key-switch-01", "someone-phone-key-switch-02"
    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "CLB Sổ Quỹ Lạ"}).json()
        owner = created["token"]
        ids = {n: client.post("/api/members", headers=_auth(owner), json={"name": n}).json()["id"] for n in ("Hoàng", "Tú")}
        client.put("/api/fund/settings", headers=_auth(owner), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 0})
        invite = client.get("/api/group", headers=_auth(owner)).json()["invite_code"]
        holder = _member_token(client, owner, invite, "Máy Hoàng")
        other = _member_token(client, owner, invite, "Máy lạ")
        client.post("/api/fund/me", headers=_auth(holder, holder_key), json={"member_id": ids["Hoàng"], "device_key": holder_key})
        client.post("/api/fund/me", headers=_auth(other, tu_key), json={"member_id": ids["Tú"], "device_key": tu_key})
        client.post(f"/api/fund/viewers/{ids['Hoàng']}/vouch", headers=_auth(owner))
        res = client.post("/api/fund/entries", headers=_auth(holder, holder_key), json={"member_id": ids["Tú"], "amount": 200000, "kind": "withdraw", "note": "rút"})
        assert res.status_code == 201, res.text
        eid = max(h["id"] for h in res.json()["history"] if h.get("id"))
        res = client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(other, tu_key))
        assert res.status_code == 403 and "chưa chắc máy này là của Tú" in res.json()["detail"]
        assert client.post(f"/api/fund/entries/{eid}/dispute", headers=_auth(other, tu_key), json={"amount": 0, "note": "không rút"}).status_code == 200
        with db_cursor() as cur:
            assert fund_confirm.member_device_trusted(cur, created["group"]["id"], tu_key, None, ids["Tú"]) is False


def test_only_the_receivers_own_yes_proves_money_for_prizes():
    """F12: a Trưởng nhóm confirming their own group's "Mình đã chuyển" is not proof."""
    from api import evidence_data

    with db_cursor() as cur:
        cur.execute("INSERT INTO groups (name, invite_code, owner_code, created_at) VALUES ('CLB Bằng Chứng', 'BC0001', 'BCO001', '2026-12-01')")
        gid = cur.lastrowid
        cur.execute("INSERT INTO sessions (group_id, title, played_at, created_at) VALUES (?, 'b', '2026-12-01', '2026-12-01')", (gid,))
        sid = cur.lastrowid
        for by in (0, 1):
            cur.execute(
                "INSERT INTO settlement_claims (group_id, session_id, from_member_id, to_member_id, amount, status, created_at, by_receiver) VALUES (?, ?, ?, 9, 1000, 'done', '2026-12-01', ?)",
                (gid, sid, 10 + by, by),
            )
        assert evidence_data.proven_transfers(cur, [sid]) == {(sid, 11, 9)}


def test_photos_only_from_the_brands_own_site():
    """E7–E8: a sitemap pointing elsewhere, or a photo on another site, is not followed."""
    assert images.photo_host_ok("https://www.yonex.com/cdn/shop/files/astrox.jpg", "Yonex")
    assert images.photo_host_ok("https://cdn.shopify.com/s/files/astrox.jpg", "Yonex")
    assert not images.photo_host_ok("https://tracker.example/pixel.png", "Yonex")
    assert not images.photo_host_ok("http://www.yonex.com/a.jpg", "Yonex")
    assert images._on_site("https://www.yonex.com/sitemap_products_1.xml", ("https://www.yonex.com/sitemap.xml",))
    assert not images._on_site("https://evil.example/sitemap.xml", ("https://www.yonex.com/sitemap.xml",))


def test_market_csv_never_starts_a_cell_with_a_formula():
    """E9: a shuttle name typed by a group must not run in Excel."""
    import market_report as mr

    rep = {"month": "2026-11", "groups": 12, "min_groups": 10, "prices": [{"brand": "=1+1", "groups": 10, "median": 1, "low": 1, "high": 1, "hidden": False}],
           "share": {"brands": [{"brand": "@SUM(A1)", "groups": 10, "pct": 50}]}, "shuttles": {"hidden": True}, "people": {"hidden": True}}
    text = mr.to_csv(rep)
    assert "'=1+1" in text and "'@SUM(A1)" in text
    assert "\n=1+1" not in text and ",=1+1" not in text


def test_tiktok_links_only_from_accesstrade_or_tiktok():
    """E15: players never get a site pasted by mistake."""
    from api import tiktok_links as tt

    assert tt.clean_url("https://go.isclix.com/deep_link/1?url=x").startswith("https://")
    assert tt.clean_url("https://shop.tiktok.com/view/product/1")
    with pytest.raises(tt.LinkError):
        tt.clean_url("https://evil.example/landing")


def test_racket_page_drops_shop_links_when_the_advisor_is_off(monkeypatch):
    """E3–E4: Tư vấn off → no money link on /vot-cau-long; on → every link carries its label."""
    from api import routes_seo

    with TestClient(app) as client:
        on = client.get("/vot-cau-long").text
        assert on.count('class="buy"') == on.count('class="ad-tag">Link tiếp thị') > 0
        monkeypatch.setattr(routes_seo, "advisor_settings", lambda: {"enabled": False, "link_template": ""})
        off = client.get("/vot-cau-long").text
        assert 'class="buy"' not in off and "sponsored" not in off
