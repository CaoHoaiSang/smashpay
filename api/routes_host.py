"""Lãi / bù của host (Đợt 3.4): GET /api/host/pnl?member_id=&month=YYYY-MM.

Only the group owner's devices see it. The owner says which member they are (the app keeps
that choice on the phone, "Bạn là ai trong nhóm?"); the answer lists, for that month, every
session where this member paid a cost or has money to collect, with what they spent, what
was marked collected, what is still pending and the profit or gap (host_pnl.py).
"""

import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

import host_pnl
import json
from court_rates import clean_rates
from pydantic import BaseModel, Field
from api.deps import require_access, require_owner
from api.ledger import _load_session_full
from database import db_cursor
from monetization import today_vn

router = APIRouter()

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
MAX_SESSIONS = 200
MAX_MONTHS = 24


@router.get("/api/host/pnl")
def host_profit(
    member_id: int = Query(...),
    month: Optional[str] = Query(default=None),
    access: Dict[str, Any] = Depends(require_owner),
):
    group_id = access["group_id"]
    month = month or today_vn().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        raise HTTPException(status_code=400, detail="Tháng phải có dạng YYYY-MM.")
    with db_cursor() as cur:
        cur.execute("SELECT id, name FROM members WHERE id = ? AND group_id = ?", (member_id, group_id))
        member = cur.fetchone()
        if not member:
            raise HTTPException(status_code=404, detail="Không tìm thấy thành viên này trong nhóm.")
        cur.execute(
            """
            SELECT DISTINCT substr(played_at, 1, 7) AS m FROM sessions
            WHERE group_id = ? AND played_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]*'
            ORDER BY m DESC LIMIT ?
            """,
            (group_id, MAX_MONTHS),
        )
        months: List[str] = [r["m"] for r in cur.fetchall()]
        cur.execute(
            "SELECT id FROM sessions WHERE group_id = ? AND substr(played_at, 1, 7) = ? ORDER BY played_at, id LIMIT ?",
            (group_id, month, MAX_SESSIONS),
        )
        session_ids = [int(r["id"]) for r in cur.fetchall()]
        rows = [host_pnl.session_pnl(_load_session_full(cur, sid, group_id), member_id) for sid in session_ids]
    return {"member_id": member_id, "member_name": member["name"], "month": month, "months": months, **host_pnl.month_pnl(rows)}


# ---------- Đợt 8.10: giá sân theo khung giờ ----------


class CourtRatesIn(BaseModel):
    normal: int = Field(default=0, ge=0, le=5_000_000)  # 0 = forget the prices
    peak: int = Field(default=0, ge=0, le=5_000_000)
    peak_from: str = Field(default="", max_length=5)
    peak_to: str = Field(default="", max_length=5)
    weekend_peak: bool = False


def _rates(cur, group_id: int) -> Dict[str, Any]:
    cur.execute("SELECT court_rates FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    try:
        return clean_rates(json.loads((row["court_rates"] if row else "") or "{}"))
    except ValueError:
        return {}


@router.get("/api/group/court-rates")
def get_court_rates(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return {"rates": _rates(cur, access["group_id"])}


def check_rates(payload: CourtRatesIn) -> Dict[str, Any]:
    """The cleaned rates, or 400 when a peak price has no window."""
    rates = clean_rates(payload.model_dump())
    if payload.peak and payload.peak != payload.normal and not rates.get("peak"):
        raise HTTPException(status_code=400, detail="Giờ vàng cần khung giờ (VD 17:00–21:00) hoặc chọn “cả ngày cuối tuần”.")
    return rates


@router.put("/api/group/court-rates")
def put_court_rates(payload: CourtRatesIn, access: Dict[str, Any] = Depends(require_owner)):
    rates = check_rates(payload)
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET court_rates = ? WHERE id = ?", (json.dumps(rates) if rates else "", access["group_id"]))
        return {"rates": rates}
