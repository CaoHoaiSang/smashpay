"""Đợt 8.2 Món riêng từng người: the group's saved extras with a price.

Court and shuttles stay shared; drinks, racket rental or an extra tube for one person are
items of a "theo món" expense (already in the calculator: each item has its own people
and "mỗi người X" or "chia tổng"). These presets only make adding them a tap: everyone in
the group reads them, the host keeps the list.
"""

from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api import cost_lock
from api.deps import require_access, require_owner
from api.ledger import (
    _assert_members_in_group,
    _compute_stored_total,
    _expense_member_ids,
    _guard_fresh,
    _load_session_full,
    _session_participant_ids,
    _write_expense_children,
)
from api.money_log import actor_of, guard_session
from api.schemas import ExpenseIn, ExpenseItemIn
from database import db_cursor

router = APIRouter()

MAX_PRESETS = 20
MAX_TREAT_PAYERS = 20


class ItemPresetIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    amount: int = Field(..., ge=0, le=10_000_000)
    pricing_mode: Literal["per_person", "split_total"] = "per_person"
    # the expense category it was saved from (drink, snack, other…); '' = any kind
    kind: str = Field("", max_length=16, pattern=r"^[a-z_]*$")


class ItemPresetsIn(BaseModel):
    items: List[ItemPresetIn] = Field(default_factory=list, max_length=MAX_PRESETS)


def _list(cur, group_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT id, name, amount, pricing_mode, kind FROM item_presets WHERE group_id = ? ORDER BY sort, id",
        (group_id,),
    )
    return [dict(r) for r in cur.fetchall()]


@router.get("/api/item-presets")
def get_presets(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return {"items": _list(cur, access["group_id"]), "max": MAX_PRESETS}


def replace_presets(cur, group_id: int, items: List[ItemPresetIn]) -> None:
    """Replace the whole list (the host edits it in one place). Same name twice in one kind:
    the last wins (the same name may be a drink and a snack)."""
    seen: Dict[str, ItemPresetIn] = {}
    for item in items:
        name = " ".join(item.name.split())
        if name:
            seen[f"{item.kind}\n{name.casefold()}"] = ItemPresetIn(
                name=name, amount=item.amount, pricing_mode=item.pricing_mode, kind=item.kind
            )
    cur.execute("DELETE FROM item_presets WHERE group_id = ?", (group_id,))
    for sort, item in enumerate(seen.values()):
        cur.execute(
            "INSERT INTO item_presets (group_id, name, amount, pricing_mode, kind, sort) VALUES (?, ?, ?, ?, ?, ?)",
            (group_id, item.name, item.amount, item.pricing_mode, item.kind, sort),
        )


@router.put("/api/item-presets")
def save_presets(payload: ItemPresetsIn, access: Dict[str, Any] = Depends(require_owner)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        replace_presets(cur, group_id, payload.items)
        return {"items": _list(cur, group_id), "max": MAX_PRESETS}


@router.get("/api/sessions/{session_id}/last-items")
def last_items(
    session_id: int,
    kind: Literal["snack", "drink"] = Query(...),
    access: Dict[str, Any] = Depends(require_access),
):
    """"Giống buổi trước": who had what in the group's latest earlier evening with a Bánh / Nước
    expense. Read only; the phone keeps the people who came tonight and lets the host change it."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT played_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        this = cur.fetchone()
        if not this:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi chơi.")
        cur.execute(
            """
            SELECT s.id, s.title, s.played_at FROM sessions s
            WHERE s.group_id = ? AND s.id <> ? AND COALESCE(s.is_template, 0) = 0
              AND substr(s.played_at, 1, 10) <= substr(?, 1, 10)
              AND EXISTS (SELECT 1 FROM expenses e JOIN expense_items i ON i.expense_id = e.id
                          WHERE e.session_id = s.id AND e.category = ? AND e.split_type = 'itemized')
            ORDER BY substr(s.played_at, 1, 10) DESC, s.id DESC LIMIT 1
            """,
            (group_id, session_id, this["played_at"], kind),
        )
        last = cur.fetchone()
        if not last:
            return {"session_id": None, "played_at": "", "title": "", "payer_id": None, "items": []}
        cur.execute(
            """
            SELECT e.payer_id, i.id, i.item_name, i.amount, i.pricing_mode FROM expenses e
            JOIN expense_items i ON i.expense_id = e.id
            WHERE e.session_id = ? AND e.category = ? AND e.split_type = 'itemized' ORDER BY e.id, i.id
            """,
            (last["id"], kind),
        )
        rows = [dict(r) for r in cur.fetchall()]
        items = []
        for r in rows:
            cur.execute("SELECT member_id FROM expense_item_participants WHERE item_id = ? ORDER BY member_id", (r["id"],))
            people = [int(x["member_id"]) for x in cur.fetchall()]
            if people:
                items.append(
                    {"item_name": r["item_name"], "amount": r["amount"], "pricing_mode": r["pricing_mode"], "participant_ids": people}
                )
        return {
            "session_id": last["id"],
            "played_at": last["played_at"],
            "title": last["title"],
            "payer_id": rows[0]["payer_id"] if rows else None,
            "items": items,
        }


class TreatPayerIn(BaseModel):
    payer_id: Optional[int] = None
    items: List[ExpenseItemIn] = Field(..., min_length=1, max_length=200)


class TreatsIn(BaseModel):
    kind: Literal["snack", "drink"]
    title: str = Field(..., min_length=1, max_length=120)
    # the expenses this list was opened from (none = a new one)
    expense_ids: List[int] = Field(default_factory=list, max_length=MAX_TREAT_PAYERS)
    # one per person who fronted something; empty = nobody has anything left, delete them
    payers: List[TreatPayerIn] = Field(default_factory=list, max_length=MAX_TREAT_PAYERS)
    base_updated_at: Optional[str] = None


@router.post("/api/sessions/{session_id}/treats")
def write_treats(session_id: int, payload: TreatsIn, access: Dict[str, Any] = Depends(require_access)):
    """21/12/2026 (mockup BM1-BM5): Bánh / Nước when two friends each went to buy something. One
    expense per payer, all of them in one go: written one by one, the transfers would be worked out
    in between and a transfer already marked as paid could lose its mark."""
    group_id = access["group_id"]
    who = [p.payer_id for p in payload.payers]
    if len(set(who)) != len(who):
        raise HTTPException(status_code=400, detail="Mỗi người trả chỉ một phần.")
    if not payload.payers and not payload.expense_ids:
        raise HTTPException(status_code=400, detail="Chưa ai có món nào.")
    with db_cursor() as cur:
        cur.execute("SELECT updated_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)

        cur.execute(
            "SELECT id, payer_id FROM expenses WHERE session_id = ? AND category = ? AND split_type = 'itemized'"
            " AND COALESCE(added_via, '') <> 'self' ORDER BY id",
            (session_id, payload.kind),
        )
        mine = set(payload.expense_ids)
        old = [dict(r) for r in cur.fetchall() if r["id"] in mine]
        if len(old) != len(mine):
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản chi.")

        allowed = _session_participant_ids(cur, session_id)
        # The same payer keeps the same expense; a new payer takes over one that is left, else a new row.
        left = [e for e in old if e["payer_id"] not in who]
        kept = {e["payer_id"]: e for e in old if e["payer_id"] in who}
        left += [e for e in old if e["payer_id"] in who and kept[e["payer_id"]]["id"] != e["id"]]
        title = payload.title.strip() or ("Bánh" if payload.kind == "snack" else "Nước")
        for part in payload.payers:
            body = ExpenseIn(category=payload.kind, title=title, split_type="itemized", payer_id=part.payer_id, unit_fee=0, items=part.items)
            _assert_members_in_group(cur, _expense_member_ids(body), group_id)
            total = _compute_stored_total(body, allowed)
            at = kept.get(part.payer_id) or (left.pop(0) if left else None)
            if at:
                expense_id = at["id"]
                cur.execute(
                    "UPDATE expenses SET title = ?, payer_id = ?, total_amount = ? WHERE id = ?",
                    (title, part.payer_id, total, expense_id),
                )
            else:
                cur.execute(
                    "INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee)"
                    " VALUES (?, ?, ?, 'itemized', ?, ?, NULL, 0)",
                    (session_id, payload.kind, title, part.payer_id, total),
                )
                expense_id = cur.lastrowid
            _write_expense_children(cur, expense_id, body, allowed)
        for e in left:
            cur.execute("DELETE FROM expenses WHERE id = ?", (e["id"],))
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        return _load_session_full(cur, session_id, group_id, actor=actor_of(access))
