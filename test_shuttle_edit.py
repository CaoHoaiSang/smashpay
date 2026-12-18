"""Kho cầu: pick one tube, read a purchase, edit it, delete it."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-shuttle-edit-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from shuttle_stock import usage_amount


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, names=("Hoàng", "Lan", "Minh", "Tú")):
    token = client.post("/api/groups", json={"name": "CLB Sửa Cầu"}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _session(client, token, people, title="Cầu thứ 6", played_at="2026-12-11"):
    res = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": title, "played_at": played_at, "participant_ids": list(people)},
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["session"]["id"]


def _buy(client, token, payer, **extra):
    body = {"tubes": 1, "per_tube": 12, "price_per_tube": 240000, "payer_id": payer, "brand": "Vina 77"}
    body.update(extra)
    res = client.post("/api/shuttles/batches", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _use(client, token, sid, count, picks=None):
    body = {"count": count}
    if picks is not None:
        body["picks"] = picks
    return client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token), json=body)


def _find(card, **match):
    for batch in card["batches"]:
        if all(batch.get(key) == value for key, value in match.items()):
            return batch
    raise AssertionError(match)


def _shuttle(session):
    return [e for e in session["expenses"] if e.get("category") == "shuttle"]


def test_pick_one_tube_and_the_session_lists_who_bought_it():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        _buy(client, token, ids["Lan"], bought_on="2026-12-01", price_per_tube=240000)
        _buy(client, token, ids["Minh"], bought_on="2026-12-10", price_per_tube=300000)
        sid = _session(client, token, people)
        state = client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()
        listed = {b["payer_name"]: b for b in state["batches"]}
        assert listed["Lan"]["unit_price"] == 20000
        assert listed["Lan"]["bought_on"] == "2026-12-01"
        assert listed["Lan"]["brand_key"] == "vina 77"
        assert listed["Minh"]["unit_price"] == 25000 and listed["Minh"]["payer_name"] == "Minh"
        minh_id = listed["Minh"]["id"]

        # Two picks of Minh's newer tube add up; Lan's older tube of the same name is left alone.
        taken = _use(
            client,
            token,
            sid,
            4,
            picks=[{"batch_id": minh_id, "count": 2}, {"batch_id": minh_id, "brand": "Vina 77", "count": 2}],
        )
        assert taken.status_code == 200, taken.text
        expenses = _shuttle(taken.json()["session"])
        assert len(expenses) == 1
        assert expenses[0]["payer_id"] == ids["Minh"]
        assert expenses[0]["total_amount"] == usage_amount(0, 4, 300000, 12)
        assert taken.json()["shuttles"]["applied"]["lines"] == [
            {"batch_id": minh_id, "brand": "Vina 77", "count": 4, "amount": 100000, "payer_name": "Minh"}
        ]

        # A kind pick still takes the oldest tube. Mixed with one exact tube in the same request.
        other = _session(client, token, people, "Cầu thứ 3", "2026-12-12")
        mixed = _use(
            client,
            token,
            other,
            5,
            picks=[{"brand": "Vina 77", "count": 3}, {"batch_id": minh_id, "count": 2}],
        )
        assert mixed.status_code == 200, mixed.text
        by_payer = {e["payer_id"]: e["total_amount"] for e in _shuttle(mixed.json()["session"])}
        assert by_payer[ids["Lan"]] == usage_amount(0, 3, 240000, 12)
        assert by_payer[ids["Minh"]] == usage_amount(0, 2, 300000, 12)

        too_many = _use(client, token, other, 13, picks=[{"batch_id": minh_id, "count": 13}])
        assert too_many.status_code == 400
        assert "Ống của Minh" in too_many.json()["detail"] and "không đủ 13" in too_many.json()["detail"]

        stranger, stranger_ids = _group(client, ("Xuân",))
        foreign = _buy(client, stranger, stranger_ids["Xuân"], brand="Khác")
        foreign_id = foreign["batches"][0]["id"]
        missing = _use(client, token, other, 1, picks=[{"batch_id": foreign_id, "count": 1}])
        assert missing.status_code == 400
        assert missing.json()["detail"] == "Ống cầu này không còn trong kho. Tải lại trang rồi chọn lại nhé."


def test_read_one_purchase_and_a_member_can_fix_the_name_and_what_is_left():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        card = _buy(client, token, ids["Lan"], bought_on="2026-12-02")
        batch_id = _find(card, payer_name="Lan")["id"]
        sid = _session(client, token, people, "Tối thứ 4", "2026-12-16")
        assert _use(client, token, sid, 4).status_code == 200

        detail = client.get(f"/api/shuttles/batches/{batch_id}", headers=_auth(token)).json()
        assert detail["host"] is True and detail["can_delete"] is True
        assert detail["batch"]["payer_name"] == "Lan"
        assert detail["batch"]["unit_price"] == 20000
        assert detail["uses"][0]["session_id"] == sid
        assert detail["uses"][0]["editable"] is True and detail["uses"][0]["reason"] == ""
        assert detail["uses"][0]["count"] == 4

        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert client.patch(
            f"/api/settlements/{full['settlements'][0]['id']}",
            headers=_auth(token),
            json={"is_paid": True},
        ).status_code == 200
        paid = client.get(f"/api/shuttles/batches/{batch_id}", headers=_auth(token)).json()
        assert paid["uses"][0]["editable"] is False and paid["uses"][0]["reason"] == "paid"
        assert paid["can_delete"] is False

        other, _ = _group(client, ("Xuân",))
        assert client.get(f"/api/shuttles/batches/{batch_id}", headers=_auth(other)).status_code == 404

        # A different purchase, closed, then a member phone reopens it by saying some are left.
        invite = client.get("/api/group", headers=_auth(token)).json()["invite_code"]
        member = _member_token(client, token, invite, "Máy Tú")
        closed_card = _buy(client, token, ids["Minh"], brand="Protech", bought_on="2026-12-03")
        closed_id = _find(closed_card, brand="Protech")["id"]
        assert client.post(f"/api/shuttles/batches/{closed_id}/close", headers=_auth(token), json={"closed": True}).status_code == 200
        seen = client.get(f"/api/shuttles/batches/{closed_id}", headers=_auth(member)).json()
        assert seen["host"] is False and seen["batch"]["closed"] is True

        edited = client.patch(
            f"/api/shuttles/batches/{closed_id}",
            headers=_auth(member),
            json={"brand": "Protech vàng", "remaining": 6},
        )
        assert edited.status_code == 200, edited.text
        body = edited.json()
        row = _find(body, id=closed_id)
        assert row["brand"] == "Protech vàng" and row["closed"] is False and row["remaining"] == 6
        assert body["stock"] == row["remaining"] + next(b["remaining"] for b in body["batches"] if b["id"] == batch_id)
        assert body["recomputed"] == [] and body["kept"] == []

        too_high = client.patch(
            f"/api/shuttles/batches/{closed_id}",
            headers=_auth(member),
            json={"remaining": 13},
        )
        assert too_high.status_code == 400
        assert too_high.json()["detail"] == "Lần mua này còn tối đa 12 quả trong kho."


def test_host_changes_the_price_and_a_paid_evening_keeps_the_old_amount():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        card = _buy(client, token, ids["Lan"], tubes=2, price_per_tube=240000, bought_on="2026-12-12", brand="Vina 77")
        batch_id = _find(card, brand="Vina 77")["id"]
        paid_id = _session(client, token, people, "Tối thứ 4", "2026-12-16")
        open_id = _session(client, token, people, "Tối thứ 6", "2026-12-18")
        assert _use(client, token, paid_id, 6).status_code == 200
        assert _use(client, token, open_id, 6).status_code == 200
        paid_full = client.get(f"/api/sessions/{paid_id}", headers=_auth(token)).json()
        assert client.patch(
            f"/api/settlements/{paid_full['settlements'][0]['id']}",
            headers=_auth(token),
            json={"is_paid": True},
        ).status_code == 200
        old_paid = _shuttle(client.get(f"/api/sessions/{paid_id}", headers=_auth(token)).json())[0]["total_amount"]
        old_open_settled = sum(s["amount"] for s in client.get(f"/api/sessions/{open_id}", headers=_auth(token)).json()["settlements"])

        invite = client.get("/api/group", headers=_auth(token)).json()["invite_code"]
        member = _member_token(client, token, invite, "Máy Tú")
        refused = client.patch(
            f"/api/shuttles/batches/{batch_id}",
            headers=_auth(member),
            json={"price_per_tube": 250000},
        )
        assert refused.status_code == 403

        saved = client.patch(
            f"/api/shuttles/batches/{batch_id}",
            headers=_auth(token),
            json={"price_per_tube": 250000},
        )
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["recomputed"] == [{"session_id": open_id, "title": "Tối thứ 6", "played_at": "2026-12-18"}]
        assert body["kept"] == [{"session_id": paid_id, "title": "Tối thứ 4", "played_at": "2026-12-16", "reason": "paid"}]
        new_amount = usage_amount(0, 6, 250000, 12)
        open_full = client.get(f"/api/sessions/{open_id}", headers=_auth(token)).json()
        paid_again = client.get(f"/api/sessions/{paid_id}", headers=_auth(token)).json()
        assert _shuttle(open_full)[0]["total_amount"] == new_amount
        assert sum(s["amount"] for s in open_full["settlements"]) != old_open_settled
        assert _shuttle(paid_again)[0]["total_amount"] == old_paid
        assert any(s["is_paid"] for s in paid_again["settlements"])

        logs = client.get("/api/money-log", headers=_auth(token)).json()["entries"]
        kho = next(entry for entry in logs if entry["session_title"] == "Kho cầu")
        text = "\n".join(kho["lines"])
        assert "Lần mua 12/12 (Vina 77): giá mỗi ống 240.000đ → 250.000đ" in text
        assert "Tính lại tiền cầu: Tối thứ 6 18/12" in text
        assert "Giữ số cũ (đã có người trả): Tối thứ 4 16/12" in text


def test_host_changes_who_paid_and_tubes_cannot_drop_under_what_was_used():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        card = _buy(client, token, ids["Lan"], bought_on="2026-12-04")
        batch_id = _find(card, payer_name="Lan")["id"]
        sid = _session(client, token, people)
        assert _use(client, token, sid, 4).status_code == 200
        saved = client.patch(f"/api/shuttles/batches/{batch_id}", headers=_auth(token), json={"payer_id": ids["Hoàng"]})
        assert saved.status_code == 200, saved.text
        assert saved.json()["recomputed"][0]["session_id"] == sid
        expenses = _shuttle(client.get(f"/api/sessions/{sid}", headers=_auth(token)).json())
        assert len(expenses) == 1 and expenses[0]["payer_id"] == ids["Hoàng"]
        text = "\n".join(
            line
            for entry in client.get("/api/money-log", headers=_auth(token)).json()["entries"]
            if entry["session_title"] == "Kho cầu"
            for line in entry["lines"]
        )
        assert "người bỏ tiền Lan → Hoàng" in text

        wide = _buy(client, token, ids["Minh"], tubes=2, brand="Đông Á", bought_on="2026-12-05")
        wide_id = _find(wide, brand="Đông Á")["id"]
        sid2 = _session(client, token, people, "Cầu dài", "2026-12-15")
        assert _use(client, token, sid2, 15, picks=[{"batch_id": wide_id, "count": 15}]).status_code == 200
        short = client.patch(f"/api/shuttles/batches/{wide_id}", headers=_auth(token), json={"tubes": 1})
        assert short.status_code == 400
        assert short.json()["detail"] == "Đã dùng 15 quả của lần mua này, số quả không thể ít hơn."
        assert _find(client.get("/api/shuttles", headers=_auth(token)).json(), id=wide_id)["tubes"] == 2


def test_delete_a_purchase_only_while_every_evening_is_still_open():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        invite = client.get("/api/group", headers=_auth(token)).json()["invite_code"]
        member = _member_token(client, token, invite, "Máy Tú")

        unused = _buy(client, token, ids["Lan"], brand="Chưa dùng")
        unused_id = _find(unused, brand="Chưa dùng")["id"]
        gone = client.delete(f"/api/shuttles/batches/{unused_id}", headers=_auth(member))
        assert gone.status_code == 200, gone.text
        assert all(b["id"] != unused_id for b in gone.json()["batches"])

        used = _buy(client, token, ids["Lan"], brand="Đã dùng", bought_on="2026-12-12")
        used_id = _find(used, brand="Đã dùng")["id"]
        sid = _session(client, token, people, "Tối thứ 4", "2026-12-16")
        assert _use(client, token, sid, 5).status_code == 200
        refused = client.delete(f"/api/shuttles/batches/{used_id}", headers=_auth(member))
        assert refused.status_code == 403
        removed = client.delete(f"/api/shuttles/batches/{used_id}", headers=_auth(token))
        assert removed.status_code == 200, removed.text
        assert removed.json()["recomputed"][0]["session_id"] == sid
        cleared = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert _shuttle(cleared) == []
        assert cleared["settlements"] == []
        log_text = "\n".join(
            line
            for entry in client.get("/api/money-log", headers=_auth(token)).json()["entries"]
            if entry["session_title"] == "Kho cầu"
            for line in entry["lines"]
        )
        assert "Xoá lần mua 12/12 (Đã dùng) — bỏ cầu khỏi: Tối thứ 4 16/12" in log_text

        paid_card = _buy(client, token, ids["Minh"], brand="Đã trả", bought_on="2026-12-06")
        paid_batch = _find(paid_card, brand="Đã trả")["id"]
        paid_sid = _session(client, token, people, "Tối chủ nhật", "2026-12-14")
        assert _use(client, token, paid_sid, 4).status_code == 200
        full = client.get(f"/api/sessions/{paid_sid}", headers=_auth(token)).json()
        assert client.patch(
            f"/api/settlements/{full['settlements'][0]['id']}",
            headers=_auth(token),
            json={"is_paid": True},
        ).status_code == 200
        blocked = client.delete(f"/api/shuttles/batches/{paid_batch}", headers=_auth(token))
        assert blocked.status_code == 409
        assert "buổi đã có người trả" in blocked.json()["detail"]
        assert "Tối chủ nhật" in blocked.json()["detail"]
        assert _shuttle(client.get(f"/api/sessions/{paid_sid}", headers=_auth(token)).json())


def test_a_locked_evening_is_not_editable():
    with TestClient(app) as client:
        token, ids = _group(client)
        people = list(ids.values())
        card = _buy(client, token, ids["Lan"], price_per_tube=240000, bought_on="2026-12-01")
        batch_id = _find(card, payer_name="Lan")["id"]
        sid = _session(client, token, people, "Tối cũ", "2026-12-02")
        used = _use(client, token, sid, 4)
        assert used.status_code == 200, used.text
        old_amount = _shuttle(used.json()["session"])[0]["total_amount"]
        with db_cursor() as cur:
            cur.execute(
                "UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?",
                ("2026-01-01", "2026-01-01", sid),
            )
        detail = client.get(f"/api/shuttles/batches/{batch_id}", headers=_auth(token)).json()
        assert detail["uses"][0]["editable"] is False and detail["uses"][0]["reason"] == "locked"
        assert detail["can_delete"] is False

        saved = client.patch(
            f"/api/shuttles/batches/{batch_id}",
            headers=_auth(token),
            json={"price_per_tube": 300000},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["recomputed"] == []
        assert saved.json()["kept"][0]["reason"] == "locked"
        again = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert _shuttle(again)[0]["total_amount"] == old_amount

        blocked = client.delete(f"/api/shuttles/batches/{batch_id}", headers=_auth(token))
        assert blocked.status_code == 409
        assert "buổi đã khoá" in blocked.json()["detail"]
        assert "Tối cũ" in blocked.json()["detail"]
