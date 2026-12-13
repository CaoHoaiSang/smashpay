"""Notices by occasion ("thông báo theo dịp"): pure functions.

The server decides *which* notices a group may see today, always by the calendar in
Vietnam (UTC+7) whatever time zone the server or the phone runs in. The phone decides
*whether* to show one right now (how many times it was seen, the × button, not on the
VietQR screen or while scoring), see `noticeAllowed` in static/app.js.

Priority (lower first), from the handoff doc: system tasks, coming back after a
while, milestones and moments, holiday greetings, promotions, the coffee tip.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

VN_TZ = timezone(timedelta(hours=7))

PRIORITY_SYSTEM = 10
PRIORITY_COMEBACK = 20
PRIORITY_MOMENT = 30
PRIORITY_GREETING = 40
PRIORITY_PROMO = 50
PRIORITY_TIP = 60

# "Nhìn lại <năm>": from 20 December until 10 January of the next year (inclusive).
YEAR_REVIEW_START = (12, 20)
YEAR_REVIEW_END = (1, 10)
YEAR_REVIEW_MAX_VIEWS = 3


def vn_today(now: Optional[datetime] = None) -> date:
    """Today in Vietnam. A naive `now` is taken as UTC (servers usually run in UTC)."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(VN_TZ).date()


def year_review_window(today: date) -> Optional[Dict[str, Any]]:
    """The year in review on show today, or None outside 20/12 – 10/1."""
    md = (today.month, today.day)
    if md >= YEAR_REVIEW_START:
        year = today.year
    elif md <= YEAR_REVIEW_END:
        year = today.year - 1
    else:
        return None
    return {
        "year": year,
        "start": date(year, *YEAR_REVIEW_START),
        "end": date(year + 1, *YEAR_REVIEW_END),
    }


def year_review_notice(today: date, sessions_that_year: int) -> Optional[Dict[str, Any]]:
    """Banner on top of the Buổi chơi tab leading to the year mode of "Nhìn lại"."""
    window = year_review_window(today)
    if not window or sessions_that_year <= 0:
        return None
    year = window["year"]
    return {
        "id": f"year_review_{year}",
        "kind": "banner",
        "place": "session_top",
        "priority": PRIORITY_MOMENT,
        "max_views": YEAR_REVIEW_MAX_VIEWS,
        "icon": "recap",
        "title": f"Nhìn lại {year} của nhóm 🎉",
        "body": f"{sessions_that_year} buổi cầu cùng nhau, ai chăm nhất, ai trả nhanh nhất… kèm bộ thẻ gửi Zalo.",
        "cta": {"label": "Nhìn lại cả năm", "action": "recap", "arg": str(year)},
        "until": window["end"].isoformat(),
    }


def pick(notices: List[Optional[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Drop empty ones and order by priority (then id, so the order never flickers)."""
    return sorted((n for n in notices if n), key=lambda n: (n["priority"], n["id"]))
