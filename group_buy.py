"""Mua chung cầu theo thùng (đợt 2, 19/12/2026, owner approved mockups O1–O4) — pure functions.

Groups running low order tubes in a shared round with one distributor. A shuttle type ships only
when the round's orders reach a box (box_tubes) by the closing time; otherwise its orders cancel
themselves and nobody loses anything. Groups pay the distributor directly: SmashPay never takes or
holds money (NĐ 52/2024) and only gets a referral fee from the distributor.
"""

import re
from datetime import datetime
from typing import Any, Dict, Iterable, Optional

MAX_TUBES = 60
PHONE_KEEP_DAYS = 30  # after delivery the recipient's number is wiped
ACTIVE = ("ordered", "confirmed", "delivered")


def totals(orders: Iterable[Dict[str, Any]]) -> Dict[int, Dict[str, int]]:
    """item id -> {tubes, groups} of the orders still standing."""
    out: Dict[int, Dict[str, int]] = {}
    for o in orders:
        if o.get("status") not in ACTIVE:
            continue
        t = out.setdefault(int(o["item_id"]), {"tubes": 0, "groups": 0})
        t["tubes"] += int(o["tubes"])
        t["groups"] += 1
    return out


def full(items: Iterable[Dict[str, Any]], orders: Iterable[Dict[str, Any]]) -> Dict[int, bool]:
    """item id -> the round's orders filled at least one box."""
    t = totals(orders)
    return {int(i["id"]): t.get(int(i["id"]), {}).get("tubes", 0) >= int(i["box_tubes"]) for i in items}


def closed(close_at: str, now: datetime) -> bool:
    try:
        return now >= datetime.strptime(str(close_at)[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return False


def clean_phone(text: str) -> str:
    """A Vietnamese phone number as 0xxxxxxxxx, or '' when it is not one."""
    digits = re.sub(r"\D", "", str(text or ""))
    if digits.startswith("84") and len(digits) in (11, 12):
        digits = "0" + digits[2:]
    return digits if re.fullmatch(r"0\d{9,10}", digits) else ""


def mask_phone(phone: str) -> str:
    p = clean_phone(phone)
    return f"{p[:2]}•• ••• {p[-3:]}" if p else ""


def fee(orders: Iterable[Dict[str, Any]], prices: Dict[int, int], pct: float) -> int:
    """The referral fee of a round's shipped orders (an estimate for the site owner)."""
    total = sum(int(o["tubes"]) * int(prices.get(int(o["item_id"]), 0)) for o in orders if o.get("status") in ("confirmed", "delivered", "received"))
    return int(round(total * max(0.0, float(pct or 0)) / 100))


def clean_text(text: Optional[str], limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]
