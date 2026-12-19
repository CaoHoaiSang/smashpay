"""Tích cầu cho cả nhóm (Đợt 4.5; bằng chứng 19/12/2026): pure helpers, no database.

A session earns the group one shuttle when at least 4 people checked in with the session's QR
code on their own phones (evidence.py: the code changes every 30 s, a phone counts for one
name a week) and everyone has paid (status settled). At most 2 sessions count per week
(Monday–Sunday, Vietnam dates). The Khai xuân session counts double. A session's shuttles
wait 14 days before they can be swapped (evidence.VEST_DAYS). New groups get 2 shuttles from
SmashPay once their first session counts, and each group that joins through this group's
link and plays a counted session with 4 phones never seen in this group adds 2 more (at most
5 groups). There is no random extra any more (owner, 19/12/2026).

Every shuttle a session earns is shared equally by the people who played and paid, kept in
thousandths so the shares always add up exactly: the people's shares plus SmashPay's gifts
equal the group's total. Points are rebuilt from the sessions each time (like Elo), so
un-marking a payment or undoing a check-in takes the shuttle back by itself.

Only sessions played on or after COUNT_FROM count: points start with the feature, so a group
with years of history does not open the card already owed several real tubes.
"""

import os
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

import evidence as ev

MIN_PLAYERS = 4
WEEK_CAP = 2
WELCOME = 2
REFERRAL_BONUS = 2
REFERRAL_CAP = 5
MILLI = 1000
def count_from() -> date:
    """First day that counts (env SMASHPAY_POINTS_FROM, YYYY-MM-DD; default 1/1/2027)."""
    try:
        return date.fromisoformat(os.environ.get("SMASHPAY_POINTS_FROM", "").strip())
    except ValueError:
        return date(2027, 1, 1)


# Tube size -> shuttles it costs.
TUBES = {6: 6, 12: 11}


def counted_sessions(
    sessions: Iterable[Dict[str, Any]],
    double_ids: Iterable[int] = (),
    start: Optional[date] = None,
    min_devices: int = ev.MIN_CHECKINS,
) -> List[Dict[str, Any]]:
    """sessions: {id, day: date, settled: bool, players: [member ids], devices: phones that
    checked in} -> the ones that count."""
    doubles = set(double_ids)
    eligible = sorted(
        (
            s
            for s in sessions
            if s.get("settled")
            and len(set(s.get("players") or [])) >= MIN_PLAYERS
            and int(s.get("devices") or 0) >= min_devices
            and (start is None or s["day"] >= start)
        ),
        key=lambda s: (s["day"], s["id"]),
    )
    per_week: Dict[tuple, int] = {}
    out = []
    for s in eligible:
        week = tuple(s["day"].isocalendar()[:2])
        if per_week.get(week, 0) >= WEEK_CAP:
            continue
        per_week[week] = per_week.get(week, 0) + 1
        points = 2 if s["id"] in doubles else 1
        out.append({**s, "players": sorted(set(s["players"])), "points": points, "week": f"{week[0]}-W{week[1]:02d}"})
    return out


def statuses(sessions: Iterable[Dict[str, Any]], counted: List[Dict[str, Any]], today: date, start: Optional[date] = None, limit: int = 6):
    """The latest sessions with why each one does (not) earn a shuttle (for the group's own list)."""
    points = {s["id"]: s["points"] for s in counted}
    rows = sorted(sessions, key=lambda s: (s["day"], s["id"]), reverse=True)
    out = []
    for s in rows:
        if s["day"] > today:
            continue
        status = ev.session_status({**s, "counted": s["id"] in points}, today, start)
        if status == "before_start":
            continue
        out.append({
            "session_id": s["id"],
            "date": s["day"].isoformat(),
            "devices": int(s.get("devices") or 0),
            "players": len(set(s.get("players") or [])),
            "status": status,
            "points": points.get(s["id"], 0),
            "available_on": ev.available_on(s["day"]).isoformat(),
        })
        if len(out) >= limit:
            break
    return out


def split_milli(total: int, ids: List[int]) -> Dict[int, int]:
    """total thousandths shared equally; the remainder goes one by one to the lowest ids."""
    ids = sorted(set(ids))
    if not ids:
        return {}
    base, rest = divmod(total, len(ids))
    return {mid: base + (1 if i < rest else 0) for i, mid in enumerate(ids)}


def tally(counted: List[Dict[str, Any]], referrals: int = 0, welcome: int = WELCOME, league: int = 0, today: Optional[date] = None) -> Dict[str, Any]:
    """league: shuttles the group won on the board between groups (Đợt 9), a gift like the others.

    The welcome gift arrives with the group's first counted session; shuttles of a session
    younger than evidence.VEST_DAYS are `waiting` (in the total, not swappable yet)."""
    by_member: Dict[int, int] = {}
    for s in counted:
        for mid, share in split_milli(s["points"] * MILLI, s["players"]).items():
            by_member[mid] = by_member.get(mid, 0) + share
    gifts = (welcome if counted else 0) + REFERRAL_BONUS * min(max(0, referrals), REFERRAL_CAP)
    earned = sum(s["points"] for s in counted)
    waiting = sum(s["points"] for s in counted if today is not None and not ev.vested(s["day"], today))
    league = max(0, int(league or 0))
    return {
        "total": earned + gifts + league,
        "earned": earned,
        "waiting": waiting,
        "gift": gifts,
        "league": league,
        "sessions": len(counted),
        "by_member_milli": by_member,
    }


def progress(total: int, spent: int, waiting: int = 0) -> Dict[str, Any]:
    """waiting: shuttles still in their 14 days (counted in the total, not swappable yet)."""
    available = max(0, total - waiting - spent)
    target = next((cost for cost in sorted(TUBES.values()) if available < cost), max(TUBES.values()))
    tube = next(size for size, cost in TUBES.items() if cost == target)
    return {
        "available": available,
        "waiting": max(0, min(waiting, total - spent)),
        "spent": spent,
        "next_tube": tube,
        "next_cost": target,
        "left": max(0, target - available),
        "can_redeem": [size for size, cost in sorted(TUBES.items()) if available >= cost],
    }


def week_key(day: date) -> str:
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"
