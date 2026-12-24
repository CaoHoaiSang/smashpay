"""Groups: create/join, join requests, devices, invite codes and backups."""

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from api import accounts, consents
from api.name_claims import person
from api.referral_gifts import maybe_grant
from api.deps import (
    _client_ip,
    _code_failures,
    _group_create_limiter,
    _join_request_limiter,
    heal_leader,
    login_account_id,
    login_required_error,
    require_access,
    require_admin,
    require_admin_write,
    require_leader,
    require_owner,
)
import api.cost_lock as cost_lock
from api.money_log import actor_of, add_log, now_vn_text
from api.routes_features import feature_flags
from api.schemas import DeviceRoleIn, MemberCostsIn, GroupCreate, GroupDeleteIn, GroupJoin, GroupRequestIn, LeaderTransferIn
from database import DB_PATH, db_cursor, make_code
from monetization import feature_on, group_pro_status, record_monetization_event
from referrals import referral_summary, resolve_referrer

router = APIRouter()


def _mark_group_rows(cur, group_id: int):
    """Fill temp.group_delete_rows with every row this group owns: the group row, rows that
    carry its group_id, and rows hanging off those by foreign key or by column name."""
    def quoted(name):
        return '"' + name.replace('"', '""') + '"'

    cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
    tables = [row["name"] for row in cur.fetchall()]
    columns, links = {}, {}
    for table in tables:
        cur.execute(f"PRAGMA table_info({quoted(table)})")
        columns[table] = {row["name"]: dict(row) for row in cur.fetchall()}
        cur.execute(f"PRAGMA foreign_key_list({quoted(table)})")
        links[table] = [dict(row) for row in cur.fetchall()]
    relations = {table: [] for table in tables}
    for table in tables:
        grouped = {}
        for fk in links[table]:
            parent = fk["table"]
            if parent not in columns:
                continue
            target = fk["to"]
            if target is None:
                target = next(c for c, info in columns[parent].items() if info["pk"] == fk["seq"] + 1)
            grouped.setdefault(fk["id"], (parent, []))[1].append((fk["from"], target))
        relations[table].extend(grouped.values())
        declared = {fk["from"] for fk in links[table]}
        for column in columns[table]:
            parent = None
            if column == "session_id":
                parent = "sessions"
            elif column == "member_id" or column.endswith("_member_id"):
                parent = "members"
            elif column == "group_id" or column.endswith("_group_id") or (table == "groups" and column == "referred_by"):
                parent = "groups"
            if parent and column not in declared:
                relations[table].append((parent, [(column, "id")]))

    cur.execute("DROP TABLE IF EXISTS temp.group_delete_rows")
    cur.execute("CREATE TEMP TABLE group_delete_rows (tbl TEXT, rid INTEGER, PRIMARY KEY (tbl, rid))")
    cur.execute("INSERT INTO group_delete_rows SELECT 'groups', rowid FROM groups WHERE id = ?", (group_id,))
    for table in tables:
        if "group_id" in columns[table]:
            cur.execute(
                f"INSERT OR IGNORE INTO group_delete_rows SELECT ?, rowid FROM {quoted(table)} WHERE group_id = ?",
                (table, group_id),
            )

    def related(parent, pairs):
        join = " AND ".join(f"c.{quoted(child)} = p.{quoted(target)}" for child, target in pairs)
        return (
            f"EXISTS (SELECT 1 FROM {quoted(parent)} p JOIN group_delete_rows d "
            f"ON d.tbl = ? AND d.rid = p.rowid WHERE {join})"
        )

    changed = True
    while changed:
        changed = False
        for table in tables:
            scope, args = "1", []
            if table == "groups":
                scope, args = "c.id = ?", [group_id]
            elif "group_id" in columns[table]:
                scope, args = "(c.group_id IS NULL OR c.group_id = ?)", [group_id]
            for parent, pairs in relations[table]:
                cur.execute(
                    f"INSERT OR IGNORE INTO group_delete_rows SELECT ?, c.rowid FROM {quoted(table)} c "
                    f"WHERE {scope} AND {related(parent, pairs)}",
                    [table, *args, parent],
                )
                changed = changed or cur.rowcount > 0
    return tables, relations, quoted, related


def _delete_group_rows(cur, group_id: int) -> None:
    """Discover owned rows before deleting children ahead of their parents."""
    tables, relations, quoted, related = _mark_group_rows(cur, group_id)

    # Keep surviving groups and clear their references to deleted rows.
    for table in tables:
        for parent, pairs in relations[table]:
            assignments = ", ".join(f"{quoted(child)} = NULL" for child, _ in pairs)
            cur.execute(
                f"UPDATE {quoted(table)} AS c SET {assignments} "
                "WHERE c.rowid NOT IN (SELECT rid FROM group_delete_rows WHERE tbl = ?) "
                f"AND {related(parent, pairs)}",
                (table, parent),
            )

    visited = set()

    def delete(table):
        if table in visited:
            return
        visited.add(table)
        for child in tables:
            if child != table and any(parent == table for parent, _ in relations[child]):
                delete(child)
        cur.execute(
            f"DELETE FROM {quoted(table)} WHERE rowid IN (SELECT rid FROM group_delete_rows WHERE tbl = ?)",
            (table,),
        )

    delete("groups")
    for table in tables:
        delete(table)


def _vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def money_left(cur, group_id: int) -> list:
    """What still ties money to this group (soát tiền 20/12/2026, M01): transfers nobody has
    paid, "Mình đã chuyển" reports waiting, money people hold in the fund, deposits and
    open-tournament fees taken for a list that is not over. Each item is one plain sentence."""
    left = []
    cur.execute(
        """
        SELECT COUNT(*) AS n, COALESCE(SUM(st.amount), 0) AS total
        FROM settlements st JOIN sessions s ON s.id = st.session_id
        WHERE s.group_id = ? AND COALESCE(s.is_template, 0) = 0 AND st.is_paid = 0
        """,
        (group_id,),
    )
    row = cur.fetchone()
    if int(row["n"] or 0):
        left.append(f"{row['n']} lượt chuyển chưa trả ({_vnd(row['total'])})")
    cur.execute("SELECT COUNT(*) AS n FROM settlement_claims WHERE group_id = ? AND status = 'pending'", (group_id,))
    n = int(cur.fetchone()["n"] or 0)
    if n:
        left.append(f"{n} lượt báo “Mình đã chuyển” chưa ai xác nhận")
    cur.execute(
        "SELECT member_id, SUM(amount) AS balance FROM fund_entries WHERE group_id = ? AND member_id IS NOT NULL GROUP BY member_id HAVING SUM(amount) != 0",
        (group_id,),
    )
    balances = [int(r["balance"]) for r in cur.fetchall()]
    if balances:
        held = sum(b for b in balances if b > 0)
        owed = -sum(b for b in balances if b < 0)
        parts = []
        if held:
            parts.append(f"còn giữ {_vnd(held)} của {sum(1 for b in balances if b > 0)} người")
        if owed:
            parts.append(f"{sum(1 for b in balances if b < 0)} người còn thiếu quỹ {_vnd(owed)}")
        left.append("quỹ " + ", ".join(parts))
    cur.execute(
        """
        SELECT COUNT(*) AS n, COALESCE(SUM(e.paid_amount), 0) AS total
        FROM signup_entries e JOIN signups s ON s.id = e.signup_id
        WHERE s.group_id = ? AND s.session_id IS NULL AND COALESCE(e.paid_amount, 0) > 0
        """,
        (group_id,),
    )
    row = cur.fetchone()
    if int(row["n"] or 0):
        left.append(f"{row['n']} người đã cọc {_vnd(row['total'])} cho lịch chưa thành buổi")
    cur.execute(
        """
        SELECT COUNT(*) AS n, COALESCE(SUM(e.paid_amount), 0) AS total
        FROM open_tour_entries e JOIN open_tours t ON t.id = e.tour_id
        WHERE t.group_id = ? AND t.status != 'finished' AND COALESCE(e.paid_amount, 0) > 0
        """,
        (group_id,),
    )
    row = cur.fetchone()
    if int(row["n"] or 0):
        left.append(f"{row['n']} đăng ký giải đã đóng lệ phí {_vnd(row['total'])}, giải chưa kết thúc")
    return left


@router.delete("/api/group")
def delete_group(payload: GroupDeleteIn, access: Dict[str, Any] = Depends(require_leader)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("BEGIN IMMEDIATE")
        cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
        group = cur.fetchone()
        if not group:
            raise HTTPException(status_code=401, detail="Nhóm không còn tồn tại.")
        if payload.confirm_name.strip() != group["name"].strip():
            raise HTTPException(status_code=400, detail="Gõ đúng tên nhóm để xác nhận xoá.")
        # M01: a group where money is still open cannot vanish with its book — everyone would
        # lose what they are owed and the proof of it. Even a group only its Trưởng nhóm has on
        # a phone: the others pay through the pay link and read the Sổ quỹ link without being
        # in the group. Marking paid (allowed on old evenings too) or settling the fund first
        # is always possible; the site owner can still delete a test group from /quan-tri.
        left = money_left(cur, group_id)
        if left:
            raise HTTPException(
                status_code=409,
                detail="Nhóm còn tiền chưa xong: " + " · ".join(left)
                + ". Trả, hoàn tiền hoặc xác nhận xong rồi mới xoá được — xoá bây giờ thì cả nhóm mất sổ và bằng chứng. "
                "Muốn thôi giữ nhóm thì chuyển Trưởng nhóm cho người khác rồi rời nhóm.",
            )
        deleted = {}
        for table in ("sessions", "members", "matches"):
            cur.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE group_id = ?", (group_id,))
            deleted[table] = cur.fetchone()["n"]
        _delete_group_rows(cur, group_id)
        record_monetization_event(cur, "group_delete", group_id=None)
    return {"ok": True, "deleted": deleted}


def _group_counts(cur, group_id: int) -> Dict[str, int]:
    out = {}
    for table in ("sessions", "members", "matches"):
        cur.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE group_id = ?", (group_id,))
        out[table] = cur.fetchone()["n"]
    return out


@router.get("/api/admin/groups/find")
def admin_find_group(name: str = "", _: str = Depends(require_admin)):
    """Look up a group by its exact name (case and outer spaces ignored), for the site owner
    to remove a test or abandoned group when no device holds its host rights any more. Only an
    exact name matches, so the admin page cannot list or browse groups."""
    wanted = name.strip()
    if len(wanted) < 2:
        raise HTTPException(status_code=400, detail="Gõ đúng tên nhóm (ít nhất 2 ký tự).")
    with db_cursor() as cur:
        cur.execute(
            "SELECT id, name, created_at FROM groups WHERE trim(name) = ? COLLATE NOCASE ORDER BY id LIMIT 5",
            (wanted,),
        )
        rows = cur.fetchall()
        items = []
        for row in rows:
            cur.execute("SELECT MAX(played_at) AS last FROM sessions WHERE group_id = ?", (row["id"],))
            last = cur.fetchone()["last"]
            cur.execute("SELECT COUNT(*) AS n FROM access_tokens WHERE group_id = ?", (row["id"],))
            items.append({
                "id": row["id"],
                "name": row["name"],
                "created_at": row["created_at"],
                "last_played": last or "",
                "devices": cur.fetchone()["n"],
                **_group_counts(cur, row["id"]),
                # M01: the site owner sees what money is still open before deleting.
                "money_left": money_left(cur, row["id"]),
            })
    return {"items": items}


@router.delete("/api/admin/groups/{group_id}")
def admin_delete_group(group_id: int, payload: GroupDeleteIn, _: str = Depends(require_admin_write)):
    """Delete a whole group from the admin page: same cleanup as the host's own delete, and the
    exact name must be typed again."""
    with db_cursor() as cur:
        cur.execute("BEGIN IMMEDIATE")
        cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
        group = cur.fetchone()
        if not group:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhóm này (có thể đã xoá).")
        if payload.confirm_name.strip() != group["name"].strip():
            raise HTTPException(status_code=400, detail="Gõ đúng tên nhóm để xác nhận xoá.")
        deleted = _group_counts(cur, group_id)
        _delete_group_rows(cur, group_id)
        record_monetization_event(cur, "group_delete", "admin", None)
    return {"ok": True, "deleted": deleted}


RIGHTS_TITLE = "Quyền trong nhóm"  # money log title of who-may-do-what changes
LEADER_MOVED_BY = "SmashPay"  # actor when the site owner moved Trưởng nhóm (api/routes_admin_leader)
LEADER_NOTICE_DAYS = 14


def _leader_moved(cur, group_id: int) -> Dict[str, Any]:
    """The seat was moved by SmashPay lately: every host phone is told, the old leader too."""
    cur.execute(
        "SELECT id, at, lines FROM money_log WHERE group_id = ? AND session_id IS NULL AND session_title = ? AND actor = ? ORDER BY id DESC LIMIT 1",
        (group_id, RIGHTS_TITLE, LEADER_MOVED_BY),
    )
    row = cur.fetchone()
    since = (datetime.strptime(now_vn_text()[:10], "%Y-%m-%d") - timedelta(days=LEADER_NOTICE_DAYS)).strftime("%Y-%m-%d")
    if not row or str(row["at"])[:10] < since:
        return {}
    return {"leader_moved": {"id": row["id"], "at": row["at"], "text": json.loads(row["lines"])[0]}}


def _public_group(access: Dict[str, Any]) -> Dict[str, Any]:
    is_leader = bool(access.get("is_leader"))
    group = {
        "id": access["group_id"],
        "name": access["name"],
        "invite_code": access["invite_code"],
        "role": access["role"],
        "is_leader": is_leader,
        **group_pro_status(access.get("plan"), access.get("pro_until")),
    }
    # The owner code is the leader's key. A Phó nhóm is an owner and still does not see it.
    if is_leader:
        group["owner_code"] = access["owner_code"]
    if access.get("host_needs_login"):
        group["host_needs_login"] = True
    return group


def _issue_token(cur, group_id: int, role: str, label: str = "", is_leader: int = 0) -> str:
    # A leader phone is always an owner phone.
    if is_leader:
        role = "owner"
    token = make_code(24)
    device_key = _fresh_device_key(cur)
    cur.execute(
        """
        INSERT INTO access_tokens (token, group_id, role, label, device_key, status, is_leader)
        VALUES (?, ?, ?, ?, ?, 'active', ?)
        """,
        (token, group_id, role, label.strip()[:40], device_key, 1 if is_leader else 0),
    )
    return token


def _fresh_device_key(cur) -> str:
    for _ in range(8):
        key = make_code(12)
        cur.execute("SELECT 1 FROM access_tokens WHERE device_key = ?", (key,))
        if not cur.fetchone():
            return key
    raise HTTPException(status_code=500, detail="Không tạo được máy vào nhóm. Thử lại.")


def _normalize_code(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch.isalnum())


def _fresh_code(cur, column: str, length: int) -> str:
    if column not in ("invite_code", "owner_code"):
        raise HTTPException(status_code=500, detail="Không tạo được mã nhóm.")
    for _ in range(8):
        code = make_code(length)
        cur.execute(f"SELECT 1 FROM groups WHERE {column} = ?", (code,))
        if not cur.fetchone():
            return code
    raise HTTPException(status_code=500, detail="Không tạo được mã nhóm. Thử lại.")


def _legacy_unclaimed(cur) -> bool:
    cur.execute("SELECT COUNT(*) AS n FROM groups")
    groups = cur.fetchone()["n"]
    cur.execute("SELECT COUNT(*) AS n FROM access_tokens")
    tokens = cur.fetchone()["n"]
    return groups == 1 and tokens == 0


def _group_login(cur, group_row, role: str, leader: bool = False) -> Dict[str, Any]:
    if leader:
        role = "owner"
    token = _issue_token(cur, group_row["id"], role, is_leader=1 if leader else 0)
    group = {
        "id": group_row["id"],
        "name": group_row["name"],
        "invite_code": group_row["invite_code"],
        "role": role,
        "is_leader": bool(leader),
        **group_pro_status(group_row["plan"], group_row["pro_until"]),
    }
    if leader:
        group["owner_code"] = group_row["owner_code"]
    return {"token": token, "group": group}


def _find_group_by_code(cur, raw_code: str, ip: str):
    if _code_failures.blocked(ip):
        raise HTTPException(status_code=429, detail="Thử sai mã nhóm quá nhiều lần. Đợi 10 phút rồi thử lại.")
    code = _normalize_code(raw_code)
    if len(code) < 4:
        raise HTTPException(status_code=400, detail="Mã nhóm chưa đúng.")
    cur.execute(
        "SELECT * FROM groups WHERE invite_code = ? OR owner_code = ?",
        (code, code),
    )
    row = cur.fetchone()
    if not row:
        # Count misses per IP so invite/owner codes cannot be enumerated.
        _code_failures.record(ip)
        raise HTTPException(status_code=404, detail="Không tìm thấy nhóm với mã này.")
    return code, row


@router.get("/api/groups/status")
def groups_status():
    with db_cursor() as cur:
        return {"legacy_unclaimed": _legacy_unclaimed(cur)}


@router.post("/api/groups", status_code=201)
def create_group(payload: GroupCreate, request: Request):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Hãy nhập tên nhóm.")
    account_id = login_account_id(request)
    if feature_on("host_login") and not account_id:
        raise login_required_error("Tạo nhóm mới cần đăng nhập (Zalo, Facebook hoặc Google) để nhóm không mất khi đổi máy.")
    if not _group_create_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Máy này vừa tạo quá nhiều nhóm. Thử lại sau ít phút.")
    with db_cursor() as cur:
        consents.require(cur, request)
        if _legacy_unclaimed(cur):
            raise HTTPException(status_code=409, detail="Hãy nhận sổ cũ trước khi tạo nhóm mới.")
        referrer = resolve_referrer(cur, payload.ref)
        cur.execute(
            "INSERT INTO groups (name, invite_code, owner_code, referred_by) VALUES (?, ?, ?, ?)",
            (
                name,
                _fresh_code(cur, "invite_code", 6),
                _fresh_code(cur, "owner_code", 10),
                referrer,
            ),
        )
        new_id = cur.lastrowid
        from api.routes_potential import creation_source

        came_from, owner_invited = creation_source(cur, bool(referrer), payload.came, payload.invite)
        cur.execute("UPDATE groups SET came_from = ?, owner_invited = ? WHERE id = ?", (came_from, owner_invited, new_id))
        from api.routes_sports import set_first_sport

        set_first_sport(cur, new_id, payload.sport)
        source = re.sub(r"[^a-z_]", "", str(payload.ref_src or "").lower())[:16]
        if source:
            cur.execute("UPDATE groups SET ref_source = ? WHERE id = ? AND referred_by IS NOT NULL", (source, new_id))
        cur.execute("SELECT * FROM groups WHERE id = ?", (new_id,))
        body = _group_login(cur, cur.fetchone(), "owner", leader=True)
        if account_id:
            accounts.link_token(cur, account_id, {"token": body["token"], "group_id": new_id, "role": "owner"})
        return body


@router.get("/api/groups/lookup")
def lookup_group(code: str, request: Request):
    with db_cursor() as cur:
        normalized, row = _find_group_by_code(cur, code, _client_ip(request))
        kind = "owner" if row["owner_code"] == normalized else "invite"
        return {
            "kind": kind,
            "name": row["name"],
            "needs_owner": _legacy_unclaimed(cur),
        }


@router.post("/api/groups/join")
def join_group(payload: GroupJoin, request: Request):
    with db_cursor() as cur:
        code, row = _find_group_by_code(cur, payload.code, _client_ip(request))
        if row["owner_code"] != code:
            raise HTTPException(
                status_code=400,
                detail="Mã mời cần gõ tên và chờ chủ nhóm duyệt.",
            )
        consents.require(cur, request)
        # The owner code is the leader's key: a phone that joins with it is Trưởng nhóm too.
        body = _group_login(cur, row, "owner", leader=True)
        account_id = login_account_id(request)
        if account_id:
            accounts.link_token(cur, account_id, {"token": body["token"], "group_id": row["id"], "role": "owner"})
        return body


@router.post("/api/groups/requests", status_code=202)
def create_join_request(payload: GroupRequestIn, request: Request):
    name = payload.display_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Hãy nhập tên để chủ nhóm nhận ra máy này.")
    ip = _client_ip(request)
    with db_cursor() as cur:
        code, row = _find_group_by_code(cur, payload.code, ip)
        if row["owner_code"] == code:
            raise HTTPException(status_code=400, detail="Mã chủ vào thẳng, không cần chờ duyệt.")
        consents.require(cur, request)
        if _legacy_unclaimed(cur):
            raise HTTPException(status_code=409, detail="Nhóm này chưa có chủ để duyệt. Nhờ người giữ sổ nhận nhóm trước.")
        if not _join_request_limiter.hit(ip):
            raise HTTPException(status_code=429, detail="Máy này đã gửi quá nhiều yêu cầu vào nhóm. Thử lại sau.")
        claim = make_code(24)
        cur.execute(
            """
            INSERT INTO join_requests (group_id, display_name, claim_code, status)
            VALUES (?, ?, ?, 'pending')
            """,
            (row["id"], name[:40], claim),
        )
        return {
            "pending": True,
            "claim_code": claim,
            "group_name": row["name"],
            "display_name": name[:40],
        }


@router.get("/api/groups/requests/status")
def join_request_status(claim: str):
    code = _normalize_code(claim)
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT r.status, r.access_token, r.display_name, g.name
            FROM join_requests r
            JOIN groups g ON g.id = r.group_id
            WHERE r.claim_code = ?
            """,
            (code,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy yêu cầu vào nhóm.")
        body = {"status": row["status"], "group_name": row["name"], "display_name": row["display_name"]}
        if row["status"] == "approved" and row["access_token"]:
            cur.execute(
                "SELECT 1 FROM access_tokens WHERE token = ? AND status = 'active'",
                (row["access_token"],),
            )
            if cur.fetchone():
                body["token"] = row["access_token"]
            else:
                body["status"] = "revoked"
        return body


@router.post("/api/groups/claim-legacy")
def claim_legacy():
    with db_cursor() as cur:
        if not _legacy_unclaimed(cur):
            raise HTTPException(status_code=409, detail="Sổ cũ đã có người nhận.")
        cur.execute("SELECT * FROM groups ORDER BY id ASC LIMIT 1")
        return _group_login(cur, cur.fetchone(), "owner", leader=True)


@router.get("/api/group")
def get_current_group(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        # Đợt 5.6: an invited group that just became real gives both groups their PRO month.
        gift = maybe_grant(cur, access["group_id"])
        features = feature_flags(cur, access["group_id"])
        member_costs = cost_lock.member_costs_on(cur, access["group_id"])
        from api.routes_sports import group_sports

        played = group_sports(cur, access["group_id"])
        moved = _leader_moved(cur, access["group_id"]) if access["role"] == "owner" else {}
    if gift:
        access = {**access, "plan": "pro", "pro_until": gift["pro_until"]}
    return {**_public_group(access), "features": features, "member_costs": member_costs, "sports": played, **moved}


@router.put("/api/group/member-costs")
def set_member_costs(payload: MemberCostsIn, access: Dict[str, Any] = Depends(require_leader)):
    """L4 (19/12/2026): "Máy thành viên được ghi và sửa chi phí". Trưởng nhóm only. After
    "Chốt" member phones never edit costs, whatever this says (api/cost_lock)."""
    with db_cursor() as cur:
        before = cost_lock.member_costs_on(cur, access["group_id"])
        on = bool(payload.on)
        if on != before:
            cur.execute("UPDATE groups SET member_costs = ? WHERE id = ?", (1 if on else 0, access["group_id"]))
            add_log(
                cur,
                access["group_id"],
                None,
                RIGHTS_TITLE,
                now_vn_text()[:10],
                actor_of(access),
                ["Máy thành viên " + ("được ghi và sửa chi phí" if on else "không ghi, không sửa chi phí nữa — chỉ Trưởng nhóm, Phó nhóm")],
            )
            record_monetization_event(cur, "member_costs", "on" if on else "off", group_id=access["group_id"])
    return {"member_costs": on}


@router.get("/api/group/referral")
def get_group_referral(access: Dict[str, Any] = Depends(require_access)):
    """Public ?ref= code for "giới thiệu SmashPay cho nhóm khác" (not an invite code)."""
    with db_cursor() as cur:
        return referral_summary(cur, access["group_id"])


@router.get("/api/group/requests")
def list_join_requests(access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, display_name, created_at
            FROM join_requests
            WHERE group_id = ? AND status = 'pending'
            ORDER BY id ASC
            """,
            (access["group_id"],),
        )
        return [dict(row) for row in cur.fetchall()]


@router.post("/api/group/requests/{request_id}/approve")
def approve_join_request(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM join_requests WHERE id = ? AND group_id = ? AND status = 'pending'",
            (request_id, access["group_id"]),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không còn yêu cầu này.")
        token = _issue_token(cur, access["group_id"], "member", row["display_name"])
        cur.execute(
            """
            UPDATE join_requests
            SET status = 'approved', access_token = ?, resolved_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (token, request_id),
        )
        return {"ok": True}


@router.post("/api/group/requests/{request_id}/reject")
def reject_join_request(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute(
            """
            UPDATE join_requests
            SET status = 'rejected', resolved_at = datetime('now', 'localtime')
            WHERE id = ? AND group_id = ? AND status = 'pending'
            """,
            (request_id, access["group_id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không còn yêu cầu này.")
        return {"ok": True}


@router.get("/api/group/devices")
def list_devices(access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT device_key, label, role, created_at, token, account_id, is_leader
            FROM access_tokens
            WHERE group_id = ? AND status = 'active'
            ORDER BY created_at ASC, rowid ASC
            """,
            (access["group_id"],),
        )
        rows = [dict(r) for r in cur.fetchall()]
        # The leader is a person when they are logged in: every phone of that login leads too
        # (18/12/2026 — the list showed a logged-in leader's second phone as Phó nhóm).
        leading = {r["account_id"] for r in rows if r["account_id"] and int(r["is_leader"] or 0) == 1}
        # Who a login is in this group (hosts already see it in "Tên của bạn trong nhóm"): the
        # name the Trưởng nhóm approved. A phone nobody logged in on belongs to nobody we know.
        cur.execute(
            """SELECT c.account_id, m.id, m.name FROM name_claims c JOIN members m ON m.id = c.member_id
               WHERE c.group_id = ? AND c.status = 'approved'""",
            (access["group_id"],),
        )
        people = {r["account_id"]: {"member_id": r["id"], "name": r["name"]} for r in cur.fetchall()}
        logins = {a: person(cur, a)["provider"] for a in {r["account_id"] for r in rows if r["account_id"]}}
        devices = []
        for row in rows:
            label = (row["label"] or "").strip()
            if not label:
                label = ("Máy của Trưởng nhóm" if int(row["is_leader"] or 0) else "Máy Phó nhóm") if row["role"] == "owner" else "Máy đã vào"
            account = row["account_id"]
            devices.append(
                {
                    "device_key": row["device_key"],
                    "label": label,
                    "role": row["role"],
                    "created_at": row["created_at"],
                    "is_current": row["token"] == access["token"],
                    "logged_in": bool(account),
                    "login": logins.get(account, ""),
                    "member_id": people.get(account, {}).get("member_id"),
                    "name": people.get(account, {}).get("name", ""),
                    "is_leader": bool(row["is_leader"]) or (row["role"] == "owner" and bool(account) and account in leading),
                    # Phones of one login show as one person; a key, not the account id.
                    "person": hashlib.sha256(f"{access['group_id']}:{account}".encode()).hexdigest()[:10] if account else "",
                }
            )
        return devices


@router.delete("/api/group/devices/{device_key}")
def revoke_device(device_key: str, access: Dict[str, Any] = Depends(require_owner)):
    key = _normalize_code(device_key)
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT token, role, group_id, account_id, is_leader FROM access_tokens
            WHERE group_id = ? AND device_key = ? AND status = 'active'
            """,
            (access["group_id"], key),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy máy này.")
        if row["token"] == access["token"]:
            raise HTTPException(status_code=400, detail="Máy này đang dùng. Hãy bấm Rời nhóm nếu muốn thoát.")
        if row["role"] == "owner":
            # Any owner may remove a member phone. Removing a Phó nhóm or a leader phone is the leader's.
            if not access.get("is_leader"):
                if access.get("host_needs_login"):
                    raise login_required_error()
                raise HTTPException(status_code=403, detail="Chỉ Trưởng nhóm làm được việc này.")
            if int(row["is_leader"] or 0) == 1:
                cur.execute(
                    """
                    SELECT COUNT(*) AS n FROM access_tokens
                    WHERE group_id = ? AND status = 'active' AND is_leader = 1
                    """,
                    (access["group_id"],),
                )
                if int(cur.fetchone()["n"] or 0) <= 1:
                    raise HTTPException(
                        status_code=400,
                        detail="Đây là máy Trưởng nhóm cuối cùng. Chuyển Trưởng nhóm cho người khác trước.",
                    )
            cur.execute(
                """
                SELECT COUNT(*) AS n FROM access_tokens
                WHERE group_id = ? AND role = 'owner' AND status = 'active'
                """,
                (access["group_id"],),
            )
            if cur.fetchone()["n"] <= 1:
                raise HTTPException(status_code=400, detail="Hãy giữ ít nhất một máy chủ nhóm.")
        cur.execute(
            "DELETE FROM access_tokens WHERE token = ? AND group_id = ?",
            (row["token"], access["group_id"]),
        )
        accounts.device_removed(cur, dict(row))
        heal_leader(cur, access["group_id"])
        return {"ok": True}


# Host phones: Trưởng nhóm plus Phó nhóm, at most MAX_OWNER_DEVICES together (leader phones
# count). Promoting here makes a Phó nhóm — it does not hand over Trưởng nhóm.
MAX_OWNER_DEVICES = 6


@router.post("/api/group/devices/{device_key}/role")
def set_device_role(device_key: str, payload: DeviceRoleIn, access: Dict[str, Any] = Depends(require_leader)):
    """Make an approved device a Phó nhóm without sharing the owner code, or take it back."""
    key = _normalize_code(device_key)
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT token, role, group_id, account_id, is_leader
            FROM access_tokens WHERE group_id = ? AND device_key = ? AND status = 'active'
            """,
            (access["group_id"], key),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy máy này.")
        if payload.role != "owner" and _device_holds_leader(cur, row):
            raise HTTPException(status_code=400, detail="Chuyển Trưởng nhóm cho người khác trước.")
        if row["token"] == access["token"]:
            raise HTTPException(status_code=400, detail="Không đổi quyền của chính máy này. Nhờ một chủ nhóm khác làm giúp.")
        if row["account_id"] and row["account_id"] == access.get("account_id"):
            raise HTTPException(status_code=400, detail="Máy này cùng tài khoản với bạn. Nhờ một chủ nhóm khác đổi quyền giúp.")
        if row["role"] == payload.role:
            return {"ok": True, "role": payload.role}
        cur.execute(
            "SELECT COUNT(*) AS n FROM access_tokens WHERE group_id = ? AND role = 'owner' AND status = 'active'",
            (access["group_id"],),
        )
        owners = int(cur.fetchone()["n"] or 0)
        if payload.role == "owner" and owners >= MAX_OWNER_DEVICES:
            raise HTTPException(
                status_code=409,
                detail=f"Nhóm đã có {MAX_OWNER_DEVICES} máy chủ nhóm. Bỏ quyền một máy cũ trước khi thêm đồng host.",
            )
        cur.execute("UPDATE access_tokens SET role = ? WHERE token = ?", (payload.role, row["token"]))
        accounts.device_role_changed(cur, dict(row), payload.role)
        record_monetization_event(cur, "cohost", "promote" if payload.role == "owner" else "demote", group_id=access["group_id"])
        return {"ok": True, "role": payload.role}


@router.post("/api/group/invite/rotate")
def rotate_invite(access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE groups SET invite_code = ? WHERE id = ?",
            (_fresh_code(cur, "invite_code", 6), access["group_id"]),
        )
        cur.execute("SELECT invite_code, owner_code, name FROM groups WHERE id = ?", (access["group_id"],))
        row = cur.fetchone()
    access = dict(access)
    access["invite_code"] = row["invite_code"]
    access["name"] = row["name"]
    access["owner_code"] = row["owner_code"]
    return _public_group(access)


def _device_holds_leader(cur, row) -> bool:
    """This phone is a leader phone, or it shares a login with one (demoting it would demote that phone too)."""
    if int(row["is_leader"] or 0) == 1:
        return True
    if not row["account_id"]:
        return False
    cur.execute(
        """
        SELECT 1 FROM access_tokens
        WHERE group_id = ? AND status = 'active' AND account_id = ? AND is_leader = 1
        LIMIT 1
        """,
        (row["group_id"], row["account_id"]),
    )
    return cur.fetchone() is not None


@router.post("/api/group/leader")
def transfer_leader(payload: LeaderTransferIn, access: Dict[str, Any] = Depends(require_leader)):
    """The target owner phone becomes Trưởng nhóm. Every other leader phone becomes Phó nhóm,
    and the owner code changes so the previous leader's copy no longer works."""
    key = _normalize_code(payload.device_key)
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT token, role, is_leader FROM access_tokens
            WHERE group_id = ? AND device_key = ? AND status = 'active'
            """,
            (access["group_id"], key),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy máy này.")
        if row["role"] != "owner":
            raise HTTPException(status_code=400, detail="Cho máy này làm Phó nhóm trước.")
        if int(row["is_leader"] or 0) == 1:
            raise HTTPException(status_code=400, detail="Máy này đã là Trưởng nhóm.")
        cur.execute(
            "UPDATE access_tokens SET is_leader = 0 WHERE group_id = ? AND status = 'active'",
            (access["group_id"],),
        )
        cur.execute(
            "UPDATE access_tokens SET is_leader = 1, role = 'owner' WHERE token = ?",
            (row["token"],),
        )
        cur.execute(
            "UPDATE groups SET owner_code = ? WHERE id = ?",
            (_fresh_code(cur, "owner_code", 10), access["group_id"]),
        )
        record_monetization_event(cur, "leader", "transfer", group_id=access["group_id"])
        return {"ok": True}


@router.post("/api/group/owner-code/rotate")
def rotate_owner_code(access: Dict[str, Any] = Depends(require_leader)):
    """Mã chủ nhóm bị lộ (12/2026): a new code, the old one stops working at once. Phones that
    are already hosts stay hosts; a phone that got in with the leaked code is removed from the
    device list, as before."""
    with db_cursor() as cur:
        cur.execute(
            "UPDATE groups SET owner_code = ? WHERE id = ?",
            (_fresh_code(cur, "owner_code", 10), access["group_id"]),
        )
        cur.execute("SELECT invite_code, owner_code, name FROM groups WHERE id = ?", (access["group_id"],))
        row = cur.fetchone()
        record_monetization_event(cur, "owner_code", "rotate", group_id=access["group_id"])
    access = dict(access)
    access["invite_code"] = row["invite_code"]
    access["name"] = row["name"]
    access["owner_code"] = row["owner_code"]
    return _public_group(access)


# A group's backup never carries what lets its holder act as someone else, not even about the
# group itself: sign-in tokens, device keys, the SePay webhook key, push addresses.
# pay_reports: what strangers told the site owner about this group stays with the owner.
# Tin của nhóm are gone after 24 hours and a reply is for the poster only: never in a backup.
# A profile (Hồ sơ của tôi) belongs to a login, not to a group: never in a group's backup.
_BACKUP_EMPTY_TABLES = (
    "access_tokens",
    "group_buy_orders",  # recipient names and phone numbers given to a distributor
    "push_subscriptions",
    "account_links",
    "name_claims",
    "pay_reports",
    "group_stories",
    "story_views",
    "story_reactions",
    "story_replies",
    "app_handoffs",
    "account_profiles",
    "account_gear",
    "account_taste",
    "profile_photo_reports",
    # V6: who offered Trưởng nhóm to whom — the rows name phones by their group token.
    "leader_offers",
    # Đợt 3: holders' names and phone numbers given to a partner court / shop.
    "court_holds",
    "shop_holds",
    # Gói doanh nghiệp: which login said "Mình là nhân viên" (names reach HR only from here).
    "company_members",
    # Tiềm năng: the Trưởng nhóm's answer to the Sean Ellis question is for the site owner only.
    "group_surveys",
    # Dữ liệu của bạn: which phone agreed to / asked for what, and who reported a Tin.
    "consents",
    "data_requests",
    "member_wishes",
    "story_reports",
    # Hỏi Bông: what one phone wrote to SmashPay is between that person and the site owner.
    "support_tickets",
    "support_messages",
    "support_answers",
)
_BACKUP_SECRET_COLUMNS = (
    "access_token",  # join_requests: the sign-in token handed to an approved phone
    "claim_code",
    "device_key",
    "saved_by",
    "added_device",
    "marked_key",  # settlements: hash of the phone that marked a transfer paid
    "opened_by",  # signups: which phone opened the sheet
    "api_key",  # SePay webhook: whoever holds these can report money that never arrived
    "hook_token",
    "endpoint",
    "p256dh",
    "auth",
    "checkin_secret",  # makes the 30-second check-in codes
    "passport_account",  # which logged-in account a guest is (Hộ chiếu trình độ)
    "hr_token",  # gói doanh nghiệp: HR's read-only report link
    # Soát 22/12/2026: a Phó nhóm may download the backup, and the owner code makes whoever types
    # it a Trưởng nhóm. The public links open without joining the group, so they stay out too.
    "owner_code",
    "pay_token",
    "checkin_token",
    "share_token",
    "keo_token",
    "ref_token",
    "token",  # signups, open_tours (access_tokens and the account tables come out empty)
)


def _strip_to_group(path: Path, group_id: int) -> None:
    """Turn a full copy of the database into this group's own backup, in place.

    A backup is never the whole file. A row stays only when it belongs to this group; tables
    with no tie to a group (site settings, admin and account sessions) come out empty, and
    VACUUM rewrites the file so no deleted row is left in a free page."""
    con = sqlite3.connect(path, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA journal_mode = DELETE")
        con.execute("PRAGMA foreign_keys = OFF")
        cur = con.cursor()
        cur.execute("BEGIN")
        tables, _relations, quoted, _related = _mark_group_rows(cur, group_id)
        for table in tables:
            if table in _BACKUP_EMPTY_TABLES:
                cur.execute(f"DELETE FROM {quoted(table)}")
                continue
            cur.execute(
                f"DELETE FROM {quoted(table)} WHERE rowid NOT IN (SELECT rid FROM group_delete_rows WHERE tbl = ?)",
                (table,),
            )
            cur.execute(f"PRAGMA table_info({quoted(table)})")
            for column in [row["name"] for row in cur.fetchall()]:
                if column in _BACKUP_SECRET_COLUMNS:
                    cur.execute(
                        f"UPDATE {quoted(table)} SET {quoted(column)} = 'removed-' || rowid "
                        f"WHERE {quoted(column)} IS NOT NULL AND {quoted(column)} != ''"
                    )
        cur.execute("SELECT 1 FROM sqlite_master WHERE name = 'sqlite_sequence'")
        if cur.fetchone():
            cur.execute("DELETE FROM sqlite_sequence")  # row counts of the other groups
        cur.execute("DROP TABLE IF EXISTS temp.group_delete_rows")
        cur.execute("COMMIT")
        con.execute("VACUUM")
    finally:
        con.close()


@router.get("/api/group/backup")
def download_group_backup(access: Dict[str, Any] = Depends(require_owner)):
    fd, name = tempfile.mkstemp(suffix=".db", dir=str(DB_PATH.parent))
    os.close(fd)
    path = Path(name)
    try:
        source = sqlite3.connect(DB_PATH)
        target = sqlite3.connect(path)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        _strip_to_group(path, int(access["group_id"]))
        payload = path.read_bytes()
    finally:
        for leftover in (path, Path(f"{path}-wal"), Path(f"{path}-shm"), Path(f"{path}-journal")):
            leftover.unlink(missing_ok=True)
    filename = f"smashpay-{datetime.now().strftime('%Y%m%d')}.db"
    return Response(
        content=payload,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
