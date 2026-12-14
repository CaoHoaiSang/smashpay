"""Đợt 4.8: SmashPay installs on a phone (manifest + service worker at the site root)."""

import io
import json
import os
import re
import tempfile
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-pwa-")

from fastapi.testclient import TestClient
from PIL import Image

from main import app

ROOT = Path(__file__).resolve().parent


def test_manifest_at_the_root_with_install_icons():
    with TestClient(app) as client:
        res = client.get("/manifest.webmanifest")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("application/manifest+json")
        data = json.loads(res.text)
        assert (data["start_url"], data["scope"], data["display"]) == ("/", "/", "standalone")
        assert data["name"] and data["short_name"] == "SmashPay"
        seen = set()
        for icon in data["icons"]:
            png = client.get(icon["src"])
            assert png.status_code == 200, icon["src"]
            image = Image.open(io.BytesIO(png.content))
            assert f"{image.size[0]}x{image.size[1]}" == icon["sizes"]
            seen.add((icon["sizes"], icon["purpose"]))
            if icon["purpose"] == "maskable":
                assert image.mode == "RGB"  # full bleed: no transparent corner for Android to cut
        assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= seen


def test_iphone_icon_is_a_180_png_without_transparency():
    with TestClient(app) as client:
        html = client.get("/").text
        link = re.search(r'<link rel="apple-touch-icon" sizes="180x180" href="([^"]+)"', html).group(1)
        assert link.endswith(".png")
        for path in (link, "/apple-touch-icon.png"):
            image = Image.open(io.BytesIO(client.get(path).content))
            assert image.size == (180, 180) and image.mode == "RGB", path
        assert '<link rel="manifest" href="/manifest.webmanifest" />' in html
        assert 'name="apple-mobile-web-app-capable" content="yes"' in html  # full screen from the home screen


def test_service_worker_at_the_root_stores_nothing():
    with TestClient(app) as client:
        res = client.get("/sw.js")
        assert res.status_code == 200
        assert "javascript" in res.headers["content-type"]
        assert res.headers["cache-control"] == "no-cache"
        code = res.text
        assert "addEventListener(\"fetch\"" in code
        for stored in ("caches.open", "cache.put", "cache.add", "indexedDB"):
            assert stored not in code  # money is always fetched fresh


def test_no_notification_permission_prompt_in_the_app():
    app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "requestPermission" not in app_js
    assert "beforeinstallprompt" in app_js and "setAppBadge" in app_js
