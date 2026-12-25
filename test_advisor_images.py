"""Ảnh thật của sản phẩm trong Tư vấn (19/12/2026, phương án B): the brand's own photo, matched
strictly, cleaned, kept on our server, taken down on request."""

import json
import os
import struct
import tempfile
import zlib

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-advisor-images-")

import pytest
from fastapi.testclient import TestClient

import advisor_feed as feed
import product_images as pi
from api import advisor_images as images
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

ADMIN = {"X-Admin-Key": "advisor-images-test-only-2026"}


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def png(size=200, text=True) -> bytes:
    rows = b"".join(b"\x00" + bytes([200]) * size for _ in range(size))
    out = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
    if text:
        out += _chunk(b"tEXt", b"Author\x00someone@example.com")
    return out + _chunk(b"IDAT", zlib.compress(rows)) + _chunk(b"IEND", b"")


def webp_with_exif() -> bytes:
    vp8x = bytes([0x08 | 0x04, 0, 0, 0]) + (199).to_bytes(3, "little") + (149).to_bytes(3, "little")
    vp8l = b"\x2f" + ((199) | (149 << 14)).to_bytes(4, "little") + b"\x00" * 5
    chunks = b"VP8X" + struct.pack("<I", len(vp8x)) + vp8x
    chunks += b"VP8L" + struct.pack("<I", len(vp8l)) + vp8l
    exif = b"Exif\x00\x00GPS-secret"
    chunks += b"EXIF" + struct.pack("<I", len(exif)) + exif
    body = b"WEBP" + chunks
    return b"RIFF" + struct.pack("<I", len(body)) + body


SITEMAP_INDEX = """<?xml version="1.0"?><sitemapindex>
<sitemap><loc>https://www.yonex.com/sitemap_products_1.xml?from=1&amp;to=2</loc></sitemap>
<sitemap><loc>https://www.yonex.com/sitemap_pages_1.xml</loc></sitemap>
</sitemapindex>"""

PRODUCTS = """<?xml version="1.0"?><urlset>
<url><loc>https://www.yonex.com/</loc></url>
<url><loc>https://www.yonex.com/products/astrox-88d-game</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/game.png?v=1</image:loc><image:title>ASTROX 88D GAME</image:title></image:image></url>
<url><loc>https://www.yonex.com/products/astrox-88d-pro-shirt</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/shirt.png?v=1</image:loc><image:title>ASTROX 88D PRO T-SHIRT</image:title></image:image></url>
<url><loc>https://www.yonex.com/products/astrox-88d-pro</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/pro.png?v=1</image:loc><image:title>ASTROX 88D PRO</image:title></image:image></url>
<url><loc>https://www.yonex.com/products/bg65-titanium-set</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/bg65ti.png?v=1</image:loc><image:title>BG65 TITANIUM - SET</image:title></image:image></url>
<url><loc>https://www.yonex.com/products/bg65-set</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/bg65.png?v=1</image:loc><image:title>BG65 - SET</image:title></image:image></url>
</urlset>"""


# ---------- matching: strict on purpose ----------

def _entries():
    return pi.parse_sitemap(PRODUCTS)[1]


def test_the_model_itself_never_a_sibling_or_a_shirt():
    hit = pi.match("Yonex", "Astrox 88D Pro (2024)", "racket", _entries(), ("yonex",))
    assert hit and hit["page"].endswith("/astrox-88d-pro")
    assert pi.match("Yonex", "Astrox 88D Tour", "racket", _entries(), ("yonex",)) is None
    assert pi.match("Yonex", "BG65", "string", _entries(), ("yonex",))["page"].endswith("/bg65-set")
    assert pi.match("Yonex", "BG65 Titanium", "string", _entries(), ("yonex",))["page"].endswith("/bg65-titanium-set")
    # A newer generation is another model; a word of another script is never harmless.
    two = [{"page": "https://www.yonex.com/products/x", "title": "POWER CUSHION - 65 Z4 (MENS)"}]
    assert pi.match("Yonex", "Power Cushion 65Z", "shoe", two) is None
    hang = [{"page": "https://www.victorsport.com/product/p9200-s", "title": "P9200夯"}]
    assert pi.match("Victor", "P9200", "shoe", hang) is None
    # A colour code letter is fine; "chính hãng" in an address is not a model word.
    assert pi.match("Victor", "Jetspeed S 12 II", "racket", [{"page": "https://www.victorsport.com/product/a", "title": "JETSPEED S 12 II R"}])
    slug = [{"page": "https://venson.vn/san-pham/vot-cau-long-vs-blade-7100-chinh-hang/"}]
    assert pi.match("Venson (VS)", "VS Blade 7100", "racket", slug, ("venson", "vs"))
    many = [{"page": "https://venson.vn/san-pham/vot-cau-long-vs-blade-7000-7100-7200-chinh-hang/"}]
    assert pi.match("Venson (VS)", "VS Blade 7100", "racket", many, ("venson", "vs")) is None


def test_sitemaps_and_smaller_copies():
    subs, entries = pi.parse_sitemap(SITEMAP_INDEX)
    assert entries == [] and pi.product_sitemaps(subs) == ["https://www.yonex.com/sitemap_products_1.xml?from=1&to=2"]
    _, entries = pi.parse_sitemap(PRODUCTS)
    assert entries[0] == {"page": "https://www.yonex.com/"}
    assert entries[3]["image"].endswith("pro.png?v=1") and entries[3]["title"] == "ASTROX 88D PRO"
    assert pi.small_url("https://cdn.shopify.com/s/files/1/pro.png?v=1&width=1920") == "https://cdn.shopify.com/s/files/1/pro.png?v=1&width=480"
    assert pi.small_url("https://x.cloudfront.net/a.webp") == "https://x.cloudfront.net/a.webp"
    html = '<meta property="og:image" content="http://www.yonex.com/cdn/shop/files/a.png?v=2">'
    assert pi.page_image(html, "https://www.yonex.com/products/a") == "https://www.yonex.com/cdn/shop/files/a.png?v=2"


def test_only_real_pictures_without_their_hidden_text():
    assert pi.image_kind(b"<svg xmlns='http://www.w3.org/2000/svg'/>") == ""
    assert pi.image_kind(b"GIF89a....") == ""
    clean, w, h = pi.clean_png(png())
    assert (w, h) == (200, 200) and b"tEXt" not in clean and b"example.com" not in clean
    clean, w, h = pi.clean_webp(webp_with_exif())
    assert (w, h) == (200, 150) and b"GPS-secret" not in clean and clean[20] & 0x0C == 0
    assert struct.unpack("<I", clean[4:8])[0] + 8 == len(clean)
    with pytest.raises(ValueError):
        pi.clean_png(png()[:60])


# ---------- the daily job, the advisor answer, taking photos down ----------

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])
    init_db()
    reset_limiters()
    with db_cursor() as cur:
        cur.execute("DELETE FROM advisor_images")
        cur.execute("DELETE FROM advisor_products")
        cur.execute("DELETE FROM app_settings WHERE key LIKE 'advisor_%'")
    for f in images.IMAGES_DIR.glob("*") if images.IMAGES_DIR.exists() else []:
        if f.is_file():
            f.unlink()
    for f in images.SITEMAP_DIR.glob("*") if images.SITEMAP_DIR.exists() else []:
        f.unlink()
    products._bump()
    fetched = []

    def fake_fetch(url, accept, limit):
        fetched.append(url)
        if url == "https://www.yonex.com/sitemap.xml":
            return 200, SITEMAP_INDEX.encode(), "utf-8"
        if url.startswith("https://www.yonex.com/sitemap_products_1.xml"):
            return 200, PRODUCTS.encode(), "utf-8"
        if url.startswith("https://cdn.shopify.com/"):
            # The brand's server makes both copies: one for the lists, one to zoom into.
            assert "width=480" in url or "width=1600" in url
            return 200, png(600 if "width=1600" in url else 200), ""
        return 404, b"", ""

    monkeypatch.setattr(images, "_fetch", fake_fetch)
    monkeypatch.setattr(pi, "IMAGE_SITES", {"Yonex": ("https://www.yonex.com/sitemap.xml",)})
    monkeypatch.setattr(pi, "IMAGE_LISTS", {})
    c = TestClient(app)
    c.fetched = fetched
    return c


ANSWERS = {"level": "advanced", "style": "attack", "format": "doubles", "strength": "strong", "budget": "1500_3000", "brand": "yonex"}


def test_photos_come_to_the_advisor_from_our_own_server(client):
    summary = images.run_once()
    assert summary["found"] >= 3
    # Only the brands' own sites (a sitemap, or a product's own page there), never a shop.
    assert client.fetched and all(feed.is_official(u, "Yonex") or feed.is_official(u, "Victor") or u.startswith("https://cdn.shopify.com/") for u in client.fetched)
    with db_cursor() as cur:
        cur.execute("SELECT * FROM advisor_images WHERE pkey = ?", (feed.product_key("Yonex", "Astrox 88D Pro (2024)"),))
        row = cur.fetchone()
    assert row["status"] == "ok" and row["page"] == "https://www.yonex.com/products/astrox-88d-pro"
    data = client.post("/api/advisor/racket", json=ANSWERS).json()
    game = next(r for r in data["rackets"] if r["model"].startswith("Astrox 88D Game"))
    assert game["image"]["credit"] == "Ảnh: Yonex" and game["image"]["page"].endswith("/astrox-88d-game")
    assert not any(r.get("image") for r in data["rackets"] if not r["model"].startswith("Astrox 88D"))
    src = game["image"]["src"]
    assert src.startswith("/api/advisor/images/") and "cdn.shopify" not in src
    got = client.get(src)
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"
    assert got.headers["x-content-type-options"] == "nosniff" and b"tEXt" not in got.content
    # Nothing else is served from that folder.
    assert client.get("/api/advisor/images/..%2F..%2Fbadminton.db").status_code == 404
    assert client.get("/api/advisor/images/0123456789abcdef0123.svg").status_code == 404
    # A second run does not fetch again before the month is over.
    client.fetched.clear()
    images.run_once()
    assert not any(u.startswith("https://cdn.shopify.com/") for u in client.fetched)


def test_the_owner_takes_a_photo_or_a_brand_down(client):
    images.run_once()
    key = feed.product_key("Yonex", "Astrox 88D Pro (2024)")
    assert client.get("/api/admin/advisor-images").status_code in (401, 403)
    listing = client.get("/api/admin/advisor-images", headers=ADMIN).json()
    item = next(i for i in listing["items"] if i["pkey"] == key)
    name = item["src"].rsplit("/", 1)[1]
    out = client.post("/api/admin/advisor-images/remove", json={"pkey": key}, headers=ADMIN)
    assert out.status_code == 200
    assert not (images.IMAGES_DIR / name).exists()
    assert key not in images.image_map()
    images.run_once(limit=500)  # a photo taken down stays down
    assert key not in images.image_map()
    client.post("/api/admin/advisor-images/remove", json={"pkey": key, "back": True}, headers=ADMIN)
    images.run_once(limit=500)
    assert key in images.image_map()
    # The brand asks: every photo of it goes, none is fetched again.
    out = client.put("/api/admin/advisor-images/brands", json={"brand": "Yonex", "off": True}, headers=ADMIN).json()
    assert out["off_brands"] == ["Yonex"] and images.image_map() == {}
    assert not list(images.IMAGES_DIR.glob("*.png"))
    images.run_once(limit=500)
    assert images.image_map() == {}
    client.put("/api/admin/advisor-images/brands", json={"brand": "Yonex", "off": False}, headers=ADMIN)
    images.run_once(limit=500)
    assert key in images.image_map()


def test_a_photo_on_a_marketplace_or_a_fake_picture_is_refused(client, monkeypatch):
    def fake_fetch(url, accept, limit):
        if url == "https://www.yonex.com/sitemap.xml":
            return 200, PRODUCTS.replace("https://cdn.shopify.com/s/files/1/pro.png", "https://cf.shopee.vn/file/pro").encode(), "utf-8"
        if url.startswith("https://cdn.shopify.com/"):
            return 200, b"<svg onload=alert(1)>", ""
        return 404, b"", ""

    monkeypatch.setattr(images, "_fetch", fake_fetch)
    images.run_once()
    with db_cursor() as cur:
        cur.execute("SELECT status, note FROM advisor_images")
        rows = cur.fetchall()
    assert rows and all(r["status"] == "none" for r in rows)
    assert images.image_map() == {}


def test_a_model_approved_today_gets_its_photo_today(client, monkeypatch):
    images.run_once()  # the brand's list is now saved
    newer = PRODUCTS.replace("</urlset>", '<url><loc>https://www.yonex.com/products/nanoflare-1000-tour</loc><image:image><image:loc>https://cdn.shopify.com/s/files/1/nf.png?v=1</image:loc><image:title>NANOFLARE 1000 TOUR</image:title></image:image></url></urlset>')
    real = images._fetch

    def fetch(url, accept, limit):
        if url.startswith("https://www.yonex.com/sitemap_products_1.xml"):
            return 200, newer.encode(), "utf-8"
        return real(url, accept, limit)

    monkeypatch.setattr(images, "_fetch", fetch)
    item = {"brand": "Yonex", "brand_name": "Yonex", "model": "Nanoflare 1000 Tour", "kind": "racket"}
    # Saved an hour ago: not read again for the new model (once a day at most)…
    assert images._find(item, set()) == ("", "", "", "")
    # …saved two days ago: read again, the new model is there.
    for f in images.SITEMAP_DIR.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        data["at"] -= 2 * 86400
        f.write_text(json.dumps(data), encoding="utf-8")
    page, src, _, _ = images._find(item, set())
    assert page.endswith("/nanoflare-1000-tour") and "width=480" in src


# ---------- 25/12/2026: more brands, and a bigger copy to zoom into ----------

KUMPOO = """<div><a class="hv" title="Vợt" href="/nebula.html"><img class="lazy" src="/blank.gif" alt="Kumpoo Nebula" data-src="/uploads/.thumbs/images/nebula.jpg"></a></div>
<div><a href="/k520.html"><img data-src="https://kumpoo.vn/uploads/.thumbs/images/k520.jpg" alt="Kumpoo K520 Pro Đen,Trắng"></a></div>
<div><a href="/tin-tuc.html">Không có ảnh</a><a href="javascript:alert(1)"><img src="x.jpg" alt="Bẫy"></a></div>"""


def test_a_list_page_gives_each_product_its_photo_and_name():
    got = pi.parse_list(KUMPOO, "https://kumpoo.vn/vot-cau-long.html")
    assert [(e["page"], e["title"]) for e in got] == [
        ("https://kumpoo.vn/nebula.html", "Kumpoo Nebula"),
        ("https://kumpoo.vn/k520.html", "Kumpoo K520 Pro Đen,Trắng"),
    ]
    assert got[0]["image"] == "https://kumpoo.vn/uploads/.thumbs/images/nebula.jpg"
    assert pi.big_url(got[0]["image"]) == "https://kumpoo.vn/uploads/images/nebula.jpg"
    assert pi.big_url("https://dkjulgymkya8y.cloudfront.net/x.webp") == ""  # one size only: that one is zoomed


def test_names_the_brand_writes_two_ways_still_never_a_sibling():
    def found(brand, kind, model, titles):
        entries = [{"page": f"https://x.vn/{i}", "image": f"https://x.vn/{i}.jpg", "title": t} for i, t in enumerate(titles)]
        hit = pi.match(brand, model, kind, entries)
        return hit["title"] if hit else None

    assert found("Victor", "racket", "Thruster Hammer Light", ["THRUSTER HMR", "THRUSTER HMR LIGHT G"]) == "THRUSTER HMR LIGHT G"
    assert found("Victor", "racket", "ARS 30H", ["AURASPEED 90K", "AURASPEED 30H"]) == "AURASPEED 30H"
    assert found("Yonex", "racket", "Nanoflare 001A", ["NANOFLARE 001 CLEAR", "NANOFLARE 001 ABILITY"]) == "NANOFLARE 001 ABILITY"
    assert found("Yonex", "racket", "Nanoflare 001A", ["NANOFLARE 001 FEEL", "NANOFLARE 002 ABILITY"]) is None
    assert found("Kumpoo", "racket", "Power Control K520 Pro", ["Kumpoo K520", "Kumpoo K520 Pro Đen,Trắng"]) == "Kumpoo K520 Pro Đen,Trắng"


def test_lining_vietnam_writes_the_series_its_own_way():
    """lining.com.vn: the Chinese series names, item codes, "(Khung vợt)", one-character numerals."""
    entries = [
        {"page": f"https://lining.com.vn/products/{i}", "image": f"https://cdn.hstatic.net/products/1000312752/{i}.jpg", "title": t}
        for i, t in enumerate((
            "Vợt cầu lông Li-Ning Axforce Thunder 10 (5U)Blue AYPU109-5 (Khung vợt)",
            "Vợt cầu lông Axforce 100 - 4U Black Golden Unisex P-AYPT235-4V (Khung Vợt)",
            "Vợt cầu lông Axforce 100 Gen II Unisex P-AYPV039-4V (Khung Vợt)",
            "Vợt cầu lông Li Ning Aeronaut 6000C AYPT415-3 (Khung vợt)",
            "Vợt cầu lông Aeronaut 6000 P-AYPT411-3 (Khung vợt)",
            "Khung vợt cầu lông Axforce 30 EX - Light - 5U Unisex P-AYPV005-5V",
            "Vợt cầu lông Li-ning Thunder Axforce 80 JR (5U) AYPT297-5 (Khung vợt)",
            "Giày cầu lông SAGA Ⅲ PRO Unisex P-AYAV001-5",
            "Băng quấn cán vợt cầu lông Unisex P-ASJU005-1V",
        ))
    ]

    def found(kind, model):
        hit = pi.match("Li-Ning", model, kind, entries)
        return hit and int(hit["page"].rsplit("/", 1)[1])

    assert found("racket", "Axforce 10") == 0
    assert found("racket", "Axforce 100") == 1 and found("racket", "Axforce 100 Gen 2") == 2
    assert found("racket", "Aeronaut 6000") == 4 and found("racket", "Aeronaut 6000C") == 3
    assert found("racket", "Axforce 30") is None and found("racket", "Axforce 80") is None  # EX and the junior racket
    assert found("shoe", "Saga 3 Pro") == 7 and found("shoe", "Saga 3") is None
    src = entries[0]["image"]
    assert pi.small_url(src).endswith("/0_large.jpg") and pi.big_url(src) == src
    # One server for every shop of that platform: only this shop's folder.
    assert images.photo_host_ok(src, "Li-Ning") and not images.photo_host_ok(src, "Yonex")
    assert not images.photo_host_ok("https://cdn.hstatic.net/products/2000000000/0.jpg", "Li-Ning")


def test_a_photo_only_from_the_brands_own_servers():
    cloud = "https://dkjulgymkya8y.cloudfront.net/a.webp"
    assert images.photo_host_ok(cloud, "Victor") and not images.photo_host_ok(cloud, "Yonex")
    assert not images.photo_host_ok("https://other.cloudfront.net/a.webp", "Victor")
    assert images.photo_host_ok("https://kumpoo.vn/uploads/images/a.jpg", "Kumpoo")
    assert not images.photo_host_ok("https://kumpoo.vn.example.com/a.jpg", "Kumpoo")
    assert not images.photo_host_ok("", "Victor")


def test_two_versions_in_brackets_and_words_the_site_spells_its_own_way():
    def found(brand, kind, model, titles):
        entries = [{"page": f"https://x.vn/{i}", "image": f"https://x.vn/{i}.jpg", "title": t} for i, t in enumerate(titles)]
        hit = pi.match(brand, model, kind, entries)
        return hit["title"] if hit else None

    victor = ["P9200JR D", "P9200II A", "P9200cHP B", "P9200NTD A"]
    assert found("Victor", "shoe", "P9200 (cHP / NTD)", victor) == "P9200cHP B"
    assert found("Victor", "shoe", "P9200 (cHP / NTD)", victor[:2]) is None
    assert pi.model_variants("Astrox 88D Pro (2024)") == ["Astrox 88D Pro (2024)"]
    assert pi.model_variants("Vina Star Xanh (tập luyện)") == ["Vina Star Xanh (tập luyện)"]
    assert found("Yonex", "shoe", "Subaxia GT Men", ["SUBAXIA GT (WIDE)", "SUBAXIA GT (MENS)"]) == "SUBAXIA GT (MENS)"
    # Kizuna's own site: Z63X and Z69T are other strings than the Z63 and Z69 sold here.
    kizuna = ["Online Store - Z63X Premium", "Online Store - Z69T Titanium", "Online Store - Z65 Premium"]
    assert found("Kizuna", "string", "Z65", kizuna) == "Online Store - Z65 Premium"
    assert found("Kizuna", "string", "Z63", kizuna) is None and found("Kizuna", "string", "Z69", kizuna) is None


def test_a_brand_whose_terms_forbid_it_has_no_photo_at_all(client):
    """25/12/2026: Mizuno, Gosen and Apacs write that their photos may not be used elsewhere."""
    assert pi.PHOTO_FORBIDDEN >= {"Mizuno", "Gosen", "Apacs"} and not pi.PHOTO_FORBIDDEN & pi.photo_brands()
    assert not images.photo_host_ok("https://vnm.mizuno.com/cdn/shop/files/a.jpg", "Mizuno")
    # A photo kept from before the terms were read: not shown, and gone after the next run.
    stem = "ab" * 10
    images.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    kept = images.IMAGES_DIR / f"{stem}.jpg"
    kept.write_bytes(b"x")
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO advisor_images (pkey, brand, model, kind, status, page, src, title, file, bytes, width, height, note, checked_at)"
            " VALUES ('mizuno:altiussonic', 'Mizuno', 'Altius Sonic', 'racket', 'ok', 'https://vnm.mizuno.com/a', '', '', ?, 1, 200, 200, '', '2026-12-25 03:00')",
            (kept.name,),
        )
    images.products._bump()
    assert "mizuno:altiussonic" not in images.image_map()
    images.run_once(limit=0)
    assert not kept.exists()
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM advisor_images WHERE brand = 'Mizuno'")
        assert cur.fetchone()["n"] == 0


def test_the_copy_to_zoom_into_is_ours_and_goes_with_the_photo(client):
    images.run_once()
    data = client.post("/api/advisor/racket", json=ANSWERS).json()
    game = next(r for r in data["rackets"] if r["model"].startswith("Astrox 88D Game"))
    big = game["image"]["big"]
    assert big.startswith("/api/advisor/images/") and "-b.png" in big
    small, large = client.get(game["image"]["src"]), client.get(big)
    assert small.status_code == large.status_code == 200 and len(large.content) > len(small.content)
    key = feed.product_key("Yonex", game["model"])
    client.post("/api/admin/advisor-images/remove", json={"pkey": key}, headers=ADMIN)
    assert client.get(big).status_code == 404 and key not in images.image_map()
    client.put("/api/admin/advisor-images/brands", json={"brand": "Yonex", "off": True}, headers=ADMIN)
    assert not list(images.IMAGES_DIR.glob("*-b.png"))


def test_rows_found_with_older_rules_are_looked_at_again_at_once(client):
    images.run_once()
    client.fetched.clear()
    images.run_once()
    assert not client.fetched  # nothing due
    with db_cursor() as cur:
        cur.execute("UPDATE advisor_images SET rules = 1 WHERE status = 'ok'")
    images.run_once()
    assert any(u.startswith("https://cdn.shopify.com/") for u in client.fetched)


def test_an_older_database_gets_the_new_columns(client):
    with db_cursor() as cur:
        cur.execute("ALTER TABLE advisor_images DROP COLUMN big")
        cur.execute("ALTER TABLE advisor_images DROP COLUMN rules")
    init_db()
    init_db()
    with db_cursor() as cur:
        cur.execute("PRAGMA table_info(advisor_images)")
        assert {"big", "rules"} <= {r[1] for r in cur.fetchall()}


# ---------- the page of a product (static files) ----------

def _static(name):
    from pathlib import Path

    return (Path(__file__).parent / "static" / name).read_text(encoding="utf-8")


def test_a_string_opens_its_page_and_the_shop_buttons_live_there():
    js = _static("advisor.js")
    row = js[js.index("function stringRow("):js.index("function renderRacketResult(")]
    assert "data-av-open" in row and "advisorHref" not in row and "ttHref" not in row and "<a " not in row
    data = TestClient(app).post("/api/advisor/racket", json=ANSWERS).json()
    assert data["strings"] and all(s["id"] and isinstance(s["tags"], list) for s in data["strings"])


def test_the_spec_guide_in_the_app_says_what_the_web_page_says():
    import re

    js = _static("advisor.js")
    block = js[js.index("const SPEC_GUIDE = ["):js.index("function specGuideHtml(")]
    pairs = re.findall(r'\["([^"]+)", "([^"]+)"\]', block)
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", TestClient(app).get("/vot-cau-long").text))
    assert len(pairs) == 4 and all(k in page and t in page for k, t in pairs)


def test_the_rule_cards_have_their_own_dark_colours():
    css = _static("theme.css")
    for card in ("faults", "let", "etiquette", "court"):
        assert f"rules-topic-{card}" in css
    assert 'html[data-theme="dark"] .court-label' in css
