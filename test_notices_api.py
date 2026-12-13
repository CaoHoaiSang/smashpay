"""GET /api/notices and PUT /api/group/notices: greetings by occasion for a group."""

import os
import tempfile
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-notices-")

import pytest
from fastapi.testclient import TestClient

import notices
from database import db_cursor, init_db
from main import app


@pytest.fixture(autouse=True)
def _calendar(monkeypatch):
    init_db()
    monkeypatch.setattr(notices, "HOLDOUT_PERCENT", 0)
    monkeypatch.setattr(notices, "vn_today", lambda now=None: date(2026, 12, 30))


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _age_device(token, minutes=60):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE access_tokens SET created_at = datetime('now', 'localtime', ?) WHERE token = ?",
            (f"-{minutes} minutes", token),
        )


def test_greetings_for_today_with_a_zalo_line():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Chúc Tết"}).json()["token"]
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert data["enabled"] is True and data["holdout"] is False
        assert data["quiet"] is True  # the device that just created the group
        _age_device(token)
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert data["quiet"] is False
        ids = [n["id"] for n in data["notices"]]
        assert ids == ["luat-3x15-2026", "new-year-2027"]  # no evening in 2026: no year review
        new_year = data["notices"][1]
        assert "CLB Chúc Tết" in new_year["body"] and new_year["place"] == "session_top"
        assert data["greeting"] == {"id": "new-year-2027", "zalo_line": new_year["zalo_line"]}


def test_owner_switch_turns_greetings_off_for_the_whole_group():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Tắt Chúc"}).json()
        token = owner["token"]
        _age_device(token)
        assert client.put("/api/group/notices", headers=_auth(token), json={"enabled": False}).json() == {"enabled": False}
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert data["enabled"] is False and data["notices"] == [] and data["greeting"] is None
        assert client.put("/api/group/notices", headers=_auth(token), json={"enabled": True}).status_code == 200
        assert client.get("/api/notices", headers=_auth(token)).json()["notices"]
        # Other groups are not touched; members cannot flip the switch.
        other = client.post("/api/groups", json={"name": "Nhóm khác"}).json()["token"]
        _age_device(other)
        assert client.get("/api/notices", headers=_auth(other)).json()["enabled"] is True
        with db_cursor() as cur:
            cur.execute("UPDATE access_tokens SET role = 'member' WHERE token = ?", (other,))
        assert client.put("/api/group/notices", headers=_auth(other), json={"enabled": False}).status_code == 403
        assert client.put("/api/group/notices", json={"enabled": False}).status_code == 401


def test_holdout_groups_see_nothing(monkeypatch):
    monkeypatch.setattr(notices, "HOLDOUT_PERCENT", 100)
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Đối Chứng"}).json()["token"]
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert data["holdout"] is True and data["notices"] == [] and data["greeting"] is None


def test_tet_hints_and_pause_suggestion(monkeypatch):
    monkeypatch.setattr(notices, "vn_today", lambda now=None: date(2027, 2, 2))
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Tất Niên"}).json()["token"]
        _age_device(token)
        data = client.get("/api/notices", headers=_auth(token)).json()
        # The Tất niên card belongs to the "Tạo buổi" form, not the banner slot.
        assert [h["id"] for h in data["session_hints"]] == ["tat-nien-2027"]
        assert data["session_hints"][0]["suggest_title"] == "Tất niên 2027"
        assert all(n["place"] != "session_create" for n in data["notices"])
        assert "nghi-tet-2027" not in [n["id"] for n in data["notices"]]  # no weekly sheet yet
        res = client.post(
            "/api/signups",
            headers=_auth(token),
            json={"title": "Cầu tối thứ 5", "date": "2027-02-04", "slots": 8, "repeat_weekly": True},
        )
        assert res.status_code in (200, 201), res.text
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert "nghi-tet-2027" in [n["id"] for n in data["notices"]]


def test_streak_comeback_and_my_evening_count(monkeypatch):
    monkeypatch.setattr(notices, "vn_today", lambda now=None: date(2027, 4, 28))  # a Wednesday
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Chuỗi Tuần"}).json()["token"]
        _age_device(token)
        lan = client.post("/api/members", headers=_auth(token), json={"name": "Lan"}).json()["id"]
        days = ["2027-03-31", "2027-04-07", "2027-04-14", "2027-04-21"]
        for day in days:
            res = client.post(
                "/api/sessions", headers=_auth(token), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": [lan]}
            )
            assert res.status_code in (200, 201), res.text
            with db_cursor() as cur:
                cur.execute("UPDATE sessions SET created_at = ? WHERE id = ?", (f"{day} 21:00:00", res.json()["session"]["id"]))
        data = client.get("/api/notices", headers=_auth(token)).json()
        assert data["streak"]["weeks"] == 4 and data["streak"]["this_week"] is False
        ids = [n["id"] for n in data["notices"]]
        assert "chuoi-nhac-2027-04-26" in ids  # owner, mid-week, nothing planned this week
        # This device was last here on 1 April and says it is Lan.
        data = client.get("/api/notices?since=2027-04-01&me=%d" % lan, headers=_auth(token)).json()
        welcome = next(n for n in data["notices"] if n["id"] == "quay-lai-2027-04-01")
        assert welcome["body"] == "Nhóm đã chơi 3 buổi từ lần cuối bạn ghé. Bạn đã trả hết các buổi trước 👍"
        # A member id from another group is ignored, a bad date too.
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        stranger = client.post("/api/members", headers=_auth(other), json={"name": "X"}).json()["id"]
        data = client.get("/api/notices?since=2027-04-01&me=%d" % stranger, headers=_auth(token)).json()
        welcome = next(n for n in data["notices"] if n["id"] == "quay-lai-2027-04-01")
        assert "trả hết" not in welcome["body"]
        assert client.get("/api/notices?since=hom-qua", headers=_auth(token)).status_code == 200
        # The owner switch hides the streak too.
        client.put("/api/group/notices", headers=_auth(token), json={"enabled": False})
        assert client.get("/api/notices", headers=_auth(token)).json()["streak"] is None
