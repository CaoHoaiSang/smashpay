"""A player adds their own drink or snack from the public pay page (/?tra=<token>).

One normal equal-split expense, shared by that player only, paid by whoever they
already owe (or by whoever put up the most money). The host edits it like any expense.
"""

from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.deps import _client_ip, _self_item_limiter
from api.ledger import _load_session_full
from api.money_log import LOCKED_DETAIL, guard_session, is_locked, now_vn_text
from api.routes_pay_link import _device_hash, _public_view, _session_by_token
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

MAX_ITEMS = 6
MAX_AMOUNT = 200_000  # soát 22/12/2026 (A35): one drink or snack, not a whole bill
MIN_DEVICE = 16  # same floor as the pay page's device_key

NO_PAYER = "Buổi chưa có ai ứng tiền — nhờ host thêm món giúp bạn nhé."
ALREADY = "Bạn đã chuyển / báo chuyển rồi — nhắn host để thêm món nhé."
SHIFT = "Thêm món lúc này sẽ đổi tiền của người đã trả — nhờ host thêm giúp nhé."
TOO_MANY = "Bạn đã thêm đủ 6 món cho buổi này rồi."
OTHER_NAME = "Máy này đã thêm món cho một tên khác trong buổi này."
KNOWN_AS = "Máy này vẫn dùng một tên khác trong nhóm, nên không thêm món cho tên này được. Nhờ host ghi giúp nhé."
SETTLED = "Buổi này đã trả xong — nhắn host nếu cần thêm món."
NO_DEVICE = "Mở lại link bằng trình duyệt của điện thoại nhé."
NOT_MEMBER = "Bạn không có trong buổi chơi này."
NOT_ITEM = "Không tìm thấy món này."
NOT_YOURS = "Chỉ máy đã thêm món này mới xóa được."


class SelfItemIn(BaseModel):
    member_id: int
    name: str = Field(..., min_length=1, max_length=40)
    amount: int = Field(..., ge=1000, le=MAX_AMOUNT)
    kind: str

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        if value not in ("drink", "snack"):
            raise ValueError("Chọn nước hoặc đồ ăn.")
        return value

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        name = value.strip()
        if not name or len(name) > 40:
            raise ValueError("Nhập tên món (1–40 ký tự).")
        return name


def _device_key(raw: Optional[str]) -> str:
    key = str(raw or "")[:64]
    if len(key) < MIN_DEVICE:
        raise HTTPException(status_code=400, detail=NO_DEVICE)
    return key


def _actor(name: str) -> str:
    label = " ".join(str(name or "").split())[:40]
    return f"{label} (tự thêm qua link)" if label else "Người chơi (tự thêm qua link)"


def _count(cur, session_id: int, member_id: int) -> int:
    cur.execute(
        "SELECT COUNT(*) FROM expenses WHERE session_id = ? AND added_via = 'self' AND added_by = ?",
        (session_id, member_id),
    )
    return int(cur.fetchone()[0])


def _other_member(cur, session_id: int, device_hash: str, member_id: int) -> bool:
    cur.execute(
        """
        SELECT 1 FROM expenses
        WHERE session_id = ? AND added_via = 'self' AND added_device = ? AND added_by != ?
        LIMIT 1
        """,
        (session_id, device_hash, member_id),
    )
    return cur.fetchone() is not None


def _paid_or_claim(cur, session_id: int, member_id: int) -> bool:
    cur.execute(
        "SELECT 1 FROM settlements WHERE session_id = ? AND from_member_id = ? AND is_paid = 1 LIMIT 1",
        (session_id, member_id),
    )
    if cur.fetchone():
        return True
    cur.execute(
        """
        SELECT 1 FROM settlement_claims
        WHERE session_id = ? AND from_member_id = ? AND status = 'pending' LIMIT 1
        """,
        (session_id, member_id),
    )
    return cur.fetchone() is not None


def _paid_keys(cur, session_id: int) -> set:
    cur.execute(
        "SELECT from_member_id, to_member_id, amount FROM settlements WHERE session_id = ? AND is_paid = 1",
        (session_id,),
    )
    return {(int(r["from_member_id"]), int(r["to_member_id"]), int(r["amount"])) for r in cur.fetchall()}


def _receiver(full: Dict[str, Any], member_id: int) -> Tuple[Optional[int], str]:
    """Who this drink is owed to: the largest transfer they already have, else the biggest payer."""
    outgoing = [s for s in full["settlements"] if int(s["from_member_id"]) == int(member_id)]
    # GM1–GM5: the person who gathers receives everybody's money, which does not mean they paid
    # for this drink — only when they fronted something themselves.
    gather = full["session"].get("gather") or {}
    fronted = {int(m["member_id"]) for m in full["summary"]["member_summaries"] if int(m.get("paid") or 0) > 0}
    if gather and int(gather["member_id"]) not in fronted:
        outgoing = [s for s in outgoing if int(s["to_member_id"]) != int(gather["member_id"])]
    if outgoing:
        best = max(outgoing, key=lambda s: (int(s["amount"]), -int(s["to_member_id"])))
        return int(best["to_member_id"]), str(best["to_name"])
    pids = {int(p["id"]) for p in full["participants"]}
    others = [
        m
        for m in full["summary"]["member_summaries"]
        if int(m["member_id"]) != int(member_id) and int(m["member_id"]) in pids and int(m.get("paid") or 0) > 0
    ]
    if not others:
        return None, ""
    best = max(others, key=lambda m: (int(m["paid"]), -int(m["member_id"])))
    return int(best["member_id"]), str(best["name"])


def _why_not(cur, full: Dict[str, Any], member_id: int, device_key: str) -> Optional[str]:
    """Vietnamese reason the pay page should hide the add form, or None when adding is ok."""
    session = full["session"]
    session_id = int(session["id"])
    if int(member_id) not in {int(p["id"]) for p in full["participants"]}:
        return NOT_MEMBER
    if is_locked(session):
        return LOCKED_DETAIL
    if session.get("status") == "settled":
        return SETTLED
    if _paid_or_claim(cur, session_id, member_id):
        return ALREADY
    key = str(device_key or "")[:64]
    if len(key) < MIN_DEVICE:
        return NO_DEVICE
    if _other_member(cur, session_id, _device_hash(key), member_id):
        return OTHER_NAME
    from api.routes_claims import _device_use  # the pay page loads before the claims routes

    use = _device_use(cur, int(session["group_id"]), _device_hash(key))
    if use and int(member_id) not in use:
        return KNOWN_AS
    if _count(cur, session_id, member_id) >= MAX_ITEMS:
        return TOO_MANY
    if _receiver(full, member_id)[0] is None:
        return NO_PAYER
    return None


def _raise_reason(reason: Optional[str]) -> None:
    if not reason or reason == TOO_MANY:
        return
    if reason == NOT_MEMBER:
        raise HTTPException(status_code=404, detail=reason)
    if reason == LOCKED_DETAIL:
        raise HTTPException(status_code=423, detail=reason)
    raise HTTPException(status_code=409, detail=reason)


def _apply_and_check(cur, session_id: int, group_id: int, actor: str, paid_before: set) -> None:
    """Reload the session. Roll back (via db_cursor) if a paid transfer would disappear."""
    _load_session_full(cur, session_id, group_id, actor=actor)
    if not paid_before <= _paid_keys(cur, session_id):
        raise HTTPException(status_code=409, detail=SHIFT)


def self_pay_extra(cur, full: Dict[str, Any], member_id: int, device_key: str) -> Dict[str, Any]:
    """Fields the pay page adds once a name is chosen. No device hash, no one else's items."""
    session_id = int(full["session"]["id"])
    cur.execute(
        """
        SELECT id, title, total_amount, category, added_at, added_device
        FROM expenses
        WHERE session_id = ? AND added_via = 'self' AND added_by = ?
        ORDER BY id
        """,
        (session_id, member_id),
    )
    rows = cur.fetchall()
    items: List[Dict[str, Any]] = []
    for row in rows:
        items.append(
            {
                "id": int(row["id"]),
                "name": row["title"],
                "amount": int(row["total_amount"]),
                "kind": "snack" if row["category"] == "snack" else "drink",
                "added_at": row["added_at"],
                "can_delete": _can_delete(cur, full, member_id, device_key, row["added_device"] or ""),
            }
        )
    reason = _why_not(cur, full, member_id, device_key)
    _payer, receiver_name = _receiver(full, member_id)
    return {
        "self_items": items,
        "self_add": {
            "allowed": reason is None,
            "reason": reason or "",
            "receiver_name": receiver_name,
            "max_amount": MAX_AMOUNT,
            "left": max(0, MAX_ITEMS - len(rows)),
        },
    }


def _can_delete(cur, full: Dict[str, Any], member_id: int, device_key: str, added_device: str) -> bool:
    key = str(device_key or "")[:64]
    if len(key) < MIN_DEVICE or _device_hash(key) != added_device:
        return False
    reason = _why_not(cur, full, member_id, key)
    return reason in (None, TOO_MANY)


def _touch(cur, session_id: int) -> None:
    cur.execute(
        "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
        (session_id,),
    )


@router.post("/api/public/pay/{token}/items", status_code=201)
def add_self_item(token: str, payload: SelfItemIn, request: Request, x_device_key: Optional[str] = Header(default=None)):
    device = _device_key(x_device_key)
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        session_id, group_id = int(srow["id"]), int(srow["group_id"])
        if not _self_item_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        cur.execute(
            "SELECT 1 FROM session_participants WHERE session_id = ? AND member_id = ?",
            (session_id, payload.member_id),
        )
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail=NOT_MEMBER)
        guard_session(cur, session_id)
        full = _load_session_full(cur, session_id, group_id)
        reason = _why_not(cur, full, payload.member_id, device)
        if reason == TOO_MANY:
            raise HTTPException(status_code=409, detail=TOO_MANY)
        _raise_reason(reason)
        payer_id, _name = _receiver(full, payload.member_id)
        paid_before = _paid_keys(cur, session_id)
        cur.execute(
            """
            INSERT INTO expenses (
                session_id, category, title, split_type, payer_id, total_amount,
                parking_mode, unit_fee, added_by, added_via, added_at, added_device
            ) VALUES (?, ?, ?, 'equal_split', ?, ?, NULL, 0, ?, 'self', ?, ?)
            """,
            (
                session_id,
                "snack" if payload.kind == "snack" else "drink",
                payload.name,
                payer_id,
                int(payload.amount),
                int(payload.member_id),
                now_vn_text(),
                _device_hash(device),
            ),
        )
        expense_id = cur.lastrowid
        cur.execute(
            "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
            (expense_id, payload.member_id),
        )
        _touch(cur, session_id)
        member_name = next(p["name"] for p in full["participants"] if int(p["id"]) == int(payload.member_id))
        _apply_and_check(cur, session_id, group_id, _actor(member_name), paid_before)
        record_monetization_event(cur, "self_item", "add", group_id=group_id)
        return _public_view(cur, srow, payload.member_id, device)


@router.delete("/api/public/pay/{token}/items/{expense_id}")
def delete_self_item(
    token: str,
    expense_id: int,
    request: Request,
    x_device_key: Optional[str] = Header(default=None),
):
    device = _device_key(x_device_key)
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        session_id, group_id = int(srow["id"]), int(srow["group_id"])
        if not _self_item_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        cur.execute(
            "SELECT added_by, added_device, added_via FROM expenses WHERE id = ? AND session_id = ?",
            (expense_id, session_id),
        )
        row = cur.fetchone()
        if not row or str(row["added_via"] or "") != "self":
            raise HTTPException(status_code=404, detail=NOT_ITEM)
        if (row["added_device"] or "") != _device_hash(device):
            raise HTTPException(status_code=403, detail=NOT_YOURS)
        guard_session(cur, session_id)
        full = _load_session_full(cur, session_id, group_id)
        member_id = int(row["added_by"])
        reason = _why_not(cur, full, member_id, device)
        _raise_reason(reason)  # a full list of 6 still allows delete (TOO_MANY is ignored)
        paid_before = _paid_keys(cur, session_id)
        cur.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        _touch(cur, session_id)
        cur.execute("SELECT name FROM members WHERE id = ?", (member_id,))
        named = cur.fetchone()
        _apply_and_check(cur, session_id, group_id, _actor(named["name"] if named else ""), paid_before)
        record_monetization_event(cur, "self_item", "delete", group_id=group_id)
        return _public_view(cur, srow, member_id, device)
