import json
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-monetize-")

from fastapi.testclient import TestClient

from database import init_db
from main import app
from monetization import get_admin_key, load_dotenv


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
        assert body["config_status"] == {"tip_active": True, "sponsor_active": True, "affiliates_count": 1}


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


def test_dotenv_populates_admin_key_without_overriding_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text('# Botkeep generated\nSMASHPAY_ADMIN_KEY="1234"\n', encoding="utf-8")
    monkeypatch.delenv("SMASHPAY_ADMIN_KEY", raising=False)
    load_dotenv(env_file)
    assert get_admin_key() == "1234"

    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", "override-key")
    load_dotenv(env_file)
    assert get_admin_key() == "override-key"
