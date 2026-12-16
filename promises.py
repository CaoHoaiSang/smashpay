"""Hẹn ngày chuyển (12/2026): pure date helpers, always Vietnam dates.

The person who owes picks when they will transfer ("Tối nay", "Thứ 6", "Cuối tháng" or a
day of their own) on the evening's pay page. A promise is information for the receiver and
the host, never a penalty: nothing is sent automatically, and a day that has passed is
shown as "đã qua ngày hẹn", not in red.
"""

import calendar
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

MAX_DAYS = 45  # a promise further away than this is not a promise
WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def day_label(d: date) -> str:
    """"Thứ 6 18/12"."""
    return f"{WEEKDAYS[d.weekday()]} {d.day:02d}/{d.month:02d}"


def _month_end(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def options(today: date) -> List[Dict[str, Any]]:
    """The quick choices, earliest first, no two on the same day. "Thứ 6" is the next Friday
    after today; "Cuối tháng" is the last day of this month, or of next month on the last day."""
    friday = today + timedelta(days=((4 - today.weekday()) % 7) or 7)
    end = _month_end(today)
    if end <= today:
        end = _month_end(today + timedelta(days=1))
    raw = [("tonight", today, "Tối nay"), ("friday", friday, "Thứ 6"), ("month_end", end, "Cuối tháng")]
    out: List[Dict[str, Any]] = []
    seen = set()
    for key, day, name in sorted(raw, key=lambda r: r[1]):
        if day in seen:
            continue
        seen.add(day)
        out.append({"key": key, "due_on": day.isoformat(), "label": name, "day": day_label(day)})
    return out


def parse_due(text: str, today: date) -> Optional[date]:
    """The day asked for, or None when it is not a date, in the past or too far away."""
    try:
        day = date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None
    if day < today or day > today + timedelta(days=MAX_DAYS):
        return None
    return day


def describe(due_on: Optional[str], today: date) -> Optional[Dict[str, Any]]:
    """What the app shows for a stored promise."""
    try:
        day = date.fromisoformat(str(due_on or "")[:10])
    except ValueError:
        return None
    return {
        "due_on": day.isoformat(),
        "day": day_label(day),
        "today": day == today,
        "late": day < today,
    }


def latest(items: List[Dict[str, Any]], today: date) -> Optional[Dict[str, Any]]:
    """For several evenings owed to one person: the last day promised, if any."""
    days = [str(i["promise"]["due_on"]) for i in items if i.get("promise")]
    return describe(max(days), today) if days else None
