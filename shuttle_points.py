"""Tích cầu cho cả nhóm (Đợt 4.5): pure helpers, no database.

A session earns the group one shuttle when at least 4 people played and everyone has paid
(status settled). At most 2 sessions count per week (Monday–Sunday, Vietnam dates), so
made-up sessions do not pay. The Khai xuân session counts double. New groups start with 2
shuttles from SmashPay, and each group that joins through this group's link and plays its
first counted session adds 2 more (at most 5 groups).

Every shuttle a session earns is shared equally by the people who played and paid, kept in
thousandths so the shares always add up exactly: the people's shares plus SmashPay's gifts
equal the group's total. Points are rebuilt from the sessions each time (like Elo), so
un-marking a payment takes the shuttle back by itself.

Only sessions played on or after COUNT_FROM count: points start with the feature, so a group
with years of history does not open the card already owed several real tubes.

Random extras ("thỉnh thoảng 2 quả") are a prize draw: they only happen with the owner's
prize switch on, and then from a hash of the session, so the result never changes.
"""

import hashlib
import os
from datetime import date
from typing import Any, Callable, Dict, Iterable, List, Optional

MIN_PLAYERS = 4
WEEK_CAP = 2
WELCOME = 2
REFERRAL_BONUS = 2
REFERRAL_CAP = 5
MILLI = 1000
EXTRA_PERCENT = 10
def count_from() -> date:
    """First day that counts (env SMASHPAY_POINTS_FROM, YYYY-MM-DD; default 1/1/2027)."""
    try:
        return date.fromisoformat(os.environ.get("SMASHPAY_POINTS_FROM", "").strip())
    except ValueError:
        return date(2027, 1, 1)


# Tube size -> shuttles it costs.
TUBES = {6: 6, 12: 11}


def extra_roll(group_id: int, session_id: int, percent: int = EXTRA_PERCENT) -> bool:
    digest = hashlib.sha256(f"extra:{group_id}:{session_id}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % 100 < percent


def counted_sessions(
    sessions: Iterable[Dict[str, Any]],
    double_ids: Iterable[int] = (),
    extra: Optional[Callable[[int], bool]] = None,
    start: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """sessions: {id, day: date, settled: bool, players: [member ids]} -> the ones that count."""
    doubles = set(double_ids)
    eligible = sorted(
        (
            s
            for s in sessions
            if s.get("settled") and len(set(s.get("players") or [])) >= MIN_PLAYERS and (start is None or s["day"] >= start)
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
        points = 2 if extra and extra(int(s["id"])) else 1
        if s["id"] in doubles:
            points *= 2
        out.append({**s, "players": sorted(set(s["players"])), "points": points, "week": f"{week[0]}-W{week[1]:02d}"})
    return out


def split_milli(total: int, ids: List[int]) -> Dict[int, int]:
    """total thousandths shared equally; the remainder goes one by one to the lowest ids."""
    ids = sorted(set(ids))
    if not ids:
        return {}
    base, rest = divmod(total, len(ids))
    return {mid: base + (1 if i < rest else 0) for i, mid in enumerate(ids)}


def tally(counted: List[Dict[str, Any]], referrals: int = 0, welcome: int = WELCOME, league: int = 0) -> Dict[str, Any]:
    """league: shuttles the group won on the board between groups (Đợt 9), a gift like the others."""
    by_member: Dict[int, int] = {}
    for s in counted:
        for mid, share in split_milli(s["points"] * MILLI, s["players"]).items():
            by_member[mid] = by_member.get(mid, 0) + share
    gifts = welcome + REFERRAL_BONUS * min(max(0, referrals), REFERRAL_CAP)
    earned = sum(s["points"] for s in counted)
    league = max(0, int(league or 0))
    return {
        "total": earned + gifts + league,
        "earned": earned,
        "gift": gifts,
        "league": league,
        "sessions": len(counted),
        "by_member_milli": by_member,
    }


def progress(total: int, spent: int) -> Dict[str, Any]:
    available = max(0, total - spent)
    target = next((cost for cost in sorted(TUBES.values()) if available < cost), max(TUBES.values()))
    tube = next(size for size, cost in TUBES.items() if cost == target)
    return {
        "available": available,
        "spent": spent,
        "next_tube": tube,
        "next_cost": target,
        "left": max(0, target - available),
        "can_redeem": [size for size, cost in sorted(TUBES.items()) if available >= cost],
    }


def week_key(day: date) -> str:
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"
