"""Tích cầu tính buổi đã trả đủ từ người trong buổi, không cần điểm danh QR."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-points-nocheckin-")

import pytest
from fastapi.testclient import TestClient

import api.routes_season as season_routes
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_POINTS_FROM", "2020-01-01")
    monkeypatch.setattr(season_routes, "feature_on", lambda name: False)
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_settled_session_earns_a_shuttle_point_without_qr_checkin():
    """Ngày chơi trước mốc mặc định 2027-01-01, không có dòng session_checkins, vẫn được 1 quả."""
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Không Điểm Danh"}).json()["token"]
        ids = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng")]
        day = "2026-06-15"
        created = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": f"Cầu {day}", "played_at": day, "participant_ids": ids},
        )
        assert created.status_code in (200, 201), created.text
        sid = created.json()["session"]["id"]
        expense = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={
                "category": "court",
                "title": "Sân",
                "split_type": "equal_split",
                "payer_id": ids[0],
                "total_amount": 400000,
                "participant_ids": ids,
            },
        )
        assert expense.status_code == 201, expense.text
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET status = 'settled' WHERE id = ?", (sid,))
            cur.execute("SELECT COUNT(*) AS n FROM session_checkins WHERE session_id = ?", (sid,))
            assert cur.fetchone()["n"] == 0
        data = client.get("/api/shuttle-points", headers=_auth(token)).json()
        assert data["counted_from"] == "2020-01-01"
        assert data["earned"] == 1 and data["sessions"] == 1
        assert any(row["session_id"] == sid and row["points"] == 1 and row["players"] == 4 for row in data["recent"])
