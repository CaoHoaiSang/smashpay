"""Bảng giá của nhóm (18/12/2026) and an evening's own prices.

GET /api/group/price-book — every phone in the group: the court's rates (court_rates.py),
the group's usual prices (price_book.py: courts, where shuttles come from, shuttle price,
parking per person and who pays it) and the saved items (Món hay dùng). `saved` = the host
has saved the book once; before that the book is a guess (stock if the group has tubes).
PUT /api/group/price-book — host only: rates + book (+ items when sent) in one save.
PUT /api/sessions/{id}/price-plan — any phone in the group: this evening's own prices
("Giá buổi này"), only what differs from the group's; parking per person stays in
sessions.parking_fee as before. These are prices for filling in expenses, not money:
the money is still the expenses the phone writes with them.
"""

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import price_book
import api.cost_lock as cost_lock
from api.deps import require_access, require_owner
from api.ledger import _guard_fresh, _load_session_full
from api.money_log import actor_of, guard_session
from api.routes_host import CourtRatesIn, _rates, check_rates
from api.routes_items import MAX_PRESETS, ItemPresetIn, _list as list_presets, replace_presets
from database import db_cursor

router = APIRouter()


class PriceBookIn(BaseModel):
    rates: CourtRatesIn = Field(default_factory=CourtRatesIn)
    book: Dict[str, Any] = Field(default_factory=dict)
    items: Optional[List[ItemPresetIn]] = Field(default=None, max_length=MAX_PRESETS)


class SessionPlanIn(BaseModel):
    plan: Dict[str, Any] = Field(default_factory=dict)
    parking_fee: Optional[int] = Field(default=None, ge=0, le=price_book.MAX_PARKING)
    base_updated_at: Optional[str] = None


def read_book(cur, group_id: int) -> Dict[str, Any]:
    """The saved book, cleaned; {} when the host never saved one."""
    cur.execute("SELECT price_book FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    try:
        raw = json.loads((row["price_book"] if row else "") or "{}")
    except ValueError:
        raw = {}
    return price_book.clean_book(raw)


def shown_book(cur, group_id: int) -> Dict[str, Any]:
    """The book the group sees: the saved one, or the guess (stock when the group has tubes)."""
    book = read_book(cur, group_id)
    if book:
        return book
    cur.execute("SELECT 1 FROM shuttle_batches WHERE group_id = ? LIMIT 1", (group_id,))
    return {**price_book.DEFAULT_BOOK, "shuttle_mode": "stock" if cur.fetchone() else "buy"}


def _view(cur, group_id: int, access: Dict[str, Any]) -> Dict[str, Any]:
    saved = bool(read_book(cur, group_id))
    book = shown_book(cur, group_id)
    return {
        "rates": _rates(cur, group_id),
        "book": book,
        "saved": saved,
        "items": list_presets(cur, group_id),
        "max_items": MAX_PRESETS,
        "can_edit": access.get("role") == "owner",
    }


@router.get("/api/group/price-book")
def get_price_book(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _view(cur, access["group_id"], access)


@router.put("/api/group/price-book")
def put_price_book(payload: PriceBookIn, access: Dict[str, Any] = Depends(require_owner)):
    rates = check_rates(payload.rates)
    try:
        book = price_book.check_book(payload.book)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            "UPDATE groups SET court_rates = ?, price_book = ? WHERE id = ?",
            (json.dumps(rates) if rates else "", json.dumps(book), group_id),
        )
        if payload.items is not None:
            replace_presets(cur, group_id, payload.items)
        return _view(cur, group_id, access)


@router.put("/api/sessions/{session_id}/price-plan")
def put_session_plan(session_id: int, payload: SessionPlanIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT id, updated_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        plan = price_book.clean_plan(payload.plan)
        cur.execute(
            "UPDATE sessions SET price_plan = ?, updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (json.dumps(plan) if plan else "", session_id),
        )
        if payload.parking_fee is not None:
            cur.execute("UPDATE sessions SET parking_fee = ? WHERE id = ?", (payload.parking_fee, session_id))
        return _load_session_full(cur, session_id, group_id, actor=actor_of(access))
