"""Buổi đã khóa vẫn cho đánh dấu đã trả, và mỗi lần đó đều vào nhật ký tiền."""

import os
import re
import tempfile
from datetime import datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-locked-paid-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from api.money_log import LOCK_DAYS
from database import db_cursor, init_db
from main import app
from monetization import VN_TZ, today_vn

_AT = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
DEVICE = "phone-payer-00001"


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
        "/api/sessions",
        headers=_auth(host),
        json={"title": "Tối thứ 5", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())},
    ).json()["session"]["id"]
    return host, member, ids, sid


def _court(client, token, sid, ids, amount=300000):
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={
            "category": "court",
            "title": "Tiền sân",
            "split_type": "equal_split",
            "payer_id": ids["An"],
            "total_amount": amount,
            "participant_ids": list(ids.values()),
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _lock(client, token, sid):
    """Khóa theo ngày muộn hơn giữa ngày chơi và ngày nhập, đủ xa hơn LOCK_DAYS."""
    old = (today_vn() - timedelta(days=LOCK_DAYS + 3)).isoformat()
    with db_cursor() as cur:
        cur.execute("UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?", (old, old + " 21:00:00", sid))
    full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
    assert full["session"]["locked"] is True
    return full


def _entries(client, token, sid):
    res = client.get(f"/api/sessions/{sid}/money-log", headers=_auth(token))
    assert res.status_code == 200, res.text
    return res.json()["entries"]


def _assert_new_log(before, after, actor, needle):
    seen = {e["id"] for e in before}
    fresh = [e for e in after if e["id"] not in seen and any(needle in line for line in e["lines"])]
    assert fresh, {"needle": needle, "new": [e for e in after if e["id"] not in seen]}
    entry = fresh[0]
    assert entry["actor"] == actor
    assert _AT.match(entry["at"]), entry["at"]
    stamped = datetime.strptime(entry["at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN_TZ)
    assert abs((datetime.now(VN_TZ) - stamped).total_seconds()) < 180
    return entry


def _expense_body(ids):
    return {
        "category": "court",
        "title": "Tiền sân",
        "split_type": "equal_split",
        "payer_id": ids["An"],
        "total_amount": 360000,
        "participant_ids": list(ids.values()),
    }


def test_locked_session_blocks_adding_and_editing_expenses():
    with TestClient(app) as client:
        host, _, ids, sid = _setup(client, "CLB Khóa Chi")
        full = _court(client, host, sid, ids)
        expense_id = full["expenses"][0]["id"]
        _lock(client, host, sid)
        body = _expense_body(ids)
        added = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(host), json=body)
        edited = client.put(f"/api/expenses/{expense_id}", headers=_auth(host), json=body)
        assert added.status_code == 423, added.text
        assert edited.status_code == 423, edited.text


def test_marking_a_transfer_paid_on_a_locked_session_is_logged():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Khóa Trả")
        full = _court(client, host, sid, ids)
        full = _lock(client, host, sid)
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Bình")
        before = _entries(client, host, sid)
        # R1–R4: a member phone cannot mark (Bình pays; An receives and has no login).
        refused = client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(member), json={"is_paid": True})
        assert refused.status_code == 403, refused.text
        res = client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": True})
        assert res.status_code == 200, res.text
        paid = next(s for s in res.json()["settlements"] if s["id"] == transfer["id"])
        assert int(paid["is_paid"]) == 1
        _assert_new_log(before, _entries(client, host, sid), "Máy host", "✓ Đã trả: Bình → An 100.000đ")


def test_unmarking_a_transfer_on_a_locked_session_is_logged():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Khóa Bỏ")
        full = _court(client, host, sid, ids)
        full = _lock(client, host, sid)
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Bình")
        marked = client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": True})
        assert marked.status_code == 200, marked.text
        before = _entries(client, host, sid)
        assert client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(member), json={"is_paid": False, "reason": "other", "note": "x"}).status_code == 403
        # R3: taking the mark back needs a reason.
        assert client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": False}).status_code == 400
        res = client.patch(f"/api/settlements/{transfer['id']}", headers=_auth(host), json={"is_paid": False, "reason": "not_arrived"})
        assert res.status_code == 200, res.text
        paid = next(s for s in res.json()["settlements"] if s["id"] == transfer["id"])
        assert int(paid["is_paid"]) == 0
        assert paid["unmarked"]["why"] == "Chưa thấy tiền về" and paid["unmarked"]["by"] == "Trưởng nhóm"
        after = _entries(client, host, sid)
        _assert_new_log(before, after, "Máy host", "Bỏ đánh dấu đã trả: Bình → An 100.000đ")
        _assert_new_log(before, after, "Máy host", "Trưởng nhóm bỏ đánh dấu Bình → An 100.000đ · Chưa thấy tiền về")


def test_mark_paid_bulk_on_a_locked_session_is_logged():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Khóa Hàng Loạt")
        full = _court(client, host, sid, ids)
        full = _lock(client, host, sid)
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Chi")
        before = _entries(client, host, sid)
        refused = client.post("/api/settlements/mark-paid", headers=_auth(member), json={"settlement_ids": [transfer["id"]]})
        assert refused.status_code == 403, refused.text
        res = client.post("/api/settlements/mark-paid", headers=_auth(host), json={"settlement_ids": [transfer["id"]]})
        assert res.status_code == 200, res.text
        assert res.json()["updated"] == 1
        seen = client.get(f"/api/sessions/{sid}", headers=_auth(host)).json()
        paid = next(s for s in seen["settlements"] if s["id"] == transfer["id"])
        assert int(paid["is_paid"]) == 1
        _assert_new_log(before, _entries(client, host, sid), "Máy host", "✓ Đã trả: Chi → An 100.000đ")


def test_pay_link_confirm_on_a_locked_session_is_logged():
    with TestClient(app) as client:
        host, member, ids, sid = _setup(client, "CLB Khóa Link")
        full = _court(client, host, sid, ids)
        full = _lock(client, host, sid)
        transfer = next(s for s in full["settlements"] if s["from_name"] == "Bình")
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(host))
        assert link.status_code == 200, link.text
        token = link.json()["token"]
        claim = client.post(
            f"/api/public/pay/{token}/claims",
            headers={"X-Device-Key": DEVICE},
            json={"from_member_id": ids["Bình"], "to_member_id": ids["An"], "device_key": DEVICE},
        )
        assert claim.status_code == 201, claim.text
        claim_id = next(p["claim"]["id"] for p in claim.json()["me"]["pays"] if p.get("claim"))
        before = _entries(client, host, sid)
        assert client.post(f"/api/settlement-claims/{claim_id}/confirm", headers=_auth(member)).status_code == 403
        res = client.post(f"/api/settlement-claims/{claim_id}/confirm", headers=_auth(host))
        assert res.status_code == 200, res.text
        paid = next(s for s in res.json()["settlements"] if s["id"] == transfer["id"])
        assert int(paid["is_paid"]) == 1
        _assert_new_log(before, _entries(client, host, sid), "Máy host", "✓ Đã trả: Bình → An 100.000đ")
