"""Kho cầu, nhắc mua đúng lúc (15/12/2026): what the group usually does, learnt from its own
evenings, and when a "sắp hết cầu" push is due.

Pure functions, no database. Three habits are read:
- how many shuttles an evening uses (shuttle_stock.estimate → `need`);
- which weekdays the group plays (sessions of the last PLAY_WEEKS weeks);
- the next evening: an open sign-up sheet / a session already created for a later day
  wins over the weekday habit.

A push is sent at most once a day, never between QUIET_FROM and QUIET_UNTIL (Vietnam
time), and at most MAX_PUSHES times for one "low" spell:
  "first"  as soon as the stock is short for one evening (right after the evening that
           emptied it, or the next morning);
  "d2"/"d1" two days and one day before the next evening, while it is still short.
Nothing is sent on the day itself: too late to buy.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PLAY_WEEKS = 8
MIN_WEEKS_FOR_DAY = 2  # a weekday counts once the group played on it in 2 different weeks
MIN_SHARE_OF_WEEKS = 0.25  # ... and in at least a quarter of the weeks it played at all
REMIND_DAYS_BEFORE = (2, 1)
QUIET_FROM = 21  # no push from 21:00 ...
QUIET_UNTIL = 8  # ... to 08:00
MAX_PUSHES = 4
SNOOZE_DAYS = 1

WEEKDAY_NAMES = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")


def _as_date(value: Any) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def play_weekdays(played: Iterable[Any], today: date, weeks: int = PLAY_WEEKS) -> List[int]:
    """Weekdays (0 = Thứ 2 … 6 = Chủ nhật) the group usually plays on, most frequent first."""
    start = today - timedelta(days=7 * weeks)
    weeks_by_day: Dict[int, set] = {}
    all_weeks = set()
    for value in played:
        day = _as_date(value)
        if day is None or day > today or day < start:
            continue
        week = day.isocalendar()[:2]
        all_weeks.add(week)
        weeks_by_day.setdefault(day.weekday(), set()).add(week)
    if not all_weeks:
        return []
    floor = max(MIN_WEEKS_FOR_DAY, MIN_SHARE_OF_WEEKS * len(all_weeks))
    usual = [(len(w), wd) for wd, w in weeks_by_day.items() if len(w) >= floor]
    return [wd for _, wd in sorted(usual, key=lambda x: (-x[0], x[1]))]


def next_play(
    today: date, weekdays: Sequence[int], planned: Iterable[Any] = (), played_today: bool = False
) -> Tuple[Optional[date], Optional[str]]:
    """(date, "plan" | "habit") of the next evening, or (None, None). Today counts until the
    group has played today. A planned date (sign-up sheet, session made ahead) wins over a
    habit date on a later day; on the same day it is reported as "plan"."""
    first = today + timedelta(days=1) if played_today else today
    plans = sorted(d for d in (_as_date(p) for p in planned) if d is not None and d >= first)
    habit = None
    if weekdays:
        for offset in range(0, 8):
            day = first + timedelta(days=offset)
            if day.weekday() in weekdays:
                habit = day
                break
    if plans and (habit is None or plans[0] <= habit):
        return plans[0], "plan"
    if habit is not None:
        return habit, "habit"
    return None, None


def weekdays_text(weekdays: Sequence[int]) -> str:
    return ", ".join(WEEKDAY_NAMES[w] for w in sorted(set(int(w) for w in weekdays if 0 <= int(w) <= 6)))


def day_text(day: date) -> str:
    return f"{WEEKDAY_NAMES[day.weekday()]} {day.day}/{day.month}"


def brand_key(brand: Any) -> str:
    """Two purchases are the same kind of shuttle when their names match, ignoring case and
    extra spaces. Different kinds are never merged: their prices differ."""
    return " ".join(str(brand or "").lower().split())


def due_stage(now: datetime, days_to_play: Optional[int], next_play_on: Optional[date], row: Dict[str, Any]) -> Optional[str]:
    """Which push (if any) is due now for a group whose stock is short. `row` is the
    shuttle_alerts row (or {}): first_sent_at, reminded_for, last_push_on, pushes, snooze_until."""
    if now.hour >= QUIET_FROM or now.hour < QUIET_UNTIL:
        return None
    today = now.date()
    snooze = _as_date(row.get("snooze_until"))
    if snooze is not None and today < snooze:
        return None
    if _as_date(row.get("last_push_on")) == today:
        return None
    if int(row.get("pushes") or 0) >= MAX_PUSHES:
        return None
    if not row.get("first_sent_at"):
        return "first"
    if days_to_play in REMIND_DAYS_BEFORE and next_play_on is not None:
        if row.get("reminded_for") != stage_key(next_play_on, days_to_play):
            return f"d{days_to_play}"
    return None


def stage_key(next_play_on: date, days_to_play: int) -> str:
    return f"{next_play_on.isoformat()}:{days_to_play}"


def stock_message(info: Dict[str, Any], group_name: str = "", group_id: Optional[int] = None) -> Dict[str, Any]:
    """The push itself: numbers only, no shop link (the labelled link lives in the app)."""
    stock = int(info.get("stock") or 0)
    need = info.get("need")
    title = ("🏸 Kho cầu đã hết" if stock <= 0 else "🏸 Kho cầu sắp hết") + (f" · {group_name}" if group_name else "")
    body = "Kho không còn quả nào." if stock <= 0 else f"Còn {stock} quả"
    if stock > 0:
        body += f", nhóm thường dùng ~{need} quả mỗi buổi." if need else "."
    day = _as_date(info.get("next_play"))
    days = info.get("days_to_play")
    if day is not None and days is not None and days >= 1:
        when = "ngày mai" if days == 1 else f"còn {days} ngày"
        body += f" Buổi tới {day_text(day)} ({when}), mua sớm cho kịp nhé."
    else:
        body += " Mua thêm cho buổi tới nhé."
    suffix = f"&g={int(group_id)}" if group_id else ""
    return {
        "title": title,
        "body": body[:200],
        "tag": f"stock-{group_id or 0}",
        "url": "/?kho=1" + suffix,
        "actions": [
            {"action": "bought", "title": "Đã mua rồi", "url": "/?kho=mua" + suffix},
            {"action": "view", "title": "Xem kho", "url": "/?kho=1" + suffix},
        ],
    }
