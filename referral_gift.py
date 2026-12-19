"""Mời nhóm khác, cả hai được quà (Đợt 5.6). Pure functions.

A group created from another group's ?ref= link becomes "real" after a few evenings;
then both groups get a month of PRO, once. No cash. To keep fake groups out, an evening
counts only with at least REAL_MIN_PEOPLE players and some money spent, and the evenings
must have been entered on different days (an evening typed in on the same day as
another does not count twice). Since 19/12/2026 (evidence.py) an evening also needs
REAL_MIN_DEVICES QR check-ins from phones never seen in the referring group, so a group split
off from the referrer, or one person's made-up group, earns nothing.
"""

from datetime import date
from typing import Any, Dict, Iterable

REAL_MIN_PEOPLE = 4
REAL_MIN_DEVICES = 4
DEFAULT_GIFT_SESSIONS = 3
MAX_REFERRER_GIFTS_PER_YEAR = 6


def real_days(sessions: Iterable[Dict[str, Any]], today: date) -> int:
    """sessions: {"created": "YYYY-MM-DD", "played": "YYYY-MM-DD", "people": n, "total": đ,
    "devices": fresh QR check-in phones}."""
    days = set()
    for s in sessions:
        if int(s.get("people") or 0) < REAL_MIN_PEOPLE or int(s.get("total") or 0) <= 0:
            continue
        if int(s.get("devices") or 0) < REAL_MIN_DEVICES:
            continue
        if str(s.get("played") or "") > today.isoformat():
            continue
        days.add(str(s.get("created") or "")[:10])
    days.discard("")
    return len(days)


def progress(sessions: Iterable[Dict[str, Any]], need: int, today: date) -> Dict[str, Any]:
    done = real_days(sessions, today)
    return {"done": min(done, need), "need": need, "ready": need > 0 and done >= need}
