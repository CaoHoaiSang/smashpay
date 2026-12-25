"""Members of a group."""

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request

from api import consents, name_claims, profiles
from api.deps import ensure_host, login_account_id, require_access, require_owner
from api.ledger import _assert_members_in_group
from api.money_log import actor_of, add_log, now_vn_text
from api.name_claims import bank_key as _bank_key, bank_text as _bank_text
from api.schemas import MemberIn
from database import db_cursor

router = APIRouter()

# `claimed`: a logged-in person holds this name (a host said yes). `bank_self`: that person
# put or confirmed the account themselves, so a QR can say whose word the number is.
_MEMBER_SQL = """
    SELECT m.*, mp.name AS default_payer_name,
           CASE WHEN c.id IS NULL THEN 0 ELSE 1 END AS claimed,
           COALESCE(c.bank_self, 0) AS bank_self
    FROM members m
    LEFT JOIN members mp ON mp.id = m.default_payer_id
    LEFT JOIN name_claims c ON c.member_id = m.id AND c.group_id = m.group_id AND c.status = 'approved'
"""


def _member_row(cur, member_id: int) -> Dict[str, Any]:
    cur.execute(_MEMBER_SQL + " WHERE m.id = ?", (member_id,))
    row = dict(cur.fetchone())
    return profiles.dress_members(cur, int(row["group_id"]), [row])[0]


@router.get("/api/members")
def list_members(include_inactive: bool = False, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        query = _MEMBER_SQL + " WHERE m.group_id = ?"
        params: List[Any] = [access["group_id"]]
        if not include_inactive:
            query += " AND m.is_active = 1"
        query += " ORDER BY m.is_regular DESC, m.name COLLATE NOCASE ASC"
        cur.execute(query, params)
        rows = profiles.dress_members(cur, int(access["group_id"]), [dict(r) for r in cur.fetchall()])
        roles = _money_roles(cur, int(access["group_id"]))
        for row in rows:  # whose number only the Trưởng nhóm types (M02)
            row["money_role"] = roles.get(int(row["id"]), "")
        return rows


def _bank_change(
    cur,
    access: Dict[str, Any],
    name: str,
    old: Tuple[str, str, str],
    new: Tuple[str, str, str],
    request: Optional[Request] = None,
    member_id: Optional[int] = None,
    bank_ok: str = "",
) -> Optional[str]:
    """Every QR in the app (session transfers, the pay link, deposits, the fund, tournament
    fees) reads the member's account as it is now, so whoever can edit it can point other
    people's money at themselves.

    A name nobody has claimed: only a host may add or change the account. A name a logged-in
    person holds (a host confirmed it): only that person, not even a host, who can take the
    claim away but not type a number over it. Every change goes in the group's money log
    (last 4 digits only). Returns who made the change, or None when the account stays."""
    group_id = int(access["group_id"])
    claim = name_claims.approved_for_member(cur, group_id, member_id) if member_id else None
    mine = bool(
        claim
        and request is not None
        and request.headers.get("x-smashpay-app") == "1"
        and login_account_id(request) == claim["account_id"]
    )
    if old == new:
        if mine and new[1] and not claim["bank_self"]:
            # "This number a host typed is mine": no change to the money, but now it is the
            # person's own word.
            cur.execute("UPDATE name_claims SET bank_self = 1 WHERE id = ?", (claim["id"],))
            line = f"{name} xác nhận tài khoản nhận tiền là của mình: {_bank_text(new)}"
            add_log(cur, group_id, None, "Tài khoản nhận tiền", now_vn_text()[:10], f"{name} (chính chủ)", [line])
        return None
    if claim and not mine:
        raise HTTPException(
            status_code=403,
            detail=f"Tài khoản nhận tiền của {name} do chính {name} giữ sau khi đăng nhập. "
            "Host không sửa thay được, chỉ gỡ việc nhận tên: Nhóm → Thành viên → bấm tên → Gỡ.",
        )
    if mine:
        actor = f"{name} (chính chủ)"
        try:
            before = json.loads(claim["prev_bank"] or "{}") or {}
        except ValueError:
            before = {}
        # From this moment the name's account is no longer the one from before the host's yes.
        leaving = old == _bank_key(before.get("bank_id"), before.get("account_no"), before.get("account_name"))
        cur.execute(
            "UPDATE name_claims SET bank_self = 1, bank_set_at = CASE WHEN ? OR bank_set_at IS NULL THEN ? ELSE bank_set_at END WHERE id = ?",
            (1 if leaving else 0, now_vn_text(), claim["id"]),
        )
    else:
        ensure_host(access, "Chỉ chủ nhóm (host) được thêm hoặc đổi số tài khoản nhận tiền. Nhờ host sửa giúp nhé.")
        if member_id and not access.get("is_leader"):
            # M02: a Phó nhóm does not move the account of someone who receives the group's
            # money for the group — that is the Trưởng nhóm's call (or the person's own).
            role = _money_role(cur, group_id, member_id)
            if role:
                raise HTTPException(
                    status_code=403,
                    detail=f"{name} đang là {role}: chỉ Trưởng nhóm đổi được số tài khoản nhận tiền của {name} "
                    f"(hoặc chính {name} sau khi đăng nhập và nhận tên).",
                )
            if old[1] and not _own_fresh_entry(cur, member_id, actor_of(access)):
                raise HTTPException(
                    status_code=403,
                    detail=f"{name} đã có số tài khoản: chỉ Trưởng nhóm thay hoặc xoá được "
                    f"(hoặc chính {name} sau khi đăng nhập và nhận tên).",
                )
        if consents.ENFORCE and new[1] and new[:2] != old[:2] and not bank_ok:
            raise HTTPException(status_code=400, detail=f"Hỏi {name} trước rồi bấm ô “{name} đã đồng ý cho ghi số này” nhé.")
        actor = actor_of(access)
    if not old[1]:
        line = f"Thêm tài khoản nhận tiền cho {name}: {_bank_text(new)}"
    elif not new[1]:
        line = f"Xóa tài khoản nhận tiền của {name} ({_bank_text(old)})"
    else:
        line = f"Đổi tài khoản nhận tiền của {name}: {_bank_text(old)} → {_bank_text(new)}"
    # DL3: who vouched that the person said yes stays next to the number they typed.
    if new[1] and bank_ok and not mine:
        line += f" · {name} đã đồng ý cho ghi" if bank_ok == "given" else " · số của chính người ghi"
    add_log(cur, group_id, None, "Tài khoản nhận tiền", now_vn_text()[:10], actor, [line])
    return actor


def _own_fresh_entry(cur, member_id: int, actor: str) -> bool:
    """A Phó nhóm fixes a typo in the first account they typed themselves, within a day. Any other
    account already there is changed by the Trưởng nhóm or by the person (22/12/2026)."""
    cur.execute("SELECT bank_changed_at, bank_changed_by, bank_first, bank_changed_deputy FROM members WHERE id = ?", (member_id,))
    row = cur.fetchone()
    if not row or not int(row["bank_first"] or 0) or not int(row["bank_changed_deputy"] or 0) or row["bank_changed_by"] != actor:
        return False
    try:
        typed = datetime.fromisoformat(str(row["bank_changed_at"]))
    except ValueError:
        return False
    return datetime.fromisoformat(now_vn_text()) - typed <= timedelta(days=1)


def _guard_rename(cur, access: Dict[str, Any], member_id: int, old: str, new: str, account_no: str) -> None:
    """People compare the name in the app with the name their bank shows, so the name of someone
    who receives money is not a member phone's to change (A43). The rename is logged."""
    if new == old or not account_no:
        return
    ensure_host(access, f"{old} đang nhận tiền qua số tài khoản trong nhóm: chỉ Trưởng nhóm, Phó nhóm đổi được tên này.")
    add_log(cur, int(access["group_id"]), None, "Đổi tên thành viên", now_vn_text()[:10], actor_of(access), [f"{old} → {new}"])


def _money_role(cur, group_id: int, member_id: int) -> str:
    return _money_roles(cur, group_id).get(int(member_id), "")


def _money_roles(cur, group_id: int) -> Dict[int, str]:
    """Who receives money for the group (M02): thủ quỹ, người nhận cọc of a sheet that still
    takes deposits, người nhận lệ phí of a tournament that is not over."""
    out: Dict[int, str] = {}
    for role, sql in (
        ("người nhận lệ phí giải", "SELECT receiver_member_id FROM open_tours WHERE group_id = ? AND status != 'finished'"),
        (
            "người nhận cọc giữ chỗ",
            "SELECT deposit_member_id FROM signups WHERE group_id = ? AND COALESCE(deposit, 0) > 0 AND session_id IS NULL",
        ),
        ("thủ quỹ", "SELECT holder_member_id FROM fund_settings WHERE group_id = ?"),
    ):
        cur.execute(sql, (group_id,))
        out.update({int(row[0]): role for row in cur.fetchall() if row[0]})
    return out


def _stamp_bank_change(cur, member_id: int, actor: str, deputy: bool = False, had_account: bool = True) -> None:
    """bank_first = 1: the first account this name ever had, so nothing "vừa đổi" next to the QR
    (every new group read that warning for a week). Clearing an account and typing another one is
    a change: the clearing stamped the row, so the second entry is no longer the first."""
    cur.execute(
        """
        UPDATE members SET bank_first = CASE WHEN ? = 0 AND COALESCE(bank_changed_at, '') = '' THEN 1 ELSE 0 END,
                           bank_changed_at = ?, bank_changed_by = ?, bank_changed_deputy = ? WHERE id = ?
        """,
        (1 if had_account else 0, now_vn_text(), actor, 1 if deputy else 0, member_id),
    )


@router.post("/api/members", status_code=201)
def create_member(payload: MemberIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        default_payer = payload.default_payer_id
        if default_payer is not None:
            _assert_members_in_group(cur, [default_payer], access["group_id"])
        bank_changed = _bank_change(
            cur, access, payload.name.strip(), ("", "", ""), _bank_key(payload.bank_id, payload.account_no, payload.account_name), bank_ok=payload.bank_ok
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
            _stamp_bank_change(cur, member_id, bank_changed, access.get("role") == "owner" and not access.get("is_leader") and "(chính chủ)" not in bank_changed, had_account=False)
        if payload.gender:
            cur.execute("UPDATE members SET gender = ? WHERE id = ?", (payload.gender, member_id))
        return _member_row(cur, member_id)


@router.put("/api/members/{member_id}")
def update_member(member_id: int, payload: MemberIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _assert_members_in_group(cur, [member_id], access["group_id"])
        default_payer = payload.default_payer_id
        if default_payer == member_id:
            default_payer = None
        if default_payer is not None:
            _assert_members_in_group(cur, [default_payer], access["group_id"])
        cur.execute(
            "SELECT name, bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
            (member_id, access["group_id"]),
        )
        saved = cur.fetchone()
        claim = name_claims.approved_for_member(cur, int(access["group_id"]), member_id)
        if not (claim and login_account_id(request) == claim["account_id"]):
            _guard_rename(cur, access, member_id, saved["name"], payload.name.strip(), saved["account_no"])
        bank_changed = _bank_change(
            cur,
            access,
            payload.name.strip(),
            _bank_key(saved["bank_id"], saved["account_no"], saved["account_name"]),
            _bank_key(payload.bank_id, payload.account_no, payload.account_name),
            request,
            member_id,
            payload.bank_ok,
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
            _stamp_bank_change(cur, member_id, bank_changed, access.get("role") == "owner" and not access.get("is_leader") and "(chính chủ)" not in bank_changed, had_account=bool(saved["account_no"]))
        if payload.gender is not None:
            cur.execute("UPDATE members SET gender = ? WHERE id = ?", (payload.gender, member_id))
        return _member_row(cur, member_id)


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
        return _member_row(cur, member_id)
