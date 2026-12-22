"""Owner-only group deletion, including child rows and cross-group references."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-group-delete-")

import pytest
from fastapi.testclient import TestClient

from api import routes_groups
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


def _ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def _group(client, name):
    return _ok(client.post("/api/groups", json={"name": name}), 201)


def _member_token(client, group):
    sent = _ok(client.post("/api/groups/requests", json={
        "code": group["group"]["invite_code"], "display_name": "Máy thành viên",
    }), 202)
    pending = _ok(client.get("/api/group/requests", headers=_auth(group["token"])))
    _ok(client.post(f"/api/group/requests/{pending[0]['id']}/approve", headers=_auth(group["token"])))
    return _ok(client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}))["token"]


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _snapshot():
    with db_cursor() as cur:
        cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        tables = [row["name"] for row in cur.fetchall()]
        return {
            table: [tuple(row) for row in cur.execute(f"SELECT * FROM {_quote(table)} ORDER BY rowid").fetchall()]
            for table in tables
        }


def _populate(client, group):
    token, gid = group["token"], group["group"]["id"]
    headers = _auth(token)
    people = [
        _ok(client.post("/api/members", headers=headers, json={"name": name, "is_regular": regular}), 201)["id"]
        for name, regular in (("An", True), ("Bình", True), ("Khách", False))
    ]
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (
            (today_vn() + timedelta(days=30)).isoformat(), gid,
        ))
    sessions = []
    for index in range(2):
        sid = _ok(client.post("/api/sessions", headers=headers, json={
            "title": f"Buổi {index}", "played_at": today_vn().isoformat(), "participant_ids": people,
        }), 201)["session"]["id"]
        sessions.append(sid)
        expenses = [
            {"category": "court", "title": "Sân", "split_type": "equal_split", "total_amount": 300000},
            {"category": "parking", "title": "Xe", "split_type": "parking", "parking_mode": "separate_payer", "unit_fee": 5000},
            {"category": "parking", "title": "Xe trong sân", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000},
            {"category": "drink", "title": "Nước", "split_type": "itemized", "items": [
                {"item_name": "Nước", "amount": 10000, "pricing_mode": "per_person", "participant_ids": people},
                {"item_name": "Trái cây", "amount": 60000, "pricing_mode": "split_total", "participant_ids": people},
            ]},
        ]
        for expense in expenses:
            _ok(client.post(f"/api/sessions/{sid}/expenses", headers=headers, json={
                "payer_id": people[0], "participant_ids": people, **expense,
            }), 201)
        full = _ok(client.get(f"/api/sessions/{sid}", headers=headers))
        assert full["settlements"]
        for settlement in full["settlements"]:
            _ok(client.patch(f"/api/settlements/{settlement['id']}", headers=headers, json={"is_paid": True}))
    _ok(client.post("/api/matches", headers=headers, json={
        "side_a": people[:1], "side_b": people[1:2], "set_scores": [[21, 19]], "points": 21,
    }), 201)
    _ok(client.post("/api/fund/entries", headers=headers, json={"member_id": people[0], "amount": 200000}), 201)
    _ok(client.post("/api/shuttles/batches", headers=headers, json={
        "tubes": 1, "price_per_tube": 240000, "payer_id": people[0],
    }), 201)
    _ok(client.put(f"/api/sessions/{sessions[0]}/shuttles", headers=headers, json={"count": 3}))
    sheet = _ok(client.post("/api/signups", headers=headers, json={
        "title": "Buổi tới", "date": (today_vn() + timedelta(days=1)).isoformat(), "time": "19:00", "slots": 6,
    }), 201)
    _ok(client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "An", "device_key": f"signup-device-{gid}"}), 201)
    _ok(client.post("/api/tournaments", headers=headers, json={"mode": "singles", "member_ids": people}), 201)
    _ok(client.put("/api/pairing-board", headers=headers, json={"data": {"round": 1, "present": people}, "base_version": 0}))
    _ok(client.put("/api/item-presets", headers=headers, json={"items": [{"name": "Nước", "amount": 10000}]}))
    return people, sessions


def test_only_owner_with_exact_current_name_can_delete():
    with TestClient(app) as client:
        group = _group(client, "Nhóm Cầu Lông")
        member = _member_token(client, group)
        assert client.request("DELETE", "/api/group", json={"confirm_name": "Nhóm Cầu Lông"}).status_code == 401
        assert client.request("DELETE", "/api/group", headers=_auth(member), json={"confirm_name": "Nhóm Cầu Lông"}).status_code == 403
        with db_cursor() as cur:
            cur.execute("UPDATE groups SET name = 'Nhóm Đổi Tên' WHERE id = ?", (group["group"]["id"],))
        before = _snapshot()
        for name in ("Nhóm Cầu Lông", "nhóm Đổi Tên", "Nhom Doi Ten", ""):
            bad = client.request("DELETE", "/api/group", headers=_auth(group["token"]), json={"confirm_name": name})
            assert bad.status_code == 400
            assert bad.json()["detail"] == "Gõ đúng tên nhóm để xác nhận xoá."
            assert _snapshot() == before


def test_delete_every_owned_row_and_preserve_second_group():
    with TestClient(app) as client:
        first = _group(client, "Nhóm Xoá")
        second = _group(client, "Nhóm Giữ")
        member = _member_token(client, first)
        people, sessions = _populate(client, first)
        before_second = _snapshot()
        other_people, _ = _populate(client, second)
        protected = {table: [r for r in rows if r not in before_second[table]] for table, rows in _snapshot().items()}
        gid, other_gid = first["group"]["id"], second["group"]["id"]
        with db_cursor() as cur:
            cur.execute("UPDATE groups SET referred_by = ? WHERE id = ?", (gid, other_gid))
            cur.execute("UPDATE members SET default_payer_id = ? WHERE id = ?", (people[0], other_people[0]))
            # Exercise new tables without cascades and undeclared legacy member links.
            cur.execute("CREATE TABLE delete_test_parent (id INTEGER PRIMARY KEY, group_id INTEGER REFERENCES groups(id))")
            cur.execute("CREATE TABLE delete_test_child (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES delete_test_parent(id))")
            cur.execute("CREATE TABLE delete_test_member (member_id INTEGER)")
            for group_id, person in ((gid, people[0]), (other_gid, other_people[0])):
                cur.execute("INSERT INTO delete_test_parent (group_id) VALUES (?)", (group_id,))
                parent_id = cur.lastrowid
                cur.execute("INSERT INTO delete_test_child (parent_id) VALUES (?)", (parent_id,))
                cur.execute("INSERT INTO delete_test_member VALUES (?)", (person,))
        # Soát tiền 20/12/2026 (M01): a group with money still open is not deleted — settle it.
        blocked = client.request("DELETE", "/api/group", headers=_auth(first["token"]), json={"confirm_name": "Nhóm Xoá"})
        assert blocked.status_code == 409
        for sid in sessions:
            for st in _ok(client.get(f"/api/sessions/{sid}", headers=_auth(first["token"])))["settlements"]:
                if not st["is_paid"]:
                    _ok(client.patch(f"/api/settlements/{st['id']}", headers=_auth(first["token"]), json={"is_paid": True}))
        _ok(client.post("/api/fund/entries", headers=_auth(first["token"]), json={"member_id": people[0], "kind": "withdraw", "amount": 200000}), 201)
        before = _snapshot()
        try:
            result = _ok(client.request("DELETE", "/api/group", headers=_auth(first["token"]), json={"confirm_name": "  Nhóm Xoá  "}))
            assert result == {"ok": True, "deleted": {"sessions": 2, "members": 3, "matches": 1}}
            after = _snapshot()
            with db_cursor() as cur:
                assert cur.execute("SELECT 1 FROM groups WHERE id = ?", (gid,)).fetchone() is None
                for table in after:
                    cur.execute(f"PRAGMA table_info({_quote(table)})")
                    columns = [r["name"] for r in cur.fetchall()]
                    if "group_id" in columns:
                        index = columns.index("group_id")
                        assert not any(row[index] == gid for row in after[table]), table
                    for index, column in enumerate(columns):
                        ids = sessions if column == "session_id" else people if column == "member_id" or column.endswith("_member_id") else []
                        assert not any(row[index] in ids for row in after[table]), (table, column)
                    # Every surviving row is unchanged except cleared references.
                    expected = []
                    for row in before[table]:
                        values = list(row)
                        if table == "groups" and values[columns.index("id")] == other_gid:
                            values[columns.index("referred_by")] = None
                        if table == "members" and values[columns.index("id")] == other_people[0]:
                            values[columns.index("default_payer_id")] = None
                        expected.append(tuple(values))
                    if table != "monetization_events":
                        assert all(row in expected for row in after[table]), table
                    if table in protected:
                        for row in protected[table]:
                            values = list(row)
                            if table == "members" and values[columns.index("id")] == other_people[0]:
                                values[columns.index("default_payer_id")] = None
                            assert tuple(values) in after[table], table
                    if "group_id" in columns:
                        index = columns.index("group_id")
                        assert [r for r in after[table] if r[index] == other_gid] == [r for r in expected if r[index] == other_gid], table
                cur.execute("SELECT referred_by FROM groups WHERE id = ?", (other_gid,))
                assert cur.fetchone()["referred_by"] is None
                cur.execute("SELECT * FROM monetization_events WHERE event_type = 'group_delete' ORDER BY id DESC LIMIT 1")
                assert cur.fetchone()["group_id"] is None
                assert not cur.execute("PRAGMA foreign_key_check").fetchall()
            for token in (first["token"], member):
                assert client.get("/api/group", headers=_auth(token)).status_code == 401
            assert client.get("/api/group", headers=_auth(second["token"])).status_code == 200
            assert len(after["delete_test_parent"]) == len(after["delete_test_child"]) == len(after["delete_test_member"]) == 1
        finally:
            with db_cursor() as cur:
                for table in ("delete_test_child", "delete_test_parent", "delete_test_member"):
                    cur.execute(f"DROP TABLE {_quote(table)}")


def test_delete_rolls_back_when_event_recording_fails(monkeypatch):
    with TestClient(app, raise_server_exceptions=False) as client:
        group = _group(client, "Nhóm Giao Dịch")
        _ok(client.post("/api/members", headers=_auth(group["token"]), json={"name": "An"}), 201)
        before = _snapshot()

        def fail(*args, **kwargs):
            raise RuntimeError("Event failure")

        monkeypatch.setattr(routes_groups, "record_monetization_event", fail)
        response = client.request("DELETE", "/api/group", headers=_auth(group["token"]), json={"confirm_name": "Nhóm Giao Dịch"})
        assert response.status_code == 500
        assert _snapshot() == before
        assert client.get("/api/group", headers=_auth(group["token"])).status_code == 200
