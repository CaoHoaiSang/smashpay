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
            assert "width=480" in url  # the brand's server makes the small copy
            return 200, png(), ""
        return 404, b"", ""

    monkeypatch.setattr(images, "_fetch", fake_fetch)
    monkeypatch.setattr(pi, "IMAGE_SITES", {"Yonex": ("https://www.yonex.com/sitemap.xml",)})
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
    assert images._find(item, set()) == ("", "", "")
    # …saved two days ago: read again, the new model is there.
    for f in images.SITEMAP_DIR.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        data["at"] -= 2 * 86400
        f.write_text(json.dumps(data), encoding="utf-8")
    page, src, _ = images._find(item, set())
    assert page.endswith("/nanoflare-1000-tour") and "width=480" in src
