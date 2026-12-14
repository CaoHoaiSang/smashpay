"""Thẻ 10 buổi / gói tháng cho khách quen (Đợt 5.4). Pure functions.

A regular buys a pass from the host (the receiver): a number of evenings, or every
evening of a month. An evening the holder and the receiver both attend uses one turn:
the holder's court + shuttle share moves to the receiver, who already has the money.
Uses are not stored: like Elo they are worked out again from the sessions, so deleting
or back-dating an evening just shifts which evenings the pass covered.
"""

import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

COUNT_CHOICES = (5, 8, 10, 12, 15, 20)
VN = timezone(timedelta(hours=7))
EARLIEST = datetime.min.replace(tzinfo=timezone.utc)


def to_utc(text: Optional[str]) -> Optional[datetime]:
    """App timestamps come two ways: UTC "2026-12-13T12:00:00Z" (settlements.paid_at) and
    VN local "2026-12-13 19:00:00" (datetime('now', 'localtime')). Both → aware UTC."""
    raw = str(text or "").strip()
    if not raw:
        return None
    utc = raw.endswith("Z")
    try:
        when = datetime.fromisoformat(raw.rstrip("Z").replace(" ", "T")[:19])
    except ValueError:
        return None
    return when.replace(tzinfo=timezone.utc if utc else VN).astimezone(timezone.utc)
RENEW_WHEN_LEFT = 2  # 8.9: remind the host to offer a new pass when 2 turns are left


def month_end(start: date) -> date:
    """Last day of a one-month pass starting on `start` (15/1 → 14/2, 1/12 → 31/12, 31/1 → 28/2)."""
    year, month = (start.year + 1, 1) if start.month == 12 else (start.year, start.month + 1)
    last = calendar.monthrange(year, month)[1]
    if start.day > last:  # 31/1 → 28/2: the whole of February
        return date(year, month, last)
    return date(year, month, start.day) - timedelta(days=1)


def allocate(
    passes: Iterable[Dict[str, Any]],
    attendance: Dict[int, Dict[str, Any]],
    skips: Iterable[Tuple[int, int]] = (),
) -> Dict[int, List[int]]:
    """Which evenings each pass covered, in play order.

    passes: {id, member_id, to_member_id, kind ("count" | "month"), uses, starts_on,
             ends_on, closed_on} (dates as "YYYY-MM-DD").
    attendance: {session_id: {"day": "YYYY-MM-DD", "order": sortable, "people": set}}.
    skips: (pass_id, session_id) the host said not to charge to the pass.
    One evening is charged to at most one pass of the same holder (the older pass first).
    An evening that was already settled when the pass was sold (attendance "locked_at":
    first transfer marked paid / fund applied, as UTC) keeps its old sums: the pass skips it,
    so selling a pass never re-opens a paid evening.
    """
    skipped: Set[Tuple[int, int]] = {(int(a), int(b)) for a, b in skips}
    taken: Set[Tuple[int, int]] = set()
    evenings = sorted(attendance.items(), key=lambda kv: kv[1]["order"])
    out: Dict[int, List[int]] = {}
    for p in sorted(passes, key=lambda p: (str(p["starts_on"]), int(p["id"]))):
        pid, holder, receiver = int(p["id"]), int(p["member_id"]), int(p["to_member_id"])
        limit: Optional[int] = int(p.get("uses") or 0) if p.get("kind") == "count" else None
        last = min(d for d in (p.get("ends_on"), p.get("closed_on")) if d) if (p.get("ends_on") or p.get("closed_on")) else None
        sold = to_utc(p.get("created_at"))
        got: List[int] = []
        for sid, ev in evenings:
            if limit is not None and len(got) >= limit:
                break
            day = ev["day"]
            if day < str(p["starts_on"]) or (last and day > str(last)):
                continue
            people = ev["people"]
            if holder not in people or receiver not in people:
                continue
            if (pid, int(sid)) in skipped or (holder, int(sid)) in taken:
                continue
            locked = ev.get("locked_at")
            if locked is not None and sold is not None and locked <= sold:
                continue
            got.append(int(sid))
            taken.add((holder, int(sid)))
        out[pid] = got
    return out


def pass_status(p: Dict[str, Any], used: int, today: date) -> Dict[str, Any]:
    """Turns left (count passes) or days left (month passes), and whether it still runs."""
    closed = bool(p.get("closed_on"))
    if p.get("kind") == "count":
        total = int(p.get("uses") or 0)
        left = max(0, total - used)
        return {
            "total": total,
            "used": used,
            "left": left,
            "active": not closed and left > 0,
            "renew": not closed and 0 < left <= RENEW_WHEN_LEFT,
        }
    end = date.fromisoformat(str(p["ends_on"]))
    days_left = (end - today).days + 1
    return {
        "total": None,
        "used": used,
        "left": max(0, days_left),
        "active": not closed and days_left > 0,
        "renew": not closed and 0 < days_left <= 5,
    }
