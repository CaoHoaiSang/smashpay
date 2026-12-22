"""Tự đánh dấu khi tiền về: SePay webhooks mark transfers paid as the money arrives.

Flow: the group owner picks the member whose bank account receives the money (thủ quỹ,
người hay ứng tiền sân) → the app makes a webhook URL + API key → that member links the
account on my.sepay.vn and adds the webhook. From then on every note the app writes for
money going to that member starts with a code "SP" + 8 digits (api/paycodes.py), and a
transfer carrying the code marks the transfer of the session, the debt across sessions,
the fund deposit, the sign-up deposit or the open tournament fee as paid.

Privacy: only transfers that carry one of our codes are stored, and only the amount, the
time, the code and what was marked. The bank's description, the balance and the sender's
account are never stored (Luật Bảo vệ dữ liệu cá nhân 91/2025).
"""

import json
import os
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Dict, Tuple

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from api import fund_confirm
from api.deps import _autopay_failures, _client_ip, require_access, require_leader
from api.ledger import _load_session_full, _outstanding_debts
from api.paycodes import now_vn
from api.routes_fund import _fund_access, _settings
from api.routes_pro import _selling
from api.schemas import AutopayHookIn
from autopay import check_auth, cover_oldest, find_codes, parse_amount, same_account
from api.money_log import SEPAY_ACTOR
from database import db_cursor
from monetization import feature_on, pro_is_active, pro_settings, record_monetization_event, today_vn
from open_tour import entry_name, pay_cover

router = APIRouter()

DEFAULT_PUBLIC_URL = "https://smashpay.bot-keep.xyz"
MAX_BODY = 16384
EVENTS_SHOWN = 15
MAX_DEBT_SESSIONS = 60
NOT_FOUND = "Không tìm thấy kết nối."


def _public_url() -> str:
    url = os.environ.get("SMASHPAY_PUBLIC_URL", "").strip().rstrip("/")
    return url if url.startswith("https://") else DEFAULT_PUBLIC_URL


def _vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def _short_date(iso: str) -> str:
    parts = str(iso or "")[:10].split("-")
    return f"{parts[2]}/{parts[1]}" if len(parts) == 3 else ""


def _access_gate(plan: Any, pro_until: Any) -> Dict[str, bool]:
    """Đợt 8.10: new connections wait for the site owner's switch `features.autopay` (off by
    default); groups already connected keep working, so nobody's set-up breaks."""
    pro = pro_settings()
    pro_only = bool(pro.get("autopay_pro_only")) and _selling(pro)
    return {
        "enabled": feature_on("autopay"),
        "pro_only": pro_only,
        "can_use": (not pro_only) or pro_is_active(plan, pro_until),
    }


# ---------- Group: connect a receiving member ----------


def _overview(cur, access: Dict[str, Any]) -> Dict[str, Any]:
    group_id = access["group_id"]
    # The webhook link and API key move money marks: Trưởng nhóm only (18/12/2026), like
    # connecting / rotating / disconnecting (require_leader).
    is_owner = access.get("role") == "owner" and bool(access.get("is_leader"))
    cur.execute(
        """
        SELECT h.id, h.member_id, h.hook_token, h.api_key, h.created_at, h.last_event_at,
               m.name, m.bank_id, m.account_no
        FROM bank_hooks h JOIN members m ON m.id = h.member_id
        WHERE h.group_id = ? ORDER BY h.id
        """,
        (group_id,),
    )
    hooks = []
    for r in cur.fetchall():
        hook = {
            "id": int(r["id"]),
            "member_id": int(r["member_id"]),
            "name": r["name"],
            "bank_id": r["bank_id"] or "",
            "account_tail": str(r["account_no"] or "")[-4:],
            "created_at": r["created_at"],
            "last_event_at": r["last_event_at"],
        }
        if is_owner:
            hook["webhook_url"] = f"{_public_url()}/api/hooks/sepay/{r['hook_token']}"
            hook["api_key"] = r["api_key"]
        hooks.append(hook)
    linked = {h["member_id"] for h in hooks}
    cur.execute(
        """
        SELECT id, name, bank_id, account_no FROM members
        WHERE group_id = ? AND is_active = 1 AND TRIM(COALESCE(account_no, '')) != ''
        ORDER BY name COLLATE NOCASE
        """,
        (group_id,),
    )
    receivers = [
        {"member_id": int(r["id"]), "name": r["name"], "bank_id": r["bank_id"] or "", "account_tail": str(r["account_no"])[-4:]}
        for r in cur.fetchall()
        if int(r["id"]) not in linked
    ]
    cur.execute(
        """
        SELECT e.received_at, e.amount, e.result, e.detail, m.name
        FROM bank_events e JOIN bank_hooks h ON h.id = e.hook_id JOIN members m ON m.id = h.member_id
        WHERE e.group_id = ? AND e.result != 'pending'
        ORDER BY e.id DESC LIMIT ?
        """,
        (group_id, EVENTS_SHOWN),
    )
    events = [dict(r) for r in cur.fetchall()]
    month = today_vn().strftime("%Y-%m")
    cur.execute("SELECT COUNT(*) AS n FROM bank_events WHERE group_id = ? AND substr(received_at, 1, 7) = ?", (group_id, month))
    return {
        "hooks": hooks,
        "receivers": receivers,
        "events": events,
        "month_count": int(cur.fetchone()["n"]),
        "can_manage": is_owner,
        **_access_gate(access.get("plan"), access.get("pro_until")),
    }


def _owner_hook(cur, hook_id: int, group_id: int):
    cur.execute("SELECT id FROM bank_hooks WHERE id = ? AND group_id = ?", (hook_id, group_id))
    if not cur.fetchone():
        raise HTTPException(status_code=404, detail=NOT_FOUND)


@router.get("/api/autopay")
def get_autopay(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _overview(cur, access)


@router.post("/api/autopay/hooks")
def create_hook(payload: AutopayHookIn, access: Dict[str, Any] = Depends(require_leader)):
    group_id = access["group_id"]
    if not feature_on("autopay"):
        raise HTTPException(status_code=403, detail="Tự đánh dấu khi tiền về đang tắt — chủ web chưa mở tính năng này.")
    if not _access_gate(access.get("plan"), access.get("pro_until"))["can_use"]:
        raise HTTPException(status_code=402, detail="Tự đánh dấu khi tiền về dành cho nhóm PRO (có dùng thử).")
    with db_cursor() as cur:
        cur.execute(
            "SELECT id, account_no FROM members WHERE id = ? AND group_id = ? AND is_active = 1",
            (payload.member_id, group_id),
        )
        member = cur.fetchone()
        if not member:
            raise HTTPException(status_code=400, detail="Thành viên không thuộc nhóm này.")
        if not str(member["account_no"] or "").strip():
            raise HTTPException(status_code=400, detail="Người này chưa có số tài khoản. Thêm STK ở tab Thành viên trước.")
        try:
            cur.execute(
                "INSERT INTO bank_hooks (group_id, member_id, hook_token, api_key, created_at) VALUES (?, ?, ?, ?, ?)",
                (group_id, payload.member_id, secrets.token_urlsafe(18), secrets.token_urlsafe(24), now_vn()),
            )
            record_monetization_event(cur, "autopay", "connect", group_id=group_id)
        except sqlite3.IntegrityError:
            pass  # already linked: show the same URL and key again
        return _overview(cur, access)


@router.post("/api/autopay/hooks/{hook_id}/rotate")
def rotate_hook_key(hook_id: int, access: Dict[str, Any] = Depends(require_leader)):
    with db_cursor() as cur:
        _owner_hook(cur, hook_id, access["group_id"])
        cur.execute("UPDATE bank_hooks SET api_key = ? WHERE id = ?", (secrets.token_urlsafe(24), hook_id))
        return _overview(cur, access)


@router.delete("/api/autopay/hooks/{hook_id}")
def delete_hook(hook_id: int, access: Dict[str, Any] = Depends(require_leader)):
    with db_cursor() as cur:
        _owner_hook(cur, hook_id, access["group_id"])
        cur.execute("DELETE FROM bank_hooks WHERE id = ?", (hook_id,))
        return _overview(cur, access)


# ---------- Matching one transfer ----------


def _paid_at() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _apply_session(cur, group_id: int, hook_member: int, ref: str, amount: int) -> Tuple[str, str]:
    session_id, frm, to = (int(x) for x in ref.split(":"))
    if to != hook_member:
        return "wrong_account", "Mã của lượt chuyển cho người khác"
    try:
        full = _load_session_full(cur, session_id, group_id)
    except HTTPException:
        return "unmatched", "Buổi chơi đã bị xóa"
    session = full["session"]
    where = f"buổi {session.get('title') or ''} ({_short_date(session.get('played_at'))})".strip()
    pair = [st for st in full["settlements"] if int(st["from_member_id"]) == frm and int(st["to_member_id"]) == to]
    open_st = next((st for st in pair if not st["is_paid"]), None)
    if not open_st:
        names = pair[0] if pair else None
        label = f"{names['from_name']} → {names['to_name']}: " if names else ""
        return ("already", f"{label}{where} đã trả từ trước") if pair else ("unmatched", f"Lượt chuyển trong {where} không còn")
    label = f"{open_st['from_name']} → {open_st['to_name']}"
    if amount < int(open_st["amount"]):
        return "partial", f"{label}: nhận {_vnd(amount)}, cần {_vnd(open_st['amount'])} ({where}) — chưa đánh dấu"
    cur.execute("UPDATE settlements SET is_paid = 1, paid_at = ? WHERE id = ?", (_paid_at(), open_st["id"]))
    extra = _extra(cur, group_id, hook_member, int(open_st["id"]), int(open_st["amount"]), amount - int(open_st["amount"]))
    _load_session_full(cur, session_id, group_id, actor=SEPAY_ACTOR)  # flips the session to "settled" when done
    return "matched", f"{label} · {where}{extra}"


def _extra(cur, group_id: int, hook_member: int, settlement_id: int, due: int, extra: int) -> str:
    """Soát 22/12/2026 (B26): more came in than was asked. When the receiver keeps the group's
    fund the rest goes to the payer's fund balance, as it does when the treasurer types the amount
    received by hand; otherwise the line in "Tiền về gần đây" says how much is left over."""
    if extra <= 0:
        return ""
    from api.routes_sessions import _fund_difference  # routes_sessions loads the fund routes first

    holder = _settings(cur, group_id)["holder_member_id"]
    cur.execute("SELECT plan, pro_until FROM groups WHERE id = ?", (group_id,))
    group = cur.fetchone()
    if holder is not None and int(holder) == hook_member and _fund_access({"plan": group["plan"], "pro_until": group["pro_until"]})["can_edit"]:
        entry_id = _fund_difference(cur, settlement_id, group_id, due + extra)
        if entry_id:
            cur.execute("UPDATE fund_entries SET source = 'sepay' WHERE id = ?", (entry_id,))
            return f" · dư {_vnd(extra)} đã cộng vào quỹ"
    return f" · dư {_vnd(extra)}, chưa ghi vào đâu"


def _apply_debt(cur, group_id: int, hook_member: int, ref: str, amount: int) -> Tuple[str, str]:
    frm, to = (int(x) for x in ref.split(":"))
    if to != hook_member:
        return "wrong_account", "Mã của khoản nợ với người khác"
    cur.execute(
        "SELECT id FROM sessions WHERE group_id = ? AND status = 'open' ORDER BY played_at DESC, id DESC LIMIT ?",
        (group_id, MAX_DEBT_SESSIONS),
    )
    fulls = [_load_session_full(cur, int(r["id"]), group_id) for r in cur.fetchall()]
    pair = next((p for p in _outstanding_debts(fulls)["pairs"] if p["from_member_id"] == frm and p["to_member_id"] == to), None)
    if not pair:
        return "already", "Khoản nợ này đã trả hết từ trước"
    label = f"{pair['from_name']} → {pair['to_name']}"
    ids, used = cover_oldest([(it["settlement_id"], it["amount"]) for it in pair["items"]], amount)
    if not ids:
        first = pair["items"][0]["amount"]
        return "partial", f"{label}: nhận {_vnd(amount)}, buổi cũ nhất cần {_vnd(first)} — chưa đánh dấu"
    marks = ",".join("?" for _ in ids)
    cur.execute(f"UPDATE settlements SET is_paid = 1, paid_at = ? WHERE id IN ({marks})", (_paid_at(), *ids))
    left = len(pair["items"]) - len(ids)
    if left:
        extra = f" · dư {_vnd(amount - used)}, chưa đủ buổi sau" if amount > used else ""
    else:
        last = next(it for it in reversed(pair["items"]) if it["settlement_id"] in ids)
        extra = _extra(cur, group_id, hook_member, int(last["settlement_id"]), int(last["amount"]), amount - used)
    sessions = sorted({it["session_id"] for it in pair["items"] if it["settlement_id"] in ids})
    for sid in sessions:
        _load_session_full(cur, sid, group_id, actor=SEPAY_ACTOR)
    tail = f" · còn {left} buổi ({_vnd(pair['total'] - used)})" if left else ""
    return "matched", f"{label}: {_vnd(used)} cho {len(ids)} buổi{tail}{extra}"


def _apply_fund(cur, group_id: int, hook_member: int, ref: str, amount: int, group) -> Tuple[str, str]:
    member_id = int(ref)
    holder = _settings(cur, group_id)["holder_member_id"]
    if holder is None or int(holder) != hook_member:
        return "wrong_account", "Tài khoản này không phải của thủ quỹ"
    if not _fund_access({"plan": group["plan"], "pro_until": group["pro_until"]})["can_edit"]:
        return "locked", "Quỹ nhóm đang dành cho nhóm PRO — chưa ghi"
    cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (member_id, group_id))
    member = cur.fetchone()
    if not member:
        return "unmatched", "Thành viên không còn trong nhóm"
    cur.execute(
        "INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date, source) VALUES (?, ?, 'deposit', ?, ?, ?, 'sepay')",
        (group_id, member_id, amount, "Tự ghi khi tiền về (SePay)", today_vn().isoformat()),
    )
    entry_id = cur.lastrowid
    # A "Mình đã chuyển" report from the fund link is answered by the money itself.
    cur.execute(
        "SELECT id FROM fund_claims WHERE group_id = ? AND member_id = ? AND status = 'pending' ORDER BY id LIMIT 1",
        (group_id, member_id),
    )
    claim = cur.fetchone()
    if claim:
        cur.execute("UPDATE fund_claims SET status = 'done', amount = ?, entry_id = ? WHERE id = ?", (amount, entry_id, claim["id"]))
    record_monetization_event(cur, "fund_entry", "deposit", group_id=group_id)
    return "matched", f"{member['name']} nộp quỹ"


def _apply_deposit(cur, group_id: int, hook_member: int, ref: str, amount: int) -> Tuple[str, str]:
    entry_id = int(ref)
    cur.execute(
        """
        SELECT e.id, e.signup_id, e.device_key, e.paid_amount, s.group_id, s.deposit, s.deposit_member_id,
               s.session_id, s.title
        FROM signup_entries e JOIN signups s ON s.id = e.signup_id
        WHERE e.id = ?
        """,
        (entry_id,),
    )
    row = cur.fetchone()
    if not row or int(row["group_id"]) != group_id:
        return "unmatched", "Tên đăng ký không còn"
    deposit = int(row["deposit"] or 0)
    if not deposit or not row["deposit_member_id"] or int(row["deposit_member_id"]) != hook_member:
        return "wrong_account", "Tài khoản này không nhận cọc của lịch này"
    if row["session_id"]:
        return "unmatched", f"Lịch {row['title']} đã thành buổi chơi — sửa khoản cọc trong buổi"
    # One transfer may pay for several names written from the same phone.
    cur.execute(
        """
        SELECT id, name FROM signup_entries
        WHERE signup_id = ? AND paid_amount = 0
          AND (id = ? OR (device_key != '' AND device_key = ?))
        ORDER BY CASE WHEN id = ? THEN 0 ELSE 1 END, id
        """,
        (row["signup_id"], entry_id, row["device_key"] or "", entry_id),
    )
    open_entries = [dict(r) for r in cur.fetchall()]
    if not open_entries:
        return "already", f"Cọc {row['title']} đã ghi từ trước"
    count = min(amount // deposit, len(open_entries))
    if not count:
        return "partial", f"Cọc {row['title']}: nhận {_vnd(amount)}, cần {_vnd(deposit)} — chưa đánh dấu"
    paid = open_entries[:count]
    cur.execute(
        f"UPDATE signup_entries SET paid_amount = ? WHERE id IN ({','.join('?' for _ in paid)})",
        (deposit, *[p["id"] for p in paid]),
    )
    record_monetization_event(cur, "signup_deposit", "paid", group_id=group_id)
    rest = amount - deposit * count
    extra = f" · dư {_vnd(rest)}, chưa ghi vào đâu" if rest > 0 else ""
    return "matched", f"Cọc {', '.join(p['name'] for p in paid)} · {row['title']}{extra}"


def _apply_entry_fee(cur, group_id: int, hook_member: int, ref: str, amount: int) -> Tuple[str, str]:
    """Giải mở: one transfer may pay several entries registered from the same phone."""
    entry_id = int(ref)
    cur.execute(
        """
        SELECT e.id, e.tour_id, e.device_key, t.group_id, t.receiver_member_id, t.title
        FROM open_tour_entries e JOIN open_tours t ON t.id = e.tour_id
        WHERE e.id = ?
        """,
        (entry_id,),
    )
    row = cur.fetchone()
    if not row or int(row["group_id"]) != group_id:
        return "unmatched", "Đăng ký giải không còn"
    if not row["receiver_member_id"] or int(row["receiver_member_id"]) != hook_member:
        return "wrong_account", "Tài khoản này không nhận lệ phí của giải này"
    cur.execute(
        """
        SELECT id, player1, player2, fee FROM open_tour_entries
        WHERE tour_id = ? AND paid_amount = 0 AND fee > 0
          AND (id = ? OR (device_key != '' AND device_key = ?))
        ORDER BY CASE WHEN id = ? THEN 0 ELSE 1 END, id
        """,
        (row["tour_id"], entry_id, row["device_key"] or "", entry_id),
    )
    open_entries = [dict(r) for r in cur.fetchall()]
    if not open_entries or int(open_entries[0]["id"]) != entry_id:
        return "already", f"Lệ phí {row['title']} đã ghi từ trước"
    ids, _used = pay_cover(open_entries, amount)
    if not ids:
        return "partial", f"Lệ phí {row['title']}: nhận {_vnd(amount)}, cần {_vnd(int(open_entries[0]['fee']))} — chưa đánh dấu"
    paid = [e for e in open_entries if int(e["id"]) in ids]
    at = now_vn()
    for e in paid:
        cur.execute("UPDATE open_tour_entries SET paid_amount = ?, paid_at = ? WHERE id = ?", (int(e["fee"]), at, e["id"]))
    names = ", ".join(entry_name(e) for e in paid)
    record_monetization_event(cur, "open_tour_fee", "paid", group_id=group_id)
    return "matched", f"Lệ phí {names} · {row['title']}"


def _apply(cur, hook, code: str, amount: int) -> Tuple[str, str]:
    group_id = int(hook["group_id"])
    cur.execute("SELECT group_id, kind, ref FROM pay_codes WHERE code = ?", (code,))
    row = cur.fetchone()
    if not row or int(row["group_id"]) != group_id:
        return "unmatched", "Mã không thuộc nhóm này"
    kind, ref, member = row["kind"], row["ref"], int(hook["member_id"])
    if kind == "set":
        return _apply_session(cur, group_id, member, ref, amount)
    if kind == "debt":
        return _apply_debt(cur, group_id, member, ref, amount)
    if kind == "fund":
        return _apply_fund(cur, group_id, member, ref, amount, hook)
    if kind == "dep":
        return _apply_deposit(cur, group_id, member, ref, amount)
    if kind == "lp":
        return _apply_entry_fee(cur, group_id, member, ref, amount)
    return "unmatched", "Mã không rõ loại"


# ---------- SePay webhook ----------


@router.post("/api/hooks/sepay/{token}", include_in_schema=False)
async def sepay_webhook(token: str, request: Request, background: BackgroundTasks):
    ip = _client_ip(request)
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(status_code=413, detail="Payload too large")
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT h.id, h.group_id, h.member_id, h.api_key, g.plan, g.pro_until
            FROM bank_hooks h JOIN groups g ON g.id = h.group_id
            WHERE h.hook_token = ?
            """,
            (str(token or "")[:64],),
        )
        hook = cur.fetchone()
        authorised = bool(hook) and check_auth(
            hook["api_key"],
            request.headers.get("authorization"),
            request.headers.get("x-sepay-signature"),
            request.headers.get("x-sepay-timestamp"),
            raw,
            time.time(),
        )
        if not authorised:
            if not _autopay_failures.hit(ip):
                raise HTTPException(status_code=429, detail="Too many attempts")
            raise HTTPException(status_code=404 if not hook else 401, detail="Unauthorized")
        cur.execute("UPDATE bank_hooks SET last_event_at = ? WHERE id = ?", (now_vn(), hook["id"]))
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid JSON")
        if not isinstance(data, dict) or str(data.get("transferType") or "in").lower() != "in":
            return {"success": True}
        amount = parse_amount(data.get("transferAmount"))
        codes = find_codes(data.get("code"), data.get("content"))
        if not amount or not codes:
            return {"success": True}  # not ours: nothing is stored
        if not _access_gate(hook["plan"], hook["pro_until"])["can_use"]:
            return {"success": True}
        sepay_id = str(data.get("id") or data.get("referenceCode") or "").strip()[:64]
        if not sepay_id:
            return {"success": True}
        try:
            cur.execute(
                "INSERT INTO bank_events (hook_id, group_id, sepay_id, amount, code, received_at) VALUES (?, ?, ?, ?, ?, ?)",
                (hook["id"], hook["group_id"], sepay_id, amount, codes[0], now_vn()),
            )
        except sqlite3.IntegrityError:
            return {"success": True}  # SePay retried a transfer already handled
        event_id = cur.lastrowid
        result, detail, code = "unmatched", "Mã không thuộc nhóm này", codes[0]
        cur.execute("SELECT account_no FROM members WHERE id = ?", (hook["member_id"],))
        member = cur.fetchone()
        reported = (data.get("accountNumber"), data.get("subAccount"))
        if not same_account(member["account_no"] if member else "", *reported):
            # The same SePay login may link other accounts: money that reached another one
            # does not pay anything here (16/12/2026).
            tail = str(data.get("accountNumber") or data.get("subAccount") or "")[-4:]
            result, detail = "wrong_account", f"Tiền về tài khoản …{tail}, không phải tài khoản đã kết nối"
        else:
            for code in codes:
                result, detail = _apply(cur, hook, code, amount)
                if result != "unmatched":
                    break
        cur.execute("UPDATE bank_events SET result = ?, detail = ?, code = ? WHERE id = ?", (result, detail[:200], code, event_id))
        record_monetization_event(cur, "autopay", result, group_id=int(hook["group_id"]))
        fund_entry = 0
        if result == "matched":
            cur.execute("SELECT kind, ref FROM pay_codes WHERE code = ?", (code,))
            pc = cur.fetchone()
            if pc and pc["kind"] == "fund":
                cur.execute(
                    "SELECT id FROM fund_entries WHERE group_id = ? AND member_id = ? AND source = 'sepay' ORDER BY id DESC LIMIT 1",
                    (hook["group_id"], int(pc["ref"])),
                )
                row = cur.fetchone()
                fund_entry = int(row["id"]) if row else 0
    if fund_entry:
        # T5: tell the treasurer and the payer once the money is written (after the reply).
        background.add_task(fund_confirm.notify_sepay, int(hook["group_id"]), fund_entry)
    return {"success": True}
