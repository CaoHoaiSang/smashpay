"""Members of a group."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends

from api.deps import require_access, require_owner
from api.ledger import _assert_members_in_group
from api.schemas import MemberIn
from database import db_cursor

router = APIRouter()


@router.get("/api/members")
def list_members(include_inactive: bool = False, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        query = """
            SELECT m.*, mp.name AS default_payer_name
            FROM members m
            LEFT JOIN members mp ON mp.id = m.default_payer_id
            WHERE m.group_id = ?
        """
        params: List[Any] = [access["group_id"]]
        if not include_inactive:
            query += " AND m.is_active = 1"
        query += " ORDER BY m.is_regular DESC, m.name COLLATE NOCASE ASC"
        cur.execute(query, params)
        return [dict(r) for r in cur.fetchall()]


@router.post("/api/members", status_code=201)
def create_member(payload: MemberIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        default_payer = payload.default_payer_id
        if default_payer is not None:
            _assert_members_in_group(cur, [default_payer], access["group_id"])
        cur.execute(
            """
            INSERT INTO members (name, bank_id, account_no, account_name, is_regular, default_payer_id, group_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.bank_id.strip().upper(),
                payload.account_no.strip(),
                payload.account_name.strip().upper(),
                1 if payload.is_regular else 0,
                default_payer,
                access["group_id"],
            ),
        )
        member_id = cur.lastrowid
        if payload.gender:
            cur.execute("UPDATE members SET gender = ? WHERE id = ?", (payload.gender, member_id))
        cur.execute("SELECT m.*, mp.name AS default_payer_name FROM members m LEFT JOIN members mp ON mp.id = m.default_payer_id WHERE m.id = ?", (member_id,))
        return dict(cur.fetchone())


@router.put("/api/members/{member_id}")
def update_member(member_id: int, payload: MemberIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _assert_members_in_group(cur, [member_id], access["group_id"])
        default_payer = payload.default_payer_id
        if default_payer == member_id:
            default_payer = None
        if default_payer is not None:
            _assert_members_in_group(cur, [default_payer], access["group_id"])
        cur.execute(
            """
            UPDATE members
            SET name = ?, bank_id = ?, account_no = ?, account_name = ?, is_regular = ?, default_payer_id = ?
            WHERE id = ? AND group_id = ?
            """,
            (
                payload.name.strip(),
                payload.bank_id.strip().upper(),
                payload.account_no.strip(),
                payload.account_name.strip().upper(),
                1 if payload.is_regular else 0,
                default_payer,
                member_id,
                access["group_id"],
            ),
        )
        if payload.gender is not None:
            cur.execute("UPDATE members SET gender = ? WHERE id = ?", (payload.gender, member_id))
        cur.execute("SELECT m.*, mp.name AS default_payer_name FROM members m LEFT JOIN members mp ON mp.id = m.default_payer_id WHERE m.id = ?", (member_id,))
        return dict(cur.fetchone())


@router.delete("/api/members/{member_id}")
def delete_member(member_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        _assert_members_in_group(cur, [member_id], access["group_id"])
        cur.execute("UPDATE members SET is_active = 0 WHERE id = ? AND group_id = ?", (member_id, access["group_id"]))
        return {"ok": True}


@router.post("/api/members/{member_id}/restore")
def restore_member(member_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        _assert_members_in_group(cur, [member_id], access["group_id"])
        cur.execute("UPDATE members SET is_active = 1 WHERE id = ? AND group_id = ?", (member_id, access["group_id"]))
        cur.execute(
            "SELECT m.*, mp.name AS default_payer_name FROM members m LEFT JOIN members mp ON mp.id = m.default_payer_id WHERE m.id = ?",
            (member_id,),
        )
        return dict(cur.fetchone())
