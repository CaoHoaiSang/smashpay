"""Personal drinks/snacks added from the public pay page (/?tra=)."""

import os
import re
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-self-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

DEV_A = "a" * 24
DEV_B = "b" * 24


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _evening(client, name="CLB Món Riêng"):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {}
    for n in ("Lan", "Minh", "Hà", "Tuấn"):
        body = {"name": n}
        if n == "Lan":
            body.update({"bank_id": "VCB", "account_no": "0011001234567", "account_name": "NGUYEN THI LAN"})
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    people = list(ids.values())
    sid = client.post(
        "/api/sessions",
        headers=_auth(token),
        json={"title": "Cầu tối T5", "played_at": "2026-12-14", "participant_ids": people},
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={
            "category": "court",
            "title": "Tiền sân",
            "split_type": "equal_split",
            "payer_id": ids["Lan"],
            "total_amount": 400_000,
            "participant_ids": people,
        },
    )
    assert res.status_code == 201, res.text
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    return token, ids, sid, link


def _add(client, link, member_id, device=DEV_A, name="Sting", amount=15_000, kind="drink"):
    return client.post(
        f"/api/public/pay/{link}/items",
        headers={"X-Device-Key": device},
        json={"member_id": member_id, "name": name, "amount": amount, "kind": kind},
    )


def _summary(client, token, sid):
    data = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
    by_id = {m["member_id"]: m for m in data["summary"]["member_summaries"]}
    return data, by_id, data["summary"]["total_spent"]


def test_item_lands_on_one_share_and_is_tagged():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client)
        before, before_m, total_before = _summary(client, token, sid)
        res = _add(client, link, ids["Minh"], kind="snack", name="Sting")
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["me"]["member_id"] == ids["Minh"]
        assert body["self_items"][0]["name"] == "Sting"
        assert body["self_items"][0]["kind"] == "snack"
        assert body["self_items"][0]["can_delete"] is True
        assert body["self_add"]["allowed"] is True
        assert body["self_add"]["receiver_name"] == "Lan"
        assert body["self_add"]["left"] == 5
        assert body["self_add"]["max_amount"] == 500_000

        after, after_m, total_after = _summary(client, token, sid)
        assert after_m[ids["Minh"]]["consumed"] == before_m[ids["Minh"]]["consumed"] + 15_000
        # Minh owes 15k more (his net shrinks). Lan fronted it, so her net grows by the same amount.
        assert after_m[ids["Minh"]]["net"] == before_m[ids["Minh"]]["net"] - 15_000
        assert after_m[ids["Lan"]]["net"] == before_m[ids["Lan"]]["net"] + 15_000
        assert after_m[ids["Lan"]]["paid"] == before_m[ids["Lan"]]["paid"] + 15_000
        for name in ("Hà", "Tuấn"):
            assert after_m[ids[name]]["consumed"] == before_m[ids[name]]["consumed"]
            assert after_m[ids[name]]["net"] == before_m[ids[name]]["net"]
        assert total_after == total_before + 15_000

        item = next(e for e in after["expenses"] if e.get("added_via") == "self")
        assert item["participant_ids"] == [ids["Minh"]]
        assert item["payer_id"] == ids["Lan"]
        assert item["category"] == "snack"
        assert item["split_type"] == "equal_split"
        assert item["total_amount"] == 15_000

        with db_cursor() as cur:
            cur.execute("SELECT * FROM expenses WHERE id = ?", (item["id"],))
            row = dict(cur.fetchone())
        assert row["added_via"] == "self"
        assert row["added_by"] == ids["Minh"]
        assert re.fullmatch(r"[0-9a-f]{16}", row["added_device"])
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", row["added_at"])
        assert DEV_A not in "".join(str(v) for v in row.values())

        page = client.get(f"/api/public/pay/{link}?me={ids['Minh']}", headers={"X-Device-Key": DEV_A}).json()
        assert row["added_device"] not in str(page)
        bare = client.get(f"/api/public/pay/{link}").json()
        assert "self_items" not in bare and "self_add" not in bare

        actors = [e["actor"] for e in client.get(f"/api/sessions/{sid}/money-log", headers=_auth(token)).json()["entries"]]
        assert any("tự thêm qua link" in a for a in actors)


def test_other_device_cannot_delete():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client)
        _before, before_m, total_before = _summary(client, token, sid)
        added = _add(client, link, ids["Minh"]).json()
        expense_id = added["self_items"][0]["id"]

        mine = client.get(f"/api/public/pay/{link}?me={ids['Minh']}", headers={"X-Device-Key": DEV_A}).json()
        assert mine["self_items"][0]["can_delete"] is True
        other = client.get(f"/api/public/pay/{link}?me={ids['Minh']}", headers={"X-Device-Key": DEV_B}).json()
        assert other["self_items"][0]["can_delete"] is False
        ha = client.get(f"/api/public/pay/{link}?me={ids['Hà']}", headers={"X-Device-Key": DEV_A}).json()
        assert ha["self_items"] == []
        assert "Sting" not in str(ha)

        denied = client.delete(
            f"/api/public/pay/{link}/items/{expense_id}",
            headers={"X-Device-Key": DEV_B},
        )
        assert denied.status_code == 403, denied.text
        _mid, still, _total = _summary(client, token, sid)
        assert still[ids["Minh"]]["consumed"] == before_m[ids["Minh"]]["consumed"] + 15_000

        gone = client.delete(
            f"/api/public/pay/{link}/items/{expense_id}",
            headers={"X-Device-Key": DEV_A},
        )
        assert gone.status_code == 200, gone.text
        assert gone.json()["self_items"] == []
        _back, back, total_back = _summary(client, token, sid)
        assert total_back == total_before
        for mid in ids.values():
            assert back[mid]["consumed"] == before_m[mid]["consumed"]
            assert back[mid]["net"] == before_m[mid]["net"]


def test_guards():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client, "CLB Đã Trả")
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        minh = next(s for s in full["settlements"] if s["from_member_id"] == ids["Minh"])
        assert client.patch(f"/api/settlements/{minh['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        paid = _add(client, link, ids["Minh"])
        assert paid.status_code == 409
        assert paid.json()["detail"] == "Bạn đã chuyển / báo chuyển rồi — nhắn host để thêm món nhé."

        token, ids, sid, link = _evening(client, "CLB Báo Chuyển")
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        minh = next(s for s in full["settlements"] if s["from_member_id"] == ids["Minh"])
        claim = client.post(
            f"/api/public/pay/{link}/claims",
            json={"from_member_id": ids["Minh"], "to_member_id": minh["to_member_id"], "device_key": DEV_A},
        )
        assert claim.status_code == 201, claim.text
        pending = _add(client, link, ids["Minh"])
        assert pending.status_code == 409
        assert "báo chuyển" in pending.json()["detail"]

        token, ids, sid, link = _evening(client, "CLB Đủ 6")
        for n in range(6):
            ok = _add(client, link, ids["Minh"], name=f"Nước {n}", amount=1_000)
            assert ok.status_code == 201, ok.text
        seventh = _add(client, link, ids["Minh"], name="Nước thừa", amount=1_000)
        assert seventh.status_code == 409
        with db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM expenses WHERE session_id = ? AND added_via = 'self'",
                (sid,),
            )
            assert int(cur.fetchone()[0]) == 6

        token, ids, sid, link = _evening(client, "CLB Một Máy")
        assert _add(client, link, ids["Minh"], name="Trà").status_code == 201
        second = _add(client, link, ids["Hà"], name="Bánh")
        assert second.status_code == 409
        with db_cursor() as cur:
            cur.execute(
                "SELECT added_by FROM expenses WHERE session_id = ? AND added_via = 'self'",
                (sid,),
            )
            assert [r["added_by"] for r in cur.fetchall()] == [ids["Minh"]]

        token, ids, sid, link = _evening(client, "CLB Khóa")
        old = (today_vn() - timedelta(days=10)).isoformat()
        with db_cursor() as cur:
            cur.execute(
                "UPDATE sessions SET played_at = ?, created_at = ? WHERE id = ?",
                (old, old + " 21:00:00", sid),
            )
        locked = _add(client, link, ids["Minh"])
        assert locked.status_code == 423, locked.text

        token, ids, sid, link = _evening(client, "CLB Xong")
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        for st in full["settlements"]:
            assert client.patch(
                f"/api/settlements/{st['id']}", headers=_auth(token), json={"is_paid": True}
            ).status_code == 200
        settled = _add(client, link, ids["Lan"], name="Nước host")
        assert settled.status_code == 409
        assert "trả xong" in settled.json()["detail"]
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM expenses WHERE session_id = ? AND added_via = 'self'", (sid,))
            assert int(cur.fetchone()[0]) == 0

        token, ids, _sid, link = _evening(client, "CLB Sai")
        for payload in (
            {"member_id": ids["Minh"], "name": "Nước", "amount": 999, "kind": "drink"},
            {"member_id": ids["Minh"], "name": "Nước", "amount": 500_001, "kind": "drink"},
            {"member_id": ids["Minh"], "name": "   ", "amount": 5_000, "kind": "drink"},
            {"member_id": ids["Minh"], "name": "", "amount": 5_000, "kind": "snack"},
        ):
            bad = client.post(f"/api/public/pay/{link}/items", headers={"X-Device-Key": DEV_A}, json=payload)
            assert bad.status_code in (400, 422), (payload, bad.status_code, bad.text)
        assert client.post(
            f"/api/public/pay/{link}/items",
            json={"member_id": ids["Minh"], "name": "Nước", "amount": 5_000, "kind": "drink"},
        ).status_code == 400
        assert client.post(
            f"/api/public/pay/NOTOKEN000/items",
            headers={"X-Device-Key": DEV_A},
            json={"member_id": ids["Minh"], "name": "Nước", "amount": 5_000, "kind": "drink"},
        ).status_code == 404
        stranger = client.post("/api/groups", json={"name": "Nhóm khác"}).json()["token"]
        outsider = client.post("/api/members", headers=_auth(stranger), json={"name": "Khách"}).json()["id"]
        assert _add(client, link, outsider).status_code == 404


def test_adding_keeps_someone_elses_paid_transfer_and_share():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Hai Người Ứng"}).json()["token"]
        ids = {}
        for n in ("Lan", "Minh", "Hà"):
            ids[n] = client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"]
        people = list(ids.values())
        sid = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Hai người ứng", "played_at": "2026-12-14", "participant_ids": people},
        ).json()["session"]["id"]
        for body in (
            {"category": "court", "title": "Tiền sân", "payer_id": ids["Lan"], "total_amount": 150_000},
            {"category": "drink", "title": "Nước chung", "payer_id": ids["Minh"], "total_amount": 120_000},
        ):
            res = client.post(
                f"/api/sessions/{sid}/expenses",
                headers=_auth(token),
                json={**body, "split_type": "equal_split", "participant_ids": people},
            )
            assert res.status_code == 201, res.text
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        paid = next(s for s in full["settlements"] if s["from_member_id"] == ids["Hà"] and s["to_member_id"] == ids["Lan"])
        assert paid["amount"] == 60_000
        assert client.patch(f"/api/settlements/{paid['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200

        owes = lambda data: sum(  # noqa: E731
            s["amount"] for s in data["settlements"] if s["from_member_id"] == ids["Hà"] and not s["is_paid"]
        )
        before = owes(client.get(f"/api/sessions/{sid}", headers=_auth(token)).json())
        assert before == 30_000

        # Soát tiền 20/12/2026 (A13): a paid transfer stays paid whatever changes afterwards, so
        # Minh's own snack goes in and Hà neither loses the mark nor owes anything more.
        res = _add(client, link, ids["Minh"], name="Trà đá", amount=20_000, kind="snack")
        assert res.status_code == 201, res.text
        again = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert again["summary"]["total_spent"] == 290_000
        kept = next(s for s in again["settlements"] if s["from_member_id"] == ids["Hà"] and s["to_member_id"] == ids["Lan"] and s["is_paid"])
        assert kept["amount"] == 60_000
        assert owes(again) == before


def test_template_copy_skips_self_items():
    with TestClient(app) as client:
        token, ids, sid, link = _evening(client, "CLB Mẫu")
        assert _add(client, link, ids["Minh"], name="Sting").status_code == 201
        cloned = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={
                "title": "Tuần sau",
                "played_at": "2026-12-21",
                "participant_ids": list(ids.values()),
                "template_session_id": sid,
            },
        )
        assert cloned.status_code == 201, cloned.text
        titles = [e["title"] for e in cloned.json()["expenses"]]
        assert titles == ["Tiền sân"]
        assert all(str(e.get("added_via") or "") != "self" for e in cloned.json()["expenses"])
