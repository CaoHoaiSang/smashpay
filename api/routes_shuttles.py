"""Shuttle stock (Kho cầu): tubes bought ahead for the group, used a few per session.

Using N shuttles in a session takes them from the oldest tube first and writes the cost
as a normal shuttle expense (equal split, paid by whoever bought that tube), so the
person who bought the tube is paid back through the usual transfers. Using shuttles
again replaces the earlier figure; deleting that expense or the session puts the
shuttles back (shuttle_usage rows go with the expense).
"""

import hashlib
from collections import OrderedDict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request

import api.cost_lock as cost_lock
import api.pay_marks as pay_marks
from api.deps import ensure_host, login_account_id, require_access
from api.ledger import _guard_fresh, _load_session_full, _session_participant_ids
from api.schemas import SessionShuttlesIn, ShuttleBatchEditIn, ShuttleBatchIn, ShuttleCloseIn
from api.money_log import _vnd, actor_of, add_log, guard_session, is_locked
from database import db_cursor
from monetization import record_monetization_event, today_vn
from shuttle_habits import PLAY_WEEKS, brand_key, next_play, play_weekdays
from shuttle_stock import allocate, estimate, quantity, usage_amount

router = APIRouter()

MAX_OPEN_BATCHES = 30
RECENT_SESSIONS = 8


def _batches(cur, group_id: int, exclude_session: Optional[int] = None) -> List[Dict[str, Any]]:
    """Every batch, oldest first, with what other sessions already used from it."""
    cur.execute(
        """
        SELECT b.id, b.bought_on, b.brand, b.tubes, b.per_tube, b.price_per_tube, b.payer_id,
               b.closed_at, b.spent_before, m.name AS payer_name
        FROM shuttle_batches b
        LEFT JOIN members m ON m.id = b.payer_id
        WHERE b.group_id = ?
        ORDER BY b.bought_on ASC, b.id ASC
        """,
        (group_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    cur.execute(
        "SELECT batch_id, SUM(count) AS used FROM shuttle_usage WHERE group_id = ? AND session_id != ? GROUP BY batch_id",
        (group_id, exclude_session or 0),
    )
    used = {int(r["batch_id"]): int(r["used"] or 0) for r in cur.fetchall()}
    for row in rows:
        row["quantity"] = quantity(row)
        # spent_before left the stock uncharged, so it counts as used. Pricing of later
        # sessions still starts at zero (no used_before key for allocate to pick up).
        spent = int(row["spent_before"] or 0)
        row["spent_before"] = spent
        row["used"] = used.get(row["id"], 0) + spent
        row["closed"] = bool(row["closed_at"])
        row["remaining"] = 0 if row["closed"] else max(0, row["quantity"] - row["used"])
        row["unit_price"] = round(row["price_per_tube"] / row["per_tube"]) if row["per_tube"] else 0
    return rows


def _recent_usage(cur, group_id: int, limit: int = RECENT_SESSIONS) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT su.session_id, s.title, s.played_at, SUM(su.count) AS count, SUM(su.amount) AS amount
        FROM shuttle_usage su
        JOIN sessions s ON s.id = su.session_id
        WHERE su.group_id = ?
        GROUP BY su.session_id
        ORDER BY s.played_at DESC, su.session_id DESC
        LIMIT ?
        """,
        (group_id, limit),
    )
    return [
        {
            "session_id": int(r["session_id"]),
            "title": r["title"],
            "played_at": r["played_at"],
            "count": int(r["count"] or 0),
            "amount": int(r["amount"] or 0),
        }
        for r in cur.fetchall()
    ]


def _play_outlook(cur, group_id: int, today: date) -> Dict[str, Any]:
    """Which weekdays the group plays (its sessions of the last weeks) and its next evening:
    an open sign-up sheet or a session made for a later day wins over the habit."""
    cur.execute(
        """
        SELECT substr(played_at, 1, 10) AS day FROM sessions
        WHERE group_id = ? AND COALESCE(is_template, 0) = 0 AND substr(played_at, 1, 10) >= ?
        """,
        (group_id, (today - timedelta(days=7 * PLAY_WEEKS)).isoformat()),
    )
    days = [r["day"] for r in cur.fetchall() if r["day"]]
    iso = today.isoformat()
    cur.execute(
        "SELECT substr(starts_at, 1, 10) AS day FROM signups WHERE group_id = ? AND status = 'open' AND substr(starts_at, 1, 10) >= ?",
        (group_id, iso),
    )
    planned = [d for d in days if d > iso] + [r["day"] for r in cur.fetchall() if r["day"]]
    weekdays = play_weekdays([d for d in days if d <= iso], today)
    day, source = next_play(today, weekdays, planned, played_today=iso in days)
    return {
        "play_days": sorted(weekdays),
        "next_play": day.isoformat() if day else None,
        "next_play_from": source,
        "days_to_play": (day - today).days if day else None,
    }


def stock_info(cur, group_id: int, today: Optional[date] = None, batches: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Stock, what one evening usually takes, the next evening, and whether a reminder is
    worth sending (`alert`: short for one evening while the group still uses its stock)."""
    today = today or today_vn()
    batches = _batches(cur, group_id) if batches is None else batches
    stock = sum(b["remaining"] for b in batches)
    recent = _recent_usage(cur, group_id)
    if batches:
        outlook = estimate(stock, [r["count"] for r in recent])
    else:
        outlook = {"avg_per_session": None, "need": None, "sessions_left": None, "low": False, "low_threshold": 0}
    used_recently = bool(recent) and str(recent[0]["played_at"] or "")[:10] >= (today - timedelta(days=30)).isoformat()
    kinds = _kinds([b for b in batches if b["remaining"] > 0])
    return {
        "stock": stock,
        "recent": recent,
        **outlook,
        **_play_outlook(cur, group_id, today),
        "alert": bool(batches) and outlook["low"] and used_recently,
        # A new purchase ends the "low" spell: the pop-up of one spell shows once per phone.
        "alert_key": f"{max((b['id'] for b in batches), default=0)}",
        "kinds": [{"brand": k["brand"], "remaining": k["remaining"]} for k in kinds],
    }


def _kinds(available: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Open batches grouped by kind of shuttle (brand name), oldest kind first. Kinds are
    never merged into one figure: each tube keeps its own price."""
    kinds: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    for b in available:
        key = brand_key(b["brand"])
        kind = kinds.setdefault(key, {"key": key, "brand": b["brand"] or "", "remaining": 0, "batches": []})
        kind["remaining"] += int(b["remaining"])
        kind["batches"].append(b)
    return list(kinds.values())


def _overview(cur, group_id: int) -> Dict[str, Any]:
    from api.shuttle_alerts import alert_row  # late: that module imports this one

    batches = _batches(cur, group_id)
    info = stock_info(cur, group_id, batches=batches)
    cur.execute("SELECT COALESCE(SUM(amount), 0) AS spent, COALESCE(SUM(count), 0) AS used FROM shuttle_usage WHERE group_id = ?", (group_id,))
    totals = cur.fetchone()
    snooze = alert_row(cur, group_id).get("snooze_until")
    return {
        "batches": list(reversed(batches)),  # newest first for the card
        "used_total": int(totals["used"] or 0),
        "spent_total": int(totals["spent"] or 0),
        "snoozed": bool(snooze and snooze > today_vn().isoformat()),
        **info,
    }


def _session_row(cur, session_id: int, group_id: int):
    cur.execute(
        "SELECT id, updated_at FROM sessions WHERE id = ? AND group_id = ?",
        (session_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
    return row


def _session_state(cur, session_id: int, group_id: int) -> Dict[str, Any]:
    batches = _batches(cur, group_id, exclude_session=session_id)
    cur.execute(
        """
        SELECT su.batch_id, su.count, su.amount, su.expense_id, b.brand, m.name AS payer_name
        FROM shuttle_usage su
        JOIN shuttle_batches b ON b.id = su.batch_id
        LEFT JOIN members m ON m.id = b.payer_id
        WHERE su.session_id = ?
        ORDER BY su.id ASC
        """,
        (session_id,),
    )
    lines = [dict(r) for r in cur.fetchall()]
    recent = [r for r in _recent_usage(cur, group_id, RECENT_SESSIONS + 1) if r["session_id"] != session_id]
    est = estimate(0, [r["count"] for r in recent][:RECENT_SESSIONS])
    available = [b for b in batches if b["remaining"] > 0]
    return {
        "session_id": session_id,
        "has_stock": bool(batches),
        "available": sum(b["remaining"] for b in available),
        # More than one kind in stock: the session box asks how many of each were used.
        "kinds": [
            {"brand": k["brand"], "remaining": k["remaining"], "batch_ids": [b["id"] for b in k["batches"]]}
            for k in _kinds(available)
        ],
        "batches": [
            {
                "id": b["id"],
                "brand": b["brand"],
                "remaining": b["remaining"],
                "used_before": b["used"],
                "price_per_tube": b["price_per_tube"],
                "per_tube": b["per_tube"],
                "unit_price": b["unit_price"],
                "bought_on": b["bought_on"],
                "brand_key": brand_key(b["brand"]),
                "payer_id": b["payer_id"],
                "payer_name": b["payer_name"] or "",
            }
            for b in available
        ],
        "applied": {
            "count": sum(int(l["count"]) for l in lines),
            "amount": sum(int(l["amount"]) for l in lines),
            "lines": [
                {"batch_id": l["batch_id"], "brand": l["brand"], "count": l["count"], "amount": l["amount"], "payer_name": l["payer_name"] or ""}
                for l in lines
            ],
        }
        if lines
        else None,
        "suggested": int(round(est["avg_per_session"])) if est["avg_per_session"] else 0,
        "participants": len(_session_participant_ids(cur, session_id)),
    }


def _touch_session(cur, session_id: int) -> None:
    cur.execute(
        "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
        (session_id,),
    )


def _clear_session_usage(cur, session_id: int) -> int:
    """Drop the stock expenses of a session; returns how many shuttles went back."""
    cur.execute("SELECT DISTINCT expense_id FROM shuttle_usage WHERE session_id = ?", (session_id,))
    expense_ids = [int(r["expense_id"]) for r in cur.fetchall()]
    cur.execute("SELECT COALESCE(SUM(count), 0) AS n FROM shuttle_usage WHERE session_id = ?", (session_id,))
    returned = int(cur.fetchone()["n"] or 0)
    for expense_id in expense_ids:
        cur.execute("DELETE FROM expenses WHERE id = ? AND session_id = ?", (expense_id, session_id))
    cur.execute("DELETE FROM shuttle_usage WHERE session_id = ?", (session_id,))
    return returned


def _write_usage(
    cur,
    group_id: int,
    session_id: int,
    participants: List[int],
    lines: List[Dict[str, Any]],
    by_batch: Dict[int, Dict[str, Any]],
) -> None:
    """One shuttle expense per payer, then one shuttle_usage row per line.

    A tube nobody paid for (a gift from Tích cầu) costs 0đ: it still gets its own 0đ line so the
    session shows where the shuttles came from, and deleting that line puts them back.
    """
    if any(line["payer_id"] is None and line["amount"] for line in lines):
        raise HTTPException(
            status_code=400,
            detail="Một lần mua cầu không còn người trả tiền (thành viên đã bị xóa). Bấm \"Đã hết\" ở lần đó rồi thử lại.",
        )
    per_payer: "OrderedDict[Optional[int], List[Dict[str, Any]]]" = OrderedDict()
    for line in lines:
        key = int(line["payer_id"]) if line["payer_id"] is not None else None
        per_payer.setdefault(key, []).append(line)
    for payer_key, payer_lines in per_payer.items():
        count = sum(l["count"] for l in payer_lines)
        brands = {by_batch[l["batch_id"]]["brand"] for l in payer_lines if by_batch[l["batch_id"]]["brand"]}
        title = f"Cầu trong kho · {count} quả" + (f" ({brands.pop()})" if len(brands) == 1 else "")
        payer_id = payer_key if payer_key is not None else participants[0]
        cur.execute(
            """
            INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee)
            VALUES (?, 'shuttle', ?, 'equal_split', ?, ?, NULL, 0)
            """,
            (session_id, title, payer_id, sum(l["amount"] for l in payer_lines)),
        )
        expense_id = int(cur.lastrowid)
        for mid in participants:
            cur.execute("INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)", (expense_id, mid))
        for line in payer_lines:
            cur.execute(
                "INSERT INTO shuttle_usage (group_id, session_id, batch_id, count, amount, expense_id) VALUES (?, ?, ?, ?, ?, ?)",
                (group_id, session_id, line["batch_id"], line["count"], line["amount"], expense_id),
            )


def _session_usage_lines(cur, session_id: int) -> List[Dict[str, Any]]:
    """Stored stock lines of a session, with the batch payer and brand (amounts stay as stored)."""
    cur.execute(
        """
        SELECT su.batch_id, su.count, su.amount, b.payer_id, b.brand
        FROM shuttle_usage su
        JOIN shuttle_batches b ON b.id = su.batch_id
        WHERE su.session_id = ?
        ORDER BY su.id ASC
        """,
        (session_id,),
    )
    return [dict(r) for r in cur.fetchall()]


# ---------- Group card ----------


@router.get("/api/shuttles")
def get_shuttles(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _overview(cur, access["group_id"])


def _ensure_batch_writer(cur, access: Dict[str, Any], account_id: Optional[int], payer_id: int) -> None:
    """Soát tiền 20/12/2026 (A49): whoever is written as the buyer is paid back by the whole group
    for every shuttle used, over many evenings. The Trưởng nhóm and Phó nhóm write any buyer;
    a member phone only writes a purchase it paid itself — the name its login holds (approved
    by the Trưởng nhóm), and only while member phones may write costs (Quyền trong nhóm).
    Picking "Bạn là ai" on a phone proves nothing (R1–R4)."""
    if access.get("role") == "owner":
        return
    if not cost_lock.member_costs_on(cur, access["group_id"]):
        raise HTTPException(status_code=403, detail="Lần mua cầu do Trưởng nhóm, Phó nhóm ghi.")
    if pay_marks.verified_member(cur, access["group_id"], account_id) != int(payer_id):
        raise HTTPException(
            status_code=403,
            detail="Máy thành viên chỉ ghi được lần mua do chính mình bỏ tiền: đăng nhập và nhận tên trong nhóm trước, "
            "hoặc nhờ Trưởng nhóm, Phó nhóm ghi.",
        )


@router.post("/api/shuttles/batches", status_code=201)
def add_batch(payload: ShuttleBatchIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    account_id = login_account_id(request)
    with db_cursor() as cur:
        cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (payload.payer_id, group_id))
        payer = cur.fetchone()
        if not payer:
            raise HTTPException(status_code=400, detail="Người mua cầu phải là thành viên của nhóm.")
        _ensure_batch_writer(cur, access, account_id, payload.payer_id)
        cur.execute("SELECT COUNT(*) AS n FROM shuttle_batches WHERE group_id = ? AND closed_at IS NULL", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_OPEN_BATCHES:
            raise HTTPException(status_code=400, detail="Kho đang có quá nhiều lần mua chưa dùng hết. Bấm \"Đã hết\" ở các lần cũ trước.")
        bought_on = payload.bought_on or today_vn().isoformat()
        if bought_on > today_vn().isoformat():
            raise HTTPException(status_code=400, detail="Ngày mua không thể ở tương lai.")
        used_before = int(payload.used_before or 0)
        if used_before > payload.tubes * payload.per_tube:
            raise HTTPException(status_code=400, detail="Số quả đã dùng nhiều hơn số quả vừa ghi.")
        # A session id only matters when some shuttles were already used and should be charged.
        session_id = int(payload.used_session_id) if used_before > 0 and payload.used_session_id else None
        participants: List[int] = []
        if session_id:
            _session_row(cur, session_id, group_id)
            guard_session(cur, session_id)
            cost_lock.ensure_cost_writer(cur, access, session_id)
            participants = sorted(_session_participant_ids(cur, session_id))
            if not participants:
                raise HTTPException(status_code=400, detail="Buổi chưa có người tham gia để chia tiền cầu.")
        brand = payload.brand.strip()
        # Charged shuttles become usage rows (spent_before stays 0). Uncharged ones just leave the stock.
        spent_before = 0 if session_id else used_before
        cur.execute(
            """
            INSERT INTO shuttle_batches (group_id, bought_on, brand, tubes, per_tube, price_per_tube, payer_id, spent_before)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, bought_on, brand, payload.tubes, payload.per_tube, payload.price_per_tube, payload.payer_id, spent_before),
        )
        batch_id = int(cur.lastrowid)
        if session_id:
            old = _session_usage_lines(cur, session_id)
            _clear_session_usage(cur, session_id)
            lines = [
                {
                    "batch_id": int(r["batch_id"]),
                    "count": int(r["count"]),
                    "amount": int(r["amount"]),
                    "payer_id": r["payer_id"],
                }
                for r in old
            ]
            lines.append(
                {
                    "batch_id": batch_id,
                    "count": used_before,
                    "amount": usage_amount(0, used_before, payload.price_per_tube, payload.per_tube),
                    "payer_id": payload.payer_id,
                }
            )
            by_batch = {int(r["batch_id"]): {"brand": r["brand"] or ""} for r in old}
            by_batch[batch_id] = {"brand": brand}
            _write_usage(cur, group_id, session_id, participants, lines, by_batch)
            _touch_session(cur, session_id)
        record_monetization_event(cur, "shuttle_batch", str(payload.tubes), group_id=group_id)
        add_log(
            cur,
            group_id,
            None,
            "Kho cầu",
            "",
            actor_of(access),
            [f"Ghi lần mua: {payload.tubes} ống {brand or 'cầu'} × {_vnd(payload.price_per_tube)}, người bỏ tiền {payer['name']}"],
        )
        if not stock_info(cur, group_id)["alert"]:
            # Bought: the "sắp hết" spell is over, its reminders stop and a later one starts afresh.
            cur.execute("DELETE FROM shuttle_alerts WHERE group_id = ?", (group_id,))
        overview = _overview(cur, group_id)
        if session_id:
            overview["session"] = _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        return overview


@router.post("/api/shuttles/alert/snooze")
def snooze_alert(access: Dict[str, Any] = Depends(require_access)):
    """ "Nhắc lại ngày mai" on the low-stock pop-up: no push for this group until tomorrow."""
    from api.shuttle_alerts import snooze  # late: that module imports this one

    group_id = access["group_id"]
    with db_cursor() as cur:
        until = snooze(cur, group_id, today_vn())
        record_monetization_event(cur, "shuttle_alert", "snooze", group_id=group_id)
        return {"snooze_until": until, **_overview(cur, group_id)}


@router.post("/api/shuttles/batches/{batch_id}/close")
def close_batch(batch_id: int, payload: ShuttleCloseIn, access: Dict[str, Any] = Depends(require_access)):
    """Mark a purchase used up (the rest was lost or broken) or open it again."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            "UPDATE shuttle_batches SET closed_at = CASE WHEN ? THEN datetime('now', 'localtime') ELSE NULL END WHERE id = ? AND group_id = ?",
            (1 if payload.closed else 0, batch_id, group_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy lần mua cầu này.")
        return _overview(cur, group_id)


def _day_label(iso: str) -> str:
    """'2026-12-16' → '16/12' (the year is not needed on a purchase or an evening)."""
    text = str(iso or "")[:10]
    parts = text.split("-")
    if len(parts) == 3 and len(parts[1]) == 2 and len(parts[2]) == 2:
        return f"{parts[2]}/{parts[1]}"
    return text


def _session_label(title: str, played_at: str) -> str:
    return f"{title} {_day_label(played_at)}".strip()


def _buy_label(bought_on: str, brand: str) -> str:
    name = str(brand or "").strip() or "cầu chưa ghi tên"
    return f"Lần mua {_day_label(bought_on)} ({name})"


def _member_name(cur, member_id: Optional[int]) -> str:
    if not member_id:
        return ""
    cur.execute("SELECT name FROM members WHERE id = ?", (member_id,))
    row = cur.fetchone()
    return row["name"] if row else ""


def _session_editable(cur, session_id: int):
    """Whether this evening's stock lines may still be rebuilt.

    Locked evenings, evenings already paid, and evenings whose fund share was applied
    stay as they were. Reason is "" or "paid" / "fund" / "locked".
    """
    cur.execute(
        "SELECT played_at, created_at, unlocked_until, fund_applied_at FROM sessions WHERE id = ?",
        (session_id,),
    )
    row = cur.fetchone()
    if not row or is_locked(row):
        return False, "locked"
    if row["fund_applied_at"]:
        return False, "fund"
    cur.execute("SELECT 1 FROM settlements WHERE session_id = ? AND is_paid = 1 LIMIT 1", (session_id,))
    if cur.fetchone():
        return False, "paid"
    return True, ""


def _find_batch(cur, batch_id: int, group_id: int) -> Dict[str, Any]:
    found = next((b for b in _batches(cur, group_id) if int(b["id"]) == int(batch_id)), None)
    if not found:
        raise HTTPException(status_code=404, detail="Không tìm thấy lần mua cầu này.")
    return found


def _public_batch(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "brand": row["brand"],
        "bought_on": row["bought_on"],
        "tubes": row["tubes"],
        "per_tube": row["per_tube"],
        "price_per_tube": row["price_per_tube"],
        "unit_price": row["unit_price"],
        "payer_id": row["payer_id"],
        "payer_name": row["payer_name"] or "",
        "quantity": row["quantity"],
        "used": row["used"],
        "spent_before": row["spent_before"],
        "remaining": row["remaining"],
        "closed": row["closed"],
    }


def _usage_sessions(cur, batch_id: int) -> List[Dict[str, Any]]:
    """One row per evening that took shuttles from this purchase, newest first."""
    cur.execute(
        """
        SELECT s.id AS session_id, s.title, s.played_at, SUM(su.count) AS count, SUM(su.amount) AS amount
        FROM shuttle_usage su
        JOIN sessions s ON s.id = su.session_id
        WHERE su.batch_id = ?
        GROUP BY s.id
        ORDER BY s.played_at DESC, s.id DESC
        """,
        (batch_id,),
    )
    out = []
    for r in cur.fetchall():
        editable, reason = _session_editable(cur, int(r["session_id"]))
        out.append(
            {
                "session_id": int(r["session_id"]),
                "title": r["title"] or "",
                "played_at": r["played_at"],
                "count": int(r["count"] or 0),
                "amount": int(r["amount"] or 0),
                "editable": editable,
                "reason": reason,
            }
        )
    return out


def _brief(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"session_id": row["session_id"], "title": row["title"], "played_at": row["played_at"]}


def _rewrite_stock(cur, group_id: int, session_id: int, lines: List[Dict[str, Any]], access: Dict[str, Any]) -> None:
    """Replace a session's stock expenses with `lines` (other expenses stay)."""
    participants = sorted(_session_participant_ids(cur, session_id))
    _clear_session_usage(cur, session_id)
    if lines:
        by_batch = {int(line["batch_id"]): {"brand": line.get("brand") or ""} for line in lines}
        _write_usage(
            cur,
            group_id,
            session_id,
            participants,
            [
                {
                    "batch_id": int(line["batch_id"]),
                    "count": int(line["count"]),
                    "amount": int(line["amount"]),
                    "payer_id": line["payer_id"],
                }
                for line in lines
            ],
            by_batch,
        )
    _touch_session(cur, session_id)
    _load_session_full(cur, session_id, group_id, actor=actor_of(access))


def _lines_after_batch_change(cur, session_id: int, batch_id: int, price: int, per_tube: int, drop: bool) -> List[Dict[str, Any]]:
    """Stored stock lines, with this purchase repriced (or removed). Other lines keep their amount."""
    changed = []
    for row in _session_usage_lines(cur, session_id):
        bid = int(row["batch_id"])
        if drop and bid == batch_id:
            continue
        amount = int(row["amount"])
        if bid == batch_id:
            amount = usage_amount(0, int(row["count"]), price, per_tube)
        changed.append(
            {
                "batch_id": bid,
                "count": int(row["count"]),
                "amount": amount,
                "payer_id": row["payer_id"],
                "brand": row["brand"] or "",
            }
        )
    return changed


def _blocked_detail(row: Dict[str, Any]) -> str:
    why = "buổi đã khoá" if row["reason"] == "locked" else "buổi đã trừ quỹ" if row["reason"] == "fund" else "buổi đã có người trả"
    return (
        f"Cầu của lần mua này đã tính vào {why} ({_session_label(row['title'], row['played_at'])}). "
        'Bấm "Đã hết" thay vì xoá.'
    )


@router.get("/api/shuttles/batches/{batch_id}")
def get_batch(batch_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        batch = _find_batch(cur, batch_id, access["group_id"])
        uses = _usage_sessions(cur, batch_id)
        return {
            "batch": _public_batch(batch),
            "uses": uses,
            "can_delete": all(row["editable"] for row in uses),
            "host": access.get("role") == "owner",
        }


@router.patch("/api/shuttles/batches/{batch_id}")
def edit_batch(batch_id: int, payload: ShuttleBatchEditIn, access: Dict[str, Any] = Depends(require_access)):
    """Rename a purchase, correct what is left, or (host) change who paid and the price.

    A new price, tube size or payer rebuilds the stock lines of evenings that are still
    open. Evenings someone already paid, or that are locked, keep the old figure.
    """
    group_id = access["group_id"]
    with db_cursor() as cur:
        batch = _find_batch(cur, batch_id, group_id)
        new_payer = int(payload.payer_id) if payload.payer_id is not None else batch["payer_id"]
        new_tubes = int(payload.tubes) if payload.tubes is not None else int(batch["tubes"])
        new_per = int(payload.per_tube) if payload.per_tube is not None else int(batch["per_tube"])
        new_price = int(payload.price_per_tube) if payload.price_per_tube is not None else int(batch["price_per_tube"])
        brand = payload.brand.strip() if payload.brand is not None else batch["brand"]
        bought_on = batch["bought_on"]
        if payload.bought_on is not None:
            bought_on = payload.bought_on or today_vn().isoformat()
            if bought_on > today_vn().isoformat():
                raise HTTPException(status_code=400, detail="Ngày mua không thể ở tương lai.")
        price_changed = int(new_price) != int(batch["price_per_tube"])
        per_changed = int(new_per) != int(batch["per_tube"])
        payer_changed = int(new_payer or 0) != int(batch["payer_id"] or 0)
        tubes_changed = int(new_tubes) != int(batch["tubes"])
        if price_changed or per_changed or payer_changed or tubes_changed:
            ensure_host(access, "Chỉ host đổi người bỏ tiền, giá hoặc số ống của lần mua cầu.")
        if payload.payer_id is not None:
            cur.execute("SELECT 1 FROM members WHERE id = ? AND group_id = ?", (new_payer, group_id))
            if not cur.fetchone():
                raise HTTPException(status_code=400, detail="Người mua cầu phải là thành viên của nhóm.")
        charged = int(batch["used"]) - int(batch["spent_before"])
        quantity_now = new_tubes * new_per
        if payload.remaining is not None:
            new_spent = quantity_now - charged - int(payload.remaining)
            if new_spent < 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Lần mua này còn tối đa {quantity_now - charged} quả trong kho.",
                )
        else:
            new_spent = int(batch["spent_before"])
            if quantity_now < charged + new_spent:
                raise HTTPException(
                    status_code=400,
                    detail=f"Đã dùng {charged + new_spent} quả của lần mua này, số quả không thể ít hơn.",
                )
        closed_at = batch["closed_at"]
        if payload.remaining is not None and int(payload.remaining) > 0 and batch["closed"]:
            closed_at = None
        old_name = batch["payer_name"] or _member_name(cur, batch["payer_id"])
        new_name = _member_name(cur, new_payer) if payer_changed else old_name
        cur.execute(
            """
            UPDATE shuttle_batches
            SET brand = ?, bought_on = ?, payer_id = ?, tubes = ?, per_tube = ?, price_per_tube = ?,
                spent_before = ?, closed_at = ?
            WHERE id = ? AND group_id = ?
            """,
            (brand, bought_on, new_payer, new_tubes, new_per, new_price, new_spent, closed_at, batch_id, group_id),
        )
        recomputed: List[Dict[str, Any]] = []
        kept: List[Dict[str, Any]] = []
        if price_changed or per_changed or payer_changed:
            for use in reversed(_usage_sessions(cur, batch_id)):
                if not use["editable"]:
                    kept.append({**_brief(use), "reason": use["reason"]})
                    continue
                if not _session_participant_ids(cur, use["session_id"]):
                    kept.append({**_brief(use), "reason": "empty"})
                    continue
                lines = _lines_after_batch_change(cur, use["session_id"], batch_id, new_price, new_per, drop=False)
                _rewrite_stock(cur, group_id, use["session_id"], lines, access)
                recomputed.append(_brief(use))
        if price_changed or per_changed or payer_changed or tubes_changed:
            label = _buy_label(bought_on, brand)
            log_lines = []
            if price_changed:
                log_lines.append(f"{label}: giá mỗi ống {_vnd(batch['price_per_tube'])} → {_vnd(new_price)}")
            if payer_changed:
                log_lines.append(f"{label}: người bỏ tiền {old_name} → {new_name}")
            if tubes_changed or per_changed:
                log_lines.append(
                    f"{label}: số ống {int(batch['tubes'])} × {int(batch['per_tube'])} → {new_tubes} × {new_per}"
                )
            if recomputed:
                log_lines.append("Tính lại tiền cầu: " + ", ".join(_session_label(s["title"], s["played_at"]) for s in recomputed))
            if kept:
                log_lines.append("Giữ số cũ (đã có người trả): " + ", ".join(_session_label(s["title"], s["played_at"]) for s in kept))
            add_log(cur, group_id, None, "Kho cầu", "", actor_of(access), log_lines)
        overview = _overview(cur, group_id)
        overview["recomputed"] = recomputed
        overview["kept"] = kept
        return overview


@router.delete("/api/shuttles/batches/{batch_id}")
def delete_batch(batch_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Drop a purchase. Unused tubes go straight away. Tubes already shared across
    evenings are removed from those evenings by the host, unless one of them is paid or locked."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        batch = _find_batch(cur, batch_id, group_id)
        uses = _usage_sessions(cur, batch_id)
        if not uses:
            cur.execute("DELETE FROM shuttle_batches WHERE id = ? AND group_id = ?", (batch_id, group_id))
            return _overview(cur, group_id)
        blocked = next((row for row in uses if not row["editable"]), None)
        if blocked:
            raise HTTPException(status_code=409, detail=_blocked_detail(blocked))
        ensure_host(access, "Chỉ host xoá lần mua cầu đã tính vào buổi chơi.")
        recomputed = []
        # Oldest evening first, so the log reads in play order.
        for use in reversed(uses):
            lines = _lines_after_batch_change(cur, use["session_id"], batch_id, 0, 1, drop=True)
            _rewrite_stock(cur, group_id, use["session_id"], lines, access)
            recomputed.append(_brief(use))
        cur.execute("DELETE FROM shuttle_batches WHERE id = ? AND group_id = ?", (batch_id, group_id))
        name = str(batch["brand"] or "").strip() or "cầu chưa ghi tên"
        phrase = ", ".join(_session_label(s["title"], s["played_at"]) for s in recomputed)
        add_log(
            cur,
            group_id,
            None,
            "Kho cầu",
            "",
            actor_of(access),
            [f"Xoá lần mua {_day_label(batch['bought_on'])} ({name}) — bỏ cầu khỏi: {phrase}"],
        )
        overview = _overview(cur, group_id)
        overview["recomputed"] = recomputed
        return overview


# ---------- Inside a session ----------


@router.get("/api/sessions/{session_id}/shuttles")
def get_session_shuttles(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _session_row(cur, session_id, access["group_id"])
        return _session_state(cur, session_id, access["group_id"])


def _allocate_picks(batches: List[Dict[str, Any]], picks, total: int) -> List[Dict[str, Any]]:
    """Take the shuttles as chosen.

    A pick with `batch_id` takes that tube (two picks of the same tube add up). A pick
    without one takes the oldest open tube of that kind, as before. Both may be mixed;
    the counts still have to add up to `total`. Each line is priced from zero.
    """
    by_id = {b["id"]: b for b in batches}
    specific: Dict[int, int] = {}
    wanted: "OrderedDict[str, int]" = OrderedDict()
    for pick in picks:
        count = int(pick.count)
        if count <= 0:
            continue
        if pick.batch_id is not None:
            bid = int(pick.batch_id)
            if bid not in by_id:
                raise ValueError("Ống cầu này không còn trong kho. Tải lại trang rồi chọn lại nhé.")
            specific[bid] = specific.get(bid, 0) + count
        else:
            key = brand_key(pick.brand)
            wanted[key] = wanted.get(key, 0) + count
    if sum(specific.values()) + sum(wanted.values()) != int(total):
        raise ValueError("Số quả từng loại cộng lại chưa khớp tổng số quả.")
    left = {b["id"]: int(b["remaining"]) for b in batches}
    for bid, count in specific.items():
        batch = by_id[bid]
        if count > left[bid]:
            who = batch.get("payer_name") or "người mua"
            raise ValueError(f"Ống của {who} chỉ còn {left[bid]} quả, không đủ {count} quả.")
        left[bid] -= count
    lines: List[Dict[str, Any]] = []
    for bid, count in specific.items():
        batch = by_id[bid]
        lines.append(
            {
                "batch_id": bid,
                "count": count,
                "amount": usage_amount(0, count, batch["price_per_tube"], batch["per_tube"]),
                "payer_id": batch.get("payer_id"),
            }
        )
    adjusted = []
    for batch in batches:
        copy = dict(batch)
        copy["remaining"] = left[batch["id"]]
        adjusted.append(copy)
    kinds = {k["key"]: k for k in _kinds(adjusted)}
    for key, count in wanted.items():
        kind = kinds.get(key)
        if kind is None:
            raise ValueError("Kho không còn loại cầu này. Tải lại trang rồi chọn lại nhé.")
        if count > kind["remaining"]:
            raise ValueError(f"Loại {kind['brand'] or 'cầu chưa ghi tên'} chỉ còn {kind['remaining']} quả, không đủ {count} quả.")
        lines += allocate(kind["batches"], count)
    # One line per tube, so two picks of the same tube are priced once from zero.
    merged: Dict[int, Dict[str, Any]] = {}
    for line in lines:
        bid = int(line["batch_id"])
        if bid in merged:
            merged[bid]["count"] += int(line["count"])
            batch = by_id[bid]
            merged[bid]["amount"] = usage_amount(0, merged[bid]["count"], batch["price_per_tube"], batch["per_tube"])
        else:
            merged[bid] = dict(line)
    order = {b["id"]: i for i, b in enumerate(batches)}
    return sorted(merged.values(), key=lambda line: order[line["batch_id"]])


@router.put("/api/sessions/{session_id}/shuttles")
def use_session_shuttles(
    session_id: int,
    payload: SessionShuttlesIn,
    background: BackgroundTasks,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(default=None),
):
    from api.shuttle_alerts import process_group  # late: that module imports this one

    group_id = access["group_id"]
    # After the answer is sent: tell the phones that asked when this evening left the stock
    # short for the next one (not the phone that recorded it: it shows the pop-up itself).
    writer = hashlib.sha256(x_device_key.strip().encode()).hexdigest()[:16] if x_device_key and len(x_device_key.strip()) >= 8 else ""
    background.add_task(process_group, group_id, None, writer)
    with db_cursor() as cur:
        row = _session_row(cur, session_id, group_id)
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        participants = sorted(_session_participant_ids(cur, session_id))
        if payload.count and not participants:
            raise HTTPException(status_code=400, detail="Buổi chưa có người tham gia để chia tiền cầu.")
        _clear_session_usage(cur, session_id)
        if payload.count:
            batches = [b for b in _batches(cur, group_id, exclude_session=session_id) if b["remaining"] > 0]
            try:
                if payload.picks is not None:
                    lines = _allocate_picks(batches, payload.picks, payload.count)
                else:
                    lines = allocate(batches, payload.count)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            by_batch = {b["id"]: b for b in batches}
            _write_usage(cur, group_id, session_id, participants, lines, by_batch)
            record_monetization_event(cur, "shuttle_use", str(payload.count), group_id=group_id)
        _touch_session(cur, session_id)
        return {"session": _load_session_full(cur, session_id, group_id, actor=actor_of(access)), "shuttles": _session_state(cur, session_id, group_id)}
