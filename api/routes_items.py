"""Đợt 8.2 Món riêng từng người: the group's saved extras with a price.

Court and shuttles stay shared; drinks, racket rental or an extra tube for one person are
items of a "theo món" expense (already in the calculator: each item has its own people
and "mỗi người X" or "chia tổng"). These presets only make adding them a tap: everyone in
the group reads them, the host keeps the list.
"""

from typing import Any, Dict, List, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.deps import require_access, require_owner
from database import db_cursor

router = APIRouter()

MAX_PRESETS = 20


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
