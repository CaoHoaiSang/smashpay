"""Trang trả tiền of one evening (/?tra=<token>): the link at the end of the Zalo message.

Anyone in the group chat, members of the app or not (a guest who came once), opens it,
picks their own name and sees only what *they* have to transfer: to whom, how much, a
VietQR, and copy buttons for the account number, the amount (digits only) and a short
transfer note. "Mình đã chuyển" files a report (settlement_claims) that any device of
the group confirms in one tap, which marks the transfer paid at the time of the report.
A report never marks anything paid by itself: someone outside the app must not be able
to clear a debt. The money goes straight to the receiver; the app never holds it.

The page shows no list of who has not paid: only "x/y bạn đã xong" and each person's
own transfers. The phone remembers which name it picked (localStorage), nothing more.
"""

import hashlib
import secrets
import string
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from api import name_claims
from api.deps import _client_ip, _pay_link_limiter, require_access
from api.ledger import _load_session_full
from api.schemas import FundDeviceIn, PayClaimIn
from autopay import note_with_code
from api.money_log import actor_of
from database import db_cursor
from monetization import ascii_note, record_monetization_event
from referrals import ensure_ref_code

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_LEN = 10
MAX_PENDING = 2  # "Mình đã chuyển" reports waiting, per transfer
NOT_FOUND = "Link trả tiền không đúng hoặc buổi chơi đã bị xóa. Xin link mới trong nhóm nhé."


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _device_hash(key: str) -> str:
    return hashlib.sha256(str(key or "").encode()).hexdigest()[:16]


def transfer_note(played_at: str, from_name: str) -> str:
    """Short transfer note with the evening's code: "CL 1312 Thao" (day + month)."""
    day = str(played_at or "")[:10]
    code = f"{day[8:10]}{day[5:7]}" if len(day) == 10 else ""
    return ascii_note(f"CL {code} {from_name}".replace("  ", " "), 25)


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(TOKEN_LEN))
        cur.execute("SELECT 1 FROM sessions WHERE pay_token = ?", (token,))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được link trả tiền. Thử lại.")


@router.post("/api/sessions/{session_id}/pay-link")
def make_pay_link(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    """The evening's public pay link, created on first use and then kept."""
    with db_cursor() as cur:
        cur.execute(
            "SELECT id, pay_token FROM sessions WHERE id = ? AND group_id = ? AND is_template = 0",
            (session_id, access["group_id"]),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi chơi.")
        token = row["pay_token"]
        if not token:
            token = _new_token(cur)
            cur.execute("UPDATE sessions SET pay_token = ? WHERE id = ?", (token, session_id))
        return {"token": token}


def _session_by_token(cur, token: str):
    code = str(token or "").strip().upper()
    if len(code) != TOKEN_LEN or not code.isalnum():
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    cur.execute(
        """
        SELECT s.id, s.group_id, g.name AS group_name FROM sessions s
        JOIN groups g ON g.id = s.group_id
        WHERE s.pay_token = ? AND s.is_template = 0
        """,
        (code,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return row


def _pending_claims(cur, session_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT id, from_member_id, to_member_id, amount, created_at, device_hash FROM settlement_claims WHERE session_id = ? AND status = 'pending' ORDER BY id",
        (session_id,),
    )
    return [dict(r) for r in cur.fetchall()]


def _public_view(cur, srow, me: Optional[int], device_key: str = "") -> Dict[str, Any]:
    session_id, group_id = int(srow["id"]), int(srow["group_id"])
    full = _load_session_full(cur, session_id, group_id)
    session = full["session"]
    people = [{"id": int(p["id"]), "name": p["name"]} for p in full["participants"]]
    people.sort(key=lambda p: (str(p["name"]).lower(), p["id"]))
    ids = {p["id"] for p in people}
    settlements = full["settlements"]
    owing = {int(s["from_member_id"]) for s in settlements if not int(s["is_paid"])}
    total = int(full["summary"].get("total_spent") or 0)
    claims = _pending_claims(cur, session_id)
    mine_hash = _device_hash(device_key) if device_key else ""

    me_view = None
    if me is not None and (me in ids or any(int(s["from_member_id"]) == me or int(s["to_member_id"]) == me for s in settlements)):
        name = next((p["name"] for p in people if p["id"] == me), "")
        if not name:
            cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (me, group_id))
            r = cur.fetchone()
            name = r["name"] if r else ""
        share = next((m for m in full["summary"]["member_summaries"] if int(m["member_id"]) == me), {})
        pays = []
        notes = name_claims.account_notes(cur, group_id, [s["to_member_id"] for s in settlements if int(s["from_member_id"]) == me])
        for s in settlements:
            if int(s["from_member_id"]) != me:
                continue
            about = notes.get(int(s["to_member_id"]), {})
            claim = next(
                (c for c in claims if c["from_member_id"] == me and c["to_member_id"] == int(s["to_member_id"])),
                None,
            )
            pays.append(
                {
                    "to_member_id": int(s["to_member_id"]),
                    "to_name": s["to_name"],
                    "bank_id": s.get("to_bank_id") or "",
                    "account_no": s.get("to_account_no") or "",
                    "account_name": s.get("to_account_name") or "",
                    # Whose word this number is, and whether it changed this week.
                    "account_self": bool(about.get("self")),
                    "account_changed": about.get("changed") or "",
                    "amount": int(s["amount"]),
                    "is_paid": bool(int(s["is_paid"])),
                    "paid_at": s.get("paid_at"),
                    "note": note_with_code(s.get("pay_code"), transfer_note(session["played_at"], name), 40),
                    "autopay": bool(s.get("pay_code")),
                    "claim": (
                        {"id": claim["id"], "created_at": claim["created_at"], "mine": bool(mine_hash) and claim["device_hash"] == mine_hash}
                        if claim and not int(s["is_paid"])
                        else None
                    ),
                }
            )
        incoming = [s for s in settlements if int(s["to_member_id"]) == me]
        me_view = {
            "member_id": me,
            "name": name,
            "consumed": int(share.get("consumed") or 0),
            "pays": pays,
            "receive_count": len(incoming),
            "receive_total": sum(int(s["amount"]) for s in incoming),
            "receive_open": sum(int(s["amount"]) for s in incoming if not int(s["is_paid"])),
        }
    # Drinks/snacks this person added from the pay page. Only their own rows.
    extra: Dict[str, Any] = {}
    if me_view is not None:
        from api.routes_self_items import self_pay_extra

        extra = self_pay_extra(cur, full, int(me), str(device_key or "")[:64])
    return {
        "group_name": srow["group_name"],
        "ref_code": ensure_ref_code(cur, group_id),
        "session": {"title": session["title"], "played_at": session["played_at"], "status": session["status"]},
        "people": len(people),
        "done": len(ids - owing),
        "total": total,
        "per_person": round(total / len(people)) if people else 0,
        "names": people,
        "me": me_view,
        **extra,
    }


@router.get("/api/public/pay/{token}")
def public_pay(token: str, me: Optional[int] = Query(default=None), x_device_key: Optional[str] = Header(default=None)):
    # The device key travels in a header, never in the URL (it would end up in logs).
    with db_cursor() as cur:
        return _public_view(cur, _session_by_token(cur, token), me, str(x_device_key or "")[:64])


@router.post("/api/public/pay/{token}/claims", status_code=201)
def report_paid(token: str, payload: PayClaimIn, request: Request):
    """"Mình đã chuyển": tell the group; a device of the group confirms it."""
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        session_id, group_id = int(srow["id"]), int(srow["group_id"])
        _load_session_full(cur, session_id, group_id)  # settlements up to date
        cur.execute(
            "SELECT amount, is_paid FROM settlements WHERE session_id = ? AND from_member_id = ? AND to_member_id = ?",
            (session_id, payload.from_member_id, payload.to_member_id),
        )
        st = cur.fetchone()
        if not st:
            raise HTTPException(status_code=404, detail="Không còn khoản chuyển này (số tiền buổi chơi vừa đổi). Tải lại trang nhé.")
        if int(st["is_paid"]):
            raise HTTPException(status_code=409, detail="Khoản này đã được đánh dấu là đã trả rồi 🎉")
        cur.execute(
            "SELECT COUNT(*) FROM settlement_claims WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND status = 'pending'",
            (session_id, payload.from_member_id, payload.to_member_id),
        )
        if int(cur.fetchone()[0]) >= MAX_PENDING:
            raise HTTPException(status_code=409, detail="Bạn đã báo rồi — chờ người nhận kiểm tra tài khoản và xác nhận nhé.")
        if not _pay_link_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        cur.execute(
            """
            INSERT INTO settlement_claims (group_id, session_id, from_member_id, to_member_id, amount, device_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, session_id, payload.from_member_id, payload.to_member_id, int(st["amount"]), _device_hash(payload.device_key), _utc_now()),
        )
        record_monetization_event(cur, "pay_link", "claim", group_id=group_id)
        return _public_view(cur, srow, payload.from_member_id, payload.device_key)


@router.post("/api/public/pay/{token}/claims/{claim_id}/cancel")
def cancel_report(token: str, claim_id: int, payload: FundDeviceIn, me: Optional[int] = Query(default=None)):
    """Only the phone that sent the report can take it back."""
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        cur.execute(
            "DELETE FROM settlement_claims WHERE id = ? AND session_id = ? AND status = 'pending' AND device_hash = ?",
            (claim_id, int(srow["id"]), _device_hash(payload.device_key)),
        )
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không tìm thấy lần báo này trên máy của bạn.")
        return _public_view(cur, srow, me, payload.device_key)


# ---------- Group side (in the app) ----------


def _group_claim(cur, claim_id: int, group_id: int):
    cur.execute(
        "SELECT * FROM settlement_claims WHERE id = ? AND group_id = ? AND status = 'pending'",
        (claim_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Lần báo này đã được xử lý hoặc không còn.")
    return row


@router.post("/api/settlement-claims/{claim_id}/confirm")
def confirm_report(claim_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Money arrived: mark the transfer paid at the time of the report."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        claim = _group_claim(cur, claim_id, group_id)
        session_id = int(claim["session_id"])
        _load_session_full(cur, session_id, group_id)
        cur.execute(
            "UPDATE settlements SET is_paid = 1, paid_at = ? WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND is_paid = 0",
            (claim["created_at"], session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        cur.execute(
            "UPDATE settlement_claims SET status = 'done', resolved_at = ? WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND status = 'pending'",
            (_utc_now(), session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        record_monetization_event(cur, "pay_link", "confirm", group_id=group_id)
        return _load_session_full(cur, session_id, group_id, actor=actor_of(access))


@router.post("/api/settlement-claims/{claim_id}/dismiss")
def dismiss_report(claim_id: int, access: Dict[str, Any] = Depends(require_access)):
    """"Chưa thấy tiền": the report goes away, the transfer stays open."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        claim = _group_claim(cur, claim_id, group_id)
        cur.execute(
            "UPDATE settlement_claims SET status = 'dismissed', resolved_at = ? WHERE id = ?",
            (_utc_now(), claim_id),
        )
        return _load_session_full(cur, int(claim["session_id"]), group_id)
