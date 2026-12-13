"""Lãi / bù của host (Đợt 3.4), pure functions.

A host books the court and buys the shuttles, then collects from the players. For one
member of the group (the host) and one session:

- spent: what the host paid for the session's costs (their `paid` in the ledger) plus the
  transfers the host has made to others in that session, marked paid;
- collected: transfers to the host marked paid, plus deposits (cọc) handed to the host;
- pnl = collected - spent: money in minus money out so far. When the host paid every cost
  this is exactly "money marked collected minus the session's costs";
- pending: transfers to the host not marked yet, minus those the host still owes;
- projected = pnl + pending: where the host ends up once everyone has paid.

A host who also plays ends at minus their own share; a host who charges drop-in players
more than the court and shuttles cost (exact guest prices) ends above zero.

The break-even price calculator runs in the browser (breakEvenPrice in app.js).
"""

from typing import Any, Dict, Iterable, List, Optional


def session_pnl(full: Dict[str, Any], member_id: int) -> Optional[Dict[str, Any]]:
    """The host's money for one session (a _load_session_full payload), or None when the
    member neither paid a cost nor has a transfer in that session."""
    member_id = int(member_id)
    summary = full.get("summary") or {}
    me = next((m for m in summary.get("member_summaries") or [] if int(m["member_id"]) == member_id), None)
    paid = int(me["paid"]) if me else 0
    collected = sent = pending_in = pending_out = 0
    for st in full.get("settlements") or []:
        amount = int(st.get("amount") or 0)
        is_paid = bool(int(st.get("is_paid") or 0))
        if int(st["to_member_id"]) == member_id:
            if is_paid:
                collected += amount
            else:
                pending_in += amount
        elif int(st["from_member_id"]) == member_id:
            if is_paid:
                sent += amount
            else:
                pending_out += amount
    deposits = sum(
        int(p.get("amount") or 0) for p in full.get("prepayments") or [] if int(p["to_member_id"]) == member_id
    )
    collected += deposits
    if paid <= 0 and not collected and not pending_in:
        return None
    session = full.get("session") or {}
    spent = paid + sent
    pnl = collected - spent
    pending = pending_in - pending_out
    return {
        "session_id": int(session.get("id") or 0),
        "title": session.get("title") or "",
        "played_at": str(session.get("played_at") or "")[:10],
        "total_spent": int(summary.get("total_spent") or 0),
        "paid": paid,
        "sent": sent,
        "spent": spent,
        "collected": collected,
        "deposits": deposits,
        "pending": pending,
        "pnl": pnl,
        "projected": pnl + pending,
        "players": len(full.get("participants") or []),
        "settled": (session.get("status") == "settled"),
    }


def month_pnl(rows: Iterable[Optional[Dict[str, Any]]]) -> Dict[str, Any]:
    """Add up the sessions of one month (None rows are skipped)."""
    items: List[Dict[str, Any]] = [r for r in rows if r]
    items.sort(key=lambda r: (r["played_at"], r["session_id"]))
    keys = ("spent", "collected", "pending", "pnl", "projected")
    total = {k: sum(r[k] for r in items) for k in keys}
    return {
        "sessions": items,
        "count": len(items),
        **total,
        "profit_sessions": sum(1 for r in items if r["projected"] > 0),
        "loss_sessions": sum(1 for r in items if r["projected"] < 0),
    }
