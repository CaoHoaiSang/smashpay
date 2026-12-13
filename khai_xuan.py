"""Buổi Khai xuân (Đợt 4.4): pure helpers, no database.

The first session a group plays between mùng 1 and Rằm tháng Giêng is its "Buổi Khai xuân".
Everyone in it gets a lì xì that opens a greeting and a New Year title (no money, no draw,
picked from a hash so it never changes), a "Khai xuân <year>" badge shown until the next
Tết, and the group gets PRO free for one calendar month. The theme of each year lives in
khai_xuan.json: next year is a new line there, not new code.
"""

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import lunar

CONFIG_FILE = Path(__file__).with_name("khai_xuan.json")


def _day(value: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(value or "").strip())
    except ValueError:
        return None


def load_seasons(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Every season, oldest first, with from / to as dates (the lunar dates when left blank)."""
    try:
        data = json.loads((path or CONFIG_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for row in data.get("seasons") or []:
        try:
            year = int(row["year"])
        except (KeyError, TypeError, ValueError):
            continue
        start = _day(row.get("from")) or lunar.lunar_to_solar(1, 1, year)
        end = _day(row.get("to")) or lunar.lunar_to_solar(15, 1, year)
        if not start or not end or end < start:
            continue
        out.append({**row, "year": year, "from": start, "to": end})
    return sorted(out, key=lambda r: r["from"])


def season_on(day: date, seasons: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The season whose window (mùng 1 .. Rằm) contains this day."""
    return next((s for s in seasons if s["from"] <= day <= s["to"]), None)


def badge_season(day: date, seasons: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The season whose badge is shown on this day: from its mùng 1 until the next one (at most a year)."""
    current = None
    for i, s in enumerate(seasons):
        if s["from"] > day:
            break
        nxt = seasons[i + 1]["from"] if i + 1 < len(seasons) else s["from"] + timedelta(days=365)
        if day < nxt:
            current = s
    return current


def add_months(day: date, months: int) -> date:
    """Same day-of-month `months` later (the 31st becomes the last day of a shorter month)."""
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    for d in (day.day, 30, 29, 28):
        try:
            return date(year, month, d)
        except ValueError:
            continue
    raise ValueError("bad date")


def gift_until(today: date, current_until: Any, months: int) -> str:
    """Last PRO day after a gift of `months` calendar months: today .. the day before the same
    date next month. A group already on PRO gets the same number of days added to its end."""
    end = add_months(today, months) - timedelta(days=1)
    current = _day(current_until)
    if current and current >= today:
        return (current + timedelta(days=(end - today).days + 1)).isoformat()
    return end.isoformat()


def _pick(items: List[str], seed: str, salt: int) -> str:
    if not items:
        return ""
    digest = hashlib.sha256(f"{seed}:{salt}".encode("utf-8")).digest()
    return items[int.from_bytes(digest[:4], "big") % len(items)]


def lixi(season: Dict[str, Any], session_id: int, member_id: int) -> Dict[str, str]:
    """The greeting and title inside one player's lì xì: the same every time it is opened."""
    seed = f"{season['year']}:{session_id}:{member_id}"
    return {"title": _pick(season.get("titles") or [], seed, 1), "greeting": _pick(season.get("greetings") or [], seed, 2)}


def lucky_prize(season: Dict[str, Any], prize_draw_on: bool) -> Optional[Dict[str, str]]:
    """A partner coupon for the lucky spin: only with the owner's prize switch on and a full entry."""
    prize = season.get("lucky_prize") or {}
    if not prize_draw_on or not str(prize.get("code") or "").strip() or not str(prize.get("label") or "").strip():
        return None
    url = str(prize.get("url") or "").strip()
    return {
        "label": str(prize["label"]).strip()[:80],
        "code": str(prize["code"]).strip()[:40],
        "partner": str(prize.get("partner") or "").strip()[:60],
        "url": url if url.startswith("https://") else "",
    }


def public_season(season: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "year": season["year"],
        "lunar_year": season.get("lunar_year") or "",
        "name": season.get("name") or "Buổi Khai xuân",
        "badge": season.get("badge") or f"Khai xuân {season['year']}",
        "from": season["from"].isoformat(),
        "to": season["to"].isoformat(),
        "pro_gift_months": int(season.get("pro_gift_months") or 0),
        "lucky_line": season.get("lucky_line") or "🎉 {name} được cả nhóm bao nước!",
    }
