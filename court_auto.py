"""Tự đăng giờ trống (đợt 3, mẫu ST8, 20/12/2026) — pure rules.

The court keeps its bookings in a Google Sheets schedule the app reads every few minutes (ST7).
Hours still free a few hours before they start are posted for it at the court's own discount,
priced from the board SmashPay approved (S5 — never a price the court types), never under the
court's floor, hidden before the start. To avoid two groups at one court:
- a schedule not read for STALE_MINUTES stops the posting and takes the app's posts down;
- an hour that turns taken in the schedule takes its post down;
- every request still waits for the court's "Xác nhận" (REPLY_MINUTES in court_offers);
- the court pressing "Sân đã kín" on the app's posts FULL_PAUSE times in FULL_DAYS days pauses it
  (the schedule probably does not match the courts) until the court switches it on again.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

import court_offers as co

READ_MINUTES = 5
STALE_MINUTES = 30
AUTO_SLOT_HOURS = 2
FULL_PAUSE = 2
FULL_DAYS = 7
ASK_AT = 16 * 60  # "Sổ tay, Zalo": the app asks at 16:00 whether the evening has free courts
LEAD_CHOICES = (1, 2, 3, 4, 6)
DISCOUNT_CHOICES = (0, 10, 20, 30, 40, 50)

DEFAULT = {"on": False, "from": "17:00", "to": "22:00", "lead": 3, "discount": 30, "floor": 0, "hide": 30}


def _hm(text: Any) -> Optional[int]:
    return co._hm(text)


def clean_auto(raw: Any) -> Dict[str, Any]:
    """The court's rules, only values the app knows (bad ones fall back to the defaults)."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULT)
    out["on"] = bool(raw.get("on"))
    a, b = _hm(raw.get("from")), _hm(raw.get("to"))
    if a is not None and b is not None and a < b and a % 60 == 0 and b % 60 == 0:
        out["from"], out["to"] = co.hm_text(a), co.hm_text(b)
    try:
        lead = int(raw.get("lead"))
        if lead in LEAD_CHOICES:
            out["lead"] = lead
    except (TypeError, ValueError):
        pass
    try:
        disc = int(raw.get("discount"))
        if disc in DISCOUNT_CHOICES:
            out["discount"] = disc
    except (TypeError, ValueError):
        pass
    try:
        floor = int(raw.get("floor") or 0)
        if 0 <= floor <= 2_000_000:
            out["floor"] = floor // 1000 * 1000
    except (TypeError, ValueError):
        pass
    try:
        hide = int(raw.get("hide"))
        if hide in co.HIDE_BEFORE_MINUTES:
            out["hide"] = hide
    except (TypeError, ValueError):
        pass
    return out


def window_hours(auto: Dict[str, Any]) -> Tuple[int, int]:
    return (_hm(auto["from"]) // 60, _hm(auto["to"]) // 60)


def chunks(hours: Iterable[int], size: int = AUTO_SLOT_HOURS) -> List[Tuple[int, int]]:
    """Free hours in a row, cut into posts of at most `size` hours (a group books 2 hours; one
    long post would make it take the whole evening): [17..21] → (17,19), (19,21), (21,22)."""
    out: List[Tuple[int, int]] = []
    run: List[int] = []
    for h in sorted(set(int(x) for x in hours)):
        if run and h != run[-1] + 1:
            out.extend(_cut(run, size))
            run = []
        run.append(h)
    if run:
        out.extend(_cut(run, size))
    return out


def _cut(run: List[int], size: int) -> List[Tuple[int, int]]:
    return [(run[i], min(run[i] + size, run[-1] + 1)) for i in range(0, len(run), size)]


def price_for(list_price: int, auto: Dict[str, Any]) -> int:
    """Board price less the discount, never under the court's floor, never above the board."""
    if list_price <= 0:
        return 0
    price = int(round(list_price * (100 - auto["discount"]) / 100.0 / 1000.0)) * 1000
    price = max(price, int(auto.get("floor") or 0))
    return min(price, list_price)


def plan(free: Dict[str, List[int]], day: date, now: datetime, auto: Dict[str, Any], board: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """ST8 "Tối nay sẽ đăng": each post the app makes from today's free hours — when it goes up
    (`post_at`, `lead` hours before), its price, and whether it is already due."""
    lo, hi = window_hours(auto)
    out = []
    for court in sorted(free, key=_court_order):
        hours = [h for h in free[court] if lo <= h < hi]
        for a, b in chunks(hours):
            start, end = co.hm_text(a * 60), co.hm_text(b * 60)
            begin = datetime.combine(day, datetime.min.time()) + timedelta(hours=a)
            hide_at = begin - timedelta(minutes=auto["hide"])
            if now >= hide_at:
                continue
            list_price = co.board_price(board, day, start)
            price = price_for(list_price, auto)
            if not price or co.check_price(list_price, price):
                continue
            post_at = begin - timedelta(hours=auto["lead"])
            out.append(
                {
                    "court": court,
                    "start": start,
                    "end": end,
                    "list_price": list_price,
                    "price": price,
                    "post_at": post_at.strftime("%H:%M"),
                    "due": now >= post_at,
                    "hide_at": hide_at.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
    out.sort(key=lambda x: (x["start"], _court_order(x["court"])))
    return out


def _court_order(label: str) -> Tuple[int, str]:
    tail = str(label).split()[-1] if label else ""
    return (int(tail), "") if tail.isdigit() else (999, tail)


def stale(ok_at: str, now: datetime) -> bool:
    """The schedule has not been read for STALE_MINUTES: nothing it says can be trusted."""
    try:
        last = datetime.strptime(ok_at, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return True
    return now - last > timedelta(minutes=STALE_MINUTES)


def due_read(read_at: str, now: datetime) -> bool:
    try:
        last = datetime.strptime(read_at, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return True
    return now - last >= timedelta(minutes=READ_MINUTES)


def slot_hours(start: str, end: str) -> List[int]:
    a, b = _hm(start), _hm(end)
    if a is None or b is None or b <= a:
        return []
    return list(range(a // 60, (b + 59) // 60))


def still_free(slot: Dict[str, Any], free: Dict[str, List[int]]) -> bool:
    """A post stays up only while every one of its hours is still free in the schedule."""
    have = set(free.get(slot["court"], []))
    hours = slot_hours(slot["start"], slot["end"])
    return bool(hours) and all(h in have for h in hours)


def busy_by_day(grids: List[Dict[str, Any]], days: List[date], pick) -> Dict[str, Dict[str, List[int]]]:
    """ST5b: the hours the schedule shows taken, per day and court (to leave them out of a post).
    `pick(grids, day)` chooses the day's grid (court_sheet.grid_for_day)."""
    out: Dict[str, Dict[str, List[int]]] = {}
    for d in days:
        g = pick(grids, d)
        if not g:
            continue
        free = free_of(g)
        all_hours = set(_covered(g))
        out[d.isoformat()] = {c: sorted(all_hours - set(free.get(c, []))) for c in g["courts"]}
    return out


def _covered(g: Dict[str, Any]) -> List[int]:
    hours = set()
    for a, b in g.get("slots") or []:
        for h in range(a // 60, (b + 59) // 60):
            hours.add(h)
    return sorted(hours)


def free_of(grid: Dict[str, Any], window: Optional[Tuple[int, int]] = None) -> Dict[str, List[int]]:
    import court_sheet as cs

    g = dict(grid)
    g["slots"] = [tuple(x) for x in g.get("slots") or []]
    return cs.free_hours(g, window)
