"""Tủ đồ (số buổi một tên đã chơi từ một ngày) và Tính năng đang dùng (trang quản trị)."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-usage-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "usage-test-admin-key"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_sessions_a_name_played_since_a_day():
    today = today_vn()
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Tủ Đồ"}).json()["token"]
        an, binh = (client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình"))
        for ago, people in ((40, [an]), (10, [an, binh]), (3, [an])):
            day = (today - timedelta(days=ago)).isoformat()
            sid = client.post("/api/sessions", headers=_auth(token), json={"title": day, "played_at": day, "participant_ids": people}).json()["session"]["id"]
            if ago == 10:
                with db_cursor() as cur:
                    cur.execute("UPDATE sessions SET start_time = '19:00', end_time = '21:30' WHERE id = ?", (sid,))
        since = (today - timedelta(days=30)).isoformat()
        got = client.get("/api/me/play", headers=_auth(token), params={"member_id": an, "since": since}).json()
        assert got["sessions"] == 2 and got["hours"] == 2.5 and got["timed"] == 1
        assert client.get("/api/me/play", headers=_auth(token), params={"member_id": binh, "since": since}).json()["sessions"] == 1
        assert client.get("/api/me/play", headers=_auth(token), params={"member_id": an, "since": "2020-13-01"}).status_code in (400, 422)
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get("/api/me/play", headers=_auth(other), params={"member_id": an, "since": since}).status_code == 404
        assert client.get("/api/me/play", params={"member_id": an, "since": since}).status_code == 401


def test_feature_usage_counts_groups_and_lists_the_quiet_ones():
    today = today_vn().isoformat()
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Dùng"}).json()["token"]
        mid = client.post("/api/members", headers=_auth(token), json={"name": "An"}).json()["id"]
        sid = client.post("/api/sessions", headers=_auth(token), json={"title": "Nay", "played_at": today, "participant_ids": [mid]}).json()["session"]["id"]
        client.post(
            f"/api/sessions/{sid}/expenses", headers=_auth(token),
            json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": mid, "total_amount": 100000, "participant_ids": [mid]},
        )
        assert client.get("/api/admin/feature-usage").status_code in (401, 403)
        data = client.get("/api/admin/feature-usage", headers={"X-Admin-Key": ADMIN_KEY}).json()
        rows = {r["key"]: r for r in data["features"]}
        assert rows["sessions"]["now"] >= 1 and data["active_groups"] >= 1
        keys = {r["key"] for r in data["features"]} | {r["key"] for r in data["quiet"]}
        assert {"sessions", "checkin", "stock", "fund", "advisor", "voice"} <= keys
        text = str(data)
        assert "CLB Dùng" not in text and token not in text  # numbers only
