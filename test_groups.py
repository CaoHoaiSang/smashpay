import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-groups-")

from fastapi.testclient import TestClient

from api.deps import reset_limiters
from api.ledger import _prune_all_orphaned_expense_participants
from database import DATA_DIR, db_cursor, init_db
from main import app


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _wipe_db():
    """pytest shares one DATA_DIR across modules; the legacy-claim test needs an empty book."""
    with db_cursor() as cur:
        cur.execute("PRAGMA foreign_keys = OFF")
        cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        for (table,) in [tuple(row) for row in cur.fetchall()]:
            cur.execute(f'DELETE FROM "{table}"')


def test_groups_isolate_ledgers_and_backup():
    init_db()
    _wipe_db()
    with db_cursor() as cur:
        cur.execute("INSERT INTO members (name) VALUES ('Sổ cũ')")
        cur.execute(
            "INSERT INTO sessions (title, played_at) VALUES ('Buổi cũ', '2026-01-01')"
        )
    init_db()

    with TestClient(app) as client:
        status = client.get("/api/groups/status")
        assert status.status_code == 200
        assert status.json() == {"legacy_unclaimed": True}

        blocked = client.post("/api/groups", json={"name": "Chưa được"})
        assert blocked.status_code == 409

        claim = client.post("/api/groups/claim-legacy")
        assert claim.status_code == 200
        legacy = claim.json()
        token_a = legacy["token"]
        assert legacy["group"]["role"] == "owner"
        assert legacy["group"]["name"] == "Nhóm của tôi"
        assert client.post("/api/groups/claim-legacy").status_code == 409

        members = client.get("/api/members?include_inactive=true", headers=_auth(token_a))
        assert members.status_code == 200
        old_member = next(m for m in members.json() if m["name"] == "Sổ cũ")
        sessions = client.get("/api/sessions", headers=_auth(token_a)).json()
        old_session = next(s for s in sessions if s["title"] == "Buổi cũ")
        marked = client.put(
            f"/api/sessions/{old_session['id']}/template",
            headers=_auth(token_a),
            json={"is_template": True},
        )
        assert marked.status_code == 200

        created = client.post("/api/groups", json={"name": "Nhóm B"})
        assert created.status_code == 201
        group_b = created.json()
        token_b = group_b["token"]
        assert client.get("/api/sessions", headers=_auth(token_b)).json() == []
        assert client.get("/api/members", headers=_auth(token_b)).json() == []
        assert client.get(f"/api/sessions/{old_session['id']}", headers=_auth(token_b)).status_code == 404

        member_b = client.post("/api/members", headers=_auth(token_b), json={"name": "Bình"}).json()
        session_b = client.post(
            "/api/sessions",
            headers=_auth(token_b),
            json={
                "title": "Buổi B",
                "played_at": "2026-11-20",
                "participant_ids": [member_b["id"]],
            },
        )
        assert session_b.status_code == 201
        session_b_id = session_b.json()["session"]["id"]
        assert (
            client.put(
                f"/api/sessions/{session_b_id}/template",
                headers=_auth(token_b),
                json={"is_template": True},
            ).status_code
            == 200
        )
        still_a = client.get(f"/api/sessions/{old_session['id']}", headers=_auth(token_a)).json()
        still_b = client.get(f"/api/sessions/{session_b_id}", headers=_auth(token_b)).json()
        assert still_a["session"]["is_template"] == 1
        assert still_b["session"]["is_template"] == 1

        foreign_expense = client.post(
            f"/api/sessions/{session_b_id}/expenses",
            headers=_auth(token_a),
            json={
                "category": "court",
                "title": "Sân",
                "split_type": "equal_split",
                "total_amount": 1000,
                "payer_id": old_member["id"],
                "participant_ids": [old_member["id"]],
            },
        )
        assert foreign_expense.status_code == 404

        own_session = client.post(
            "/api/sessions",
            headers=_auth(token_a),
            json={
                "title": "Buổi A",
                "played_at": "2026-11-20",
                "participant_ids": [old_member["id"]],
            },
        ).json()
        mixed = client.post(
            f"/api/sessions/{own_session['session']['id']}/expenses",
            headers=_auth(token_a),
            json={
                "category": "court",
                "title": "Sân",
                "split_type": "equal_split",
                "total_amount": 1000,
                "payer_id": member_b["id"],
                "participant_ids": [old_member["id"]],
            },
        )
        assert mixed.status_code == 400

        invite = legacy["group"]["invite_code"]
        direct = client.post("/api/groups/join", json={"code": f" {invite.lower()} "})
        assert direct.status_code == 400
        pending = client.post(
            "/api/groups/requests",
            json={"code": f" {invite.lower()} ", "display_name": "Máy Minh"},
        )
        assert pending.status_code == 202
        claim = pending.json()["claim_code"]
        assert client.get("/api/groups/requests/status", params={"claim": claim}).json()["status"] == "pending"
        waiting = client.get("/api/group/requests", headers=_auth(token_a)).json()
        assert waiting[0]["display_name"] == "Máy Minh"
        assert client.post(
            f"/api/group/requests/{waiting[0]['id']}/approve",
            headers=_auth(token_b),
        ).status_code == 404
        assert client.post(
            f"/api/group/requests/{waiting[0]['id']}/approve",
            headers=_auth(token_a),
        ).status_code == 200
        approved = client.get("/api/groups/requests/status", params={"claim": claim}).json()
        assert approved["status"] == "approved"
        member_token = approved["token"]
        assert "owner_code" not in client.get("/api/group", headers=_auth(member_token)).json()
        assert client.delete(f"/api/members/{old_member['id']}", headers=_auth(member_token)).status_code == 403
        assert (
            client.put(
                f"/api/sessions/{old_session['id']}/template",
                headers=_auth(member_token),
                json={"is_template": False},
            ).status_code
            == 403
        )
        seen = client.get("/api/members", headers=_auth(member_token)).json()
        assert [m["name"] for m in seen] == ["Sổ cũ"]
        assert client.get("/api/members", headers=_auth(token_b)).json()[0]["name"] == "Bình"

        owner_again = client.post("/api/groups/join", json={"code": legacy["group"]["owner_code"]})
        assert owner_again.status_code == 200
        assert owner_again.json()["group"]["role"] == "owner"
        assert owner_again.json()["group"]["owner_code"] == legacy["group"]["owner_code"]

        fresh = client.get(f"/api/sessions/{old_session['id']}", headers=_auth(token_a)).json()
        stamp = fresh["session"]["updated_at"]
        renamed = client.put(
            f"/api/sessions/{old_session['id']}",
            headers=_auth(token_a),
            json={"title": "Buổi cũ đã sửa", "base_updated_at": stamp},
        )
        assert renamed.status_code == 200
        stale = client.put(
            f"/api/sessions/{old_session['id']}",
            headers=_auth(token_a),
            json={"title": "Ghi đè", "base_updated_at": stamp},
        )
        assert stale.status_code == 409

        backup = client.get("/api/group/backup", headers=_auth(token_a))
        assert backup.status_code == 200
        assert backup.content.startswith(b"SQLite format 3")
        assert client.get("/api/group/backup", headers=_auth(member_token)).status_code == 403

        rotated = client.post("/api/group/invite/rotate", headers=_auth(token_a))
        assert rotated.status_code == 200
        assert rotated.json()["invite_code"] != invite
        assert client.post(
            "/api/groups/requests",
            json={"code": invite, "display_name": "Link cũ"},
        ).status_code == 404

        assert client.get("/api/members").status_code == 401
        assert client.post("/api/groups/join", json={"code": "KHONGTONTAI"}).status_code == 404
        assert client.post("/api/voice/transcribe", content=b"\x00" * 100).status_code == 401
        assert (
            client.post(
                "/api/voice/transcribe",
                headers=_auth(token_a),
                content=b"\x00" * 100,
            ).status_code
            == 403  # recordings go through the server only while voice_server is on
        )

    backups = list((DATA_DIR / "backups").glob("badminton-*.db"))
    assert backups, "daily sqlite backup was not written"


def test_removing_session_participant_prunes_expense_splits_and_template_clone():
    init_db()
    with TestClient(app) as client:
        group = client.post("/api/groups", json={"name": "Nhóm Bánh Ngọt"}).json()
        token = group["token"]
        members = [
            client.post("/api/members", headers=_auth(token), json={"name": name}).json()
            for name in ("An", "Binh", "Chi", "Dung", "Em", "Khach")
        ]
        mids = [m["id"] for m in members]
        five_ids = mids[:5]
        sixth_id = mids[5]

        sess = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": "Buổi 1", "played_at": "2026-11-24", "participant_ids": mids},
        ).json()
        sid = sess["session"]["id"]

        created = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={
                "category": "snack",
                "title": "Bánh / Ăn nhẹ",
                "split_type": "itemized",
                "payer_id": mids[0],
                "items": [{"item_name": "Bánh loại 1", "amount": 30000, "pricing_mode": "per_person", "participant_ids": mids}],
                "base_updated_at": sess["session"]["updated_at"],
            },
        )
        assert created.status_code == 201
        assert created.json()["expenses"][0]["computed_total"] == 180000

        # Remove 6th person via Sửa buổi: splits must prune immediately and stay pruned if re-added.
        removed = client.put(
            f"/api/sessions/{sid}",
            headers=_auth(token),
            json={"participant_ids": five_ids, "base_updated_at": created.json()["session"]["updated_at"]},
        )
        assert removed.status_code == 200
        snack_after_remove = removed.json()["expenses"][0]
        assert snack_after_remove["computed_total"] == 150000
        assert snack_after_remove["items"][0]["participant_ids"] == sorted(five_ids)

        readded = client.put(
            f"/api/sessions/{sid}",
            headers=_auth(token),
            json={"participant_ids": mids, "base_updated_at": removed.json()["session"]["updated_at"]},
        )
        assert readded.status_code == 200
        assert readded.json()["expenses"][0]["items"][0]["participant_ids"] == sorted(five_ids)

        # Simulate pre-existing orphaned DB row for a non-session member; read, clone, and startup heal must drop it.
        without_sixth = client.put(
            f"/api/sessions/{sid}",
            headers=_auth(token),
            json={"participant_ids": five_ids, "base_updated_at": readded.json()["session"]["updated_at"]},
        )
        assert without_sixth.status_code == 200
        item_id = without_sixth.json()["expenses"][0]["items"][0]["id"]
        with db_cursor() as cur:
            cur.execute("INSERT INTO expense_item_participants (item_id, member_id) VALUES (?, ?)", (item_id, sixth_id))

        fetched = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert fetched["expenses"][0]["items"][0]["participant_ids"] == sorted(five_ids)

        cloned = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={
                "title": "Buổi 2",
                "played_at": "2026-12-01",
                "participant_ids": mids,
                "template_session_id": sid,
            },
        )
        assert cloned.status_code == 201
        assert cloned.json()["expenses"][0]["computed_total"] == 150000
        assert cloned.json()["expenses"][0]["items"][0]["participant_ids"] == sorted(five_ids)

        with db_cursor() as cur:
            _prune_all_orphaned_expense_participants(cur)
            cur.execute("SELECT member_id FROM expense_item_participants WHERE item_id = ? ORDER BY member_id", (item_id,))
            assert [r["member_id"] for r in cur.fetchall()] == sorted(five_ids)

        # Adding an expense directly ignores any group member who is not in this session.
        non_session_exp = client.post(
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={
                "category": "parking",
                "title": "Gửi xe",
                "split_type": "parking",
                "payer_id": mids[0],
                "parking_mode": "separate_payer",
                "unit_fee": 5000,
                "participant_ids": mids,
                "base_updated_at": fetched["session"]["updated_at"],
            },
        )
        assert non_session_exp.status_code == 201
        parking = next(e for e in non_session_exp.json()["expenses"] if e["category"] == "parking")
        assert parking["computed_total"] == 25000
        assert parking["participant_ids"] == sorted(five_ids)


def test_group_endpoints_throttle_abuse_per_ip():
    init_db()
    reset_limiters()
    try:
        with TestClient(app) as client:
            real = client.post("/api/groups", json={"name": "Nhóm thật"}).json()["group"]

            guesser = {"X-Forwarded-For": "192.0.2.50"}
            for i in range(30):
                miss = client.get("/api/groups/lookup", params={"code": f"ZZZZ{i:02d}"}, headers=guesser)
                assert miss.status_code == 404
            # Locked out after 30 misses, even for a correct code, on lookup and join alike.
            assert client.get("/api/groups/lookup", params={"code": real["invite_code"]}, headers=guesser).status_code == 429
            assert client.post("/api/groups/join", headers=guesser, json={"code": real["owner_code"]}).status_code == 429
            # Other devices are unaffected.
            assert client.get("/api/groups/lookup", params={"code": real["invite_code"]}).status_code == 200

            creator = {"X-Forwarded-For": "192.0.2.60"}
            for i in range(20):
                assert client.post("/api/groups", headers=creator, json={"name": f"Nhóm {i}"}).status_code == 201
            assert client.post("/api/groups", headers=creator, json={"name": "Nhóm thừa"}).status_code == 429

            requester = {"X-Forwarded-For": "192.0.2.70"}
            for i in range(20):
                sent = client.post(
                    "/api/groups/requests",
                    headers=requester,
                    json={"code": real["invite_code"], "display_name": f"Máy {i}"},
                )
                assert sent.status_code == 202
            spam = client.post(
                "/api/groups/requests",
                headers=requester,
                json={"code": real["invite_code"], "display_name": "Máy spam"},
            )
            assert spam.status_code == 429
    finally:
        reset_limiters()


def test_spa_shell_is_revalidated_but_api_404s():
    with TestClient(app) as client:
        shell = client.get("/")
        assert shell.status_code == 200
        assert shell.headers["cache-control"] == "no-cache"
        assert "app.js?v=" in shell.text
        deep = client.get("/some/deep/link")
        assert deep.status_code == 200 and deep.headers["cache-control"] == "no-cache"
        assert client.get("/api/does-not-exist").status_code == 404
        assert client.get("/static/admin.js").status_code == 200


def test_pro_plan_columns_migrate_old_groups_table_idempotently():
    import sqlite3

    from database import _ensure_group_plan_columns

    # A groups table as it was before PRO existed, with a live group in it.
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            invite_code TEXT NOT NULL UNIQUE,
            owner_code TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
        """
    )
    cur.execute("INSERT INTO groups (name, invite_code, owner_code) VALUES ('Nhóm cũ', 'ABC234', 'OWNERCODE2')")
    _ensure_group_plan_columns(cur)
    _ensure_group_plan_columns(cur)  # second startup must not fail
    columns = {row["name"] for row in cur.execute("PRAGMA table_info(groups)")}
    assert {"plan", "pro_until"} <= columns
    old = cur.execute("SELECT plan, pro_until FROM groups WHERE invite_code = 'ABC234'").fetchone()
    assert old["plan"] == "free" and old["pro_until"] is None
    conn.close()

    # The real startup path runs twice cleanly and leaves every existing group on the free plan.
    init_db()
    init_db()
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM groups WHERE plan IS NULL OR plan NOT IN ('free', 'pro')")
        assert cur.fetchone()["n"] == 0
        cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'pro_requests'")
        assert cur.fetchone() is not None

    with TestClient(app) as client:
        created = client.post("/api/groups", json={"name": "Nhóm mới"}).json()
        assert created["group"]["is_pro"] is False
        assert created["group"]["pro_until"] == ""
        me = client.get("/api/group", headers=_auth(created["token"])).json()
        assert me["is_pro"] is False and me["pro_until"] == ""
