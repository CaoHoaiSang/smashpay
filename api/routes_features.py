"""Nhóm dùng những gì: twelve switches for the whole group (share_data = Góp số liệu ẩn danh, đợt 2).

The app hides the cards of a switch that is off. Nothing is deleted and these routes do
not block the feature's own API. parking / stock / buy are the price book's parking_mode
and shuttle_mode. The other eight are a JSON object on groups.features; a key that was
never saved is guessed from data the group already has. "round" (Làm tròn tiền chuyển) is
not a card: it changes the amounts of the transfers (api/ledger.session_rounding).
"""

import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import price_book
from api.deps import require_access, require_owner
from api.routes_prices import shown_book
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

# Order is the order the app shows.
FEATURE_KEYS = (
    "parking",
    "guest_fee",
    "stock",
    "buy",
    "round",
    "fund",
    "passes",
    "deposit",
    "autopay",
    "ranking",
    "tournaments",
    "share_data",
)
STORED_KEYS = ("guest_fee", "round", "fund", "passes", "deposit", "autopay", "ranking", "tournaments", "share_data")
SET_KEY = "_set"  # in groups.features: which switches the group flipped itself


class FeaturesIn(BaseModel):
    features: Dict[str, bool]


def _load_stored(cur, group_id: int):
    """(parsed object, saved). saved is false while groups.features is still empty."""
    cur.execute("SELECT features FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    text = "" if row is None else (row["features"] or "")
    saved = bool(str(text).strip())
    data: Dict[str, Any] = {}
    if saved:
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = {}
        if isinstance(parsed, dict):
            data = parsed
    return data, saved


def _guess_stored(cur, group_id: int) -> Dict[str, bool]:
    """Defaults for the stored switches when the group has not saved them."""
    gid = (group_id,)

    def has(sql: str) -> bool:
        cur.execute(sql, gid)
        return cur.fetchone() is not None

    fund = has("SELECT 1 FROM fund_entries WHERE group_id = ? LIMIT 1") or has(
        "SELECT 1 FROM fund_settings WHERE group_id = ? AND holder_member_id IS NOT NULL LIMIT 1"
    )
    tournaments = has("SELECT 1 FROM tournaments WHERE group_id = ? LIMIT 1") or has(
        "SELECT 1 FROM open_tours WHERE group_id = ? LIMIT 1"
    )
    return {
        "guest_fee": has("SELECT 1 FROM sessions WHERE group_id = ? AND COALESCE(guest_fee, 0) > 0 LIMIT 1"),
        "fund": fund,
        "passes": has("SELECT 1 FROM session_passes WHERE group_id = ? LIMIT 1"),
        "deposit": has("SELECT 1 FROM signups WHERE group_id = ? AND COALESCE(deposit, 0) > 0 LIMIT 1"),
        "autopay": has("SELECT 1 FROM bank_hooks WHERE group_id = ? LIMIT 1"),
        "ranking": True,
        "tournaments": tournaments,
        # Làm tròn tiền chuyển (18/12/2026): off until a leader turns it on.
        "round": False,
        # Góp số liệu ẩn danh (đợt 2): rà 20/12/2026 (E5, Luật 91/2025 — agreement first, never
        # on by default): off until the Trưởng / Phó nhóm turns it on.
        "share_data": False,
    }


def shares_data(features_text: Any) -> bool:
    """Whether a group's numbers may go into the anonymous market report (api/routes_market.py)."""
    try:
        parsed = json.loads(features_text or "{}")
    except ValueError:
        parsed = {}
    return isinstance(parsed, dict) and parsed.get("share_data") is True


def _price_flags(book: Dict[str, Any]) -> Dict[str, bool]:
    mode = book.get("shuttle_mode") or "buy"
    parking_mode = book.get("parking_mode") or "self"
    return {
        "parking": parking_mode != "self",
        "stock": mode in ("stock", "both"),
        "buy": mode in ("buy", "both"),
    }


def feature_flags(cur, group_id: int) -> Dict[str, bool]:
    """The switches the app should show, stored value or guess."""
    stored, _saved = _load_stored(cur, group_id)
    guess = _guess_stored(cur, group_id)
    flags = _price_flags(shown_book(cur, group_id))
    out = {}
    for key in STORED_KEYS:
        out[key] = bool(stored[key]) if key in stored else bool(guess[key])
    out.update(flags)
    return {key: bool(out[key]) for key in FEATURE_KEYS}


def _payload(cur, group_id: int, access: Dict[str, Any]) -> Dict[str, Any]:
    stored, saved = _load_stored(cur, group_id)
    return {
        "features": feature_flags(cur, group_id),
        "saved": saved,
        # Switches the group flipped itself; the rest were saved along with a guess.
        "chosen": [key for key in STORED_KEYS if key in stored.get(SET_KEY, stored)],
        "can_edit": access.get("role") == "owner",
    }


def _apply_price(cur, group_id: int, parking: bool, stock: bool, buy: bool) -> None:
    """Write parking / stock / buy into the price book. A group that never saved one
    starts from the same guess the price-book screen shows, so this save makes it saved
    too. Court rates and saved items are not touched."""
    book = dict(shown_book(cur, group_id))
    if parking:
        if book.get("parking_mode") == "self":
            book["parking_mode"] = "court"
    else:
        book["parking_mode"] = "self"
    if stock and buy:
        book["shuttle_mode"] = "both"
    elif stock:
        book["shuttle_mode"] = "stock"
    elif buy:
        book["shuttle_mode"] = "buy"
    else:
        book["shuttle_mode"] = "included"
    book = price_book.check_book(book)
    cur.execute("UPDATE groups SET price_book = ? WHERE id = ?", (json.dumps(book), group_id))


@router.get("/api/group/features")
def get_features(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _payload(cur, access["group_id"], access)


@router.put("/api/group/features")
def put_features(payload: FeaturesIn, access: Dict[str, Any] = Depends(require_owner)):
    unknown = [key for key in payload.features if key not in FEATURE_KEYS]
    if unknown:
        raise HTTPException(status_code=400, detail="Không có mục này trong danh sách nhóm dùng.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        before, _saved = _load_stored(cur, group_id)
        current = feature_flags(cur, group_id)
        for key, value in payload.features.items():
            current[key] = bool(value)
        stored: Dict[str, Any] = {key: bool(current[key]) for key in STORED_KEYS}
        # A save from before SET_KEY existed: every stored switch counts as the group's own word.
        own = before.get(SET_KEY, [key for key in STORED_KEYS if key in before])
        stored[SET_KEY] = sorted({*own, *(key for key in payload.features if key in STORED_KEYS)})
        cur.execute(
            "UPDATE groups SET features = ? WHERE id = ?",
            (json.dumps(stored, ensure_ascii=False), group_id),
        )
        _apply_price(cur, group_id, current["parking"], current["stock"], current["buy"])
        record_monetization_event(cur, "features", "save", group_id=group_id)
        return _payload(cur, group_id, access)
