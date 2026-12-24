"""Search-engine pages: served before the SPA fallback, real content, safe links."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-seo-")

from fastapi.testclient import TestClient

import seo_pages
from advisor import load_catalog
from database import init_db
from main import app


def test_racket_and_rules_pages_render_from_the_catalog():
    init_db()
    with TestClient(app) as client:
        page = client.get("/vot-cau-long", headers={"Host": "evil.example"})
        assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
        html = page.text
        assert "<h1>Chọn vợt cầu lông theo trình độ và ngân sách</h1>" in html
        assert 'rel="canonical" href="https://smashpay.bot-keep.xyz/vot-cau-long"' in html
        assert "evil.example" not in html
        catalog = load_catalog()
        for racket in catalog["rackets"]:
            assert racket["model"].replace("&", "&amp;") in html
        assert html.count('rel="sponsored nofollow noopener"') >= len(catalog["rackets"])
        assert "liên kết tiếp thị" in html and "/#tu-van-vot" in html
        assert "<script" not in html

        rules = client.get("/luat-cau-long-3x15").text
        assert "4/1/2027" in rules and "14–14" in rules and "điểm 8" in rules
        assert "<script" not in rules

        robots = client.get("/robots.txt")
        assert robots.headers["content-type"].startswith("text/plain")
        assert "Sitemap: https://smashpay.bot-keep.xyz/sitemap.xml" in robots.text and "Disallow: /api/" in robots.text
        sitemap = client.get("/sitemap.xml")
        assert sitemap.headers["content-type"].startswith("application/xml")
        assert sitemap.text.count("<loc>") == 3 and "/luat-cau-long-3x15" in sitemap.text

        # Everything else still falls back to the app.
        spa = client.get("/some/app/route")
        assert spa.status_code == 200 and "app.js" in spa.text


def test_static_site_for_github_pages_has_absolute_links_and_no_shop_links(tmp_path):
    import re

    from tools.build_pages import APP_URL, SITE_URL, build

    written = build(tmp_path, google_file="google0123456789abcdef.html", today="2026-12-12")
    assert {"index.html", "vot-cau-long/index.html", "luat-cau-long-3x15/index.html", "sitemap.xml", ".nojekyll", "favicon.svg"} <= set(written)
    assert (tmp_path / "google0123456789abcdef.html").read_text(encoding="utf-8") == "google-site-verification: google0123456789abcdef.html"

    pages = {rel: (tmp_path / rel).read_text(encoding="utf-8") for rel in written if rel.endswith("index.html")}
    for rel, html in pages.items():
        # Pages live under /smashpay/: a root-relative link would leave the site.
        assert not re.search(r'(href|src)="/', html), rel
        assert "<script" not in html and "sponsored" not in html and "Xem giá shop" not in html, rel
        assert "hoa hồng" not in html, rel
        assert f'href="{APP_URL}/"' in html, rel
    assert f'rel="canonical" href="{SITE_URL}/vot-cau-long/"' in pages["vot-cau-long/index.html"]
    assert f'rel="canonical" href="{SITE_URL}/luat-cau-long-3x15/"' in pages["luat-cau-long-3x15/index.html"]
    assert f'rel="canonical" href="{SITE_URL}/"' in pages["index.html"]
    assert f'{APP_URL}/#tu-van-vot' in pages["vot-cau-long/index.html"]
    catalog = load_catalog()
    for racket in catalog["rackets"]:
        assert racket["model"].replace("&", "&amp;") in pages["vot-cau-long/index.html"]

    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<loc>") == 3 and f"<loc>{SITE_URL}/vot-cau-long/</loc>" in sitemap

    # A rebuild wipes the old build; a folder that is not a build is never wiped.
    (tmp_path / "old.html").write_text("x", encoding="utf-8")
    build(tmp_path, today="2026-12-12")
    assert not (tmp_path / "old.html").exists() and not (tmp_path / "google0123456789abcdef.html").exists()
    other = tmp_path / "other"
    other.mkdir()
    (other / "keep.txt").write_text("x", encoding="utf-8")
    import pytest

    with pytest.raises(ValueError):
        build(other)
    with pytest.raises(ValueError):
        build(tmp_path / "x", google_file="../evil.html")


def test_privacy_and_terms_pages(monkeypatch):
    from fastapi.testclient import TestClient
    from main import app

    monkeypatch.delenv("SMASHPAY_CONTACT_EMAIL", raising=False)
    client = TestClient(app)
    privacy = client.get("/quyen-rieng-tu")
    assert privacy.status_code == 200 and "Chính sách quyền riêng tư" in privacy.text
    assert "không bán" in privacy.text and "14 ngày" in privacy.text and "mailto:" not in privacy.text
    assert 'rel="canonical" href="https://smashpay.bot-keep.xyz/quyen-rieng-tu"' in privacy.text
    terms = client.get("/dieu-khoan")
    assert terms.status_code == 200 and "không giữ tiền" in terms.text and 'href="/quyen-rieng-tu"' in terms.text
    monkeypatch.setenv("SMASHPAY_CONTACT_EMAIL", "lienhe@example.com")
    assert 'href="mailto:lienhe@example.com"' in client.get("/quyen-rieng-tu").text
    monkeypatch.setenv("SMASHPAY_CONTACT_EMAIL", "<script>@x")
    assert "<script>" not in client.get("/quyen-rieng-tu").text
    assert 'href="/quyen-rieng-tu"' in client.get("/vot-cau-long").text


def test_a_pasted_link_shows_a_picture_and_what_the_app_does():
    """Facebook and Zalo read the page without running it: full addresses, a real 1200×630 picture."""
    import struct

    page = open("static/index.html", encoding="utf-8").read()
    assert f'property="og:image" content="{seo_pages.SHARE_IMAGE}"' in page
    for tag in ("og:title", "og:description", "og:image:width"):
        assert f'property="{tag}"' in page
    raw = open("static/img/chia-se.jpg", "rb").read()
    assert raw[:3] == b"\xff\xd8\xff" and len(raw) < 300_000
    at = raw.index(b"\xff\xc0")
    assert struct.unpack(">HH", raw[at + 5:at + 9]) == (630, 1200)
    with TestClient(app) as client:
        assert client.get("/static/img/chia-se.jpg").headers["content-type"] == "image/jpeg"
        assert seo_pages.SHARE_IMAGE in client.get("/luat-cau-long-3x15").text
