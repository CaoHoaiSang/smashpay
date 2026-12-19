"""Thi đua giữa các nhóm (Đợt 9): pure helpers, no database.

Groups are ranked by how keenly they play, never by Elo (Elo is relative inside each group).
A month's score is 100 points from three numbers the app really has:

- Buổi chơi (40): real evenings in the month — at least 4 people and money spent, one per day,
  at most 3 a week and 12 a month, so playing more than 3 times a week does not pay.
  40 x evenings / 12.
- Đi đều (30): the share of the group's regular members who came to at least half of the
  evenings held after they joined. A share, so a small group is not behind a big one.
- Trả đúng hạn (30): the share of the evenings' transfers marked paid within 3 days
  (by the end of the second day after the evening, the same rule as the guest book).
  Transfers of the last 2 days that are not paid yet are not due yet.

A group that lacks data is not ranked: fewer than 2 evenings, fewer than 4 regular members
who could have come, or fewer than 3 transfers due. Nothing is guessed.

The board starts again every month (Vietnam dates). Awards are shuttles for Tích cầu: places
1, 2 and 3 get 6, 4 and 2 when at least 5 groups are on the month's public board.

Evidence (evidence.py, 19/12/2026): an evening counts only with 4 QR check-ins from different
phones, "Đi đều" counts a member's own QR check-in, "Trả đúng hạn" only transfers with proof
(the payer's confirmed report or SePay) — a host's tick is left out. A group joins the board
after LEAGUE_MIN_AGE_DAYS days with LEAGUE_MIN_DEVICES phones; groups sharing most of their
phones are one cluster: they count once towards the 5 and only the best of them can win.
Awards wait for the site owner's approval before they reach Tích cầu.
"""

from datetime import date, timedelta
from math import ceil
from typing import Any, Dict, Iterable, List, Optional

import evidence as ev

SESSION_CAP = 12  # evenings that count in a month (3 a week)
WEEK_CAP = 3
MIN_PLAYERS = 4  # same bar as Tích cầu
MIN_SESSIONS = 2
MIN_REGULARS = 4
MIN_TRANSFERS = 3
ON_TIME_DAYS = 3  # paid before the start of the third day after the evening
WEIGHTS = {"sessions": 40, "regular": 30, "on_time": 30}
AWARDS = {1: 6, 2: 4, 3: 2}  # shuttles for places 1–3
MIN_BOARD_FOR_AWARDS = 5
SETTLE_DAYS = 3  # a month closes on day 4 of the next one, once its last transfers are due
NAME_MAX = 40


def parse_month(text: Optional[str], today: date) -> str:
    """'YYYY-MM' (or empty for this month) -> the month; ValueError for bad or future months."""
    raw = (text or "").strip()
    if not raw:
        return today.strftime("%Y-%m")
    try:
        year, month = (int(p) for p in raw.split("-"))
        first = date(year, month, 1)
    except (TypeError, ValueError):
        raise ValueError("Tháng phải có dạng YYYY-MM.")
    if first > today.replace(day=1):
        raise ValueError("Tháng này chưa tới.")
    return first.strftime("%Y-%m")


def month_bounds(month: str) -> tuple:
    year, mon = (int(p) for p in month.split("-"))
    first = date(year, mon, 1)
    nxt = date(year + (mon == 12), mon % 12 + 1, 1)
    return first, nxt - timedelta(days=1)


def previous_month(month: str) -> str:
    first, _ = month_bounds(month)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def closes_on(month: str) -> date:
    _, last = month_bounds(month)
    return last + timedelta(days=SETTLE_DAYS + 1)


def counted_sessions(sessions: Iterable[Dict[str, Any]], min_devices: int = 0) -> List[Dict[str, Any]]:
    """sessions: {id, day, players: [member ids], spent, devices} -> real evenings, one a day, 3 a
    week, 12 a month. min_devices: QR check-ins from different phones an evening needs."""
    real = sorted(
        (
            s
            for s in sessions
            if len(set(s.get("players") or [])) >= MIN_PLAYERS
            and int(s.get("spent") or 0) > 0
            and int(s.get("devices") or 0) >= min_devices
        ),
        key=lambda s: (s["day"], s["id"]),
    )
    days, weeks, out = set(), {}, []
    for s in real:
        week = tuple(s["day"].isocalendar()[:2])
        if s["day"] in days or weeks.get(week, 0) >= WEEK_CAP or len(out) >= SESSION_CAP:
            continue
        days.add(s["day"])
        weeks[week] = weeks.get(week, 0) + 1
        out.append(s)
    return out


def group_month(
    sessions: Iterable[Dict[str, Any]],
    regulars: Iterable[Dict[str, Any]],
    transfers: Iterable[Dict[str, Any]],
    today: date,
    facts: Optional[Dict[str, int]] = None,
    min_devices: int = 0,
) -> Dict[str, Any]:
    """One group's month.

    regulars: {id, joined: date}; transfers: {session_id, paid_day: date | None};
    facts: {age_days, devices} for the evidence bar (None = not checked).
    """
    counted = counted_sessions(sessions, min_devices)
    days = {s["id"]: s["day"] for s in counted}
    came: Dict[int, int] = {}
    for s in counted:
        for mid in set(s.get("players") or []):
            came[mid] = came.get(mid, 0) + 1

    base = keen = 0
    for m in regulars:
        held = [s for s in counted if s["day"] >= m["joined"]]
        if not held:
            continue  # joined after the month's last evening: could not have come
        base += 1
        attended = sum(1 for s in held if m["id"] in set(s.get("players") or []))
        if attended >= ceil(len(held) / 2):
            keen += 1

    due = on_time = 0
    for t in transfers:
        day = days.get(t["session_id"])
        if day is None:
            continue
        deadline = day + timedelta(days=ON_TIME_DAYS)
        paid = t.get("paid_day")
        if paid is None and today < deadline:
            continue  # not due yet
        due += 1
        if paid is not None and paid < deadline:
            on_time += 1

    missing = []
    if len(counted) < MIN_SESSIONS:
        missing.append("sessions")
    if base < MIN_REGULARS:
        missing.append("regulars")
    if due < MIN_TRANSFERS:
        missing.append("transfers")
    if facts is not None:
        if int(facts.get("age_days") or 0) < ev.LEAGUE_MIN_AGE_DAYS:
            missing.append("age")
        if int(facts.get("devices") or 0) < ev.LEAGUE_MIN_DEVICES:
            missing.append("devices")

    parts = {
        "sessions": WEIGHTS["sessions"] * min(len(counted), SESSION_CAP) / SESSION_CAP,
        "regular": WEIGHTS["regular"] * (keen / base if base else 0),
        "on_time": WEIGHTS["on_time"] * (on_time / due if due else 0),
    }
    return {
        "sessions": len(counted),
        "session_cap": SESSION_CAP,
        "regulars": base,
        "keen": keen,
        "due": due,
        "on_time": on_time,
        "parts": {k: round(v, 1) for k, v in parts.items()},
        "score": round(sum(parts.values()), 1),
        "ranked": not missing,
        "missing": missing,
    }


def rank(entries: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ranked entries ({group_id, score, on_time share, sessions…}) -> sorted with `rank` (ties share a place)."""
    rows = sorted(
        (e for e in entries if e.get("ranked")),
        key=lambda e: (-e["score"], -_share(e), -e["sessions"], e["group_id"]),
    )
    out, last, place = [], None, 0
    for i, e in enumerate(rows, start=1):
        key = (e["score"], _share(e), e["sessions"])
        if key != last:
            place, last = i, key
        out.append({**e, "rank": place})
    return out


def _share(e: Dict[str, Any]) -> float:
    return e["on_time"] / e["due"] if e.get("due") else 0.0


def place_among(board: List[Dict[str, Any]], mine: Dict[str, Any]) -> Optional[int]:
    """Where a group that is not on the board would stand (for its own eyes only)."""
    if not mine.get("ranked"):
        return None
    key = (mine["score"], _share(mine), mine["sessions"])
    ahead = sum(1 for e in board if (e["score"], _share(e), e["sessions"]) > key)
    return ahead + 1


def awards(board: List[Dict[str, Any]], cluster_of: Optional[Dict[int, int]] = None) -> List[Dict[str, Any]]:
    """Places 1–3 when at least MIN_BOARD_FOR_AWARDS clusters are on the board. In a cluster only
    its best-placed group can win; the places below it are not handed down."""
    cluster_of = cluster_of or {}
    root = lambda gid: cluster_of.get(gid, gid)
    if len({root(e["group_id"]) for e in board}) < MIN_BOARD_FOR_AWARDS:
        return []
    seen, out = set(), []
    for e in board:
        if e["rank"] not in AWARDS:
            continue
        r = root(e["group_id"])
        if r in seen:
            continue
        seen.add(r)
        out.append({"group_id": e["group_id"], "rank": e["rank"], "points": AWARDS[e["rank"]]})
    return out


def clean_name(name: str) -> str:
    text = " ".join(str(name or "").split())
    return text if len(text) <= NAME_MAX else text[: NAME_MAX - 1].rstrip() + "…"
