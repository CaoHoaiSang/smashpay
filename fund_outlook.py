"""Group fund outlook (Quỹ nhóm sắp cạn): how many more sessions the fund covers, and
who should top up before they go negative. Pure functions; routes_fund feeds them
the fund rows of the most recent sessions that were paid through the fund.

A session paid through the fund moves each member's balance by `net` (paid − share).
For everyone except a member who paid a bill themselves (not the holder), that change
is exactly −share, so the negative changes are a good estimate of what one session
costs each person and the group. It is an estimate: the UI always says "khoảng".
"""

from typing import Dict, Iterable, List, Optional

RECENT_SESSIONS = 6  # look at the last few fund sessions only: prices and turnout change
LOW_SESSIONS = 2  # the fund is "low" when it covers fewer sessions than this
COVER_SESSIONS = 4  # without a set amount, suggest topping up to ~4 sessions (about a month)
ROUND_TO = 10_000


def round_up(amount: int, step: int = ROUND_TO) -> int:
    """Round a positive amount up to a tidy transfer (10.000đ steps)."""
    if amount <= 0:
        return 0
    return -(-int(amount) // step) * step


def member_costs(sessions: Iterable[Dict[int, int]]) -> Dict[int, int]:
    """Average cost per session for each member, from sessions where they were charged."""
    totals: Dict[int, List[int]] = {}
    for changes in sessions:
        for member_id, change in changes.items():
            if change < 0:
                totals.setdefault(int(member_id), []).append(-int(change))
    return {mid: round(sum(costs) / len(costs)) for mid, costs in totals.items()}


def session_cost(changes: Dict[int, int]) -> int:
    return sum(-int(c) for c in changes.values() if c < 0)


def suggest_topup(balance: int, avg_cost: int, monthly_amount: int = 0) -> int:
    """What to ask a member for: enough for the next session at least, and the group's
    usual amount (or ~COVER_SESSIONS sessions) when that is more."""
    need = max(0, avg_cost - balance) if avg_cost > 0 else max(0, -balance)
    if monthly_amount > 0:
        target = monthly_amount
    elif avg_cost > 0:
        target = avg_cost * COVER_SESSIONS - balance
    else:
        target = -balance
    return round_up(max(need, target))


def outlook(
    cash: int,
    balances: Dict[int, int],
    sessions: List[Dict[int, int]],
    monthly_amount: int = 0,
    active: Optional[Iterable[int]] = None,
) -> Dict[str, object]:
    """sessions: newest first, each {member_id: balance change} of one fund session."""
    recent = [s for s in sessions if s][:RECENT_SESSIONS]
    costs = member_costs(recent)
    per_session = [session_cost(s) for s in recent]
    avg_session = round(sum(per_session) / len(per_session)) if per_session else 0
    sessions_left = max(0, int(cash) // avg_session) if avg_session > 0 else None
    active_ids = set(int(a) for a in active) if active is not None else set(balances)

    members: Dict[int, Dict[str, object]] = {}
    for member_id, balance in balances.items():
        avg = costs.get(int(member_id), 0)
        if balance < 0:
            status = "owing"
        elif avg > 0 and balance < avg and int(member_id) in active_ids:
            status = "low"  # the next session will take them below zero
        else:
            status = "ok"
        members[int(member_id)] = {
            "avg_cost": avg,
            "status": status,
            "need": max(0, avg - balance) if status != "ok" and avg > 0 else max(0, -balance),
            "suggest": suggest_topup(balance, avg, monthly_amount) if status != "ok" else 0,
        }
    return {
        "sessions_counted": len(recent),
        "avg_session_cost": avg_session,
        "sessions_left": sessions_left,
        "low": avg_session > 0 and int(cash) < avg_session * LOW_SESSIONS,
        "low_sessions": LOW_SESSIONS,
        "members": members,
    }
