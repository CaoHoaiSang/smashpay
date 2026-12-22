"""Dữ liệu tối thiểu (20/12/2026, Luật 91/2025): số đếm sử dụng không gắn với nhóm, trang chính sách có
quyền của chủ thể dữ liệu, ảnh sân có biển số xe không được duyệt."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-privacy-")

import pytest
from fastapi.testclient import TestClient

import court_photos
from api.deps import reset_limiters
from database import _ensure_anonymous_events, db_cursor, init_db
from main import app
from seo_pages import terms_page
from monetization import GROUP_LINKED_EVENTS, record_monetization_event


@pytest.fixture(autouse=True)
def _fresh():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _gid(token):
    with db_cursor() as cur:
        cur.execute("SELECT group_id FROM access_tokens WHERE token = ?", (token,))
        return cur.fetchone()["group_id"]


def test_usage_events_from_a_group_phone_keep_no_group():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Riêng Tư"}).json()["token"]
        gid = _gid(token)
        res = client.post("/api/monetization/events", headers={"Authorization": f"Bearer {token}"}, json={"event_type": "advisor_open", "target_id": "racket"})
        assert res.status_code in (200, 201, 204)
        with db_cursor() as cur:
            record_monetization_event(cur, "match_save", "doubles", group_id=gid)
            record_monetization_event(cur, "pro_trial", "14", group_id=gid)
            cur.execute("SELECT event_type, group_id FROM monetization_events WHERE group_id = ?", (gid,))
            rows = {r["event_type"] for r in cur.fetchall()}
        assert rows == {"pro_trial"}  # only the business record keeps the group
        assert GROUP_LINKED_EVENTS == {"pro_admin", "pro_trial", "pro_referral_reward"}


def test_old_events_lose_their_group_on_start():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Sự Kiện Cũ"}).json()["token"]
        gid = _gid(token)
    with db_cursor() as cur:
        cur.execute("INSERT INTO monetization_events (event_type, target_id, group_id) VALUES ('taste', 'yes', ?)", (gid,))
        cur.execute("INSERT INTO monetization_events (event_type, target_id, group_id) VALUES ('pro_admin', '+30', ?)", (gid,))
        _ensure_anonymous_events(cur)
        cur.execute("SELECT event_type FROM monetization_events WHERE group_id = ?", (gid,))
        assert [r["event_type"] for r in cur.fetchall()] == ["pro_admin"]


def test_privacy_page_tells_people_their_rights_and_how_to_ask():
    with TestClient(app) as client:
        html = client.get("/quyen-rieng-tu").text
    assert 'id="quyen-cua-ban"' in html and "Luật 91/2025/QH15" in html
    assert "2 ngày làm việc" in html
    assert "không gắn với nhóm, người hay máy nào" in html
    assert "gắn với nhóm chứ không gắn với người" not in html


def test_terms_court_photos_licence_and_plates():
    html = terms_page("https://example.com", on={"court_partners"})  # shown while Đặt sân is on
    assert "tự gỡ ảnh bất cứ lúc nào" in html and "biển số xe" in html
    assert ("plate", "Có biển số xe") in court_photos.REJECT_REASONS
