"""Sổ quỹ link (/?quy=<token>): one message to the whole Zalo group, yet each person
sees only their own fund.

Whoever opens the link picks their own name once. From then on that phone shows only
that member's balance, history and a VietQR for the amount they should pay, and:
- a phone keeps one name (it cannot switch to look at someone else),
- a name opened on one phone cannot be opened on another,
- the names list never shows amounts and is sorted by name (not by who owes most).
If someone picked the wrong name, the holder taps "Mở lại" in the app (fund_viewers row
deleted) and the phones pick again. A new link ("Đổi link") drops every pick.

"Mình đã chuyển" records a report (fund_claims) the holder confirms in one tap, which
writes the deposit. The app never touches the money: it goes straight to the holder.
"""

import secrets
import string
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from api.deps import _client_ip, _fund_link_limiter, require_access
from api.routes_fund import _overview, _require_edit
from api.schemas import FundClaimConfirmIn, FundDeviceIn, FundPaidIn, FundPickIn, FundShareIn
from autopay import note_with_code
from database import db_cursor
from monetization import VN_TZ, ascii_note, record_monetization_event, today_vn

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_LEN = 10
MAX_PENDING = 3  # "Mình đã chuyển" reports waiting for the holder, per member
HISTORY_LIMIT = 40
NOT_FOUND = "Link sổ quỹ không đúng hoặc đã được đổi. Xin link mới trong nhóm nhé."


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def fund_transfer_note(member_id: int, name: str) -> str:
    """Transfer content for a member's fund payment: "QUY<id> <NAME>" in plain ASCII.
    Member ids are unique across groups, so the code alone tells whose money it is."""
    return ascii_note(f"QUY{int(member_id)} {name}".upper(), 25)


# ---------- Group side (in the app) ----------


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(TOKEN_LEN))
        cur.execute("SELECT 1 FROM fund_settings WHERE share_token = ?", (token,))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được link sổ quỹ. Thử lại.")


@router.post("/api/fund/share")
def share_fund(payload: FundShareIn, access: Dict[str, Any] = Depends(require_access)):
    """Create the group's Sổ quỹ link (or a new one: the old link stops working and every
    phone picks its name again)."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT share_token FROM fund_settings WHERE group_id = ?", (group_id,))
        row = cur.fetchone()
        if row and row["share_token"] and not payload.reset:
            return _overview(cur, access)
        token = _new_token(cur)
        cur.execute(
            """
            INSERT INTO fund_settings (group_id, share_token) VALUES (?, ?)
            ON CONFLICT(group_id) DO UPDATE SET share_token = excluded.share_token
            """,
            (group_id, token),
        )
        if payload.reset:
            cur.execute("DELETE FROM fund_viewers WHERE group_id = ?", (group_id,))
        record_monetization_event(cur, "fund_link", "reset" if payload.reset else "create", group_id=group_id)
        return _overview(cur, access)


@router.delete("/api/fund/viewers/{member_id}")
def reopen_member(member_id: int, access: Dict[str, Any] = Depends(require_access)):
    """"Mở lại": forget which phone opened this member's fund (picked the wrong name,
    new phone). Both the phone and the name are free to pick again."""
    with db_cursor() as cur:
        cur.execute("DELETE FROM fund_viewers WHERE group_id = ? AND member_id = ?", (access["group_id"], member_id))
        return _overview(cur, access)


def _pending_claim(cur, claim_id: int, group_id: int):
    cur.execute(
        "SELECT id, member_id, amount, status FROM fund_claims WHERE id = ? AND group_id = ?",
        (claim_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy lần báo chuyển này.")
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail="Lần báo chuyển này đã được xử lý.")
    return row


@router.post("/api/fund/claims/{claim_id}/confirm")
def confirm_claim(claim_id: int, payload: FundClaimConfirmIn, access: Dict[str, Any] = Depends(require_access)):
    """The holder saw the money arrive: write it as a deposit (amount may be corrected)."""
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        claim = _pending_claim(cur, claim_id, group_id)
        amount = int(payload.amount or claim["amount"])
        cur.execute(
            "INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date) VALUES (?, ?, 'deposit', ?, ?, ?)",
            (group_id, claim["member_id"], amount, "Báo đã chuyển qua link sổ quỹ", today_vn().isoformat()),
        )
        entry_id = cur.lastrowid
        cur.execute("UPDATE fund_claims SET status = 'done', amount = ?, entry_id = ? WHERE id = ?", (amount, entry_id, claim_id))
        record_monetization_event(cur, "fund_entry", "deposit", group_id=group_id)
        record_monetization_event(cur, "fund_link", "confirm", group_id=group_id)
        return _overview(cur, access)


@router.post("/api/fund/claims/{claim_id}/dismiss")
def dismiss_claim(claim_id: int, access: Dict[str, Any] = Depends(require_access)):
    """The money did not arrive (or was already written): drop the report."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        _pending_claim(cur, claim_id, group_id)
        cur.execute("UPDATE fund_claims SET status = 'dismissed' WHERE id = ?", (claim_id,))
        return _overview(cur, access)


# ---------- Public link ----------


def _group_by_token(cur, token: str):
    code = str(token or "").strip().upper()
    if len(code) != TOKEN_LEN or not code.isalnum():
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    cur.execute(
        """
        SELECT g.id, g.name, g.plan, g.pro_until FROM fund_settings fs
        JOIN groups g ON g.id = fs.group_id
        WHERE fs.share_token = ?
        """,
        (code,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return row


def _device_member(cur, group_id: int, device_key: Optional[str]) -> Optional[int]:
    key = str(device_key or "")
    if len(key) < 16:
        return None
    cur.execute("SELECT member_id FROM fund_viewers WHERE group_id = ? AND device_key = ?", (group_id, key[:64]))
    row = cur.fetchone()
    return int(row["member_id"]) if row else None


def _statement(cur, group_id: int, member: Dict[str, Any], code: Optional[str] = None) -> Dict[str, Any]:
    mid = int(member["member_id"])
    cur.execute(
        """
        SELECT f.kind, f.amount, f.entry_date, f.note, f.session_id, s.title
        FROM fund_entries f LEFT JOIN sessions s ON s.id = f.session_id
        WHERE f.group_id = ? AND f.member_id = ?
        ORDER BY f.entry_date DESC, f.id DESC LIMIT ?
        """,
        (group_id, mid, HISTORY_LIMIT),
    )
    history = [
        {
            "kind": r["kind"] if not r["session_id"] else "session",
            "amount": int(r["amount"]),
            "date": r["entry_date"],
            "title": r["title"] or "",
            "note": r["note"] if not r["session_id"] else "",
        }
        for r in cur.fetchall()
    ]
    cur.execute(
        """
        SELECT id, amount, status, created_at FROM fund_claims
        WHERE group_id = ? AND member_id = ?
          AND (status = 'pending' OR (status = 'done' AND created_at >= datetime('now', 'localtime', '-14 days')))
        ORDER BY id DESC LIMIT 6
        """,
        (group_id, mid),
    )
    claims = [dict(r) for r in cur.fetchall()]
    return {
        "member_id": mid,
        "name": member["name"],
        "balance": int(member.get("balance") or 0),
        "deposited": int(member.get("deposited") or 0),
        "status": member.get("status") or "ok",
        "avg_cost": int(member.get("avg_cost") or 0),
        "need": int(member.get("need") or 0),
        "suggest": int(member.get("suggest") or 0),
        "transfer_note": note_with_code(code, fund_transfer_note(mid, member["name"]), 40),
        "history": history,
        "pending": [c for c in claims if c["status"] == "pending"],
        "confirmed": [c for c in claims if c["status"] == "done"][:2],
    }


def _public_view(cur, group, device_key: Optional[str]) -> Dict[str, Any]:
    group_id = int(group["id"])
    overview = _overview(cur, {"group_id": group_id, "plan": group["plan"], "pro_until": group["pro_until"]})
    cur.execute("SELECT member_id FROM fund_viewers WHERE group_id = ?", (group_id,))
    taken = {int(r["member_id"]) for r in cur.fetchall()}
    mine = _device_member(cur, group_id, device_key)

    cur.execute("SELECT id, name FROM members WHERE group_id = ? AND is_active = 1 ORDER BY name COLLATE NOCASE", (group_id,))
    active = [dict(r) for r in cur.fetchall()]
    # Names only, alphabetical: the list must not hint at who owes what.
    names = [{"id": int(m["id"]), "name": m["name"], "taken": int(m["id"]) in taken and int(m["id"]) != mine} for m in active]

    rows = {int(m["member_id"]): m for m in overview["members"]}
    active_rows = [rows.get(int(m["id"]), {"status": "ok"}) for m in active]
    o = overview.get("outlook") or {}
    me = None
    if mine is not None:
        member = rows.get(mine)
        if member is None:
            cur.execute("SELECT id, name FROM members WHERE id = ? AND group_id = ?", (mine, group_id))
            r = cur.fetchone()
            member = {"member_id": mine, "name": r["name"] if r else "", "balance": 0}
        me = _statement(cur, group_id, member, overview.get("pay_codes", {}).get(int(member["member_id"])))
        cur.execute(
            "UPDATE fund_viewers SET last_seen_at = ? WHERE group_id = ? AND member_id = ?",
            (_now_vn(), group_id, mine),
        )
    holder = overview.get("holder")
    return {
        "group_name": group["name"],
        "holder": {k: holder[k] for k in ("name", "bank_id", "account_no", "account_name")} if holder else None,
        "monthly_amount": overview.get("monthly_amount") or 0,
        "names": names,
        "summary": {
            "cash": overview["cash"],
            "avg_session_cost": o.get("avg_session_cost") or 0,
            "sessions_left": o.get("sessions_left"),
            "low": bool(o.get("low")),
            "ready": sum(1 for r in active_rows if r.get("status") == "ok"),
            "people": len(active_rows),
        },
        "me": me,
    }


@router.get("/api/public/fund/{token}")
def public_fund(token: str, x_device_key: Optional[str] = Header(default=None)):
    with db_cursor() as cur:
        return _public_view(cur, _group_by_token(cur, token), x_device_key)


@router.post("/api/public/fund/{token}/me")
def pick_name(token: str, payload: FundPickIn, request: Request):
    """This phone is <member>: from now on it sees only that member's fund."""
    with db_cursor() as cur:
        group = _group_by_token(cur, token)
        group_id = int(group["id"])
        mine = _device_member(cur, group_id, payload.device_key)
        if mine is not None and mine != payload.member_id:
            raise HTTPException(
                status_code=409,
                detail="Máy này đã mở sổ quỹ của một người khác. Mỗi máy chỉ xem được 1 người — chọn nhầm thì nhờ thủ quỹ bấm “Mở lại”.",
            )
        if mine is None:
            cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ? AND is_active = 1", (payload.member_id, group_id))
            member = cur.fetchone()
            if not member:
                raise HTTPException(status_code=400, detail="Tên này không có trong nhóm.")
            cur.execute("SELECT 1 FROM fund_viewers WHERE group_id = ? AND member_id = ?", (group_id, payload.member_id))
            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail=f"Sổ quỹ của {member['name']} đã được mở trên một máy khác. Nếu không phải bạn mở, nhờ thủ quỹ bấm “Mở lại”.",
                )
            if not _fund_link_limiter.hit(_client_ip(request)):
                raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
            cur.execute(
                "INSERT INTO fund_viewers (group_id, member_id, device_key, claimed_at, last_seen_at) VALUES (?, ?, ?, ?, ?)",
                (group_id, payload.member_id, payload.device_key, _now_vn(), _now_vn()),
            )
            record_monetization_event(cur, "fund_link", "claim", group_id=group_id)
        return _public_view(cur, group, payload.device_key)


@router.post("/api/public/fund/{token}/me/paid", status_code=201)
def report_paid(token: str, payload: FundPaidIn, request: Request):
    """"Mình đã chuyển": tell the holder, who confirms it in the app."""
    with db_cursor() as cur:
        group = _group_by_token(cur, token)
        group_id = int(group["id"])
        mine = _device_member(cur, group_id, payload.device_key)
        if mine is None:
            raise HTTPException(status_code=403, detail="Hãy chọn tên của bạn trước.")
        cur.execute("SELECT COUNT(*) FROM fund_claims WHERE group_id = ? AND member_id = ? AND status = 'pending'", (group_id, mine))
        if int(cur.fetchone()[0]) >= MAX_PENDING:
            raise HTTPException(status_code=409, detail="Bạn đã báo mấy lần rồi — chờ thủ quỹ kiểm tra tài khoản và xác nhận nhé.")
        if not _fund_link_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        cur.execute(
            "INSERT INTO fund_claims (group_id, member_id, amount, created_at) VALUES (?, ?, ?, ?)",
            (group_id, mine, payload.amount, _now_vn()),
        )
        record_monetization_event(cur, "fund_link", "paid", group_id=group_id)
        return _public_view(cur, group, payload.device_key)


@router.post("/api/public/fund/{token}/me/paid/{claim_id}/cancel")
def cancel_paid(token: str, claim_id: int, payload: FundDeviceIn):
    with db_cursor() as cur:
        group = _group_by_token(cur, token)
        group_id = int(group["id"])
        mine = _device_member(cur, group_id, payload.device_key)
        if mine is None:
            raise HTTPException(status_code=403, detail="Hãy chọn tên của bạn trước.")
        cur.execute(
            "DELETE FROM fund_claims WHERE id = ? AND group_id = ? AND member_id = ? AND status = 'pending'",
            (claim_id, group_id, mine),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Lần báo này đã được thủ quỹ xử lý.")
        return _public_view(cur, group, payload.device_key)
