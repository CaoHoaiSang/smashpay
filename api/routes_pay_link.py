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
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

import api.pay_marks as pay_marks
from api import name_claims
from api.deps import _client_ip, _pay_link_limiter, _pay_report_limiter, login_account_id, require_access, require_admin, require_admin_write
from api.ledger import _load_session_full
from api.schemas import FundDeviceIn, PayClaimIn, PayPromiseIn, PayReportIn
from autopay import note_with_code
from api.money_log import _vnd, actor_of
import promises
from database import db_cursor
from monetization import VN_TZ, ascii_note, record_monetization_event, today_vn
from referrals import ensure_ref_code

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_LEN = 10
MAX_PENDING = 2  # "Mình đã chuyển" reports waiting, per transfer
NOT_FOUND = "Link trả tiền không đúng hoặc buổi chơi đã bị xóa. Xin link mới trong nhóm nhé."
# A group younger than this, or with fewer evenings played, gets the "ask first" line.
NEW_GROUP_DAYS = 14
NEW_GROUP_SESSIONS = 3
REPORT_DAYS = 30  # the site owner sees reports from the last 30 days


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


def group_trust(cur, group_id: int) -> Dict[str, Any]:
    """What a stranger holding the pay link can check before sending money: since when the
    group uses the app and how many real evenings (2 people or more, not in the future) it
    has played. Nothing about who is in it."""
    cur.execute("SELECT created_at FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    created = str((row["created_at"] if row else "") or "")[:10]
    today = today_vn()
    cur.execute(
        """
        SELECT COUNT(*) AS n FROM sessions s
        WHERE s.group_id = ? AND s.is_template = 0 AND substr(s.played_at, 1, 10) <= ?
          AND (SELECT COUNT(*) FROM session_participants p WHERE p.session_id = s.id) >= 2
        """,
        (group_id, today.isoformat()),
    )
    sessions = int(cur.fetchone()["n"])
    try:
        age = (today - date.fromisoformat(created)).days
    except ValueError:
        age = 0
    return {
        "since": created[:7],
        "sessions": sessions,
        "new": age < NEW_GROUP_DAYS or sessions < NEW_GROUP_SESSIONS,
    }


def _per_person(total: int, people: int, rounds: bool, shares: Optional[List[int]] = None) -> int:
    """The "~X/người" of the summary line; up to whole thousands when the evening rounds. 0 (the
    line leaves it out) when the shares are not about the same — a guest price, drinks for some:
    "~135.833đ/người" next to one's own 154.000đ reads like a mistake (same rule as the Zalo text)."""
    if shares is not None and (len(shares) != people or min(shares, default=0) <= 0 or max(shares) - min(shares) > 1000):
        return 0
    per = round(total / people) if people else 0
    return -(-per // 1000) * 1000 if rounds else per


def _gather_view(gather: Optional[Dict[str, Any]], me: int) -> Optional[Dict[str, Any]]:
    """GM3–GM5 on the public page: only what concerns the name this phone picked. Someone who
    pays reads whom the money goes back to, someone who is owed reads whether it has arrived,
    the person who gathers reads the total — never who has not paid."""
    if not gather:
        return None
    back = gather["back"]
    out: Dict[str, Any] = {"name": gather["name"], "role": "payer", "back": [b["to_name"] for b in back]}
    if int(gather["member_id"]) == int(me):
        return {**{k: gather[k] for k in ("name", "in_total", "in_paid", "people", "people_paid", "keep")}, "role": "gatherer", "back": back}
    mine = next((b for b in back if int(b["to_member_id"]) == int(me)), None)
    if mine:
        return {**out, "role": "owed", "missing": mine["missing"], "is_paid": mine["is_paid"]}
    return out


def _public_view(cur, srow, me: Optional[int], device_key: str = "") -> Dict[str, Any]:
    session_id, group_id = int(srow["id"]), int(srow["group_id"])
    full = _load_session_full(cur, session_id, group_id)
    session = full["session"]
    people = [{"id": int(p["id"]), "name": p["name"]} for p in full["participants"]]
    people.sort(key=lambda p: (str(p["name"]).lower(), p["id"]))
    ids = {p["id"] for p in people}
    settlements = full["settlements"]
    owing = {int(s["from_member_id"]) for s in settlements if not int(s["is_paid"])}
    # People who have something to send. The person who gathers only passes the money on (GM1–GM5).
    gather = session.get("gather")
    payers = {int(s["from_member_id"]) for s in settlements} - ({gather["member_id"]} if gather else set())
    total = int(full["summary"].get("total_spent") or 0)
    claims = _pending_claims(cur, session_id)
    mine_hash = _device_hash(device_key) if device_key else ""
    today = today_vn()
    cur.execute(
        "SELECT from_member_id, to_member_id, due_on, device_hash FROM pay_promises WHERE session_id = ?",
        (session_id,),
    )
    promised = {(int(r["from_member_id"]), int(r["to_member_id"])): dict(r) for r in cur.fetchall()}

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
            kept = promised.get((me, int(s["to_member_id"])))
            promise = None
            if kept and not int(s["is_paid"]):
                promise = {
                    **(promises.describe(kept["due_on"], today) or {}),
                    "mine": bool(mine_hash) and kept["device_hash"] == mine_hash,
                }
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
                    # Làm tròn tiền chuyển: the share before rounding up (None = not rounded).
                    "exact": s.get("exact"),
                    "is_paid": bool(int(s["is_paid"])),
                    "paid_at": s.get("paid_at"),
                    "note": note_with_code(s.get("pay_code"), transfer_note(session["played_at"], name), 40),
                    "autopay": bool(s.get("pay_code")),
                    "claim": (
                        {"id": claim["id"], "created_at": claim["created_at"], "mine": bool(mine_hash) and claim["device_hash"] == mine_hash}
                        if claim and not int(s["is_paid"])
                        else None
                    ),
                    "promise": promise,
                    # R3: the mark was taken back — by whom, when, why.
                    "unmarked": s.get("unmarked") if not int(s["is_paid"]) else None,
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
            # Their friends see no QR: said to the receiver too (yes / no only, never typed here).
            "receive_no_account": any(not int(s["is_paid"]) and not (s.get("to_bank_id") and s.get("to_account_no")) for s in incoming),
            "gather": _gather_view(gather, me),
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
        # 18/12/2026: "x/y bạn đã trả" counts only people who had to transfer (a receiver
        # has paid nothing); "done" / "people" stay for pages opened before this version.
        "payers": len(payers),
        "paid": len(payers - owing),
        "total": total,
        "per_person": _per_person(
            total, len(people), bool(session.get("rounds")), [int(m["consumed"] or 0) for m in full["summary"]["member_summaries"]]
        ),
        "names": people,
        "me": me_view,
        "trust": group_trust(cur, group_id),
        "promise_options": promises.options(today),
        "promise_max_days": promises.MAX_DAYS,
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


def _open_transfer(cur, session_id: int, group_id: int, frm: int, to: int):
    _load_session_full(cur, session_id, group_id)  # settlements up to date
    cur.execute(
        "SELECT amount, is_paid FROM settlements WHERE session_id = ? AND from_member_id = ? AND to_member_id = ?",
        (session_id, frm, to),
    )
    st = cur.fetchone()
    if not st:
        raise HTTPException(status_code=404, detail="Không còn khoản chuyển này (số tiền buổi chơi vừa đổi). Tải lại trang nhé.")
    if int(st["is_paid"]):
        raise HTTPException(status_code=409, detail="Khoản này đã được đánh dấu là đã trả rồi 🎉")
    return st


@router.post("/api/public/pay/{token}/promise")
def promise_day(token: str, payload: PayPromiseIn, request: Request):
    """"Hẹn ngày chuyển": the person who owes says when. Only the phone that set the day
    changes it; the receiver and host see it in the app. Nothing is sent automatically."""
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        session_id, group_id = int(srow["id"]), int(srow["group_id"])
        _open_transfer(cur, session_id, group_id, payload.from_member_id, payload.to_member_id)
        day = promises.parse_due(payload.due_on, today_vn())
        if not day:
            raise HTTPException(
                status_code=400,
                detail=f"Chọn một ngày từ hôm nay tới {promises.MAX_DAYS} ngày tới nhé.",
            )
        mine = _device_hash(payload.device_key)
        cur.execute(
            "SELECT device_hash FROM pay_promises WHERE session_id = ? AND from_member_id = ? AND to_member_id = ?",
            (session_id, payload.from_member_id, payload.to_member_id),
        )
        row = cur.fetchone()
        if row and row["device_hash"] != mine:
            raise HTTPException(status_code=409, detail="Khoản này đã có ngày hẹn từ một máy khác.")
        if not _pay_link_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        cur.execute(
            """
            INSERT INTO pay_promises (group_id, session_id, from_member_id, to_member_id, due_on, device_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, from_member_id, to_member_id) DO UPDATE SET due_on = excluded.due_on, created_at = excluded.created_at
            """,
            (group_id, session_id, payload.from_member_id, payload.to_member_id, day.isoformat(), mine, _utc_now()),
        )
        kind = next((o["key"] for o in promises.options(today_vn()) if o["due_on"] == day.isoformat()), "other")
        record_monetization_event(cur, "pay_promise", kind, group_id=group_id)
        return _public_view(cur, srow, payload.from_member_id, payload.device_key)


@router.post("/api/public/pay/{token}/promise/cancel")
def cancel_promise(token: str, payload: PayClaimIn):
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        cur.execute(
            "DELETE FROM pay_promises WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND device_hash = ?",
            (int(srow["id"]), payload.from_member_id, payload.to_member_id, _device_hash(payload.device_key)),
        )
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không tìm thấy ngày hẹn này trên máy của bạn.")
        return _public_view(cur, srow, payload.from_member_id, payload.device_key)


def _ip_hash(ip: str) -> str:
    return hashlib.sha256(f"pay-report:{ip}".encode()).hexdigest()[:16]


@router.post("/api/public/pay/{token}/report")
def report_pay_page(token: str, payload: PayReportIn, request: Request):
    """"Báo cáo trang này": goes to the site owner only. It changes nothing on the page and
    nothing in the group, so a bored member cannot use it to hurt a host."""
    if not _pay_report_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn đã báo nhiều lần rồi. Cảm ơn bạn!")
    with db_cursor() as cur:
        srow = _session_by_token(cur, token)
        cur.execute(
            "INSERT OR IGNORE INTO pay_reports (group_id, session_id, ip_hash, reason, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                int(srow["group_id"]),
                int(srow["id"]),
                _ip_hash(_client_ip(request)),
                payload.reason,
                datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        if cur.rowcount:
            record_monetization_event(cur, "pay_report", payload.reason, group_id=int(srow["group_id"]))
    return {"ok": True}


# ---------- Chủ web: trang trả tiền bị báo cáo (tab Việc cần làm) ----------
# Grouped by group: name (exact, so "Xoá một nhóm" can find it), since when, evenings
# played, how many phones reported and why. No IP, no device, no member names.


def _reported_groups(cur) -> List[Dict[str, Any]]:
    since = (today_vn() - timedelta(days=REPORT_DAYS)).isoformat()
    cur.execute(
        """
        SELECT r.group_id, r.reason, COUNT(DISTINCT r.ip_hash) AS n, MAX(r.created_at) AS last_at,
               g.name AS group_name
        FROM pay_reports r JOIN groups g ON g.id = r.group_id
        WHERE r.created_at >= ?
        GROUP BY r.group_id, r.reason
        """,
        (since,),
    )
    out: Dict[int, Dict[str, Any]] = {}
    for r in cur.fetchall():
        gid = int(r["group_id"])
        item = out.setdefault(gid, {"group_id": gid, "group_name": r["group_name"], "reasons": {}, "last_at": r["last_at"]})
        item["reasons"][r["reason"]] = int(r["n"])
        item["last_at"] = max(item["last_at"], r["last_at"])
    for gid, item in out.items():
        cur.execute(
            "SELECT COUNT(DISTINCT ip_hash) AS n, COUNT(DISTINCT session_id) AS evenings FROM pay_reports WHERE group_id = ? AND created_at >= ?",
            (gid, since),
        )
        row = cur.fetchone()
        item["reports"] = int(row["n"])
        item["evenings"] = int(row["evenings"])
        item.update(group_trust(cur, gid))
    items = sorted(out.values(), key=lambda i: i["last_at"], reverse=True)
    return sorted(items, key=lambda i: i["reports"], reverse=True)


@router.get("/api/admin/pay-reports")
def admin_pay_reports(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return {"items": _reported_groups(cur), "days": REPORT_DAYS}


@router.post("/api/admin/pay-reports/{group_id}/dismiss")
def admin_pay_reports_dismiss(group_id: int, _: str = Depends(require_admin_write)):
    """Checked, the group is fine: forget its reports."""
    with db_cursor() as cur:
        cur.execute("DELETE FROM pay_reports WHERE group_id = ?", (group_id,))
        if cur.rowcount:
            record_monetization_event(cur, "pay_report", "admin_dismiss", group_id=group_id)
        return {"items": _reported_groups(cur)}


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


def _answerer(cur, access: Dict[str, Any], request: Request, claim) -> bool:
    """R1–R4: the person the money went to (logged in, name approved), the Trưởng or Phó nhóm.
    True when it is the receiver's own login (rà 20/12/2026, F12: only that is proof for prizes)."""
    cur.execute("SELECT name FROM members WHERE id = ?", (claim["to_member_id"],))
    row = cur.fetchone()
    account_id = login_account_id(request)
    pay_marks.ensure_can_mark(cur, access, account_id, int(claim["to_member_id"]), row["name"] if row else "")
    return bool(account_id) and pay_marks.verified_member(cur, int(access["group_id"]), account_id) == int(claim["to_member_id"])


@router.post("/api/settlements/{settlement_id}/claim", status_code=201)
def report_paid_in_app(settlement_id: int, payload: FundDeviceIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """R2: "Mình đã chuyển" from the app, like the pay page. The receiver (or the Trưởng /
    Phó nhóm) answers Đã nhận / Chưa thấy; nothing is marked paid here."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            "SELECT st.session_id FROM settlements st JOIN sessions s ON s.id = st.session_id WHERE st.id = ? AND s.group_id = ?",
            (settlement_id, group_id),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không còn khoản chuyển này (số tiền buổi chơi vừa đổi). Tải lại nhé.")
        session_id = int(row["session_id"])
        _load_session_full(cur, session_id, group_id)
        cur.execute("SELECT from_member_id, to_member_id, amount, is_paid FROM settlements WHERE id = ?", (settlement_id,))
        st = cur.fetchone()
        if not st:
            raise HTTPException(status_code=404, detail="Số tiền buổi chơi vừa đổi. Xem lại phần của bạn rồi báo lại nhé.")
        if int(st["is_paid"]):
            raise HTTPException(status_code=409, detail="Khoản này đã được đánh dấu là đã trả rồi 🎉")
        cur.execute(
            "SELECT COUNT(*) FROM settlement_claims WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND status = 'pending'",
            (session_id, st["from_member_id"], st["to_member_id"]),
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
            (group_id, session_id, st["from_member_id"], st["to_member_id"], int(st["amount"]), _device_hash(payload.device_key), _utc_now()),
        )
        record_monetization_event(cur, "pay_link", "claim_app", group_id=group_id)
        return _load_session_full(cur, session_id, group_id)


@router.post("/api/settlement-claims/{claim_id}/confirm")
def confirm_report(claim_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """Money arrived: mark the transfer paid at the time of the report."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        claim = _group_claim(cur, claim_id, group_id)
        by_receiver = _answerer(cur, access, request, claim)
        session_id = int(claim["session_id"])
        _load_session_full(cur, session_id, group_id)
        # The costs may have grown since the report: confirming would mark the bigger amount
        # paid while only the reported one was sent (18/12/2026).
        cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS due FROM settlements WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND is_paid = 0",
            (session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        due = int(cur.fetchone()["due"] or 0)
        if due > int(claim["amount"] or 0):
            raise HTTPException(
                status_code=409,
                detail=f"Lúc báo đã chuyển, phần này là {_vnd(int(claim['amount'] or 0))}; giờ là {_vnd(due)} vì chi phí vừa đổi. "
                "Xem tiền về bao nhiêu rồi đánh dấu tay, hoặc bấm “Chưa thấy” để người đó chuyển nốt.",
            )
        cur.execute(
            "SELECT id FROM settlements WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND is_paid = 0",
            (session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        waiting, to_id = cur.fetchall(), int(claim["to_member_id"])
        account_id = login_account_id(request)
        by = pay_marks.helper_name(
            cur, access, account_id, pay_marks.mark_role(cur, access, account_id, to_id), to_id, request.headers.get("x-smashpay-me") or ""
        )
        for st in waiting:
            pay_marks.stamp(cur, int(st["id"]), access, by)
        cur.execute(
            "UPDATE settlements SET is_paid = 1, paid_at = ? WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND is_paid = 0",
            (claim["created_at"], session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        pay_marks.clear_unmark(cur, session_id, int(claim["from_member_id"]), int(claim["to_member_id"]))
        cur.execute(
            "UPDATE settlement_claims SET status = 'done', resolved_at = ?, by_receiver = ? WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND status = 'pending'",
            (_utc_now(), 1 if by_receiver else 0, session_id, claim["from_member_id"], claim["to_member_id"]),
        )
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        record_monetization_event(cur, "pay_link", "confirm", group_id=group_id)
        return _load_session_full(cur, session_id, group_id, actor=actor_of(access))


@router.post("/api/settlement-claims/{claim_id}/dismiss")
def dismiss_report(claim_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """"Chưa thấy tiền": the report goes away, the transfer stays open."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        claim = _group_claim(cur, claim_id, group_id)
        _answerer(cur, access, request, claim)
        cur.execute(
            "UPDATE settlement_claims SET status = 'dismissed', resolved_at = ? WHERE id = ?",
            (_utc_now(), claim_id),
        )
        return _load_session_full(cur, int(claim["session_id"]), group_id)
