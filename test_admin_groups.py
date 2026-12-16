"""Admin directory/overview: aggregate only, isolated groups, no credentials or people."""
import json
import os
import tempfile
from datetime import timedelta
from uuid import uuid4

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-admin-directory-")

import pytest
from fastapi.testclient import TestClient
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

# Synthetic test credential, never a configured/deployed credential.
ADMIN = {"X-Admin-Key": "admin-directory-test-only-2026"}


@pytest.fixture
def directory(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])
    reset_limiters()
    init_db()
    today = today_vn()
    prefix = "Dir" + uuid4().hex[:12]
    made = []
    with db_cursor() as cur:
        for name, age, state, until in [
            ("Cầu tối", 2, "pro", 30), ("cầu tối", 2, "free", None),
            ("Đánh đôi", 45, "pro", 5), ("Ngủ lâu", 60, "free", None),
            ("Hết hạn", 10, "pro", -2), ("Mới tuần trước", 7, "free", None),
        ]:
            secret = uuid4().hex
            created = (today - timedelta(days=age)).isoformat() + " 10:00:00"
            end = (today + timedelta(days=until)).isoformat() if until is not None else None
            cur.execute("""INSERT INTO groups(name, invite_code, owner_code, ref_code, created_at, plan, pro_until, pro_trial_until)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (prefix + " " + name, "I" + secret, "O" + secret, "R" + secret, created, state, end,
                         end if name == "Đánh đôi" else None))
            gid = cur.lastrowid
            made.append(gid)
            cur.execute("INSERT INTO members(name, account_no, group_id, is_active) VALUES (?, ?, ?, 1)",
                        ("PRIVATE-PERSON-" + secret, "BANK-" + secret, gid))
            cur.execute("INSERT INTO members(name, group_id, is_active) VALUES ('hidden', ?, 0)", (gid,))
            for n in range(1 if name != "Cầu tối" else 3):
                cur.execute("INSERT INTO access_tokens(token, group_id, role) VALUES (?, ?, 'owner')", (uuid4().hex, gid))
            if name in ("Cầu tối", "Đánh đôi", "Mới tuần trước"):
                day = today - timedelta(days=0 if name == "Cầu tối" else 8)
                cur.execute("INSERT INTO sessions(title, played_at, group_id) VALUES ('session', ?, ?)", (day.isoformat(), gid))
        cur.execute("UPDATE groups SET referred_by = ? WHERE id = ?", (made[2], made[0]))
        cur.execute("INSERT INTO accounts(name) VALUES ('PRIVATE ACCOUNT')")
        account = cur.lastrowid
        cur.execute("INSERT INTO account_links(account_id, group_id) VALUES (?, ?)", (account, made[0]))
        cur.execute("SELECT invite_code FROM groups WHERE id = ?", (made[0],))
        note = "PRO " + cur.fetchone()["invite_code"]
        cur.execute("""INSERT INTO pro_requests(group_id, plan_id, plan_label, price, days, status, transfer_note, updated_at)
                       VALUES (?, 'month', 'Gói 1 tháng', 29000, 30, 'done', ?, ?)""", (made[0], note, today.isoformat() + " 09:00:00"))
        cur.execute("INSERT INTO pro_requests(group_id, plan_id, price, status) VALUES (?, 'month', 123, 'new')", (made[1],))
    with TestClient(app) as client:
        yield client, prefix, made
    reset_limiters()


def get(client, path, **params):
    res = client.get(path, headers=ADMIN, params=params)
    assert res.status_code == 200, res.text
    return res.json()


def test_directory_auth_and_session_header(directory):
    client, _, ids = directory
    for path in ("/api/admin/groups", f"/api/admin/groups/{ids[0]}", "/api/admin/overview"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"X-Admin-Key": "invalid"}).status_code in (401, 403)
    assert client.post("/api/admin/session", json={"key": ADMIN["X-Admin-Key"], "remember": False}).status_code == 200
    assert client.get("/api/admin/groups").status_code == 403
    assert client.get("/api/admin/groups", headers={"X-SmashPay-Admin": "1"}).status_code == 200


def test_search_duplicates_counts_and_privacy(directory):
    client, prefix, ids = directory
    for query in (str(ids[0]), f"#{ids[0]}"):
        assert [g["id"] for g in get(client, "/api/admin/groups", q=query)["items"]] == [ids[0]]
    found = get(client, "/api/admin/groups", q=prefix + " cau toi")
    assert {g["id"] for g in found["items"]} == set(ids[:2])
    assert all(g["dup_name"] == 1 and g["members"] == 1 for g in found["items"])
    g = get(client, f"/api/admin/groups/{ids[0]}")
    assert g["logins"] == 1 and g["devices"] == 3 and g["sessions"] == 1
    assert g["referred_by"]["id"] == ids[2]
    assert len(g["pro_history"]) == 1 and g["pro_history"][0]["price"] == 29000
    assert get(client, f"/api/admin/groups/{ids[2]}")["referrals"] == 1
    serialized = json.dumps([found, g, get(client, "/api/admin/overview")], ensure_ascii=False)
    with db_cursor() as cur:
        cur.execute("SELECT invite_code, owner_code, ref_code FROM groups WHERE id = ?", (ids[0],))
        private = list(cur.fetchone())
        cur.execute("SELECT name, account_no FROM members WHERE group_id = ? AND is_active = 1", (ids[0],))
        private += list(cur.fetchone())
    assert all(secret not in serialized for secret in private)
    for key in ("invite_code", "owner_code", "ref_code", "account_no", "device_key", "token", "email", "contact"):
        assert f'"{key}"' not in serialized
    assert client.get("/api/admin/groups/2147483647", headers=ADMIN).status_code == 404
    # The literal /find route still reaches the existing exact-name lookup, not {id}.
    assert client.get("/api/admin/groups/find", headers=ADMIN, params={"name": prefix + " Cầu tối"}).status_code == 200


def test_search_by_transfer_note_finds_the_group_without_showing_the_code(directory):
    # The owner sees "PRO <invite code>" in the bank app and pastes it into the search box.
    client, _, ids = directory
    with db_cursor() as cur:
        cur.execute("SELECT invite_code FROM groups WHERE id = ?", (ids[3],))
        code = cur.fetchone()["invite_code"]
    for query in (f"PRO {code}", code.lower(), f"pro {code} chuyen khoan"):
        found = get(client, "/api/admin/groups", q=query)
        assert [g["id"] for g in found["items"]] == [ids[3]]
        assert code not in json.dumps(found)
    with db_cursor() as cur:
        cur.execute("SELECT transfer_note FROM pro_requests WHERE group_id = ?", (ids[0],))
        note = cur.fetchone()["transfer_note"]
        cur.execute("UPDATE groups SET invite_code = ? WHERE id = ?", ("NEW" + uuid4().hex, ids[0]))
    # The code changed after the request: the note on the request still finds the group.
    assert ids[0] in [g["id"] for g in get(client, "/api/admin/groups", q=note)["items"]]


def test_admin_taps_show_in_the_group_history(directory):
    client, _, ids = directory
    for days in (30, 0):
        res = client.post("/api/admin/pro/activate", headers=ADMIN, json={"group_id": ids[3], "days": days})
        assert res.status_code == 200, res.text
    events = get(client, f"/api/admin/groups/{ids[3]}")["pro_events"]
    assert [(e["kind"], e["value"]) for e in events] == [("pro_admin", "off"), ("pro_admin", "+30")]
    assert get(client, f"/api/admin/groups/{ids[4]}")["pro_events"] == []


def test_filters_sort_and_pagination(directory):
    client, prefix, ids = directory
    expected = {"pro": [ids[0]], "trial": [ids[2]], "new": ids[:2], "sleeping": [ids[3]]}
    for f, wanted in expected.items():
        data = get(client, "/api/admin/groups", q=prefix, filter=f)
        assert {g["id"] for g in data["items"]} == set(wanted)
        assert data["total"] == len(wanted)
        assert data["counts"][f] >= len(wanted)
    active = get(client, "/api/admin/groups", q=prefix)["items"]
    assert active[0]["id"] == ids[0]
    assert active[-1]["last_played"] is None
    for sort, key in (("members", "members"), ("sessions", "sessions"), ("created", "created_at")):
        rows = get(client, "/api/admin/groups", q=prefix, sort=sort)["items"]
        assert [r[key] for r in rows] == sorted([r[key] for r in rows], reverse=True)
    rows = get(client, "/api/admin/groups", q=prefix, sort="name")["items"]
    from api.routes_admin_groups import _fold
    assert [_fold(r["name"]) for r in rows] == sorted(_fold(r["name"]) for r in rows)
    page = get(client, "/api/admin/groups", q=prefix, sort="name", offset=2, limit=2)
    assert page["items"] == rows[2:4] and page["total"] == 6
    assert get(client, "/api/admin/groups", q=prefix, offset=100)["items"] == []
    for params in ({"filter": "bad"}, {"sort": "bad"}, {"limit": 0}, {"offset": -1}):
        assert client.get("/api/admin/groups", headers=ADMIN, params=params).status_code == 422


def test_overview_month_windows_and_sources(directory):
    client, _, ids = directory
    before = get(client, "/api/admin/overview")
    today = today_vn()
    with db_cursor() as cur:
        for event, target, when in [("affiliate_click", "shuttle", today), ("advisor_click", "racket", today),
                                     ("affiliate_click", "shuttle", today), ("sponsor_click", "banner", today),
                                     ("advisor_click", "racket", today.replace(day=1) - timedelta(days=1))]:
            cur.execute("INSERT INTO monetization_events(event_type, target_id, group_id, created_at) VALUES (?, ?, ?, ?)",
                        (event, target, ids[0], when.isoformat() + " 10:00:00"))
    after = get(client, "/api/admin/overview")
    assert after["affiliate_clicks_month"] == before["affiliate_clicks_month"] + 3
    assert after["pro_received_month"] >= 29000
    assert after["active_groups_7d"] >= 1 and after["active_groups_previous_7d"] >= 2
    assert len(after["affiliate_sources"]) <= 2
    # This month's payment total uses completion time, not original order creation.
    with db_cursor() as cur:
        cur.execute("UPDATE pro_requests SET created_at = '2001-01-01' WHERE group_id = ?", (ids[0],))
    assert get(client, "/api/admin/overview")["pro_received_month"] == after["pro_received_month"]


def test_history_is_bounded_and_stays_in_its_group(directory):
    client, _, ids = directory
    with db_cursor() as cur:
        for n in range(25):
            cur.execute("INSERT INTO pro_requests(group_id, plan_id, days, price) VALUES (?, ?, 14, ?)",
                        (ids[0], f"gift-{n}", n))
        cur.execute("INSERT INTO pro_requests(group_id, plan_id, days, price) VALUES (?, 'tour:123', 30, 999)", (ids[0],))
    history = get(client, f"/api/admin/groups/{ids[0]}")["pro_history"]
    assert len(history) == 20
    assert [r["price"] for r in history] == [999] + list(range(24, 5, -1))
    other = get(client, f"/api/admin/groups/{ids[1]}")
    assert len(other["pro_history"]) == 1 and other["pro_history"][0]["price"] == 123
    assert other["devices"] == 1 and other["logins"] == 0


def test_active_count_does_not_disappear_when_a_future_session_exists(directory):
    client, prefix, ids = directory
    before = get(client, "/api/admin/groups", q=prefix)
    with db_cursor() as cur:
        cur.execute("INSERT INTO sessions(title, played_at, group_id) VALUES ('Future', ?, ?)",
                    ((today_vn() + timedelta(days=10)).isoformat(), ids[0]))
    after = get(client, "/api/admin/groups", q=prefix)
    assert after["active_7d"] == before["active_7d"]


def test_legacy_database_without_account_links():
    import sqlite3
    from api.routes_admin_groups import _directory
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE groups(id INTEGER, name TEXT, created_at TEXT, plan TEXT, pro_until TEXT, pro_trial_until TEXT);
        CREATE TABLE sessions(group_id INTEGER, played_at TEXT);
        CREATE TABLE members(group_id INTEGER, is_active INTEGER);
        CREATE TABLE access_tokens(group_id INTEGER);
        INSERT INTO groups VALUES(1, 'Legacy', '2020-01-01', 'free', NULL, NULL);
    """)
    try:
        assert _directory(conn.cursor())[0]["logins"] == 0
    finally:
        conn.close()
