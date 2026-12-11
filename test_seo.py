"""Search-engine pages: served before the SPA fallback, real content, safe links."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-seo-")

from fastapi.testclient import TestClient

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
