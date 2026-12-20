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


def test_notification_permission_is_asked_only_from_the_push_buttons():
    """Đợt 8.5: never on page open. The one prompt lives in pushSubscribe, which only three
    buttons reach: "Bật báo" (data-push="on" → enablePush), since 15/12/2026 "Bật nhắc"
    in Kho cầu (data-shuttle-remind="on" → enableStockPush), and since 12/2026 "Bật báo trận"
    on an open tournament page (data-ot-push="on" → otEnablePush). Since 18/12/2026 (mẫu N1–N2)
    also a switch on the Thông báo page (data-notify, change → notifyToggle) and the
    "Bật thông báo" button in the bell (data-notify-ask="on" → onNotifyAsk → notifyToggle)."""
    import re

    app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert app_js.count("requestPermission") == 1
    start = app_js.index("async function pushSubscribe(")
    end = app_js.index("\nasync function ", start + 1)
    assert start < app_js.index("requestPermission") < end

    def callers(name):
        return [m.start() for m in re.finditer(name + r"\(", app_js) if not app_js[max(0, m.start() - 15):m.start()].endswith("async function ")]

    # 12/2026: a third button, "Bật báo trận" on an open tournament's page (data-ot-push="on").
    # 18/12/2026: two more, both inside notifyTurnOn (a group topic, a tournament).
    # 19/12/2026 (mẫu T3): two more for the other groups on this phone and one tournament,
    # inside notifyOther / notifyOtherGroup — reached only from notifyToggle (a switch tap).
    # 20/12/2026 (đợt 3, ST7): the court owner's switch "Báo trên máy này" (data-cp-push → courtPushOn).
    assert len(callers("pushSubscribe")) == 8

    def inside(pos):
        head = max(app_js.rfind("\nasync function ", 0, pos), app_js.rfind("\nfunction ", 0, pos))
        return re.match(r"\n(?:async )?function (\w+)", app_js[head:]).group(1)

    where = sorted({inside(pos) for pos in callers("pushSubscribe")})
    assert where == ["courtPushOn", "enablePush", "enableStockPush", "notifyOther", "notifyOtherGroup", "notifyTurnOn", "otEnablePush"], where
    assert len(callers("courtPushOn")) == 1 and "(cpPush.checked ? courtPushOn() : courtPushOff())" in app_js
    assert {inside(pos) for pos in callers("notifyOther")} == {"notifyToggle"}
    assert {inside(pos) for pos in callers("notifyOtherGroup")} <= {"notifyOther", "notifyToggle"}
    start = app_js.index("async function notifyTurnOn(")
    end = app_js.index("\nasync function ", start + 1)
    assert app_js.count("pushSubscribe(", start, end) == 2
    assert len(callers("notifyTurnOn")) == 1 and "await notifyTurnOn(k, notes);" in app_js
    assert len(callers("notifyToggle")) == 2
    assert "notifyToggle(sw.dataset.notify, sw.checked);" in app_js and 'return notifyToggle("all", true);' in app_js
    assert len(callers("onNotifyAsk")) == 2 and "onNotifyAsk(ask.dataset.notifyAsk)" in app_js  # itself + the bell tap
    assert 'await pushSubscribe("turn")' in app_js and 'await pushSubscribe("stock")' in app_js
    assert 'await pushSubscribe("match", ' in app_js
    assert len(callers("otEnablePush")) == 1
    assert 'otPush.dataset.otPush === "on" ? otEnablePush() : otDisablePush()' in app_js
    assert len(callers("enablePush")) == 1
    assert 'if (action === "on") return enablePush();' in app_js
    assert len(callers("enableStockPush")) == 1
    assert 'if (action === "on") return enableStockPush();' in app_js
    assert "beforeinstallprompt" in app_js and "setAppBadge" in app_js


def test_service_worker_opens_the_page_of_the_notification_button():
    """15/12/2026: "Kho cầu sắp hết" carries buttons (Đã mua rồi / Xem kho); a tap on one
    opens that button's page, a tap on the notification itself opens its own url."""
    sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    assert "actions: buttons.map" in sw and ".slice(0, 2)" in sw
    assert "data.links[event.action]" in sw


def test_admin_page_installs_as_its_own_app():
    """Thêm /quan-tri vào màn hình chính phải mở trang quản trị, không phải trang người chơi."""
    from PIL import Image

    with TestClient(app) as client:
        admin = client.get("/quan-tri")
        player = client.get("/")
        man = client.get("/quan-tri.webmanifest")
    assert admin.status_code == player.status_code == man.status_code == 200
    assert '<link rel="manifest" href="/quan-tri.webmanifest" />' in admin.text
    assert "/static/apple-touch-icon-admin-180.png" in admin.text
    assert 'content="Quản trị SP"' in admin.text
    assert admin.headers["x-robots-tag"].startswith("noindex")
    assert '<link rel="manifest" href="/manifest.webmanifest" />' in player.text
    assert "apple-touch-icon-admin" not in player.text and "quan-tri.webmanifest" not in player.text

    data = man.json()
    assert data["id"] == data["start_url"] == data["scope"] == "/quan-tri"
    assert data["display"] == "standalone" and data["short_name"] == "Quản trị SP"
    for icon in data["icons"]:
        path = ROOT / icon["src"].lstrip("/")
        size = int(icon["sizes"].split("x")[0])
        assert Image.open(path).size == (size, size)
    for name in ("apple-touch-icon-admin-180.png", "icon-admin-maskable-512.png"):
        assert Image.open(ROOT / "static" / name).mode == "RGB"  # iPhone / Android mask: no transparency


def test_static_files_are_cached_by_version():
    """19/12/2026: versioned files are kept a year, others an hour; the page itself is never cached."""
    from fastapi.testclient import TestClient

    from main import app

    with TestClient(app) as client:
        versioned = client.get("/static/vietqr.js?v=5.52")
        assert versioned.status_code == 200
        assert versioned.headers["cache-control"] == "public, max-age=86400"
        plain = client.get("/static/img/icons/scan.svg")
        assert plain.status_code == 200 and plain.headers["cache-control"] == "public, max-age=3600"
        assert "no-cache" in client.get("/").headers.get("cache-control", "")
        assert "immutable" not in client.get("/sw.js").headers.get("cache-control", "")
