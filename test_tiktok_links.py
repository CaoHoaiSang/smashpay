"""TikTok Shop links in Tư vấn (19/12/2026): one link per product pasted in /quan-tri, shown
next to the Shopee button only while the switch is on and the link is inside its 100 days."""

import os
import tempfile
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-tiktok-")

import pytest
from fastapi.testclient import TestClient

import monetization
from api import advisor_products as products
from api import tiktok_links as tt
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN = {"X-Admin-Key": "tiktok-links-test-only-2026"}
LINK = "https://go.isclix.com/deep_link/123456?url=https%3A%2F%2Fshop.tiktok.com%2Fview%2Fproduct%2F1"
RACKET = {"level": "intermediate", "style": "all_round", "play": "doubles", "strength": "medium", "budget": "mid"}


def _first_racket(client):
    res = client.post("/api/advisor/racket", json=RACKET)
    assert res.status_code == 200, res.text
    return res.json()["rackets"][0]


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    init_db()
    reset_limiters()
    monetization.reset_monetization_config()
    with db_cursor() as cur:
        tt.ensure_table(cur)
        cur.execute("DELETE FROM advisor_tiktok_links")
    products._bump()
    with TestClient(app) as c:
        yield c
    monetization.reset_monetization_config()


@pytest.fixture(autouse=True)
def _feed_switch_on(monkeypatch):
    """The feed tests below run the feed itself; `_switch` decides for the player side."""
    from api import advisor_products as _prod, tiktok_feed as _tf

    for mod in (_tf, _prod):
        monkeypatch.setattr(mod, "feature_on", lambda name: name == "tiktok_shop")


def test_switch_off_means_no_accesstrade_call_even_with_a_key(client, monkeypatch):
    """Rà 20/12/2026: a key in the environment is not enough — the campaign must be approved
    and the owner must have turned the switch on."""
    from api import tiktok_feed as _tf

    monkeypatch.setenv("SMASHPAY_ACCESSTRADE_API_KEY", "test-key-not-real")
    calls = []
    monkeypatch.setattr(_tf, "_request", lambda *a, **k: calls.append(a) or {})
    monkeypatch.setattr(_tf, "feature_on", lambda name: False)
    summary = _tf.run_once()
    assert calls == []
    assert summary["errors"] == ["công tắc TikTok Shop đang tắt"]
    monkeypatch.setattr(products, "feature_on", lambda name: False)
    assert "tiktok" not in products.run_once("test", discover=False)


def _switch(monkeypatch, on):
    from api import advisor_products as _prod, routes_advisor as _ra, tiktok_feed as _tf

    for mod in (tt, _tf, _prod, _ra):
        monkeypatch.setattr(mod, "feature_on", lambda name: on and name == "tiktok_shop")


# ---------- the 100 days ----------

def test_a_link_is_shown_for_97_days_and_warned_10_days_before():
    made = date(2026, 12, 1)
    assert tt.days_left(made.isoformat(), made) == 97
    assert tt.state_of(made.isoformat(), made) == "ok"
    assert tt.state_of(made.isoformat(), made + timedelta(days=87)) == "soon"  # 10 days left
    assert tt.state_of(made.isoformat(), made + timedelta(days=96)) == "soon"  # last day shown
    assert tt.state_of(made.isoformat(), made + timedelta(days=97)) == "expired"  # 3 days before ACCESSTRADE kills it
    assert tt.days_left("not a date") == 0


def test_only_https_links_and_a_made_on_day_inside_the_100_days():
    assert tt.clean_url("  " + LINK + " ") == LINK
    assert tt.clean_url("") == ""
    for bad in ("http://go.isclix.com/x", "javascript:alert(1)", "data:text/html,x", "https://", "x" * 700):
        with pytest.raises(tt.LinkError):
            tt.clean_url(bad)
    today = date(2026, 12, 19)
    assert tt.clean_made_on(None, today) == "2026-12-19"
    assert tt.clean_made_on("2026-12-01", today) == "2026-12-01"
    for bad in ("2026-12-20", "2026-09-01", "19/12/2026"):
        with pytest.raises(tt.LinkError):
            tt.clean_made_on(bad, today)


def test_admin_page_says_when_a_link_pays_nothing():
    assert tt.link_note(LINK) == ""
    assert tt.link_note("https://shorten.asia/abc") == ""
    assert "không có hoa hồng" in tt.link_note("https://vt.tiktok.com/ZSabc/")
    assert "ACCESSTRADE" in tt.link_note("https://example.com/p")


def test_every_advisor_product_and_every_training_item_can_take_a_link():
    items = tt.products(products.catalog())
    kinds = {i["kind"] for i in items}
    assert kinds == {"rackets", "strings", "shoes", "shuttles", "gear"}
    keys = [i["pkey"] for i in items]
    assert len(keys) == len(set(keys))
    assert sum(k.startswith("gear:") for k in keys) == len(__import__("practice_gear").GEAR)


# ---------- admin + what players see ----------

def test_admin_saves_a_link_players_see_it_only_with_the_switch_on(client, monkeypatch):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    assert client.get("/api/admin/advisor-tiktok").status_code in (401, 403)
    assert client.put("/api/admin/advisor-tiktok", json={"pkey": key, "url": LINK}).status_code in (401, 403)

    listing = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()
    assert listing["enabled"] is False and listing["link_days"] == 100
    out = client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK})
    assert out.status_code == 200, out.text
    row = next(i for i in out.json()["items"] if i["pkey"] == key)
    assert row["url"] == LINK and row["state"] == "ok" and row["days_left"] == 97

    # Switch off (the default): nothing reaches players.
    assert "tiktok_url" not in _first_racket(client)
    _switch(monkeypatch, True)
    assert _first_racket(client)["tiktok_url"] == LINK
    # The Shopee button is still there, unchanged.
    assert _first_racket(client)["buy_url"].startswith("https://")

    # Remove = empty url.
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": ""})
    assert "tiktok_url" not in _first_racket(client)


def test_an_expired_link_is_not_shown_and_counts_as_due(client, monkeypatch):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    old = (tt.today_vn() - timedelta(days=60)).isoformat()
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK, "made_on": old})
    with db_cursor() as cur:  # 98 days old: past the 97 days it is shown
        cur.execute("UPDATE advisor_tiktok_links SET made_on = ? WHERE pkey = ?", ((tt.today_vn() - timedelta(days=98)).isoformat(), key))
    _switch(monkeypatch, True)
    assert "tiktok_url" not in _first_racket(client)
    listing = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()
    assert listing["counts"]["expired"] == 1
    assert listing["items"][0]["pkey"] == key  # due rows first
    stats = client.get("/api/admin/stats", headers=ADMIN).json()
    assert stats["config_status"]["tiktok_links"]["expired"] == 1


def test_bad_links_and_unknown_products_are_refused(client):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": "javascript:alert(1)"}).status_code == 400
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": "nope:nothing", "url": LINK}).status_code == 400
    future = (tt.today_vn() + timedelta(days=1)).isoformat()
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK, "made_on": future}).status_code == 400


def test_training_gear_gets_its_tiktok_link_too(client, monkeypatch):
    gid = __import__("practice_gear").GEAR[0]["id"]
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": tt.gear_key(gid), "url": LINK})
    data = client.get("/api/advisor/practice").json()
    assert "tiktok_url" not in data["items"][gid]
    _switch(monkeypatch, True)
    data = client.get("/api/advisor/practice").json()
    assert data["items"][gid]["tiktok_url"] == LINK
    assert data["items"][gid]["buy_url"].startswith("https://")


def test_a_tiktok_card_in_uu_dai_waits_for_the_same_switch():
    cfg = monetization.normalize_editable_config({
        "affiliates": [
            {"id": "a", "title": "Ống cầu", "url": "https://s.shopee.vn/abc"},
            {"id": "b", "title": "Ống cầu TikTok", "url": "https://vt.tiktok.com/ZSabc/"},
        ],
    })
    off = monetization._public_from_editable(cfg)
    assert [a["id"] for a in off["affiliates"]] == ["a"]
    cfg["features"]["tiktok_shop"] = True
    on = monetization._public_from_editable(cfg)
    assert [a["id"] for a in on["affiliates"]] == ["a", "b"]


def test_no_tiktok_link_in_backups_pushes_or_zalo_text():
    """The table is not tied to a group, and nothing outside Tư vấn reads it."""
    import pathlib

    root = pathlib.Path(__file__).parent
    for name in ("push_notify.py", "shuttle_habits.py", "api/fund_confirm.py", "api/routes_open_tour_push.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "tiktok_links" not in text and "tiktok_url" not in text


def test_the_admin_switch_saves_and_turns_the_buttons_on(client):
    """End to end: the switch in /quan-tri → Tính năng chờ kiểm tra really reaches players."""
    racket = _first_racket(client)
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": tt.catalog_key(racket), "url": LINK})
    assert "tiktok_url" not in _first_racket(client)
    saved = client.put("/api/admin/monetization", headers=ADMIN, json={"features": {"tiktok_shop": True}})
    assert saved.status_code == 200, saved.text
    assert client.get("/api/monetization/config").json()["features"]["tiktok_shop"] is True
    assert _first_racket(client)["tiktok_url"] == LINK
    assert client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()["enabled"] is True
    client.put("/api/admin/monetization", headers=ADMIN, json={"features": {"tiktok_shop": False}})
    assert "tiktok_url" not in _first_racket(client)


# ---------- the app finds, checks and renews links itself (api/tiktok_feed.py) ----------

import json as _json

import tiktok_match as tm
from api import tiktok_feed as feedtt

FAKE_KEY = "fake-accesstrade-key-for-tests-only"


def _listing(pid, title, shop, price, stock=True, sold=50, rate=1000):
    return {
        "id": pid, "title": title, "detail_link": f"https://shop.tiktok.com/view/product/{pid}",
        "shop": {"name": shop}, "sales_price": {"currency": "VND", "minimum_amount": str(price), "maximum_amount": str(price)},
        "commission": {"rate": rate, "currency": "VND", "amount": "1000"}, "has_inventory": stock, "units_sold": sold,
        "main_image_url": f"https://p16.tiktokcdn.com/{pid}.jpg",
    }


class FakeAT:
    """Stands in for ACCESSTRADE's API: listings per keyword, links per product page."""

    def __init__(self):
        self.listings = {}
        self.not_in_campaign = set()
        self.calls = []

    def __call__(self, method, path, params=None, body=None):
        self.calls.append((method, path))
        if path == feedtt.SEARCH_PATH:
            kw = params["title_keywords"]
            return {"data": {"products": self.listings.get(kw, []), "total_count": 0}}
        url = body["product_url"]
        if url in self.not_in_campaign:
            return {"data": {}, "message": "The link is not part of the campaign", "status": False}
        return {"status": True, "data": {"aff_url": "https://go.isclix.com/x?url=" + url, "aff_short_url": "https://shorten.asia/" + url.rsplit("/", 1)[1] + str(len(self.calls))}}


@pytest.fixture()
def at(monkeypatch, client):
    fake = FakeAT()
    monkeypatch.setenv("SMASHPAY_ACCESSTRADE_API_KEY", FAKE_KEY)
    monkeypatch.setattr(feedtt, "_request", fake)
    with db_cursor() as cur:
        feedtt.ensure_tables(cur)
        cur.execute("DELETE FROM advisor_tiktok_candidates")
        cur.execute("DELETE FROM app_settings WHERE key = ?", (feedtt.STATE_KEY,))
    return fake


def _racket(model):
    cat = products.catalog()
    return next(r for r in cat["rackets"] if r["model"] == model)


def _keywords(item):
    return feedtt._catalog_items(products.catalog())[tt.catalog_key(item)]["keywords"]


def test_name_rules_tell_the_model_apart():
    assert tm.name_check("Yonex", "Astrox 88D Pro", "Vợt cầu lông Yonex Astrox 88D Pro 4U G5 chính hãng")[0]
    assert tm.name_check("Yonex", "Astrox 88D Pro", "Vợt Yonex ASTROX88D PRO tặng quấn cán")[0]
    assert not tm.name_check("Yonex", "Astrox 88D", "Vợt cầu lông Yonex Astrox 88D Pro")[0]  # another model
    assert not tm.name_check("Yonex", "BG65", "Cước Yonex BG65 Titanium")[0]
    assert tm.name_check("Yonex", "BG65", "Cước cầu lông Yonex BG65 0.70mm 10m chính hãng")[0]
    assert not tm.name_check("Yonex", "Astrox 99", "Vợt Yonex Astrox 99 Pro")[0]
    assert not tm.name_check("Yonex", "Astrox 88D Pro", "Vợt Lining Astrox 88D Pro")[0]  # no brand
    assert tm.name_check("Li-Ning", "Axforce 80", "Vợt cầu lông Lining Axforce 80")[0]


def test_kind_and_counterfeit_price_rules():
    assert tm.kind_check("rackets", "Vợt cầu lông Yonex Astrox 88D")[0]
    assert not tm.kind_check("rackets", "Quấn cán vợt Yonex Astrox")[0]
    assert not tm.kind_check("rackets", "Áo cầu lông Yonex Astrox 88D")[0]
    assert tm.kind_check("shuttles", "Ống cầu lông Yonex AS50")[0]
    assert tm.price_check((900000, 1010000), 350000, False)[0] is False  # far cheaper: looks fake
    assert tm.price_check((900000, 1010000), 4000000, False)[0] is False
    assert tm.price_check((900000, 1010000), 950000, False)[0] is True
    assert tm.price_check(None, 950000, False)[0] is None
    assert tm.shop_check("Yonex", "Yonex Official Store", [])[0]
    assert not tm.shop_check("Yonex", "Shop cầu lông giá rẻ", [])[0]
    assert tm.shop_check("Yonex", "Shop cầu lông giá rẻ", ["shop cau long gia re"])[0]


def test_the_app_puts_up_an_official_listing_and_queues_a_doubtful_one(at):
    good = _racket("Astrox 01 Ability")
    doubt = _racket("Astrox 77 Play")
    at.listings[_keywords(good)] = [
        _listing("111", "Vợt cầu lông Yonex Astrox 01 Ability giá sốc", "Cầu lông Hà Nội", 300000),  # fake price
        _listing("222", "Vợt cầu lông Yonex Astrox 01 Ability 4U chính hãng", "Yonex Official Store", 950000),
    ]
    at.listings[_keywords(doubt)] = [
        _listing("333", "Vợt cầu lông Yonex Astrox 77 Play chính hãng", "VNB Sports", 1100000),
    ]
    summary = feedtt.run_once()
    assert summary["auto"] == 1, summary
    with db_cursor() as cur:
        live = tt.live_links(cur)
        rows = tt.all_rows(cur)
        q = feedtt.queue(cur)
    assert live[tt.catalog_key(good)].startswith("https://shorten.asia/222")
    assert rows[tt.catalog_key(good)]["source"] == "auto"
    assert rows[tt.catalog_key(good)]["product_url"].endswith("/222")
    assert tt.catalog_key(doubt) not in live
    queued = [c for c in q if c["pkey"] == tt.catalog_key(doubt)]
    assert queued and queued[0]["product_id"] == "333"
    shop = next(c for c in queued[0]["checks"] if c["key"] == "shop")
    assert shop["ok"] is False
    assert not any(c["product_id"] == "111" for c in q)  # a fake-looking price never reaches the queue


def test_one_tap_approve_and_trust_the_shop(at, client):
    doubt = _racket("Astrox 77 Play")
    at.listings[_keywords(doubt)] = [_listing("333", "Vợt cầu lông Yonex Astrox 77 Play", "VNB Sports", 1100000)]
    feedtt.run_once()
    view = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()
    cand = next(c for c in view["queue"] if c["product_id"] == "333")
    assert cand["name"].endswith("Astrox 77 Play") and view["auto"]["key"] is True
    out = client.post(f"/api/admin/advisor-tiktok/candidates/{cand['id']}", headers=ADMIN, json={"action": "approve", "trust_shop": True})
    assert out.status_code == 200, out.text
    assert "VNB Sports" in out.json()["auto"]["trusted_shops"]
    with db_cursor() as cur:
        assert tt.all_rows(cur)[tt.catalog_key(doubt)]["source"] == "approved"
    assert not any(c["product_id"] == "333" for c in out.json()["queue"])


def test_rejected_listings_never_come_back(at, client):
    doubt = _racket("Astrox 77 Play")
    key = _keywords(doubt)
    at.listings[key] = [_listing("333", "Vợt cầu lông Yonex Astrox 77 Play", "VNB Sports", 1100000)]
    feedtt.run_once()
    cand = next(c for c in client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()["queue"] if c["product_id"] == "333")
    client.post(f"/api/admin/advisor-tiktok/candidates/{cand['id']}", headers=ADMIN, json={"action": "reject"})
    with db_cursor() as cur:
        st = feedtt._read_state(cur)
        st["searched"] = {}
        st["trusted_shops"] = ["VNB Sports"]  # even a shop trusted later does not bring it back
        feedtt._write_state(cur, st)
    feedtt.run_once()
    with db_cursor() as cur:
        assert tt.catalog_key(doubt) not in tt.live_links(cur)
        assert not any(c["product_id"] == "333" for c in feedtt.queue(cur))


def test_links_renew_before_day_100_and_go_when_the_product_leaves(at):
    good, other = _racket("Astrox 01 Ability"), _racket("Astrox 77 Play")
    old = (tt.today_vn() - timedelta(days=91)).isoformat()
    with db_cursor() as cur:
        tt.store(cur, tt.catalog_key(good), "https://shorten.asia/old1", old, source="auto", product_url="https://shop.tiktok.com/view/product/222", product_id="222")
        tt.store(cur, tt.catalog_key(other), "https://shorten.asia/old2", old, source="manual", product_url="https://shop.tiktok.com/view/product/444")
    at.not_in_campaign.add("https://shop.tiktok.com/view/product/444")
    summary = feedtt.run_once()
    assert summary["renewed"] == 1 and summary["removed"] == 1
    with db_cursor() as cur:
        rows = tt.all_rows(cur)
    assert rows[tt.catalog_key(good)]["made_on"] == tt.today_vn().isoformat()
    assert rows[tt.catalog_key(good)]["url"] != "https://shorten.asia/old1"
    assert tt.catalog_key(other) not in rows


def test_a_pasted_tiktok_product_page_becomes_a_renewing_link(at, client):
    racket = _racket("Astrox 01 Ability")
    page = "https://vt.tiktok.com/ZSdemo123/"
    out = client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": tt.catalog_key(racket), "url": page})
    assert out.status_code == 200, out.text
    row = next(i for i in out.json()["items"] if i["pkey"] == tt.catalog_key(racket))
    assert row["url"].startswith("https://shorten.asia/") and row["renews"] is True


def test_no_key_no_calls_and_the_key_never_shows(at, monkeypatch, client):
    monkeypatch.delenv("SMASHPAY_ACCESSTRADE_API_KEY")
    assert feedtt.run_once()["errors"] == ["chưa có khoá API ACCESSTRADE"]
    assert at.calls == []
    monkeypatch.setenv("SMASHPAY_ACCESSTRADE_API_KEY", FAKE_KEY)
    feedtt.run_once()
    text = _json.dumps(client.get("/api/admin/advisor-tiktok", headers=ADMIN).json(), ensure_ascii=False)
    with db_cursor() as cur:
        cur.execute("SELECT value FROM app_settings WHERE key = ?", (feedtt.STATE_KEY,))
        text += cur.fetchone()["value"]
    assert FAKE_KEY not in text


def test_a_429_stops_the_day_without_breaking(at, monkeypatch):
    def busy(*_a, **_k):
        raise feedtt.StopToday("ACCESSTRADE báo gọi quá nhiều (429)")

    monkeypatch.setattr(feedtt, "_request", busy)
    summary = feedtt.run_once()
    assert summary["errors"] == ["ACCESSTRADE báo gọi quá nhiều (429)"]
    with db_cursor() as cur:
        assert feedtt._read_state(cur)["last"]["errors"]


def test_players_never_get_tiktok_data_other_than_the_link(at, client, monkeypatch):
    good = _racket(_first_racket(client)["model"])
    lo = good["price_vnd"][0]
    at.listings[_keywords(good)] = [_listing("222", f"Vợt cầu lông {good['brand']} {good['model']} chính hãng", f"{good['brand']} Official Store", lo)]
    assert feedtt.run_once()["auto"] == 1
    _switch(monkeypatch, True)
    res = client.post("/api/advisor/racket", json=RACKET).text
    assert "shorten.asia/222" in res
    for leak in ("tiktokcdn", "Yonex Official Store", "commission"):
        assert leak not in res


def test_trusting_a_shop_puts_up_its_other_checked_listings(at, client):
    a, b = _racket("Astrox 77 Play"), _racket("Astrox 01 Ability")
    at.listings[_keywords(a)] = [_listing("333", "Vợt cầu lông Yonex Astrox 77 Play", "VNB Sports", 1100000)]
    at.listings[_keywords(b)] = [
        _listing("555", "Vợt cầu lông Yonex Astrox 01 Ability", "VNB Sports", 950000),
    ]
    feedtt.run_once()
    q = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()["queue"]
    first = next(c for c in q if c["product_id"] == "333")
    out = client.post(f"/api/admin/advisor-tiktok/candidates/{first['id']}", headers=ADMIN, json={"action": "approve", "trust_shop": True}).json()
    assert out["trusted_added"] == 1
    with db_cursor() as cur:
        live = tt.live_links(cur)
    assert tt.catalog_key(a) in live and tt.catalog_key(b) in live


# ---------- 25/12/2026: what the first real run taught ----------

def test_the_commission_is_read_whichever_way_the_api_writes_it():
    price = 932_727
    for rate in (324, "324", 3.24, "3.24", 0.0324):
        assert tm.commission_percent({"rate": rate, "amount": 30_220}, price) == 3.24
    assert tm.commission_percent({"rate": "3.24"}, price) == 3.24
    assert tm.commission_percent({"rate": 324}, 0) == 3.24
    assert tm.commission_percent({"amount": "30220"}, price) == 3.24
    for junk in (None, {}, "x", {"rate": "abc"}, {"rate": None}):
        assert tm.commission_percent(junk, price) == 0.0


def test_a_junior_racket_is_another_model():
    assert not tm.name_check("Li-Ning", "Axforce 80", "Vợt cầu lông Li-ning Thunder Axforce 80 JR (5U) AYPT297-5")[0]
    assert not tm.name_check("Victor", "Jetspeed S 12 II", "Vợt Cầu Lông Victor Jetspeed S12 II R")[0]
    assert tm.name_check("Li-Ning", "Axforce 80", "Vợt cầu lông Lining Axforce 80 ChenLong Xanh")[0]


def test_the_days_calls_survive_a_restart(monkeypatch):
    monkeypatch.setattr(feedtt, "daily_calls", lambda: 3)
    with db_cursor() as cur:
        cur.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (feedtt.CALLS_KEY, feedtt.STATE_KEY))
    restart = lambda: feedtt._calls.update(day="", n=0)
    restart()
    feedtt._count_call()
    feedtt._count_call()
    restart()
    feedtt._count_call()
    restart()
    with pytest.raises(feedtt.StopToday):
        feedtt._count_call()
    # a run today by a version that did not write the count down: unknown = used up
    with db_cursor() as cur:
        cur.execute("DELETE FROM app_settings WHERE key = ?", (feedtt.CALLS_KEY,))
        feedtt._write_state(cur, {"last_run": feedtt.now_text()})
    restart()
    with pytest.raises(feedtt.StopToday):
        feedtt._count_call()
    with db_cursor() as cur:
        cur.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (feedtt.CALLS_KEY, feedtt.STATE_KEY))
    restart()


def test_the_nightly_run_puts_up_what_a_trusted_shop_left_in_the_queue(at, monkeypatch):
    fake = at
    with db_cursor() as cur:
        feedtt.ensure_tables(cur)
        cur.execute("DELETE FROM advisor_tiktok_candidates")
        cur.execute("DELETE FROM advisor_tiktok_links")
        cur.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (feedtt.CALLS_KEY, feedtt.STATE_KEY))
    feedtt._calls.update(day="", n=0)
    catalog = {"rackets": [{"brand": "Yonex", "model": "Astrox 77 Play", "price_vnd": [1_040_000, 1_190_000]}]}
    fake.listings["Yonex Astrox 77 Play"] = [
        _listing("901", "Vợt cầu lông Yonex Astrox 77 Play chính hãng", "Shop Quen", 1_100_000, sold=5),
        _listing("902", "Vợt cầu lông Yonex Astrox 77 Play", "Shop Quen", 1_150_000, sold=400),
        _listing("903", "Vợt cầu lông Yonex Astrox 77 Play", "Shop Lạ", 1_120_000, sold=900),
    ]
    monkeypatch.setattr(feedtt.practice_gear, "GEAR", [])
    first = feedtt.run_once(catalog, {})
    assert first["queued"] == 1 and first["auto"] == 0
    with db_cursor() as cur:
        feedtt.save_settings(cur, trusted_shops=["shop quen"])
    again = feedtt.run_once(catalog, {})
    assert again["auto"] == 1 and again["searched"] == 0
    with db_cursor() as cur:
        cur.execute("SELECT product_id, shop FROM advisor_tiktok_links")
        assert [tuple(r) for r in cur.fetchall()] == [("902", "Shop Quen")]
        cur.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (feedtt.CALLS_KEY, feedtt.STATE_KEY))


def test_accesstrade_v6_links_carry_the_shop_address_in_base64():
    from base64 import b64decode
    from urllib.parse import parse_qs, urlsplit

    from advisor import shop_search_url, wrap_link
    from monetization import _normalize_advisor, affiliate_platform

    template = "https://go.isclix.com/deep_link/v6/1/2?sub4=oneatweb&url_enc={url_b64}"
    shop = shop_search_url("vợt", "Yonex", "Astrox 88D Pro??>>", "chính hãng")
    link = wrap_link(shop, template)
    inside = parse_qs(urlsplit(link).query)["url_enc"][0]
    assert b64decode(inside).decode() == shop
    assert affiliate_platform(link) == "shopee"
    assert affiliate_platform(wrap_link(shop, "https://go.isclix.com/deep_link/1?url={url}")) == "shopee"
    assert affiliate_platform("https://go.isclix.com/deep_link/v6/1/2?url_enc=%%%") == "other"
    assert _normalize_advisor({"link_template": template}, strict=True)["link_template"] == template
    for bad in ("https://go.isclix.com/x", "http://go.isclix.com/x?u={url}", "https://a.vn/{url}{url_b64}"):
        with pytest.raises(ValueError):
            _normalize_advisor({"link_template": bad}, strict=True)


# ---------- 26/12/2026: one question per shop (mẫu HT1–HT5) ----------

def _shops(view):
    return {s["shop"]: s for s in view["shops"]}


def _view(client):
    return client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()


def _answer(client, shop, action):
    res = client.post("/api/admin/advisor-tiktok/shops", headers=ADMIN, json={"shop": shop, "action": action})
    assert res.status_code == 200, res.text
    return res.json()


def _two_shops(at):
    a, b = _racket("Astrox 77 Play"), _racket("Astrox 01 Ability")
    at.listings[_keywords(a)] = [
        _listing("331", "Vợt cầu lông Yonex Astrox 77 Play màu đỏ", "Shop Lạ", 1100000, sold=9),
        _listing("332", "Vợt cầu lông Yonex Astrox 77 Play màu xanh", "Shop Lạ", 1100000, sold=7),
        _listing("333", "Vợt cầu lông Yonex Astrox 77 Play", "Shop Khác", 1500000, sold=3),
        _listing("334", "Vợt cầu lông Yonex Astrox 77 Play", "Shop Chưa Bán", 1100000, sold=0),
    ]
    at.listings[_keywords(b)] = [_listing("441", "Vợt cầu lông Yonex Astrox 01 Ability", "Shop Lạ", 950000, sold=2)]
    feedtt.run_once()
    return a, b


def test_the_queue_asks_once_per_shop_and_skips_what_nobody_bought(at, client):
    _two_shops(at)
    view = _view(client)
    assert [s["shop"] for s in view["shops"]] == ["Shop Lạ", "Shop Khác"]  # best selling first
    mine = _shops(view)["Shop Lạ"]
    assert mine["sold"] == 11 and sorted(i["name"] for i in mine["items"]) == ["Yonex Astrox 01 Ability", "Yonex Astrox 77 Play"]
    assert mine["items"][0]["image"].startswith("https://")  # the seller's own photo, for the site owner only
    assert _shops(view)["Shop Khác"]["items"][0]["note"]["tone"] == "warn"
    assert [(g["why"], [i["shop"] for i in g["items"]]) for g in view["skipped"]] == [("unsold", ["Shop Chưa Bán"])]
    assert client.get("/api/admin/stats", headers=ADMIN).json()["config_status"]["tiktok_links"]["queue"] == 2
    # "Xem lại": the skipped one is asked about like the others
    again = client.post(f"/api/admin/advisor-tiktok/candidates/{view['skipped'][0]['items'][0]['id']}", headers=ADMIN, json={"action": "keep"}).json()
    assert "Shop Chưa Bán" in _shops(again) and not again["skipped"]


def test_trusting_a_shop_then_undoing_it(at, client):
    a, b = _two_shops(at)
    out = _answer(client, "Shop Lạ", "trust")
    assert out["answer"] == {"added": 2, "later": 0} and "Shop Lạ" in out["auto"]["trusted_shops"]
    assert "Shop Lạ" not in _shops(out)
    with db_cursor() as cur:
        rows = tt.all_rows(cur)
        assert rows[tt.catalog_key(a)]["product_id"] == "331" and rows[tt.catalog_key(b)]["source"] == "auto"
    back = _answer(client, "Shop Lạ", "undo")
    assert "Shop Lạ" in _shops(back) and "Shop Lạ" not in back["auto"]["trusted_shops"]
    with db_cursor() as cur:
        assert tt.catalog_key(a) not in tt.live_links(cur) and tt.catalog_key(b) not in tt.live_links(cur)


def test_a_yes_when_the_days_calls_are_used_up_goes_up_the_next_night(at, client, monkeypatch):
    a, _b = _two_shops(at)

    def used_up(*_a, **_k):
        raise feedtt.StopToday("đã dùng hết lượt gọi hôm nay")

    monkeypatch.setattr(feedtt, "_request", used_up)
    out = _answer(client, "Shop Lạ", "trust")
    assert out["answer"] == {"added": 0, "later": 2} and "Shop Lạ" not in _shops(out)
    monkeypatch.setattr(feedtt, "_request", at)
    assert feedtt.run_once()["auto"] == 2
    with db_cursor() as cur:
        assert tt.catalog_key(a) in tt.live_links(cur)


def test_a_refused_shop_is_not_proposed_again_until_it_is_taken_back(at, client):
    _two_shops(at)
    out = _answer(client, "Shop Lạ", "block")
    assert "Shop Lạ" not in _shops(out) and out["auto"]["blocked_shops"] == ["Shop Lạ"]
    with db_cursor() as cur:
        st = feedtt._read_state(cur)
        st["searched"] = {}
        feedtt._write_state(cur, st)
        cur.execute("DELETE FROM advisor_tiktok_candidates WHERE answered = ''")
    at.listings[_keywords(_racket("Astrox 01 Ability"))] = [_listing("442", "Vợt cầu lông Yonex Astrox 01 Ability", "SHOP LA", 950000, sold=8)]
    feedtt.run_once()
    assert not any(feedtt.shop_key(n) == "shopla" for n in _shops(_view(client)))
    back = _answer(client, "Shop Lạ", "undo")
    assert back["auto"]["blocked_shops"] == [] and "Shop Lạ" in _shops(back)


def test_rows_of_the_first_reader_are_read_again_the_next_night(at, client):
    """25/12/2026: the first run wrote commission 0 for listings that pay 6%."""
    a, _b = _two_shops(at)
    with db_cursor() as cur:
        cur.execute("UPDATE advisor_tiktok_candidates SET read_v = 0, comm_known = 0, commission = 0")
    old = _shops(_view(client))["Shop Lạ"]["items"]
    assert all(i["commission"] is None for i in old)  # "chưa rõ", never "không có hoa hồng"
    summary = feedtt.run_once()
    assert summary["searched"] >= 2
    assert all(i["commission"] for i in _shops(_view(client))["Shop Lạ"]["items"])
    assert feedtt.run_once()["searched"] == 0  # once is enough


def test_no_commission_is_only_said_when_accesstrade_said_it():
    base = _listing("1", "Vợt", "Shop", 1000000)
    paid, zero, silent = dict(base), dict(base), dict(base)
    zero["commission"] = {"rate": "0", "amount": "0"}
    silent["commission"] = {}
    assert [tm.skip_reason(tm.normalize(x)) for x in (paid, zero, silent)] == ["", "no_commission", ""]


def test_the_price_note_speaks_only_when_it_matters():
    ref = (1000000, 1260000)
    assert tm.price_note(ref, 1292620)["text"] == "Đúng tầm giá"
    assert tm.price_note((2750000, 2750000), 1842500) == {"tone": "warn", "text": "Rẻ hơn giá tham khảo 33%, coi chừng hàng giả"}
    assert tm.price_note((110000, 130000), 173000)["text"] == "Đắt hơn giá tham khảo 33%"


def test_the_night_search_can_be_turned_off_and_a_shop_untrusted(at, client):
    _two_shops(at)
    with db_cursor() as cur:
        st = feedtt._read_state(cur)
        st["searched"] = {}
        feedtt._write_state(cur, st)
    off = client.put("/api/admin/advisor-tiktok/settings", headers=ADMIN, json={"search": False}).json()
    assert off["auto"]["search"] is False and feedtt.run_once()["searched"] == 0
    client.put("/api/admin/advisor-tiktok/settings", headers=ADMIN, json={"search": True, "trusted_shops": ["Shop Lạ"]})
    with db_cursor() as cur:
        cur.execute("UPDATE advisor_tiktok_candidates SET status = 'accepted', answered = 'shopla' WHERE shop = 'Shop Lạ'")
    out = client.put("/api/admin/advisor-tiktok/settings", headers=ADMIN, json={"trusted_shops": []}).json()
    assert out["auto"]["search"] is True and "Shop Lạ" in _shops(out)
