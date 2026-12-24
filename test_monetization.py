import json
import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-monetize-")

import pytest
from fastapi.testclient import TestClient

from database import db_cursor, init_db
from api.deps import reset_limiters
from main import app
from monetization import get_admin_key, load_dotenv, reset_monetization_config, today_vn

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _clean_admin_state():
    init_db()
    reset_monetization_config()
    reset_limiters()
    with db_cursor() as cur:
        cur.execute("DELETE FROM ad_requests")
        cur.execute("DELETE FROM pro_requests")
        cur.execute("UPDATE groups SET plan = 'free', pro_until = NULL")
    yield
    reset_monetization_config()
    reset_limiters()


def _full_config(**overrides):
    cfg = {
        "tip": {
            "enabled": True,
            "bank_id": "mb",
            "account_no": "0999888777",
            "account_name": "nguyen van chu web",
            "title": "Ủng hộ SmashPay",
            "subtitle": "Cảm ơn bạn!",
            "amounts": [10000, 20000],
            "note_prefix": "Ung ho",
        },
        "sponsor": {
            "enabled": True,
            "badge": "Tài trợ",
            "title": "Sân Cầu Lông ABC",
            "description": "Giảm 10% giờ vàng",
            "cta_text": "Đặt sân",
            "url": "https://example.com/abc",
            "promo_code": "SMASH10",
        },
        "affiliates": [
            {"id": "Shuttle Pro", "title": "Ống cầu", "url": "https://s.shopee.vn/abc123"},
            {"id": "paused", "enabled": False, "title": "Tạm tắt", "url": "https://s.shopee.vn/zzz"},
            {"id": "", "title": "Chưa có link", "url": ""},
            {"id": "", "title": "", "url": ""},
        ],
    }
    cfg.update(overrides)
    return cfg


def test_monetization_hides_unconfigured_slots_and_blocks_unsafe_urls(tmp_path, monkeypatch):
    init_db()
    cfg_file = tmp_path / "monetization.json"
    cfg_file.write_text(
        json.dumps(
            {
                "tip": {"enabled": True, "bank_id": "", "account_no": ""},
                "sponsor": {"enabled": True, "title": "Bad", "url": "javascript:alert(1)"},
                "affiliates": [
                    {"id": "bad", "title": "Bad", "url": "data:text/html,xss"},
                    {"id": "empty", "title": "Unfilled", "url": ""},
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SMASHPAY_MONETIZATION_FILE", str(cfg_file))

    with TestClient(app) as client:
        res = client.get("/api/monetization/config")
        assert res.status_code == 200
        body = res.json()
        assert body["tip"] is None and body["sponsor"] is None and body["affiliates"] == []
        assert body["social"] is None
        # No bank account configured, so the ad slot cannot show a payment QR.
        assert body["advertise"]["payment"] is None


def test_monetization_config_env_tracking_and_admin_stats(tmp_path, monkeypatch):
    init_db()
    empty_cfg = tmp_path / "monetization.json"
    empty_cfg.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("SMASHPAY_MONETIZATION_FILE", str(empty_cfg))
    monkeypatch.setenv("SMASHPAY_TIP_BANK_ID", "VCB")
    monkeypatch.setenv("SMASHPAY_TIP_ACCOUNT_NO", "0123456789")
    monkeypatch.setenv("SMASHPAY_TIP_ACCOUNT_NAME", "NGUYEN VAN A")
    monkeypatch.setenv("SMASHPAY_SPONSOR_TITLE", "Sân Cầu Lông Demo")
    monkeypatch.setenv("SMASHPAY_SPONSOR_URL", "https://example.com/court")
    monkeypatch.setenv("SMASHPAY_SPONSOR_CODE", "SMASH10")
    monkeypatch.setenv(
        "SMASHPAY_AFFILIATES_JSON",
        json.dumps(
            [
                {"id": "shuttle", "title": "Ống cầu", "url": "https://example.com/shuttle"},
                {"id": "skipped", "title": "No link", "url": ""},
            ]
        ),
    )

    with TestClient(app) as client:
        cfg = client.get("/api/monetization/config").json()
        assert cfg["tip"]["bank_id"] == "VCB"
        assert cfg["tip"]["account_no"] == "0123456789"
        assert cfg["sponsor"]["promo_code"] == "SMASH10"
        assert [item["id"] for item in cfg["affiliates"]] == ["shuttle"]

        # Create a group + session + paid settlement to verify usage metrics
        group = client.post("/api/groups", json={"name": "Nhóm Thống Kê"}).json()
        token = group["token"]
        headers = {"Authorization": f"Bearer {token}"}
        m1 = client.post("/api/members", headers=headers, json={"name": "An"}).json()
        m2 = client.post("/api/members", headers=headers, json={"name": "Bình"}).json()
        sess = client.post(
            "/api/sessions",
            headers=headers,
            json={"title": "Buổi test", "played_at": "2026-12-11", "participant_ids": [m1["id"], m2["id"]]},
        ).json()
        sid = sess["session"]["id"]
        exp = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=headers,
            json={
                "category": "court",
                "title": "Sân",
                "split_type": "equal_split",
                "payer_id": m1["id"],
                "total_amount": 100000,
                "participant_ids": [m1["id"], m2["id"]],
            },
        ).json()
        st_id = exp["settlements"][0]["id"]
        client.patch(f"/api/settlements/{st_id}", headers=headers, json={"is_paid": True})

        assert client.post("/api/monetization/events", json={"event_type": "invalid"}).status_code == 400
        assert (
            client.post(
                "/api/monetization/events",
                headers=headers,
                json={"event_type": "tip_open", "target_id": "30000"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/monetization/events",
                json={"event_type": "affiliate_click", "target_id": "shuttle"},
            ).status_code
            == 200
        )

        # Admin stats requires configured SMASHPAY_ADMIN_KEY
        monkeypatch.delenv("SMASHPAY_ADMIN_KEY", raising=False)
        assert client.get("/api/admin/stats").status_code == 503

        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "secret-key-999")
        assert client.get("/api/admin/stats", headers={"X-Admin-Key": "wrong"}).status_code == 403

        stats = client.get("/api/admin/stats", headers={"X-Admin-Key": "secret-key-999"})
        assert stats.status_code == 200
        body = stats.json()
        assert body["usage"]["groups_total"] >= 1
        assert body["usage"]["groups_active_7d"] >= 1
        assert body["usage"]["paid_settlements_count"] >= 1
        assert body["usage"]["paid_settlements_amount"] >= 50000
        assert body["monetization"]["by_type"]["tip_open"]["total"] >= 1
        assert body["monetization"]["by_type"]["affiliate_click"]["total"] >= 1
        status = body["config_status"]
        assert status["tip_active"] is True
        assert status["sponsor_active"] is True
        assert status["affiliates_count"] == 1
        assert status["source"] == "default"


def test_default_monetization_json_is_valid(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.delenv("SMASHPAY_TIP_BANK_ID", raising=False)
    monkeypatch.delenv("SMASHPAY_TIP_ACCOUNT_NO", raising=False)
    monkeypatch.delenv("SMASHPAY_TIP_ACCOUNT_NAME", raising=False)
    monkeypatch.delenv("SMASHPAY_AFFILIATES_JSON", raising=False)

    with TestClient(app) as client:
        res = client.get("/api/monetization/config")
        assert res.status_code == 200
        data = res.json()
        assert data["tip"]["bank_id"] == "CAKE"
        assert data["tip"]["account_no"] == "0366866248"
        assert data["tip"]["account_name"] == "CAO HOAI SANG"
        assert len(data["affiliates"]) == 8
        assert all(item["url"].startswith("https://") for item in data["affiliates"])


def test_admin_monetization_requires_key(monkeypatch):
    monkeypatch.delenv("SMASHPAY_ADMIN_KEY", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/admin/monetization").status_code == 503
        assert client.put("/api/admin/monetization", json=_full_config()).status_code == 503

        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
        assert client.get("/api/admin/monetization").status_code == 401  # locked, not a wrong guess
        assert client.put("/api/admin/monetization", headers={"X-Admin-Key": "nope"}, json=_full_config()).status_code == 403
        assert client.delete("/api/admin/monetization", headers={"X-Admin-Key": "nope"}).status_code == 403
        # Nothing was stored by the rejected calls.
        assert client.get("/api/admin/monetization", headers=ADMIN).json()["source"] == "default"


def test_admin_saves_config_to_db_overriding_file_and_env(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    monkeypatch.setenv("SMASHPAY_TIP_BANK_ID", "VCB")  # env must not beat an admin-saved config
    with TestClient(app) as client:
        before = client.get("/api/admin/monetization", headers=ADMIN)
        assert before.status_code == 200
        assert before.json()["source"] == "default"
        assert before.json()["config"]["tip"]["bank_id"] == "VCB"
        # Default file items come back in the editable shape with an enabled flag.
        assert all(item["enabled"] is True for item in before.json()["config"]["affiliates"])

        saved = client.put("/api/admin/monetization", headers=ADMIN, json=_full_config())
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["source"] == "saved"
        assert body["updated_at"]
        editable = body["config"]
        assert editable["tip"]["bank_id"] == "MB"
        assert editable["tip"]["account_name"] == "NGUYEN VAN CHU WEB"
        # Blank form rows are dropped, ids are slugged, disabled + unfilled items are kept for editing.
        assert [a["id"] for a in editable["affiliates"]] == ["shuttle-pro", "paused", "item-3"]

        public = client.get("/api/monetization/config").json()
        assert public == body["public"]
        assert public["tip"]["bank_id"] == "MB"
        assert public["tip"]["amounts"] == [10000, 20000]
        assert public["sponsor"]["promo_code"] == "SMASH10"
        assert [a["id"] for a in public["affiliates"]] == ["shuttle-pro"]
        assert "enabled" not in public["affiliates"][0]

        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["config_status"]["source"] == "saved"
        assert stats["config_status"]["affiliates_count"] == 1

        # Turning sections off hides them publicly.
        off = _full_config()
        off["tip"]["enabled"] = False
        off["sponsor"]["enabled"] = False
        client.put("/api/admin/monetization", headers=ADMIN, json=off)
        public_off = client.get("/api/monetization/config").json()
        assert public_off["tip"] is None and public_off["sponsor"] is None

        # Reset falls back to monetization.json (+ env overrides).
        reset = client.delete("/api/admin/monetization", headers=ADMIN)
        assert reset.status_code == 200
        assert reset.json()["source"] == "default"
        assert client.get("/api/monetization/config").json()["tip"]["bank_id"] == "VCB"


def test_admin_config_rejects_unsafe_urls(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        bad_aff = _full_config(
            affiliates=[{"id": "x", "title": "XSS", "url": "javascript:alert(1)"}]
        )
        res = client.put("/api/admin/monetization", headers=ADMIN, json=bad_aff)
        assert res.status_code == 400
        assert "https://" in res.json()["detail"]

        bad_sponsor = _full_config()
        bad_sponsor["sponsor"]["url"] = "data:text/html,<script>alert(1)</script>"
        assert client.put("/api/admin/monetization", headers=ADMIN, json=bad_sponsor).status_code == 400

        too_many = _full_config(
            affiliates=[{"title": f"SP {i}", "url": "https://s.shopee.vn/x"} for i in range(13)]
        )
        assert client.put("/api/admin/monetization", headers=ADMIN, json=too_many).status_code == 422

        assert client.get("/api/admin/monetization", headers=ADMIN).json()["source"] == "default"


def test_short_admin_key_can_read_stats_but_not_save(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "1234")
    with TestClient(app) as client:
        headers = {"X-Admin-Key": "1234"}
        assert client.get("/api/admin/stats", headers=headers).status_code == 200
        assert client.get("/api/admin/monetization", headers=headers).status_code == 200
        res = client.put("/api/admin/monetization", headers=headers, json=_full_config())
        assert res.status_code == 403
        assert "12" in res.json()["detail"]
        assert client.delete("/api/admin/monetization", headers=headers).status_code == 403


def test_admin_key_bruteforce_is_throttled(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/api/admin/stats", headers={"X-Admin-Key": "guess"}).status_code == 403
        # The 6th try inside a minute is refused, even with the right key (Đợt 6.1).
        assert client.get("/api/admin/stats", headers=ADMIN).status_code == 429
        # Another client IP is unaffected.
        other = {**ADMIN, "X-Forwarded-For": "203.0.113.9"}
        assert client.get("/api/admin/stats", headers=other).status_code == 200


def test_event_tracking_flood_is_dropped(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        flood_ip = {"X-Forwarded-For": "198.51.100.7"}
        start = client.get("/api/admin/stats", headers=ADMIN).json()["monetization"]["by_type"]
        start_total = start.get("sponsor_click", {}).get("total", 0)
        results = [
            client.post(
                "/api/monetization/events",
                headers=flood_ip,
                json={"event_type": "sponsor_click", "target_id": "sponsor"},
            ).json()
            for _ in range(130)
        ]
        assert sum(1 for r in results if r.get("throttled")) == 10
        end = client.get("/api/admin/stats", headers=ADMIN).json()["monetization"]["by_type"]
        assert end["sponsor_click"]["total"] - start_total == 120


def test_dotenv_populates_admin_key_without_overriding_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text('# Botkeep generated\nSMASHPAY_ADMIN_KEY="1234"\n', encoding="utf-8")
    monkeypatch.delenv("SMASHPAY_ADMIN_KEY", raising=False)
    load_dotenv(env_file)
    assert get_admin_key() == "1234"

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "override-key")
    load_dotenv(env_file)
    assert get_admin_key() == "override-key"


def test_default_config_offers_ad_slot_paid_to_tip_account(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    for name in ("SMASHPAY_TIP_BANK_ID", "SMASHPAY_TIP_ACCOUNT_NO", "SMASHPAY_TIP_ACCOUNT_NAME"):
        monkeypatch.delenv(name, raising=False)
    with TestClient(app) as client:
        data = client.get("/api/monetization/config").json()
        ad = data["advertise"]
        assert [p["id"] for p in ad["packages"]] == ["week", "month", "quarter"]
        assert all(p["price"] > 0 and p["days"] > 0 for p in ad["packages"])
        assert ad["payment"] == {"bank_id": "CAKE", "account_no": "0366866248", "account_name": "CAO HOAI SANG"}
        assert "enabled" not in ad
        assert {item["platform"] for item in data["affiliates"]} == {"shopee"}


def test_ad_requests_flow_throttle_and_admin_review(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        with db_cursor() as cur:  # other test files share this database and leave their own orders
            cur.execute("DELETE FROM ad_requests")
            cur.execute("DELETE FROM monetization_events WHERE event_type = 'ads_request'")
        ip = {"X-Forwarded-For": "192.0.2.10"}
        res = client.post(
            "/api/monetization/ad-requests",
            headers=ip,
            json={"shop_name": "Sân Cầu Lông Đức Anh", "contact": "0909 123 456", "package_id": "month", "message": "Giảm 10%"},
        )
        assert res.status_code == 200, res.text
        first = res.json()
        assert first["id"] > 0
        assert first["package"]["id"] == "month"
        assert first["transfer_note"] == f"QC SmashPay {first['id']}"

        # Validation and the bot honeypot.
        bad = client.post("/api/monetization/ad-requests", headers=ip, json={"shop_name": "A", "contact": "1"})
        assert bad.status_code == 422
        bot = client.post(
            "/api/monetization/ad-requests",
            headers=ip,
            json={"shop_name": "Spam shop", "contact": "spam@example.com", "website": "http://spam.example"},
        ).json()
        assert bot["id"] == 0

        # 5 requests per IP per hour; the honeypot and invalid bodies did not count.
        for i in range(4):
            ok = client.post(
                "/api/monetization/ad-requests",
                headers=ip,
                json={"shop_name": f"Shop {i}", "contact": "0912345678", "package_id": "nope"},
            )
            assert ok.status_code == 200
            assert ok.json()["package"] is None
        limited = client.post(
            "/api/monetization/ad-requests", headers=ip, json={"shop_name": "Shop X", "contact": "0912345678"}
        )
        assert limited.status_code == 429
        other_ip = client.post(
            "/api/monetization/ad-requests",
            headers={"X-Forwarded-For": "192.0.2.99"},
            json={"shop_name": "Shop Y", "contact": "0912345678"},
        )
        assert other_ip.status_code == 200

        # Only the owner can read and update them.
        assert client.get("/api/admin/ad-requests").status_code == 401
        listing = client.get("/api/admin/ad-requests", headers=ADMIN).json()
        assert listing["counts"]["new"] == 6
        assert listing["items"][-1]["shop_name"] == "Sân Cầu Lông Đức Anh"
        assert listing["items"][-1]["package_label"] == "Gói 1 tháng (30 ngày)"
        assert listing["items"][-1]["price"] == 150000
        assert "Spam shop" not in [item["shop_name"] for item in listing["items"]]

        url = f"/api/admin/ad-requests/{first['id']}"
        assert client.patch(url, headers=ADMIN, json={"status": "paid"}).status_code == 422
        assert client.patch("/api/admin/ad-requests/999999", headers=ADMIN, json={"status": "done"}).status_code == 404
        done = client.patch(url, headers=ADMIN, json={"status": "done"})
        assert done.status_code == 200 and done.json()["status"] == "done"

        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["monetization"]["ad_requests_new"] == 5
        assert stats["monetization"]["ad_requests_total"] == 6
        assert stats["monetization"]["by_type"]["ads_request"]["total"] == 6
        assert stats["config_status"]["advertise_active"] is True

        # A client cannot fake the server-side "ads_request" event; the new UI events are allowed.
        assert client.post("/api/monetization/events", json={"event_type": "ads_request"}).status_code == 400
        for event in ("ads_open", "ads_package", "ads_contact", "social_click", "tip_nudge_show", "tip_nudge_open"):
            assert client.post("/api/monetization/events", json={"event_type": event}).status_code == 200

        # Turning the slot off stops new requests.
        cfg = _full_config(advertise={"enabled": False, "packages": []})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 200
        assert client.get("/api/monetization/config").json()["advertise"] is None
        closed = client.post(
            "/api/monetization/ad-requests",
            headers={"X-Forwarded-For": "192.0.2.50"},
            json={"shop_name": "Late shop", "contact": "0912345678"},
        )
        assert closed.status_code == 403

        # Status changes need the strong (write) key.
        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "short")
        assert client.patch(url, headers={"X-Admin-Key": "short"}, json={"status": "new"}).status_code == 403


def test_sponsor_banner_runs_only_until_paid_date(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    today = today_vn()
    with TestClient(app) as client:
        def save_until(value):
            cfg = _full_config()
            cfg["sponsor"]["active_until"] = value
            return client.put("/api/admin/monetization", headers=ADMIN, json=cfg)

        assert save_until((today - timedelta(days=1)).isoformat()).status_code == 200
        assert client.get("/api/monetization/config").json()["sponsor"] is None
        stats = client.get("/api/admin/stats", headers=ADMIN).json()["config_status"]
        assert stats["sponsor_active"] is False
        assert stats["sponsor_until"] == (today - timedelta(days=1)).isoformat()

        # The last paid day is still shown (inclusive), and the date itself stays private.
        saved = save_until(today.isoformat())
        assert saved.json()["config"]["sponsor"]["active_until"] == today.isoformat()
        assert saved.json()["today"] == today.isoformat()
        sponsor = client.get("/api/monetization/config").json()["sponsor"]
        assert sponsor["title"] == "Sân Cầu Lông ABC"
        assert "active_until" not in sponsor

        assert save_until("").status_code == 200
        assert client.get("/api/monetization/config").json()["sponsor"] is not None

        bad = save_until("31/12/2026")
        assert bad.status_code == 400
        assert "YYYY-MM-DD" in bad.json()["detail"]


def test_affiliate_platforms_social_links_and_section_validation(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        cfg = _full_config(
            affiliates=[
                {"id": "tt", "title": "Cầu TikTok", "url": "https://vt.tiktok.com/ZSabc123/"},
                {"id": "sp", "title": "Cầu Shopee", "url": "https://s.shopee.vn/abc"},
                {"id": "lz", "title": "Vợt Lazada", "url": "https://c.lazada.vn/t/abc"},
                {"id": "fake", "title": "Giả mạo", "url": "https://evil.example/shopee.vn"},
            ],
            social={"tiktok_url": "https://www.tiktok.com/@smashpay", "facebook_url": "", "youtube_url": ""},
            advertise={
                "enabled": True,
                "contact_url": "https://zalo.me/0900000000",
                "note_prefix": "Quảng cáo SmashPay",
                "packages": [
                    {"name": "Gói tuần", "price": 70000, "days": 7},
                    {"id": "", "name": "", "price": 0},
                    {"name": "Gói tuần", "price": 200000, "days": 0},
                ],
            },
        )
        saved = client.put("/api/admin/monetization", headers=ADMIN, json=cfg)
        assert saved.status_code == 200, saved.text
        public = saved.json()["public"]
        # A TikTok Shop card waits for the "Nút TikTok Shop" switch (off by default).
        assert [a["platform"] for a in public["affiliates"]] == ["shopee", "lazada", "other"]
        cfg_on = {**cfg, "features": {"tiktok_shop": True}}
        on = client.put("/api/admin/monetization", headers=ADMIN, json=cfg_on).json()["public"]
        assert [a["platform"] for a in on["affiliates"]] == ["tiktok", "shopee", "lazada", "other"]
        public = client.put("/api/admin/monetization", headers=ADMIN, json=cfg).json()["public"]
        assert public["social"] == {"tiktok_url": "https://www.tiktok.com/@smashpay"}
        ad = public["advertise"]
        assert ad["contact_url"] == "https://zalo.me/0900000000"
        assert ad["note_prefix"] == "Quang cao SmashPay"  # bank transfer content must be ASCII
        assert [(p["id"], p["days"]) for p in ad["packages"]] == [("goi-1", 7), ("goi-3", 1)]

        stats = client.get("/api/admin/stats", headers=ADMIN).json()["config_status"]
        assert stats["affiliate_platforms"] == {"tiktok": 1, "shopee": 1, "lazada": 1, "other": 1}
        assert stats["social_count"] == 1

        # Sections the admin page did not send keep their stored values.
        partial = _full_config()
        assert client.put("/api/admin/monetization", headers=ADMIN, json=partial).status_code == 200
        kept = client.get("/api/monetization/config").json()
        assert kept["social"] == {"tiktok_url": "https://www.tiktok.com/@smashpay"}
        assert kept["advertise"]["contact_url"] == "https://zalo.me/0900000000"

        for broken in (
            _full_config(social={"tiktok_url": "javascript:alert(1)"}),
            _full_config(advertise={"contact_url": "data:text/html,x"}),
            _full_config(advertise={"packages": [{"name": "Miễn phí", "price": 0, "days": 7}]}),
        ):
            assert client.put("/api/admin/monetization", headers=ADMIN, json=broken).status_code == 400
        too_many = _full_config(advertise={"packages": [{"name": f"G{i}", "price": 1000, "days": 1} for i in range(5)]})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=too_many).status_code == 422


def test_bank_offer_shows_only_with_safe_link_and_is_kept_on_partial_save(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        # Default file ships the owner's Cake referral link and code.
        default_offer = client.get("/api/monetization/config").json()["bank_offer"]
        assert default_offer["url"].startswith("https://cake.go.link") and default_offer["ref_code"] == "0366866248"

        offer = {"bank_name": "Cake", "bonus_text": "Nhận 50k", "url": "https://cake.vn/ref/abc"}
        saved = client.put("/api/admin/monetization", headers=ADMIN, json=_full_config(bank_offer=offer))
        assert saved.status_code == 200, saved.text
        public = saved.json()["public"]["bank_offer"]
        assert public["url"] == "https://cake.vn/ref/abc" and public["bonus_text"] == "Nhận 50k"
        assert "enabled" not in public and public["cta_text"] == "Mở tài khoản"

        # An older admin page that does not send the section keeps the stored link.
        assert client.put("/api/admin/monetization", headers=ADMIN, json=_full_config()).status_code == 200
        assert client.get("/api/monetization/config").json()["bank_offer"]["url"] == "https://cake.vn/ref/abc"
        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["config_status"]["bank_offer_active"] is True

        off = _full_config(bank_offer={**offer, "enabled": False})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=off).status_code == 200
        assert client.get("/api/monetization/config").json()["bank_offer"] is None

        bad = _full_config(bank_offer={"url": "javascript:alert(1)"})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=bad).status_code == 400

        assert client.post("/api/monetization/events", json={"event_type": "bank_offer_click", "target_id": "qr"}).status_code == 200
        by_type = client.get("/api/admin/stats", headers=ADMIN).json()["monetization"]["by_type"]
        assert by_type["bank_offer_click"]["total"] >= 1


def test_referral_link_credits_the_group_that_shared_it(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        assert client.get("/api/group/referral").status_code == 401

        owner = client.post("/api/groups", json={"name": "Nhóm Giới Thiệu"}).json()
        headers = {"Authorization": f"Bearer {owner['token']}"}
        first = client.get("/api/group/referral", headers=headers).json()
        code = first["ref_code"]
        assert len(code) == 6 and first["referred_groups"] == 0
        # The code is stable and is not the invite or owner code.
        assert client.get("/api/group/referral", headers=headers).json()["ref_code"] == code
        assert code not in (owner["group"]["invite_code"], owner["group"]["owner_code"])

        # Links are typed/pasted by people: case and separators do not matter.
        loose = f"{code[:3].lower()}-{code[3:]}"
        new_group = client.post("/api/groups", json={"name": "Nhóm Mới", "ref": loose})
        assert new_group.status_code == 201
        client.post("/api/groups", json={"name": "Không mã", "ref": "ZZZZZZZZ"})
        client.post("/api/groups", json={"name": "Không ref"})

        assert client.get("/api/group/referral", headers=headers).json()["referred_groups"] == 1

        refs = client.get("/api/admin/stats", headers=ADMIN).json()["referrals"]
        assert refs["groups_referred"] >= 1 and refs["groups_with_ref_link"] >= 1
        mine = [r for r in refs["top_referrers"] if r["group_id"] == owner["group"]["id"]]
        assert mine == [{"group_id": owner["group"]["id"], "total": 1, "active": 0}]
        assert "name" not in json.dumps(refs)  # admin sees ids and counts, not group names


def test_affiliate_images_accept_https_or_own_static_files_only(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        # Every default product ships one of the app's own illustrations, and the file exists.
        defaults = client.get("/api/monetization/config").json()["affiliates"]
        assert len(defaults) == 8
        for item in defaults:
            assert item["image_url"].startswith("/static/img/aff/")
            assert client.get(item["image_url"]).status_code == 200

        good = _full_config(
            affiliates=[
                {"id": "a", "title": "Ảnh thật", "url": "https://s.shopee.vn/a", "image_url": "https://anh.example.com/file/x.jpg"},
                {"id": "b", "title": "Hình có sẵn", "url": "https://s.shopee.vn/b", "image_url": "/static/img/aff/racket.svg"},
                {"id": "c", "title": "Không hình", "url": "https://s.shopee.vn/c"},
            ]
        )
        saved = client.put("/api/admin/monetization", headers=ADMIN, json=good)
        assert saved.status_code == 200, saved.text
        assert [a["image_url"] for a in saved.json()["public"]["affiliates"]] == [
            "https://anh.example.com/file/x.jpg",
            "/static/img/aff/racket.svg",
            "",
        ]
        # The last one: pictures on Shopee are not ours to use (AGENTS.md 4.6).
        for bad in ("javascript:alert(1)", "data:image/svg+xml,<svg>", "/static/img/../../data/badminton.db", "/etc/passwd", "https://down-vn.img.susercontent.com/file/x.jpg"):
            cfg = _full_config(affiliates=[{"id": "x", "title": "X", "url": "https://s.shopee.vn/x", "image_url": bad}])
            assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 400, bad


def test_config_saved_before_a_section_existed_gets_it_from_the_file(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        # Simulate a config the owner saved before bank_offer existed (no such key at all).
        legacy = _full_config()
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO app_settings (key, value) VALUES ('monetization_config', ?)",
                (json.dumps(legacy, ensure_ascii=False),),
            )
        public = client.get("/api/monetization/config").json()
        assert public["sponsor"]["title"] == "Sân Cầu Lông ABC"  # saved values still win
        assert public["bank_offer"]["ref_code"] == "0366866248"  # new section comes from the file
        # Once the owner saves the section, the saved value wins.
        off = _full_config(bank_offer={"enabled": False, "url": "https://cake.go.link/x"})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=off).status_code == 200
        assert client.get("/api/monetization/config").json()["bank_offer"] is None
# ---------- PRO plan per group ----------


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _new_group(client, name):
    body = client.post("/api/groups", json={"name": name}).json()
    return body["token"], body["group"]


def _member_token(client, owner_token, invite_code, display_name="Bạn chơi"):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _set_pro_until(group_id, until):
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (until, group_id))


def test_pro_upgrade_request_admin_activation_and_expiry(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    for name in ("SMASHPAY_TIP_BANK_ID", "SMASHPAY_TIP_ACCOUNT_NO", "SMASHPAY_TIP_ACCOUNT_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    today = today_vn()
    with TestClient(app) as client:
        pro_cfg = client.get("/api/monetization/config").json()["pro"]
        assert [(p["id"], p["price"], p["days"]) for p in pro_cfg["plans"]] == [("month", 29000, 30), ("year", 249000, 365)]
        assert pro_cfg["payment"] == {"bank_id": "CAKE", "account_no": "0366866248", "account_name": "CAO HOAI SANG"}

        owner, group = _new_group(client, "CLB Cầu Lông Sáng")
        assert group["is_pro"] is False
        member = _member_token(client, owner, group["invite_code"])
        me = client.get("/api/group", headers=_auth(member)).json()
        assert me["is_pro"] is False and me["pro_until"] == ""

        # Only the owner can see the PRO card data or ask to upgrade.
        assert client.get("/api/group/pro", headers=_auth(member)).status_code == 403
        assert client.post("/api/group/pro-requests", headers=_auth(member), json={"plan_id": "month"}).status_code == 403
        assert client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "week"}).status_code == 422

        first = client.post(
            "/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "month", "contact": "0909 123 456"}
        )
        assert first.status_code == 200, first.text
        month_req = first.json()["request"]
        assert month_req["transfer_note"] == f"PRO {group['invite_code']}"
        assert (month_req["price"], month_req["days"], month_req["status"]) == (29000, 30, "new")
        assert first.json()["payment"]["account_no"] == "0366866248"
        # Pressing pay again shows the same request instead of piling up duplicates.
        again = client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "month"}).json()
        assert again["request"]["id"] == month_req["id"]
        assert again["request"]["contact"] == "0909 123 456"
        year_req = client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "year"}).json()["request"]
        assert year_req["id"] != month_req["id"] and year_req["price"] == 249000

        card = client.get("/api/group/pro", headers=_auth(owner)).json()
        assert card["is_pro"] is False and card["pending"]["id"] == year_req["id"]

        # Admin side: listing needs the key, writes need the strong key.
        assert client.get("/api/admin/pro").status_code == 401
        listing = client.get("/api/admin/pro", headers=ADMIN).json()
        assert listing["counts"]["new"] == 2
        assert [r["id"] for r in listing["requests"]] == [year_req["id"], month_req["id"]]
        assert listing["requests"][0]["group_name"] == "CLB Cầu Lông Sáng"
        assert listing["groups"] == []
        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["monetization"]["pro_requests_new"] == 2
        assert stats["monetization"]["by_type"]["pro_request"]["total"] >= 2
        assert stats["config_status"]["pro_active"] is True

        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "short")
        weak = client.post(
            "/api/admin/pro/activate", headers={"X-Admin-Key": "short"}, json={"group_id": group["id"], "days": 30}
        )
        assert weak.status_code == 403
        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)

        # Activation from the request card: +30 days counts today as day 1 and closes the request.
        act = client.post(
            "/api/admin/pro/activate",
            headers=ADMIN,
            json={"group_id": group["id"], "days": 30, "request_id": month_req["id"]},
        )
        assert act.status_code == 200, act.text
        until_30 = (today + timedelta(days=29)).isoformat()
        assert act.json()["group"]["pro_until"] == until_30 and act.json()["group"]["is_pro"] is True
        for token in (owner, member):
            me = client.get("/api/group", headers=_auth(token)).json()
            assert me["is_pro"] is True and me["pro_until"] == until_30
        statuses = {r["id"]: r["status"] for r in client.get("/api/admin/pro", headers=ADMIN).json()["requests"]}
        assert statuses == {month_req["id"]: "done", year_req["id"]: "new"}

        # +365 by invite code extends from the running end date, not from today.
        extended = client.post(
            "/api/admin/pro/activate", headers=ADMIN, json={"invite_code": group["invite_code"].lower(), "days": 365}
        ).json()
        assert extended["group"]["pro_until"] == (today + timedelta(days=29 + 365)).isoformat()
        assert client.get("/api/admin/stats", headers=ADMIN).json()["monetization"]["pro_groups_active"] == 1

        other_owner, other_group = _new_group(client, "Nhóm khác")
        mismatch = client.post(
            "/api/admin/pro/activate",
            headers=ADMIN,
            json={"group_id": other_group["id"], "days": 30, "request_id": year_req["id"]},
        )
        assert mismatch.status_code == 404
        assert client.get("/api/group", headers=_auth(other_owner)).json()["is_pro"] is False
        assert client.post("/api/admin/pro/activate", headers=ADMIN, json={"invite_code": "ZZZZZZ", "days": 30}).status_code == 404
        assert client.post("/api/admin/pro/activate", headers=ADMIN, json={"days": 30}).status_code == 400
        assert client.patch(f"/api/admin/pro-requests/{year_req['id']}", headers=ADMIN, json={"status": "rejected"}).json()["status"] == "rejected"

        # Expiry: the last paid day still counts, the day after it does not.
        _set_pro_until(group["id"], today.isoformat())
        assert client.get("/api/group", headers=_auth(owner)).json()["is_pro"] is True
        _set_pro_until(group["id"], (today - timedelta(days=1)).isoformat())
        expired = client.get("/api/group", headers=_auth(owner)).json()
        assert expired["is_pro"] is False and expired["pro_until"] == ""
        assert client.get("/api/group/report.csv", headers=_auth(owner)).status_code == 402
        assert client.get("/api/admin/pro", headers=ADMIN).json()["groups"][0]["is_pro"] is False
        # Renewing after expiry starts again from today.
        renewed = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": group["id"], "days": 30}).json()
        assert renewed["group"]["pro_until"] == until_30

        # days = 0 turns PRO off.
        off = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": group["id"], "days": 0}).json()
        assert off["group"]["plan"] == "free" and off["group"]["pro_until"] == ""
        assert client.get("/api/group", headers=_auth(owner)).json()["is_pro"] is False


def test_pro_month_report_csv_is_owner_and_pro_only(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    month = today_vn().strftime("%Y-%m")
    with TestClient(app) as client:
        owner, group = _new_group(client, "Nhóm Báo Cáo")
        headers = _auth(owner)
        an = client.post("/api/members", headers=headers, json={"name": "An"}).json()
        binh = client.post("/api/members", headers=headers, json={"name": "Bình"}).json()
        sneaky = client.post("/api/members", headers=headers, json={"name": "=HYPERLINK(\"http://x\")"}).json()
        ids = [an["id"], binh["id"], sneaky["id"]]
        sess = client.post(
            "/api/sessions",
            headers=headers,
            json={"title": "Buổi tối thứ Ba", "played_at": f"{month}-01", "participant_ids": ids},
        ).json()["session"]
        exp = client.post(
            f"/api/sessions/{sess['id']}/expenses",
            headers=headers,
            json={
                "category": "court",
                "title": "Tiền sân 2 tiếng",
                "split_type": "equal_split",
                "payer_id": an["id"],
                "total_amount": 150000,
                "participant_ids": ids,
            },
        ).json()
        paid = next(s for s in exp["settlements"] if s["from_member_id"] == binh["id"])
        client.patch(f"/api/settlements/{paid['id']}", headers=headers, json={"is_paid": True})
        client.post(
            "/api/sessions",
            headers=headers,
            json={"title": "Buổi tháng trước", "played_at": "2020-01-15", "participant_ids": ids},
        )
        other_owner, _ = _new_group(client, "Nhóm Người Khác")
        other_member = client.post("/api/members", headers=_auth(other_owner), json={"name": "Lạ"}).json()
        client.post(
            "/api/sessions",
            headers=_auth(other_owner),
            json={"title": "Buổi của nhóm khác", "played_at": f"{month}-02", "participant_ids": [other_member["id"]]},
        )
        member = _member_token(client, owner, group["invite_code"])

        assert client.get("/api/group/report.csv").status_code == 401
        free = client.get("/api/group/report.csv", headers=headers, params={"month": month})
        assert free.status_code == 402
        assert "PRO" in free.json()["detail"]

        assert client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": group["id"], "days": 30}).status_code == 200
        # Still owner-only once the group is PRO.
        assert client.get("/api/group/report.csv", headers=_auth(member), params={"month": month}).status_code == 403
        for bad in ("2026-13", "12-2026", "abc"):
            assert client.get("/api/group/report.csv", headers=headers, params={"month": bad}).status_code == 400

        res = client.get("/api/group/report.csv", headers=headers, params={"month": month})
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/csv")
        assert f"-{month}.csv" in res.headers["content-disposition"]
        assert res.content.startswith(b"\xef\xbb\xbf")
        text = res.content.decode("utf-8-sig")
        assert "Buổi tối thứ Ba" in text and "Tiền sân 2 tiếng" in text and "Tiền sân" in text
        assert "Buổi tháng trước" not in text
        assert "Buổi của nhóm khác" not in text and "Lạ" not in text
        lines = text.splitlines()
        assert any(line.startswith("An,1,150000,50000,0,50000") for line in lines), text
        assert any(line.startswith("Bình,1,0,50000,0,0") for line in lines), text
        assert any(line.startswith("\"'=HYPERLINK") for line in lines), text
        assert any("Bình,An,50000,Đã trả" in line for line in lines), text

        default_month = client.get("/api/group/report.csv", headers=headers)
        assert default_month.status_code == 200 and "Buổi tối thứ Ba" in default_month.content.decode("utf-8-sig")
        stats = client.get("/api/admin/stats", headers=ADMIN).json()
        assert stats["monetization"]["by_type"]["pro_export"]["total"] >= 2


def test_pro_config_is_admin_editable_and_free_groups_are_unchanged(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        # A free group keeps today's experience: same public shelf config, ledger works, not PRO.
        owner, group = _new_group(client, "Nhóm Miễn Phí")
        assert group["is_pro"] is False
        public = client.get("/api/monetization/config").json()
        assert len(public["affiliates"]) == 8 and public["advertise"] is not None and public["tip"] is not None
        m = client.post("/api/members", headers=_auth(owner), json={"name": "Chi"}).json()
        assert client.post(
            "/api/sessions",
            headers=_auth(owner),
            json={"title": "Buổi thường", "played_at": "2026-12-01", "participant_ids": [m["id"]]},
        ).status_code == 201
        assert client.get("/api/sessions", headers=_auth(owner)).status_code == 200

        before = client.get("/api/admin/monetization", headers=ADMIN).json()["config"]["pro"]
        assert before == {
            "enabled": True,
            "title": "SmashPay PRO cho nhóm",
            "description": before["description"],
            "price_month": 29000,
            "price_year": 249000,
            "note_prefix": "PRO",
            "trial_days": 14,
            "referral_days": 30,
            "referral_gift_sessions": 3,
            "fund_pro_only": False,
            "deposit_pro_only": True,
            "autopay_pro_only": False,
            "tour_free_entries": 24,
            "tour_price": 199000,
            "promos": [],
            "nudges": True,
        }

        cfg = _full_config(
            pro={"enabled": True, "title": "", "price_month": 39000, "price_year": 0, "note_prefix": "Nâng cấp PRO"}
        )
        saved = client.put("/api/admin/monetization", headers=ADMIN, json=cfg)
        assert saved.status_code == 200, saved.text
        pro = saved.json()["public"]["pro"]
        assert [(p["id"], p["price"]) for p in pro["plans"]] == [("month", 39000)]
        assert pro["title"] == "SmashPay PRO cho nhóm"
        assert pro["payment"]["bank_id"] == "MB"
        req = client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "month"}).json()["request"]
        assert req["transfer_note"] == f"Nang cap PRO {group['invite_code']}" and req["price"] == 39000
        # A hidden option cannot be bought.
        assert client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "year"}).status_code == 400

        # The open-tournament settings survive a save (they used to reset to 24 / 199.000đ).
        tours = client.put(
            "/api/admin/monetization",
            headers=ADMIN,
            json=_full_config(pro={"enabled": True, "price_month": 39000, "price_year": 0, "tour_free_entries": 40, "tour_price": 149000}),
        )
        assert tours.status_code == 200, tours.text
        assert (tours.json()["config"]["pro"]["tour_free_entries"], tours.json()["config"]["pro"]["tour_price"]) == (40, 149000)

        # An admin page that does not send the pro section keeps it.
        assert client.put("/api/admin/monetization", headers=ADMIN, json=_full_config()).status_code == 200
        assert client.get("/api/monetization/config").json()["pro"]["plans"][0]["price"] == 39000

        assert client.put(
            "/api/admin/monetization", headers=ADMIN, json=_full_config(pro={"price_month": -5})
        ).status_code == 422

        off = client.put("/api/admin/monetization", headers=ADMIN, json=_full_config(pro={"enabled": False}))
        assert off.json()["public"]["pro"] is None
        assert client.post("/api/group/pro-requests", headers=_auth(owner), json={"plan_id": "month"}).status_code == 403
        # Selling is off, but the owner card still loads (a PRO group keeps its perks).
        assert client.get("/api/group/pro", headers=_auth(owner)).status_code == 200
        assert client.get("/api/monetization/config").json()["affiliates"]  # shelf data untouched


def test_pro_trial_once_per_group_and_referral_reward_on_first_paid_pro(monkeypatch):
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    today = today_vn()
    with TestClient(app) as client:
        public = client.get("/api/monetization/config").json()["pro"]
        assert public["trial_days"] == 14 and public["referral_days"] == 30

        owner, group = _new_group(client, "CLB Dùng Thử")
        member = _member_token(client, owner, group["invite_code"])
        card = client.get("/api/group/pro", headers=_auth(owner)).json()
        assert card["trial"] == {"days": 14, "available": True, "active": False}
        assert card["referral_days"] == 30

        # Only the owner starts it; it runs 14 days counting today; only once.
        assert client.post("/api/group/pro-trial", headers=_auth(member)).status_code == 403
        started = client.post("/api/group/pro-trial", headers=_auth(owner))
        assert started.status_code == 200, started.text
        assert started.json()["pro_until"] == (today + timedelta(days=13)).isoformat()
        assert client.get("/api/group", headers=_auth(member)).json()["is_pro"] is True
        card = client.get("/api/group/pro", headers=_auth(owner)).json()
        assert card["trial"]["active"] is True and card["trial"]["available"] is False
        assert client.post("/api/group/pro-trial", headers=_auth(owner)).status_code == 409
        # Once the trial ended, it cannot be started again.
        _set_pro_until(group["id"], (today - timedelta(days=1)).isoformat())
        with db_cursor() as cur:
            cur.execute("UPDATE groups SET pro_trial_until = pro_until WHERE id = ?", (group["id"],))
        assert client.post("/api/group/pro-trial", headers=_auth(owner)).status_code == 409
        listing = client.get("/api/admin/pro", headers=ADMIN).json()
        assert any(g["id"] == group["id"] for g in listing["groups"])

        # A group that already had paid PRO gets no trial.
        paid_owner, paid_group = _new_group(client, "CLB Đã Trả")
        _set_pro_until(paid_group["id"], (today - timedelta(days=3)).isoformat())
        assert client.get("/api/group/pro", headers=_auth(paid_owner)).json()["trial"]["available"] is False

        # Referral: B joins through A's link; B's first paid month gives A 30 free days, once.
        a_owner, a_group = _new_group(client, "CLB Giới Thiệu")
        code = client.get("/api/group/referral", headers=_auth(a_owner)).json()["ref_code"]
        b = client.post("/api/groups", json={"name": "CLB Được Mời", "ref": code}).json()
        b_group = b["group"]
        # A trial does not reward anyone.
        assert client.post("/api/group/pro-trial", headers=_auth(b["token"])).status_code == 200
        assert client.get("/api/group", headers=_auth(a_owner)).json()["is_pro"] is False
        # A short manual gift (under 30 days) does not count as paid either.
        small = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": b_group["id"], "days": 7}).json()
        assert small["referral_reward"] is None
        paid = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": b_group["id"], "days": 30})
        assert paid.status_code == 200, paid.text
        reward = paid.json()["referral_reward"]
        assert reward["group_id"] == a_group["id"] and reward["days"] == 30
        assert reward["pro_until"] == (today + timedelta(days=29)).isoformat()
        a_now = client.get("/api/group", headers=_auth(a_owner)).json()
        assert a_now["is_pro"] is True and a_now["pro_until"] == reward["pro_until"]
        again = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": b_group["id"], "days": 365}).json()
        assert again["referral_reward"] is None
        assert client.get("/api/group", headers=_auth(a_owner)).json()["pro_until"] == reward["pro_until"]

        # Settings: 0 turns the trial off; values are bounded.
        cfg = _full_config(pro={"enabled": True, "price_month": 29000, "price_year": 249000, "trial_days": 0, "referral_days": 0})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 200
        fresh_owner, _ = _new_group(client, "CLB Sau")
        assert client.get("/api/group/pro", headers=_auth(fresh_owner)).json()["trial"]["available"] is False
        assert client.post("/api/group/pro-trial", headers=_auth(fresh_owner)).status_code == 403
        too_long = _full_config(pro={"trial_days": 90})
        assert client.put("/api/admin/monetization", headers=ADMIN, json=too_long).status_code in (400, 422)


def test_gated_features_stay_off_until_the_owner_switches_them_on(monkeypatch):
    """Rút thăm quà, mở app ngân hàng, đổi ống cầu thật, Tìm kèo cho người lạ: built, off."""
    import monetization

    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as client:
        client.delete("/api/admin/monetization", headers=ADMIN)
        public = client.get("/api/monetization/config").json()
        assert public["features"] == {
            "bank_deeplink": False,
            "prize_draw": False,
            "shuttle_redeem_orders": False,
            "open_discovery": False,
            "host_login": False,
            "autopay": False,
            "tiktok_shop": False,
            "group_buy": False,
            "open_tour_fees": False,
            "advisor_feed": False,
            "advisor_images": False,
            "market_report": False,
            "passport": False,
            "challenge": False,
            "referral_gift": False,
            "shuttle_points": False,
            "khai_xuan_pro": False,
            "court_partners": False,
            "multi_sport": False,
            "shop_partners": False,
            "partner_pages": False,
            "company_plan": False,
            "support_chat": False,
            "bong_pet": False,
            "voice_server": False,
        }
        assert not any(monetization.feature_on(k) for k in monetization.FEATURE_SWITCHES)
        # Every switch must survive the round trip: one missing in schemas.py saves "OK" and stays off.
        cfg = _full_config()
        cfg["features"] = {k: True for k in monetization.FEATURE_SWITCHES}
        assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 200
        assert [k for k in monetization.FEATURE_SWITCHES if not monetization.feature_on(k)] == []

        cfg = _full_config()
        cfg["features"] = {"bank_deeplink": True}
        assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 200
        on = client.get("/api/monetization/config").json()["features"]
        assert on["bank_deeplink"] is True and on["prize_draw"] is False
        assert on["deeplink_template"].startswith("https://") and on["deeplink_apps"]
        # VietQR's own lists (16/12/2026): only these 5 apps open on a filled-in transfer.
        apps = {a["id"]: a for a in on["deeplink_apps"]}
        assert {i for i, a in apps.items() if a["autofill"]} == {"mb", "icb", "bidv", "acb", "ocb"}
        assert not apps["cake"]["autofill"] and not apps["tpb"]["autofill"]
        assert "momo" not in apps and "zalopay" not in apps  # not in VietQR's lists
        assert all(a["name"] and a["short"] for a in apps.values())
        assert monetization.feature_on("bank_deeplink") and not monetization.feature_on("open_discovery")

        cfg["features"] = {"bank_deeplink": True, "deeplink_template": "javascript:alert(1)"}
        assert client.put("/api/admin/monetization", headers=ADMIN, json=cfg).status_code == 400
        client.delete("/api/admin/monetization", headers=ADMIN)
