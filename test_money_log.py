"""Đợt 8.7 Nhật ký sửa tiền và khóa buổi cũ."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-money-log-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _setup(client, name):
    host = client.post("/api/groups", json={"name": name}).json()["token"]
    invite = client.get("/api/group", headers=_auth(host)).json()["invite_code"]
    member = _member_token(client, host, invite, "Máy Bình")
    ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
    sid = client.post(
        "/api/sessions", headers=_auth(host), json={"title": "Tối thứ 5", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())}
    ).json()["session"]["id"]
    return host, member, ids, sid


def _court(client, token, sid, ids, amount):
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": amount, "participant_ids": list(ids.values())},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _lines(client, token, sid):
    return [(e["actor"], line) for e in client.get(f"/api/sessions/{sid}/money-log", headers=_auth(token)).json()["entries"] for line in e["lines"]]


def test_every_money_change_is_logged_with_who_and_from_to():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Nhật Ký")
        full = _court(client, member, sid, ids, 240000)
        expense_id = full["expenses"][0]["id"]
        stamp = full["session"]["updated_at"]
        full = client.put(
            f"/api/expenses/{expense_id}",
            headers=_auth(host),
            json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 300000, "participant_ids": list(ids.values()), "base_updated_at": stamp},
        ).json()
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Bình")
        client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": True})
        client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": False, "reason": "wrong_person"})

        lines = _lines(client, member, sid)  # a member phone reads it too
        assert ("Máy Bình (thành viên)", "Thêm khoản chi “Tiền sân”: 240.000đ (An ứng)") in lines
        assert any("host" in actor and line == "“Tiền sân”: 240.000đ → 300.000đ" for actor, line in lines)
        assert ("Máy host", "✓ Đã trả: Bình → An 100.000đ") in lines
        assert any(line == "Bỏ đánh dấu đã trả: Bình → An 100.000đ" for _, line in lines)

        # A change made outside every route (a path someone forgot) is still caught on the next read.
        with db_cursor() as cur:
            cur.execute("UPDATE expenses SET total_amount = 330000 WHERE id = ?", (expense_id,))
        client.get(f"/api/sessions/{sid}", headers=_auth(host))
        assert ("Tự tính lại", "“Tiền sân”: 300.000đ → 330.000đ") in _lines(client, host, sid)
        # Reading again with nothing changed adds nothing.
        before = len(_lines(client, host, sid))
        client.get(f"/api/sessions/{sid}", headers=_auth(host))
        assert len(_lines(client, host, sid)) == before

        # Deleting the session stays in the group's log.
        stamp = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()["session"]["updated_at"]
        assert client.delete(f"/api/sessions/{sid}", headers=_auth(host), params={"base_updated_at": stamp}).status_code == 200
        group_log = client.get("/api/money-log", headers=_auth(member)).json()["entries"]
        assert group_log[0]["lines"][0].startswith("Xóa buổi (tổng chi 330.000đ, 3 người)") and group_log[0]["session_title"] == "Tối thứ 5"
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get("/api/money-log", headers=_auth(other)).json()["entries"] == []


def test_old_sessions_lock_and_a_host_unlocks_with_a_reason():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Khóa Buổi")
        full = _court(client, host, sid, ids, 300000)
        expense_id = full["expenses"][0]["id"]
        old = (today_vn() - timedelta(days=10)).isoformat()
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?", (old, old + " 21:00:00", sid))
            cur.execute("INSERT INTO session_prepayments (session_id, from_member_id, to_member_id, amount, note) VALUES (?, ?, ?, 50000, '')", (sid, ids["Chi"], ids["An"]))
        full = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()
        assert full["session"]["locked"] is True
        prepay_id = full["prepayments"][0]["id"]
        body = {"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 1, "participant_ids": [ids["An"]]}
        attempts = [
            ("put", f"/api/sessions/{sid}", {"title": "Đổi tên"}),
            ("put", f"/api/sessions/{sid}", {"participant_ids": [ids["An"]]}),
            ("put", f"/api/sessions/{sid}/participants/{ids['Bình']}/payer", {"payer_member_id": ids["An"]}),
            ("put", f"/api/sessions/{sid}/shuttle-split", {"by_matches": True}),
            ("put", f"/api/sessions/{sid}/shuttles", {"count": 0}),
            ("post", f"/api/sessions/{sid}/expenses", body),
            ("post", f"/api/sessions/{sid}/treats", {"kind": "drink", "title": "Nước", "payers": [{"payer_id": ids["An"], "items": [{"item_name": "Trà đá", "amount": 5000, "participant_ids": [ids["An"]]}]}]}),
            ("put", f"/api/expenses/{expense_id}", body),
            ("delete", f"/api/expenses/{expense_id}", None),
            ("delete", f"/api/sessions/{sid}/prepayments/{prepay_id}", None),
            ("delete", f"/api/sessions/{sid}", None),
        ]
        for method, url, payload in attempts:
            kwargs = {"headers": _auth(host)}
            if payload is not None:
                kwargs["json"] = payload
            res = getattr(client, method)(url, **kwargs)
            assert res.status_code == 423, (method, url, res.status_code, res.text)
        assert client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()["summary"]["total_spent"] == 300000

        # Paying an old debt still works, and is logged.
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Bình")
        assert client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": True}).status_code == 200
        assert any("✓ Đã trả: Bình → An" in line for _, line in _lines(client, host, sid))

        # Unlocking: host only, with a reason; then edits work again and are logged.
        assert client.post(f"/api/sessions/{sid}/unlock", headers=_auth(member), json={"reason": "nhập nhầm"}).status_code == 403
        assert client.post(f"/api/sessions/{sid}/unlock", headers=_auth(host), json={"reason": ""}).status_code == 422
        opened = client.post(f"/api/sessions/{sid}/unlock", headers=_auth(host), json={"reason": "Nhập nhầm tiền sân"})
        assert opened.status_code == 200 and opened.json()["session"]["locked"] is False
        stamp = opened.json()["session"]["updated_at"]
        body = {**body, "title": "Tiền sân", "total_amount": 360000, "participant_ids": list(ids.values()), "base_updated_at": stamp}
        assert client.put(f"/api/expenses/{expense_id}", headers=_auth(host), json=body).status_code == 200
        lines = [line for _, line in _lines(client, member, sid)]
        assert "🔓 Mở khóa 24 giờ để sửa — lý do: Nhập nhầm tiền sân" in lines
        assert "“Tiền sân”: 300.000đ → 360.000đ" in lines
        # Soát tiền 20/12/2026 (A13): what Bình paid stays paid; only the 20.000đ more is asked.
        assert "Bình → An đã trả 100.000đ, chi phí đổi nên còn 20.000đ chưa trả" in lines
        # A recent session is not locked, so "unlock" is refused.
        fresh = client.post("/api/sessions", headers=_auth(host), json={"title": "Mới", "played_at": today_vn().isoformat(), "participant_ids": [ids["An"]]}).json()
        assert client.post(f"/api/sessions/{fresh['session']['id']}/unlock", headers=_auth(host), json={"reason": "thử thôi"}).status_code == 409


def test_a_late_entry_stays_open_for_a_week_and_saved_matches_cannot_change_a_locked_evening():
    with TestClient(app) as client:
        host, _, ids, sid = _setup(client, "CLB Nhập Muộn")
        old = (today_vn() - timedelta(days=12)).isoformat()
        late = client.post("/api/sessions", headers=_auth(host), json={"title": "Buổi nhập muộn", "played_at": old, "participant_ids": list(ids.values())}).json()
        assert late["session"]["locked"] is False  # entered today: a week to fill it in
        late_id = late["session"]["id"]
        client.post(
            f"/api/sessions/{late_id}/expenses",
            headers=_auth(host),
            json={"category": "shuttle", "title": "Cầu", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 90000, "participant_ids": list(ids.values())},
        )
        client.put(f"/api/sessions/{late_id}/shuttle-split", headers=_auth(host), json={"by_matches": True})
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET created_at = ? WHERE id = ?", (old + " 22:00:00", late_id))
        frozen = client.get(f"/api/sessions/{late_id}", headers=_auth(host)).json()
        assert frozen["session"]["locked"] is True
        before = {m["name"]: m["consumed"] for m in frozen["summary"]["member_summaries"]}
        # A match typed in later for that day would normally change the shuttle split.
        res = client.post(
            "/api/matches",
            headers=_auth(host),
            json={"side_a": [ids["An"]], "side_b": [ids["Bình"]], "set_scores": [[21, 15]], "played_on": old},
        )
        assert res.status_code in (200, 201), res.text
        after = client.get(f"/api/sessions/{late_id}", headers=_auth(host)).json()
        assert {m["name"]: m["consumed"] for m in after["summary"]["member_summaries"]} == before


def test_fund_deposits_and_their_removal_are_logged():
    with TestClient(app) as client:
        host, _, ids, _ = _setup(client, "CLB Quỹ Nhật Ký")
        res = client.post("/api/fund/entries", headers=_auth(host), json={"member_id": ids["Chi"], "kind": "deposit", "amount": 200000, "note": "tháng 12"})
        assert res.status_code == 201, res.text
        entry = next(h for h in res.json()["history"] if h["type"] == "deposit")
        assert client.delete(f"/api/fund/entries/{entry['id']}", headers=_auth(host)).status_code == 200
        lines = [line for e in client.get("/api/money-log", headers=_auth(host)).json()["entries"] for line in e["lines"]]
        assert lines[:2] == ["Xóa nộp quỹ: Chi 200.000đ (tháng 12)", "Ghi nộp quỹ: Chi 200.000đ (tháng 12)"]
