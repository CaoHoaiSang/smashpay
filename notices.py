"""Notices by occasion ("thông báo theo dịp"): pure functions.

The server decides *which* notices a group may see today, always by the calendar in
Vietnam (UTC+7) whatever time zone the server or the phone runs in. The phone decides
*whether* to show one right now (how many times it was seen, the × button, not on the
VietQR screen or while scoring), see `noticeAllowed` in static/app.js.

Priority (lower first), from the handoff doc: system tasks, coming back after a
while, milestones and moments, holiday greetings, promotions, the coffee tip.
"""

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import lunar

VN_TZ = timezone(timedelta(hours=7))
HOLIDAYS_FILE = Path(__file__).with_name("holidays.json")

PRIORITY_SYSTEM = 10
PRIORITY_COMEBACK = 20
PRIORITY_MOMENT = 30
PRIORITY_GREETING = 40
PRIORITY_PROMO = 50
PRIORITY_TIP = 60
PRIORITY_NEWS = 35  # a rule change everybody should know (3×15): after moments, before greetings
KIND_PRIORITY = {
    "system": PRIORITY_SYSTEM,
    "comeback": PRIORITY_COMEBACK,
    "moment": PRIORITY_MOMENT,
    "news": PRIORITY_NEWS,
    "greeting": PRIORITY_GREETING,
    "promo": PRIORITY_PROMO,
    "tip": PRIORITY_TIP,
}
BANNER_MAX_VIEWS = 3  # "mỗi banner tối đa 3 lần hoặc đến khi bấm ×"
QUIET_MINUTES = 10  # nothing in the first 10 minutes of a device that just joined
# ~10% of groups see no greetings or moments, to compare against (handoff doc, Đo lường).
HOLDOUT_PERCENT = 10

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
        "kind": "moment",
        "place": "session_top",
        "priority": PRIORITY_MOMENT,
        "max_views": YEAR_REVIEW_MAX_VIEWS,
        "icon": "recap",
        "title": f"Nhìn lại {year} của nhóm 🎉",
        "body": f"{sessions_that_year} buổi cầu cùng nhau, ai chăm nhất, ai trả nhanh nhất… kèm bộ thẻ gửi Zalo.",
        "cta": {"label": "Nhìn lại cả năm", "action": "recap", "arg": str(year)},
        "until": window["end"].isoformat(),
    }


def load_occasions(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Rows of holidays.json (one per occasion); a broken file means no greetings, not an error."""
    try:
        data = json.loads(Path(path or HOLIDAYS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("occasions") if isinstance(data, dict) else data
    return [row for row in rows or [] if isinstance(row, dict) and row.get("id")]


def occasion_window(row: Dict[str, Any], today: date) -> Optional[Tuple[date, date, date]]:
    """(first day shown, last day shown, the occasion's own date) around today, or None.

    Solar dates repeat every year; lunar dates are converted for each lunar year with
    the Vietnamese calendar (UTC+7); "from"/"to" rows are one-off date ranges."""
    rule = row.get("date") if isinstance(row.get("date"), dict) else {}
    try:
        if "from" in rule:
            start = date.fromisoformat(str(rule["from"]))
            end = date.fromisoformat(str(rule.get("to") or rule["from"]))
            return (start, end, start) if start <= today <= end else None
        before = int(row.get("show_from") or 0)
        after = int(row.get("show_to") or 0)
        for year in (today.year - 1, today.year, today.year + 1):
            if "solar" in rule:
                month, day = (int(x) for x in rule["solar"])
                when = date(year, month, day)
            elif "lunar" in rule:
                month, day = (int(x) for x in rule["lunar"])
                when = lunar.lunar_to_solar(day, month, year)
            else:
                return None
            if when is None:
                continue
            start, end = when + timedelta(days=before), when + timedelta(days=after)
            if start <= today <= end:
                return start, end, when
    except (TypeError, ValueError):
        return None
    return None


CAN = ("Canh", "Tân", "Nhâm", "Quý", "Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ")
CHI = ("Thân", "Dậu", "Tuất", "Hợi", "Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi")


def can_chi(lunar_year: int) -> str:
    """Name of a lunar year, e.g. 2027 -> "Đinh Mùi" (for {can_chi} in holidays.json)."""
    return f"{CAN[lunar_year % 10]} {CHI[lunar_year % 12]}"


def occasion_notices(
    today: date,
    group_name: str,
    role: str,
    rows: Optional[List[Dict[str, Any]]] = None,
    facts: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Greetings and news from holidays.json that a device of this role may see today.

    A row may also say:
    - "condition": a fact about the group that must hold (e.g. "weekly_signups": the group has
      a sheet repeating every week), passed in `facts`;
    - "skip_if_active": ids of occasions that win when both fall on the same day (Valentine
      on mùng 9 Tết: only Tết shows);
    - "place": "session_create" for a hint card in the "Tạo buổi" form instead of a banner,
      with an optional "suggest_title" for the session name.
    """
    facts = facts or {}
    source = [r for r in (load_occasions() if rows is None else rows) if r.get("enabled", True) is not False]
    active = {str(r["id"]) for r in source if occasion_window(r, today)}
    out = []
    for row in source:
        if row.get("audience", "all") == "owner" and role != "owner":
            continue
        condition = str(row.get("condition") or "")
        if condition and not facts.get(condition):
            continue
        if active.intersection(str(x) for x in row.get("skip_if_active") or []):
            continue
        window = occasion_window(row, today)
        if not window:
            continue
        _start, end, when = window

        def fill(text: Any) -> str:
            return (
                str(text or "")
                .replace("{group}", group_name or "nhóm")
                .replace("{year}", str(when.year))
                .replace("{can_chi}", can_chi(when.year))
            )

        kind = str(row.get("kind") or "greeting")
        cta = row.get("cta") if isinstance(row.get("cta"), dict) else None
        out.append(
            {
                "id": f"{row['id']}-{when.year}",
                "kind": kind,
                "place": row.get("place") if row.get("place") in ("modal", "session_create") else "session_top",
                "priority": int(row.get("priority") or KIND_PRIORITY.get(kind, PRIORITY_GREETING)),
                "max_views": max(1, min(int(row.get("max_views") or BANNER_MAX_VIEWS), BANNER_MAX_VIEWS)),
                "icon": str(row.get("icon") or ""),
                "title": fill(row.get("title")),
                "body": fill(row.get("body")),
                "cta": {"label": fill(cta.get("label")), "action": str(cta.get("action") or ""), "arg": fill(cta.get("arg"))}
                if cta and cta.get("label")
                else None,
                "zalo_line": fill(row.get("zalo_line")),
                "suggest_title": fill(row.get("suggest_title")),
                "until": end.isoformat(),
            }
        )
    return out


def in_holdout(group_id: int, percent: Optional[int] = None) -> bool:
    """Stable ~10% of groups that see no greetings or moments (the comparison group)."""
    share = HOLDOUT_PERCENT if percent is None else percent
    digest = hashlib.sha256(f"smashpay-notices:{int(group_id)}".encode()).hexdigest()
    return int(digest[:8], 16) % 100 < share


def pick(notices: List[Optional[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Drop empty ones and order by priority (then id, so the order never flickers)."""
    return sorted((n for n in notices if n), key=lambda n: (n["priority"], n["id"]))
