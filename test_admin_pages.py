"""Đợt 6.2–6.5: admin page — one section saved at a time, ad orders "Đang chạy", sponsor
status reason, Tìm kèo reports in Việc cần làm."""

import os
import tempfile
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-adminpages-")

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}


def test_sponsor_state_reasons():
    from monetization import sponsor_state

    base = {"enabled": True, "title": "Sân A", "url": "https://example.com", "active_until": ""}
    today = date(2027, 1, 10)
    assert sponsor_state(base, today) == "running"
    assert sponsor_state({**base, "enabled": False}, today) == "off"
    assert sponsor_state({**base, "title": ""}, today) == "empty"
    assert sponsor_state({**base, "active_until": "2027-01-09"}, today) == "expired"
    assert sponsor_state({**base, "active_until": "2027-01-10"}, today) == "running"


def test_saving_one_section_keeps_the_others(monkeypatch):
    from fastapi.testclient import TestClient

    from main import app

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        client.delete("/api/admin/monetization", headers=ADMIN)
        before = client.get("/api/admin/monetization", headers=ADMIN).json()["config"]
        sponsor = {**before["sponsor"], "enabled": True, "title": "Sân Cầu Lông Thử", "url": "https://example.com/san"}
        res = client.put("/api/admin/monetization", headers=ADMIN, json={"sponsor": sponsor})
        assert res.status_code == 200, res.text
        after = res.json()["config"]
        assert after["sponsor"]["title"] == "Sân Cầu Lông Thử"
        for key in ("tip", "affiliates", "pro", "advertise", "partners", "features"):
            assert after[key] == before[key], key
        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["config_status"]["sponsor_state"] == "running"
        client.delete("/api/admin/monetization", headers=ADMIN)


def test_ad_order_runs_while_its_banner_lasts(monkeypatch):
    from fastapi.testclient import TestClient

    from main import app

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        made = client.post(
            "/api/monetization/ad-requests",
            json={"shop_name": "Shop Đan Cước Thử", "contact": "0900000001", "package_id": "", "message": ""},
        )
        assert made.status_code == 200, made.text
        rid = made.json()["id"]
        future = (date.today() + timedelta(days=30)).isoformat()
        past = (date.today() - timedelta(days=60)).isoformat()
        res = client.patch(f"/api/admin/ad-requests/{rid}", headers=ADMIN, json={"status": "done", "sponsor_until": future})
        assert res.status_code == 200 and res.json()["running"] is True
        item = next(i for i in client.get("/api/admin/ad-requests", headers=ADMIN).json()["items"] if i["id"] == rid)
        assert item["running"] is True and item["sponsor_until"] == future
        # Changing only the status keeps the date; a past date is no longer running.
        assert client.patch(f"/api/admin/ad-requests/{rid}", headers=ADMIN, json={"status": "contacted"}).json()["running"] is False
        res = client.patch(f"/api/admin/ad-requests/{rid}", headers=ADMIN, json={"status": "done", "sponsor_until": past})
        assert res.json()["running"] is False
        bad = client.patch(f"/api/admin/ad-requests/{rid}", headers=ADMIN, json={"status": "done", "sponsor_until": "mai"})
        assert bad.status_code == 422


def test_keo_reports_for_the_site_owner(monkeypatch):
    from fastapi.testclient import TestClient

    import api.routes_keo as routes_keo
    from database import db_cursor
    from main import app

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    monkeypatch.setattr(routes_keo, "feature_on", lambda name: name == "open_discovery")
    routes_keo.reset_keo_limiters()
    auth = lambda t: {"Authorization": f"Bearer {t}"}
    day = (date.today() + timedelta(days=3)).isoformat()
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Bị Báo Cáo"}).json()["token"]
        sid = client.post(
            "/api/signups", headers=auth(owner),
            json={"title": "Kèo thử báo cáo", "date": day, "time": "19:00", "venue": "Sân B", "slots": 4},
        ).json()["id"]
        token = client.put(f"/api/signups/{sid}/keo", headers=auth(owner), json={"listed": True}).json()
        assert token["sheets"][str(sid)]["listed"] is True
        with db_cursor() as cur:
            for ip, reason in (("a", "fake"), ("b", "fake"), ("c", "spam")):
                cur.execute("INSERT INTO keo_reports (signup_id, ip_hash, reason) VALUES (?, ?, ?)", (sid, ip, reason))

        assert client.get("/api/admin/keo-reports").status_code in (401, 403, 503)
        data = client.get("/api/admin/keo-reports", headers=ADMIN).json()
        item = next(i for i in data["items"] if i["signup_id"] == sid)
        assert item["reports"] == 3 and item["hidden"] is True and item["reasons"] == {"fake": 2, "spam": 1}
        assert "ip_hash" not in str(item)

        left = client.post(f"/api/admin/keo-reports/{sid}/dismiss", headers=ADMIN).json()["items"]
        assert not [i for i in left if i["signup_id"] == sid]
        with db_cursor() as cur:
            cur.execute("INSERT INTO keo_reports (signup_id, ip_hash, reason) VALUES (?, 'd', 'rude')", (sid,))
        client.post(f"/api/admin/keo-reports/{sid}/unlist", headers=ADMIN)
        with db_cursor() as cur:
            cur.execute("SELECT keo_token FROM signups WHERE id = ?", (sid,))
            assert cur.fetchone()["keo_token"] is None
        assert client.post("/api/admin/keo-reports/999999/unlist", headers=ADMIN).status_code == 404


def test_admin_screens_move_in_one_place():
    """Going into a group / page / section and back must tell app.js (Back, the edge swipe), keep the
    scroll and redraw the band over the title: all of it lives in changeAdminScreen."""
    from pathlib import Path

    static = Path(__file__).parent / "static"
    admin = (static / "admin.js").read_text(encoding="utf-8")
    app = (static / "app.js").read_text(encoding="utf-8")
    assert admin.count("scrollTop = ") == 1
    assert "syncAdminLayers();" in admin[admin.index("function changeAdminScreen(") :][:900]
    assert 'layer.kind === "admin") window.SmashAdmin?.stepBack()' in app
    for name in ("function closeAdminGroup(", "function closeAdminPage(", "function closeAdminSection("):
        assert "changeAdminScreen(" in admin[admin.index(name) :][:420], name
