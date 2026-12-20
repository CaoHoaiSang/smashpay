"""Tư vấn tự cập nhật sản phẩm mới (19/12/2026): checks before a product is recommended."""

import json
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-advisor-feed-")

import pytest
from fastapi.testclient import TestClient

import advisor
import advisor_feed as feed
from api import advisor_products as products
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _switches_on(monkeypatch):
    """Rà 20/12/2026: these parts are off until the owner turns them on; the tests turn them on."""
    import monetization
    from api import advisor_images as _img, advisor_products as _prod, routes_advisor as _ra, tiktok_feed as _tf

    real = monetization.feature_on
    on = {"advisor_images", "advisor_feed"}
    for mod in (_img, _prod, _ra, _tf):
        monkeypatch.setattr(mod, "feature_on", lambda name, _r=real: name in on or _r(name))

ADMIN = {"X-Admin-Key": "advisor-feed-test-only-2026"}

RACKET = {
    "kind": "racket",
    "brand": "Mizuno",
    "model": "Fortius 99 Test",
    "price_vnd": [2_100_000, 2_400_000],
    "weights": ["4U"],
    "balance": "head_heavy",
    "flex": "stiff",
    "levels": ["intermediate", "advanced"],
    "styles": ["attack"],
    "formats": ["doubles", "singles"],
    "max_tension_lbs": 30,
    "note_vi": "Vợt nặng đầu cho người đánh tấn công.",
    "official_url": "https://www.mizuno.com/badminton/fortius-99-test",
    "sources": [],
}

PAGE_OK = "<html><h1>Mizuno Fortius 99 Test</h1><p>Weight: 4U · Balance: Head heavy · Flex: Stiff · 30 lbs</p></html>"
PAGE_WRONG = "<html><h1>Mizuno Fortius 99 Test</h1><p>Weight: 4U · Balance: Head light · Flex: Flexible</p></html>"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])
    monkeypatch.delenv("SMASHPAY_GEMINI_API_KEY", raising=False)
    init_db()
    reset_limiters()
    with db_cursor() as cur:
        cur.execute("DELETE FROM advisor_products")
        cur.execute("DELETE FROM app_settings WHERE key LIKE 'advisor_feed%'")
    products._bump()
    return TestClient(app)


def _page(html, status=200):
    def read(url):
        assert url.startswith("https://")
        return status, feed.page_text(html)

    return read


# ---------- pure rules ----------


def test_clean_candidate_keeps_known_values_only():
    item, problems = feed.clean_candidate({**RACKET, "balance": "very heavy", "weights": ["4U", "9U"], "price_vnd": [10, 20]})
    assert item["balance"] == "" and item["weights"] == ["4U"] and item["price_vnd"] is None
    assert "thiếu điểm cân bằng" in problems and "giá ngoài khoảng hợp lý" in problems


def test_marketplace_and_unknown_brand_never_enter():
    item, problems = feed.clean_candidate({**RACKET, "sources": ["https://shopee.vn/abc"]})
    assert "sàn" in feed.hard_fail(item, problems, set())
    item, problems = feed.clean_candidate({**RACKET, "brand": "NoName"})
    assert "Hãng" in feed.hard_fail(item, problems, set())


def test_known_product_is_a_duplicate_whatever_the_spelling():
    known = {feed.product_key("Yonex", "Astrox 99 Pro")}
    item, problems = feed.clean_candidate({**RACKET, "brand": "yonex", "model": "ASTROX 99 PRO (2024)"})
    assert feed.hard_fail(item, problems, known) == "Đã có trong danh sách sản phẩm."


def test_page_evidence_reads_vietnamese_spec_lines():
    text = feed.page_text("<p>Vợt Mizuno Fortius 99 Test</p><p>Độ cứng: Trung bình</p><p>Điểm cân bằng: Nặng đầu</p>")
    ev = feed.page_evidence({**RACKET, "flex": "medium"}, text)
    assert ev["name"] and ev["fields"]["flex"] is True and ev["fields"]["balance"] is True
    # the label "Độ cứng" alone is not "stiff"
    ev = feed.page_evidence(RACKET, text)
    assert ev["fields"]["flex"] is False


def test_auto_approve_needs_page_name_and_no_contradiction():
    item, problems = feed.clean_candidate(RACKET)
    ev = feed.page_evidence(item, feed.page_text(PAGE_OK))
    value, _ = feed.score(item, problems, True, ev)
    assert feed.decide(item, value, ev, auto=True) == "approved"
    assert feed.decide(item, value, ev, auto=False) == "candidate"
    ev = feed.page_evidence(item, feed.page_text(PAGE_WRONG))
    value, _ = feed.score(item, problems, True, ev)
    assert feed.decide(item, value, ev, auto=True) == "candidate"
    value, _ = feed.score(item, problems, False, None)
    assert feed.decide(item, value, None, auto=True) != "approved"


def test_merge_adds_approved_marks_fresh_and_static_wins():
    static = {"rackets": [{"brand": "Yonex", "model": "Astrox 99 Pro"}], "strings": [], "shoes": [], "shuttles": []}
    fresh, _ = feed.clean_candidate({**RACKET, "released": "2026-10"})
    dup, _ = feed.clean_candidate({**RACKET, "brand": "Yonex", "model": "Astrox 99 Pro"})
    out = feed.merge(static, [fresh, dup], "2026-12-19")
    assert len(out["rackets"]) == 2 and out["rackets"][1]["fresh"] is True


def test_unknown_price_is_kept_in_every_budget():
    item, _ = feed.clean_candidate({**RACKET, "price_vnd": None, "levels": ["new", "casual", "intermediate", "advanced"], "styles": ["attack", "allround", "defense", "control"]})
    catalog = feed.merge({"rackets": [], "strings": [], "shoes": [], "shuttles": []}, [item], "2026-12-19")
    for budget in advisor.BUDGETS:
        names = [r["model"] for r in advisor.recommend({"budget": budget}, catalog)["rackets"]]
        assert "Fortius 99 Test" in names


def test_any_known_brand_can_be_chosen():
    item, _ = feed.clean_candidate({**RACKET, "levels": ["intermediate"], "styles": ["attack"]})
    catalog = feed.merge(advisor.load_catalog(), [item], "2026-12-19")
    out = advisor.recommend({"brand": "mizuno", "budget": "1500_3000", "level": "intermediate", "style": "attack"}, catalog)
    assert out["answers"]["brand"] == "mizuno"
    assert out["rackets"][0]["brand"] == "Mizuno"


# ---------- server ----------


def test_research_file_goes_through_checks(client, monkeypatch):
    monkeypatch.setattr(products, "RESEARCH_PATH", products.RESEARCH_PATH.with_name("nope.json"))
    monkeypatch.setattr(products, "read_page", _page(PAGE_OK))
    with db_cursor() as cur:
        pid = products.add_candidate(cur, RACKET, "research")
        assert products.add_candidate(cur, RACKET, "research") is None  # once only
    summary = products.run_once("test", discover=False)
    assert summary["approved"] == 1
    names = [r["model"] for r in products.catalog()["rackets"]]
    assert "Fortius 99 Test" in names
    info = client.get("/api/advisor/info").json()
    assert {"key": "mizuno", "name": "Mizuno", "count": 1} in info["brands"]["racket"]
    assert pid


def test_contradicting_page_waits_for_the_owner(client, monkeypatch):
    monkeypatch.setattr(products, "RESEARCH_PATH", products.RESEARCH_PATH.with_name("nope.json"))
    monkeypatch.setattr(products, "read_page", _page(PAGE_WRONG))
    with db_cursor() as cur:
        pid = products.add_candidate(cur, RACKET, "research")
    products.run_once("test", discover=False)
    assert "Fortius 99 Test" not in [r["model"] for r in products.catalog()["rackets"]]
    listing = client.get("/api/admin/advisor-products", headers=ADMIN).json()
    row = next(r for r in listing["items"] if r["id"] == pid)
    assert row["status"] == "candidate" and any(c["ok"] is False for c in row["checks"])
    # the owner approves after reading the checks
    out = client.post(f"/api/admin/advisor-products/{pid}", json={"action": "approve"}, headers=ADMIN)
    assert out.status_code == 200 and out.json()["status"] == "approved"
    assert "Fortius 99 Test" in [r["model"] for r in products.catalog()["rackets"]]
    # retire takes it out again
    client.post(f"/api/admin/advisor-products/{pid}", json={"action": "retire"}, headers=ADMIN)
    assert "Fortius 99 Test" not in [r["model"] for r in products.catalog()["rackets"]]


def test_approve_refuses_items_the_advisor_cannot_score(client):
    with db_cursor() as cur:
        pid = products.add_candidate(cur, {**RACKET, "balance": None, "flex": None}, "research")
    out = client.post(f"/api/admin/advisor-products/{pid}", json={"action": "approve"}, headers=ADMIN)
    assert out.status_code == 400
    out = client.post(
        f"/api/admin/advisor-products/{pid}",
        json={"action": "approve", "edits": {"balance": "head_heavy", "flex": "stiff"}},
        headers=ADMIN,
    )
    assert out.status_code == 200 and out.json()["item"]["flex"] == "stiff"


def test_admin_routes_need_the_key(client):
    assert client.get("/api/admin/advisor-products").status_code in (401, 403)
    assert client.post("/api/admin/advisor-feed/run").status_code in (401, 403)
    assert client.put("/api/admin/advisor-feed/settings", json={"auto": False}).status_code in (401, 403)


def test_settings_drop_marketplace_pages(client):
    out = client.put(
        "/api/admin/advisor-feed/settings",
        json={"auto": False, "pages": [{"kind": "racket", "url": "https://shopee.vn/x"}, {"kind": "racket", "url": "https://www.yonex.com/a"}]},
        headers=ADMIN,
    ).json()
    assert out["settings"]["auto"] is False
    assert [p["url"] for p in out["settings"]["pages"]] == ["https://www.yonex.com/a"]


def test_gemini_needs_a_key_and_counts_calls(client, monkeypatch):
    with db_cursor() as cur:
        with pytest.raises(products.FeedError):
            products.gemini(cur, "x")
    monkeypatch.setenv("SMASHPAY_GEMINI_API_KEY", "test-key-not-real")
    calls = []

    class Res:
        status = 200

        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(request, timeout=0):
        calls.append(request.full_url)
        assert request.headers.get("X-goog-api-key") == "test-key-not-real"
        assert "test-key-not-real" not in request.full_url  # key in a header, never in the URL
        return Res(b'{"candidates":[{"content":{"parts":[{"text":"[{\\"model\\":\\"A\\"}]"}]}}]}')

    monkeypatch.setattr(products.urllib.request, "urlopen", fake_urlopen)
    with db_cursor() as cur:
        assert products.gemini(cur, "x") == [{"model": "A"}]
        assert products.state(cur)["calls"] == 1


def test_read_page_refuses_private_and_marketplace(client):
    for url in ("http://www.yonex.com/a", "https://127.0.0.1/a", "https://shopee.vn/a", "https://localhost/a"):
        with pytest.raises(products.FeedError):
            products.read_page(url)


def test_only_the_brands_own_site_counts_as_official():
    """19/12/2026 review: "victorinox.com" or "yonex-sale.example" are not the brand's site."""
    assert feed.is_official("https://www.yonex.com/a", "Yonex")
    assert feed.is_official("https://badminton.yonex.co.jp/a", "Yonex")
    assert feed.is_official("https://www.victorsport.com/a", "Victor")
    assert not feed.is_official("https://victorinox.com/a", "Victor")
    assert not feed.is_official("https://yonex-sale.example/a", "Yonex")
    assert not feed.is_official("https://yonex.evil.example/a", "Yonex")
    assert feed.is_official("https://shopvnb.com/a", "Yonex", ["shopvnb.com"])


def test_public_note_drops_links_discounts_and_marketplaces():
    assert feed.clean_candidate({**RACKET, "note_vi": "Giảm 50% tại Shopee"})[0]["note_vi"] == ""
    assert feed.clean_candidate({**RACKET, "note_vi": "Gọi 0912345678"})[0]["note_vi"] == ""
    assert feed.clean_candidate(RACKET)[0]["note_vi"] == RACKET["note_vi"]


def test_a_list_page_never_approves_by_itself(client, monkeypatch):
    listing = "https://www.mizuno.com/badminton/racquets"
    monkeypatch.setattr(products, "RESEARCH_PATH", products.RESEARCH_PATH.with_name("nope.json"))
    monkeypatch.setattr(products, "read_page", _page(PAGE_OK))
    with db_cursor() as cur:
        products.save_settings(cur, None, [{"kind": "racket", "url": listing}], None)
        products.add_candidate(cur, {**RACKET, "model": "Fortius 99 Test", "official_url": listing}, "gemini")
    summary = products.run_once("test", discover=False)
    assert summary["approved"] == 0
    with db_cursor() as cur:
        products.save_settings(cur, None, products.DEFAULT_PAGES, None)


# ---------- every brand, every product, one share of the brands a day ----------

LIST_1 = """<html><h1>Vợt cầu lông Mizuno</h1>
<a href="/vot-mizuno-fortius-99-test.html"><img alt="Vợt Mizuno Fortius 99 Test"></a><span>2.150.000đ</span>
<a href="/vot-mizuno-altius-01.html">Vợt Mizuno Altius 01</a><span>1.890.000 ₫</span>
<a href="https://shopee.vn/x">Mua trên sàn</a>
<a rel="next" href="?page=2">Sau ›</a></html>"""
LIST_2 = """<html><a href="/vot-mizuno-jpx-limited.html">Vợt Mizuno JPX Limited</a><span>3.050.000đ</span></html>"""
PRODUCT = """<html><h1>Vợt Mizuno Fortius 99 Test</h1><p>Điểm cân bằng: Hơi nặng đầu</p><p>Độ cứng: Cứng</p>
<p>Trọng lượng: 4U</p><p>Mức căng tối đa: 30 lbs</p></html>"""


def test_brands_are_shared_over_the_week():
    days = feed.assign_days({b: n for b, n in zip("ABCDEFGHIJKLMN", [4, 4, 4, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1, 1])})
    assert set(days.values()) == set(range(7)) and len(days) == 14
    load = [0] * 7
    for b, n in zip("ABCDEFGHIJKLMN", [4, 4, 4, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1, 1]):
        load[days[b]] += n
    assert max(load) - min(load) <= 1  # no day carries the whole week


def test_list_page_links_next_page_prices_and_specs():
    links = feed.page_links(LIST_1, "https://shopvnb.com/vot-cau-long-mizuno.html")
    assert ("Vợt Mizuno Fortius 99 Test", "https://shopvnb.com/vot-mizuno-fortius-99-test.html") in links
    assert not any("shopee" in u for _, u in links)
    assert feed.next_page_url(LIST_1, "https://shopvnb.com/vot-cau-long-mizuno.html") == "https://shopvnb.com/vot-cau-long-mizuno.html?page=2"
    assert feed.next_page_url(LIST_2, "https://shopvnb.com/vot-cau-long-mizuno.html?page=2") == ""
    assert feed.page_prices(LIST_1) == [2_150_000, 1_890_000]
    assert feed.price_confirmed(2_150_000, [2_150_000]) and not feed.price_confirmed(2_900_000, [2_150_000])
    specs = feed.page_specs("racket", feed.page_text(PRODUCT))
    assert specs == {"balance": "slightly_head_heavy", "flex": "stiff", "weights": ["4U"], "max_tension_lbs": 30}
    assert "Vợt Mizuno Fortius 99 Test" in feed.visible_text(PRODUCT)


def test_the_day_reads_its_brands_whole_list(client, monkeypatch):
    monday = products.datetime(2026, 12, 21, 9, 0)
    monkeypatch.setattr(products, "now_vn", lambda: monday)
    monkeypatch.setattr(products, "RESEARCH_PATH", products.RESEARCH_PATH.with_name("nope.json"))
    monkeypatch.setattr(products, "CALL_GAP_SECONDS", 0)
    monkeypatch.setenv("SMASHPAY_GEMINI_API_KEY", "test-key-not-real")
    with db_cursor() as cur:
        products.save_settings(cur, None, [{"brand": "Mizuno", "kind": "racket", "url": "https://shopvnb.com/vot-cau-long-mizuno.html"}], ["shopvnb.com"])
    pages = {"https://shopvnb.com/vot-cau-long-mizuno.html": LIST_1, "https://shopvnb.com/vot-cau-long-mizuno.html?page=2": LIST_2}
    read = []
    monkeypatch.setattr(products, "read_html", lambda url: (read.append(url), (200, pages[url]))[1])
    monkeypatch.setattr(products, "read_page", _page(PRODUCT))
    asked = []

    def fake_gemini(cur, prompt):
        asked.append(prompt)
        if "?page=2" in prompt.split("\n")[0]:
            return [{"brand": "Mizuno", "model": "JPX Limited", "official_url": "https://evil.example/jpx", "price_vnd": 3_050_000}]
        return [
            {"brand": "Mizuno", "model": "Fortius 99 Test", "official_url": "https://shopvnb.com/vot-mizuno-fortius-99-test.html", "price_vnd": 2_150_000,
             "levels": ["intermediate"], "styles": ["attack"], "arm_friendly": True},
            {"brand": "Mizuno", "model": "Altius 01", "official_url": "https://shopvnb.com/vot-mizuno-altius-01.html", "price_vnd": 9_990_000},
        ]

    monkeypatch.setattr(products, "gemini", fake_gemini)
    summary = products.run_once("test")
    assert summary["brands"] == ["Mizuno"] and summary["added"] == 3, summary
    assert read == list(pages)  # the whole list, page 2 too
    assert "LINKS:" in asked[0] and "https://shopvnb.com/vot-mizuno-fortius-99-test.html" in asked[0]
    with db_cursor() as cur:
        cur.execute("SELECT data FROM advisor_products")
        items = {json.loads(r["data"])["model"]: json.loads(r["data"]) for r in cur.fetchall()}
    assert items["Fortius 99 Test"]["price_vnd"] == [2_150_000, 2_150_000]  # shown on the page
    assert items["Altius 01"]["price_vnd"] is None  # 9.990.000 is not on the page
    assert items["JPX Limited"]["official_url"] == ""  # not one of the page's links
    assert "arm_friendly" not in items["Fortius 99 Test"] or not items["Fortius 99 Test"]["arm_friendly"]
    # Specs the product page states were filled by the server itself.
    assert items["Fortius 99 Test"]["balance"] == "slightly_head_heavy" and items["Fortius 99 Test"]["flex"] == "stiff"
    # Tuesday: Mizuno is not read again (its day is Monday), nothing new to check.
    monkeypatch.setattr(products, "now_vn", lambda: products.datetime(2026, 12, 22, 9, 0))
    read.clear()
    assert products.run_once("test")["brands"] == [] and read == []


def test_daily_budget_and_daily_run(client, monkeypatch):
    now = {"t": products.datetime(2026, 12, 21, 2, 0)}
    monkeypatch.setattr(products, "now_vn", lambda: now["t"])
    monkeypatch.setenv("SMASHPAY_GEMINI_DAILY_CALLS", "2")
    monkeypatch.setenv("SMASHPAY_GEMINI_API_KEY", "test-key-not-real")
    with db_cursor() as cur:
        assert products.due(cur)  # never ran
        st = products.state(cur)
        st.update({"calls": 2, "last_run": "2026-12-21 01:00:00"})
        products._write(cur, products.STATE_KEY, st)
        with pytest.raises(products.QuotaError):
            products.gemini(cur, "x")
        assert not products.due(cur)  # ran today
        now["t"] = products.datetime(2026, 12, 22, 2, 30)
        assert not products.due(cur)  # a new day, but before 03:00
        now["t"] = products.datetime(2026, 12, 22, 3, 5)
        assert products.due(cur) and products.state(cur)["calls"] == 0  # new day, fresh budget


def test_robots_txt_is_honoured(client, monkeypatch):
    products._robots.clear()

    def fake_get(url):
        if url.endswith("/robots.txt"):
            return 200, "User-agent: *\nDisallow: /private/\n"
        return 200, "<html>ok</html>"

    monkeypatch.setattr(products, "_get", fake_get)
    monkeypatch.setattr(products, "_check_url", lambda url: None)
    monkeypatch.setattr(products, "HOST_GAP_SECONDS", 0)
    assert products.read_html("https://robots-test.example/list")[0] == 200
    with pytest.raises(products.FeedError):
        products.read_html("https://robots-test.example/private/a")
    products._robots.clear()


def test_shop_menus_are_left_out_and_shopify_feeds_read():
    links = [("Giỏ hàng", "https://shopvnb.com/gio-hang"), ("Vợt Yonex Astrox 99", "https://shopvnb.com/vot-yonex-astrox-99.html"),
             ("Vợt Yonex Nanoflare 800", "https://shopvnb.com/vot-yonex-nanoflare-800.html"), ("Vợt Yonex Arcsaber 11", "https://shopvnb.com/x.html?yonex=1"),
             ("Vợt Lining Axforce 80", "https://shopvnb.com/vot-lining-axforce-80.html")]
    assert [t for t, _ in feed.product_links(links, "Yonex")] == ["Vợt Yonex Astrox 99", "Vợt Yonex Nanoflare 800", "Vợt Yonex Arcsaber 11"]
    assert feed.product_links(links, "Kizuna") == links  # nothing names it: show everything
    assert feed.with_param("https://shopvnb.com/qua-cau-long.html?thuong_hieu=8", "page", 3) == "https://shopvnb.com/qua-cau-long.html?thuong_hieu=8&page=3"
    raw = json.dumps({"products": [{"title": "RSL Classic Tourney", "handle": "rsl-classic", "product_type": "Shuttlecock", "variants": [{"price": "39.00"}]}]})
    html = feed.shopify_page(raw, "https://rslbadminton.com/collections/all")
    assert feed.page_links(html, "https://rslbadminton.com/collections/all") == [("RSL Classic Tourney", "https://rslbadminton.com/products/rsl-classic")]
    assert feed.page_prices(html) == []  # a shop selling in dollars: no VND price
    assert feed.page_prices(feed.shopify_page(raw.replace("39.00", "1890000.00"), "https://lining.com.vn/collections/x", vnd=True)) == [1_890_000]
    assert feed.shopify_page('{"products": []}', "https://rslbadminton.com/collections/all") == ""


def test_who_a_racket_suits_from_its_specs():
    item = feed.derive_fit({"kind": "racket", "balance": "head_light", "flex": "flexible"})
    assert item["styles"] == ["defense", "control"] and item["levels"] == ["new", "casual"] and item["derived"] == ["levels", "styles"]
    stated = feed.derive_fit({"kind": "racket", "balance": "head_heavy", "flex": "stiff", "styles": ["allround"], "levels": ["advanced"]})
    assert stated["styles"] == ["allround"] and "derived" not in stated  # what the page says wins
    assert "derived" not in feed.derive_fit({"kind": "shoe", "balance": "head_heavy"})


def test_every_brand_has_a_list_and_the_week_is_balanced():
    pages = products.DEFAULT_PAGES
    brands = {p["brand"] for p in pages}
    assert len(brands) >= 60 and all(feed.brand_name(b) == b for b in brands)
    for name in ("Yonex", "Victor", "Li-Ning", "Mizuno", "Kumpoo", "Apacs", "Felet", "Venson (VS)", "Kawasaki", "Hải Yến", "Thành Công", "RSL"):
        assert name in brands, name
    assert all(p["url"].startswith("https://") and not feed.is_marketplace(p["url"]) for p in pages)
    conf = {"pages": [{**p, **products._paging(p)} for p in pages]}
    days = products.schedule(conf)
    load = [0] * 7
    for p in conf["pages"]:
        load[days[p["brand"]]] += p["est"]
    assert max(load) <= products.daily_calls() * 0.8, load  # room left for checking products


def test_an_unchanged_page_costs_no_call_and_gone_products_leave(client, monkeypatch):
    monkeypatch.setattr(products, "now_vn", lambda: products.datetime(2026, 12, 21, 9, 0))
    monkeypatch.setattr(products, "RESEARCH_PATH", products.RESEARCH_PATH.with_name("nope.json"))
    monkeypatch.setattr(products, "CALL_GAP_SECONDS", 0)
    monkeypatch.setenv("SMASHPAY_GEMINI_API_KEY", "test-key-not-real")
    page = {"brand": "Mizuno", "kind": "racket", "url": "https://shopvnb.com/vot-cau-long-mizuno.html"}
    html = {"now": LIST_2}
    monkeypatch.setattr(products, "read_html", lambda url: (200, html["now"]) if "page" not in url else (404, ""))
    calls = []

    def fake_gemini(cur, prompt):
        calls.append(1)
        return [{"brand": "Mizuno", "model": "JPX Limited", "official_url": "https://shopvnb.com/vot-mizuno-jpx-limited.html"}]

    monkeypatch.setattr(products, "gemini", fake_gemini)
    summary = {"added": 0}
    products._discover_page(page, summary, {})
    products._discover_page(page, summary, {})
    assert summary["added"] == 1 and len(calls) == 1  # the second read found the same page
    with db_cursor() as cur:
        cur.execute("UPDATE advisor_products SET status = 'approved'")
        assert [x["model"] for x in products.approved_items(cur)] == ["JPX Limited"]
    html["now"] = "<html><a href='/vot-mizuno-other.html'>Vợt Mizuno Other</a></html>"
    monkeypatch.setattr(products, "gemini", lambda cur, prompt: [])
    products._discover_page(page, summary, {})
    with db_cursor() as cur:
        assert [x["model"] for x in products.approved_items(cur)] == ["JPX Limited"]  # one miss: maybe a glitch
    html["now"] = "<html><a href='/vot-mizuno-other2.html'>Vợt Mizuno Other 2</a></html>"
    products._discover_page(page, summary, {})
    with db_cursor() as cur:
        assert products.approved_items(cur) == []  # two full reads without it: no longer sold


def test_a_busy_site_is_left_alone(client, monkeypatch):
    products._busy.clear()
    hits = []
    monkeypatch.setattr(products, "_check_url", lambda url: None)
    monkeypatch.setattr(products, "_polite", lambda url: None)
    monkeypatch.setattr(products, "_get", lambda url: (hits.append(url), (429, ""))[1])
    with pytest.raises(products.SiteBusy):
        products.read_html("https://busy.example/a")
    with pytest.raises(products.SiteBusy):
        products.read_html("https://busy.example/b")
    assert hits == ["https://busy.example/a"]  # the second read never went out
    products._busy.clear()
