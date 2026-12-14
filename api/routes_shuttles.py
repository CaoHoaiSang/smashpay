"""Shuttle stock (Kho cầu): tubes bought ahead for the group, used a few per session.

Using N shuttles in a session takes them from the oldest tube first and writes the cost
as a normal shuttle expense (equal split, paid by whoever bought that tube), so the
person who bought the tube is paid back through the usual transfers. Using shuttles
again replaces the earlier figure; deleting that expense or the session puts the
shuttles back (shuttle_usage rows go with the expense).
"""

from collections import OrderedDict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException

from api.deps import require_access
from api.ledger import _guard_fresh, _load_session_full, _session_participant_ids
from api.schemas import SessionShuttlesIn, ShuttleBatchIn, ShuttleCloseIn
from api.money_log import actor_of, guard_session
from database import db_cursor
from monetization import record_monetization_event, today_vn
from shuttle_stock import allocate, estimate, quantity

router = APIRouter()

MAX_OPEN_BATCHES = 30
RECENT_SESSIONS = 8


def _batches(cur, group_id: int, exclude_session: Optional[int] = None) -> List[Dict[str, Any]]:
    """Every batch, oldest first, with what other sessions already used from it."""
    cur.execute(
        """
        SELECT b.id, b.bought_on, b.brand, b.tubes, b.per_tube, b.price_per_tube, b.payer_id,
               b.closed_at, m.name AS payer_name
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
        row["used"] = used.get(row["id"], 0)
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


def _overview(cur, group_id: int) -> Dict[str, Any]:
    batches = _batches(cur, group_id)
    stock = sum(b["remaining"] for b in batches)
    recent = _recent_usage(cur, group_id)
    cur.execute("SELECT COALESCE(SUM(amount), 0) AS spent, COALESCE(SUM(count), 0) AS used FROM shuttle_usage WHERE group_id = ?", (group_id,))
    totals = cur.fetchone()
    if batches:
        outlook = estimate(stock, [r["count"] for r in recent])
    else:
        outlook = {"avg_per_session": None, "sessions_left": None, "low": False, "low_threshold": 0}
    return {
        "stock": stock,
        "batches": list(reversed(batches)),  # newest first for the card
        "recent": recent,
        "used_total": int(totals["used"] or 0),
        "spent_total": int(totals["spent"] or 0),
        **outlook,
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
        "batches": [
            {
                "id": b["id"],
                "brand": b["brand"],
                "remaining": b["remaining"],
                "used_before": b["used"],
                "price_per_tube": b["price_per_tube"],
                "per_tube": b["per_tube"],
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


# ---------- Group card ----------


@router.get("/api/shuttles")
def get_shuttles(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _overview(cur, access["group_id"])


@router.post("/api/shuttles/batches", status_code=201)
def add_batch(payload: ShuttleBatchIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT 1 FROM members WHERE id = ? AND group_id = ?", (payload.payer_id, group_id))
        if not cur.fetchone():
            raise HTTPException(status_code=400, detail="Người mua cầu phải là thành viên của nhóm.")
        cur.execute("SELECT COUNT(*) AS n FROM shuttle_batches WHERE group_id = ? AND closed_at IS NULL", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_OPEN_BATCHES:
            raise HTTPException(status_code=400, detail="Kho đang có quá nhiều lần mua chưa dùng hết. Bấm \"Đã hết\" ở các lần cũ trước.")
        bought_on = payload.bought_on or today_vn().isoformat()
        if bought_on > today_vn().isoformat():
            raise HTTPException(status_code=400, detail="Ngày mua không thể ở tương lai.")
        cur.execute(
            """
            INSERT INTO shuttle_batches (group_id, bought_on, brand, tubes, per_tube, price_per_tube, payer_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, bought_on, payload.brand.strip(), payload.tubes, payload.per_tube, payload.price_per_tube, payload.payer_id),
        )
        record_monetization_event(cur, "shuttle_batch", str(payload.tubes), group_id=group_id)
        return _overview(cur, group_id)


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


@router.delete("/api/shuttles/batches/{batch_id}")
def delete_batch(batch_id: int, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT 1 FROM shuttle_batches WHERE id = ? AND group_id = ?", (batch_id, group_id))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy lần mua cầu này.")
        cur.execute("SELECT COUNT(*) AS n FROM shuttle_usage WHERE batch_id = ?", (batch_id,))
        if int(cur.fetchone()["n"]):
            raise HTTPException(
                status_code=409,
                detail="Cầu của lần mua này đã được tính vào buổi chơi. Bấm \"Đã hết\" thay vì xóa, hoặc bỏ cầu kho ở các buổi đó trước.",
            )
        cur.execute("DELETE FROM shuttle_batches WHERE id = ? AND group_id = ?", (batch_id, group_id))
        return _overview(cur, group_id)


# ---------- Inside a session ----------


@router.get("/api/sessions/{session_id}/shuttles")
def get_session_shuttles(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _session_row(cur, session_id, access["group_id"])
        return _session_state(cur, session_id, access["group_id"])


@router.put("/api/sessions/{session_id}/shuttles")
def use_session_shuttles(session_id: int, payload: SessionShuttlesIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        row = _session_row(cur, session_id, group_id)
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        participants = sorted(_session_participant_ids(cur, session_id))
        if payload.count and not participants:
            raise HTTPException(status_code=400, detail="Buổi chưa có người tham gia để chia tiền cầu.")
        _clear_session_usage(cur, session_id)
        if payload.count:
            batches = [b for b in _batches(cur, group_id, exclude_session=session_id) if b["remaining"] > 0]
            try:
                lines = allocate(batches, payload.count)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            by_batch = {b["id"]: b for b in batches}
            # A tube nobody paid for (a gift from Tích cầu) costs 0đ: it still gets its own 0đ line so the
            # session shows where the shuttles came from, and deleting that line puts them back.
            if any(line["payer_id"] is None and line["amount"] for line in lines):
                raise HTTPException(status_code=400, detail="Một lần mua cầu không còn người trả tiền (thành viên đã bị xóa). Bấm \"Đã hết\" ở lần đó rồi thử lại.")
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
            record_monetization_event(cur, "shuttle_use", str(payload.count), group_id=group_id)
        _touch_session(cur, session_id)
        return {"session": _load_session_full(cur, session_id, group_id, actor=actor_of(access)), "shuttles": _session_state(cur, session_id, group_id)}
