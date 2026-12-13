"""Đợt 8.10 Giá sân theo khung giờ (pure functions).

A court often charges more in "giờ vàng" (VD 17:00–21:00, and all day at the weekend). The
host saves both prices once for the group; the break-even calculator and weekly sign-up
sheets then cost an evening by the minutes it spends in each band. The same sums live in
app.js (courtCost / breakEvenPrice) for the calculator: keep the two in step.
"""

import math
import re
from datetime import date
from typing import Any, Dict, Optional

CLOCK_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
MAX_PRICE = 5_000_000
PLAN_KEYS = ("courts", "hours", "tubes", "tube_price", "people", "buffer", "female_off")
PRICE_STEP = 5000


def _clock(value: Any) -> Optional[int]:
    m = CLOCK_RE.match(str(value or ""))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _money(value: Any) -> int:
    try:
        return max(0, min(MAX_PRICE, int(float(value or 0))))
    except (TypeError, ValueError):
        return 0


def clean_rates(raw: Any) -> Dict[str, Any]:
    """{normal, peak, peak_from, peak_to, weekend_peak}; {} when there is no normal price.
    A peak price with no window (and no weekend rule) is dropped: it would never apply."""
    if not isinstance(raw, dict):
        return {}
    normal = _money(raw.get("normal"))
    if not normal:
        return {}
    peak = _money(raw.get("peak"))
    start, end = _clock(raw.get("peak_from")), _clock(raw.get("peak_to"))
    weekend = bool(raw.get("weekend_peak"))
    window = start is not None and end is not None and start != end
    if not peak or peak == normal or not (window or weekend):
        return {"normal": normal, "peak": 0, "peak_from": "", "peak_to": "", "weekend_peak": False}
    return {
        "normal": normal,
        "peak": peak,
        "peak_from": str(raw.get("peak_from")) if window else "",
        "peak_to": str(raw.get("peak_to")) if window else "",
        "weekend_peak": weekend,
    }


def _is_peak(rates: Dict[str, Any], weekday: int, minute: int) -> bool:
    if not rates.get("peak"):
        return False
    if rates.get("weekend_peak") and weekday >= 5:
        return True
    start, end = _clock(rates.get("peak_from")), _clock(rates.get("peak_to"))
    if start is None or end is None:
        return False
    if start < end:
        return start <= minute < end
    return minute >= start or minute < end  # a window past midnight


def court_cost(rates: Dict[str, Any], day: Optional[date], start: str, hours: float, courts: int) -> Dict[str, Any]:
    """Cost of `courts` courts for `hours` from `start` on `day`, minute by minute.
    Without a start time the normal price is used and `timed` is False (no guessing)."""
    rates = clean_rates(rates)
    minutes = max(0, int(round(float(hours or 0) * 60)))
    courts = max(0, int(courts or 0))
    if not rates or not minutes or not courts:
        return {"total": 0, "peak_hours": 0.0, "normal_hours": 0.0, "timed": False}
    begin = _clock(start)
    if begin is None or day is None:
        return {"total": int(round(rates["normal"] * minutes / 60 * courts)), "peak_hours": 0.0, "normal_hours": minutes / 60, "timed": False}
    peak = 0
    for i in range(minutes):
        m = begin + i
        weekday = (day.weekday() + m // 1440) % 7
        peak += _is_peak(rates, weekday, m % 1440)
    normal = minutes - peak
    total = (rates["normal"] * normal + (rates["peak"] or rates["normal"]) * peak) / 60 * courts
    return {"total": int(round(total)), "peak_hours": peak / 60, "normal_hours": normal / 60, "timed": True}


def clean_plan(raw: Any) -> Dict[str, float]:
    """The calculator inputs a weekly sheet keeps so the next week can be priced again."""
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, float] = {}
    for key in PLAN_KEYS:
        try:
            val = float(raw.get(key) or 0)
        except (TypeError, ValueError):
            val = 0.0
        out[key] = max(0.0, min(val, 10_000_000.0))
    return out if out["courts"] and out["hours"] and out["people"] else {}


def plan_price(plan: Dict[str, float], court_total: int) -> Dict[str, int]:
    """Same rounding as breakEvenPrice in app.js: cost per person + buffer, up to 5.000đ."""
    people = int(plan.get("people") or 0)
    cost = int(court_total) + int(round(plan.get("tubes", 0) * plan.get("tube_price", 0)))
    if not people or not cost:
        return {"price": 0, "price_female": 0}
    even = math.ceil(cost / people)
    price = math.ceil((even + plan.get("buffer", 0)) / PRICE_STEP) * PRICE_STEP
    female = max(0, price - int(plan.get("female_off", 0)))
    return {"price": int(price), "price_female": int(female) if female != price else 0}
