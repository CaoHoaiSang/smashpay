"""Group fund over one month, for the PRO monthly CSV report (routes_pro). Kept apart
from routes_fund, which imports routes_pro for the PRO gate."""

from typing import Any, Dict, List, Optional


def fund_month_summary(cur, group_id: int, month: str) -> Optional[Dict[str, Any]]:
    """The fund over one month (YYYY-MM) for the PRO monthly report; None if the group has
    no fund rows up to that month. Cash counts the same rows as the fund card, so the
    closing cash always equals the sum of the members' closing balances."""
    cur.execute(
        """
        SELECT f.kind, f.member_id, f.amount, f.note, f.entry_date, f.session_id,
               m.name AS member_name, s.title AS session_title
        FROM fund_entries f
        LEFT JOIN members m ON m.id = f.member_id
        LEFT JOIN sessions s ON s.id = f.session_id
        WHERE f.group_id = ? AND substr(f.entry_date, 1, 7) <= ?
        ORDER BY f.entry_date ASC, f.id ASC
        """,
        (group_id, month),
    )
    rows = [dict(r) for r in cur.fetchall()]
    if not rows:
        return None
    opening_cash = closing_cash = 0
    people: Dict[int, Dict[str, Any]] = {}
    moves: List[Dict[str, Any]] = []
    sessions: Dict[int, Dict[str, Any]] = {}
    for r in rows:
        amount = int(r["amount"] or 0)
        in_month = str(r["entry_date"])[:7] == month
        counts_as_cash = r["member_id"] is None or r["kind"] in ("deposit", "withdraw")
        if counts_as_cash:
            closing_cash += amount
            if not in_month:
                opening_cash += amount
        if r["member_id"] is not None:
            p = people.setdefault(
                int(r["member_id"]),
                {"name": r["member_name"] or "", "opening": 0, "deposits": 0, "withdrawals": 0, "sessions": 0, "closing": 0},
            )
            p["closing"] += amount
            if not in_month:
                p["opening"] += amount
            elif r["kind"] == "deposit":
                p["deposits"] += amount
            elif r["kind"] == "withdraw":
                p["withdrawals"] += -amount
            else:
                p["sessions"] += amount
        if not in_month:
            continue
        if r["kind"] in ("deposit", "withdraw"):
            moves.append(
                {
                    "date": r["entry_date"],
                    "name": r["member_name"] or "",
                    "kind": r["kind"],
                    "amount": amount,
                    "note": r["note"] or "",
                }
            )
        elif r["session_id"] is not None:
            sess = sessions.setdefault(
                int(r["session_id"]),
                {"date": r["entry_date"], "title": r["session_title"] or r["note"] or "", "cash_change": 0, "charged": 0},
            )
            if r["member_id"] is None:
                sess["cash_change"] += amount
            elif amount < 0:
                sess["charged"] += -amount
    members = sorted(people.values(), key=lambda p: (p["closing"], p["name"].casefold()))
    return {
        "opening_cash": opening_cash,
        "closing_cash": closing_cash,
        "moves": moves,
        "sessions": sorted(sessions.values(), key=lambda s: s["date"]),
        "members": members,
    }
