import json
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-monetize-")

import pytest
from fastapi.testclient import TestClient

from database import init_db
from main import _admin_failures, _event_limiter, app
from monetization import get_admin_key, load_dotenv, reset_monetization_config

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _clean_admin_state():
    init_db()
    reset_monetization_config()
    _admin_failures.clear()
    _event_limiter.clear()
    yield
    reset_monetization_config()
    _admin_failures.clear()
    _event_limiter.clear()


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
        assert res.json() == {"tip": None, "sponsor": None, "affiliates": []}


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
        assert len(data["affiliates"]) == 4
        assert all(item["url"].startswith("https://") for item in data["affiliates"])


def test_admin_monetization_requires_key(monkeypatch):
    monkeypatch.delenv("SMASHPAY_ADMIN_KEY", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/admin/monetization").status_code == 503
        assert client.put("/api/admin/monetization", json=_full_config()).status_code == 503

        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
        assert client.get("/api/admin/monetization").status_code == 403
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
        for _ in range(10):
            assert client.get("/api/admin/stats", headers={"X-Admin-Key": "guess"}).status_code == 403
        # Even the right key is refused while this client is locked out.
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
