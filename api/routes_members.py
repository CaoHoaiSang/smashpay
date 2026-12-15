"""Members of a group."""

import unicodedata
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends

from api.deps import ensure_host, require_access, require_owner
from api.ledger import _assert_members_in_group
from api.money_log import actor_of, add_log, now_vn_text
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


def _bank_key(bank_id: Any, account_no: Any, account_name: Any) -> Tuple[str, str, str]:
    """What a transfer is addressed to. Without an account number there is nothing to pay
    into, so a bank or a holder name on its own does not count as an account."""
    number = "".join(str(account_no or "").split())
    if not number:
        return ("", "", "")
    # The app re-types the holder's name in capitals without accents on every save, so
    # "Nguyễn Hoàng" and "NGUYEN HOANG" are the same holder, not a change.
    holder = unicodedata.normalize("NFD", str(account_name or "").upper().replace("Đ", "D"))
    holder = " ".join("".join(ch for ch in holder if not unicodedata.combining(ch)).split())
    return (str(bank_id or "").strip().upper(), number, holder)


def _bank_text(key: Tuple[str, str, str]) -> str:
    number = key[1]
    return f"{key[0] or '?'} ••••{number[-4:]}" if len(number) > 4 else f"{key[0] or '?'} ••••"


def _bank_change(cur, access: Dict[str, Any], name: str, old: Tuple[str, str, str], new: Tuple[str, str, str]) -> bool:
    """Every QR in the app (session transfers, the pay link, deposits, the fund, tournament
    fees) reads the member's account as it is now, so whoever can edit it can point other
    people's money at themselves. Only a host may add or change it, and the change goes in
    the group's money log (last 4 digits only). True when the account really changes."""
    if old == new:
        return False
    ensure_host(access, "Chỉ chủ nhóm (host) được thêm hoặc đổi số tài khoản nhận tiền. Nhờ host sửa giúp nhé.")
    if not old[1]:
        line = f"Thêm tài khoản nhận tiền cho {name}: {_bank_text(new)}"
    elif not new[1]:
        line = f"Xóa tài khoản nhận tiền của {name} ({_bank_text(old)})"
    else:
        line = f"Đổi tài khoản nhận tiền của {name}: {_bank_text(old)} → {_bank_text(new)}"
    add_log(cur, access["group_id"], None, "Tài khoản nhận tiền", now_vn_text()[:10], actor_of(access), [line])
    return True


def _stamp_bank_change(cur, access: Dict[str, Any], member_id: int) -> None:
    cur.execute(
        "UPDATE members SET bank_changed_at = ?, bank_changed_by = ? WHERE id = ?",
        (now_vn_text(), actor_of(access), member_id),
    )


@router.post("/api/members", status_code=201)
def create_member(payload: MemberIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        default_payer = payload.default_payer_id
        if default_payer is not None:
            _assert_members_in_group(cur, [default_payer], access["group_id"])
        bank_changed = _bank_change(
            cur, access, payload.name.strip(), ("", "", ""), _bank_key(payload.bank_id, payload.account_no, payload.account_name)
        )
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
        if bank_changed:
            _stamp_bank_change(cur, access, member_id)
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
            "SELECT bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
            (member_id, access["group_id"]),
        )
        saved = cur.fetchone()
        bank_changed = _bank_change(
            cur,
            access,
            payload.name.strip(),
            _bank_key(saved["bank_id"], saved["account_no"], saved["account_name"]),
            _bank_key(payload.bank_id, payload.account_no, payload.account_name),
        )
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
        if bank_changed:
            _stamp_bank_change(cur, access, member_id)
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
