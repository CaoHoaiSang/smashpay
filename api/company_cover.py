"""Gói doanh nghiệp: the company's part of an evening (đợt 3, DN3). Used by api/ledger.py.

company_input() builds what calculate_session_summary needs; pin() keeps the parts once the
evening is closed (Chốt), someone paid or reported paying, the fund paid it or it is locked —
like sessions.round_up, the amounts people were asked to send must not move afterwards. A month's
cap counts the pinned evenings of that month; an open evening gets what is left (an estimate
until it is closed)."""

import json
from typing import Any, Dict, Optional

from monetization import feature_on

SWITCH = "company_plan"


def plan(cur, group_id: int) -> Optional[Dict[str, Any]]:
    cur.execute("SELECT * FROM company_plans WHERE group_id = ?", (int(group_id),))
    row = cur.fetchone()
    return dict(row) if row else None


def plan_on(p: Optional[Dict[str, Any]], day: str) -> bool:
    """The group's plan pays for an evening on `day`: switch on, the Trưởng nhóm left it on,
    SmashPay granted a trial still running that day, or the paid plan."""
    if not p or not feature_on(SWITCH) or not int(p.get("enabled") or 0):
        return False
    # Never an evening from before SmashPay switched the plan on: closed ones must not move.
    if not p.get("starts_on") or str(day or "")[:10] < str(p["starts_on"]):
        return False
    if p["status"] == "active":
        return True
    return p["status"] == "trial" and str(day or "")[:10] <= str(p.get("trial_until") or "")


def employees(cur, group_id: int):
    cur.execute("SELECT member_id FROM company_members WHERE group_id = ? AND answer = 'employee'", (int(group_id),))
    return [int(r["member_id"]) for r in cur.fetchall()]


def _pinned(session: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw = session.get("company_cover") or ""
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def month_used(cur, group_id: int, month: str, but: int) -> int:
    cur.execute(
        "SELECT company_cover FROM sessions WHERE group_id = ? AND substr(played_at, 1, 7) = ? AND id != ? AND company_cover != ''",
        (int(group_id), month, int(but)),
    )
    total = 0
    for r in cur.fetchall():
        try:
            total += int((json.loads(r["company_cover"]) or {}).get("total") or 0)
        except (ValueError, AttributeError):
            pass
    return total


def _receiver(p: Dict[str, Any], participants, expenses) -> Optional[int]:
    ids = {int(x["id"]) for x in participants}
    want = int(p.get("receiver_member_id") or 0)
    if want in ids:
        return want
    paid: Dict[int, int] = {}
    for e in expenses:
        if e.get("category") == "court" and e.get("payer_id") is not None and int(e["payer_id"]) in ids:
            paid[int(e["payer_id"])] = paid.get(int(e["payer_id"]), 0) + int(e.get("total_amount") or 0)
    return max(paid, key=paid.get) if paid else None


def company_input(cur, group_id: int, session: Dict[str, Any], participants, expenses) -> Optional[Dict[str, Any]]:
    pinned = _pinned(session)
    if pinned is not None:
        if not pinned.get("covers"):
            return None
        return {"to": int(pinned.get("to") or 0), "fixed": pinned.get("covers") or {}}
    p = plan(cur, group_id)
    day = str(session.get("played_at") or "")[:10]
    if not plan_on(p, day):
        return None
    to = _receiver(p, participants, expenses)
    if not to:
        return None
    left = None
    if int(p.get("month_cap") or 0) > 0:
        left = max(0, int(p["month_cap"]) - month_used(cur, group_id, day[:7], int(session["id"])))
    return {"to": to, "mode": p["mode"], "amount": int(p.get("amount") or 0), "employees": employees(cur, group_id), "left": left}


def pin(cur, session: Dict[str, Any], part: Optional[Dict[str, Any]], keep: bool) -> None:
    """Keep the parts once money is settled for the evening; let go when it opens again.
    An evening the company pays nothing for is left alone (no write for every old session)."""
    pinned = _pinned(session)
    if keep and pinned is None and not part:
        return
    if keep:
        if pinned is None:
            data = {"to": part["to"], "covers": {str(k): v for k, v in part["covers"].items()}, "total": part["total"]} if part else {"to": 0, "covers": {}, "total": 0}
            text = json.dumps(data)
            cur.execute("UPDATE sessions SET company_cover = ? WHERE id = ?", (text, session["id"]))
            session["company_cover"] = text
        return
    if pinned is not None:
        cur.execute("UPDATE sessions SET company_cover = '' WHERE id = ?", (session["id"],))
        session["company_cover"] = ""


def view(cur, group_id: int, part: Optional[Dict[str, Any]], names: Dict[int, str], session: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """What the session page shows (DN3); None when the company pays nothing this evening."""
    if not part or not part.get("total"):
        return None
    p = plan(cur, group_id) or {}
    month = str((session or {}).get("played_at") or "")[:7]
    used = month_used(cur, group_id, month, int((session or {}).get("id") or 0)) + int(part["total"]) if month else int(part["total"])
    return {
        "month": month,
        "month_used": used,
        "company": p.get("company") or "Công ty",
        "mode": p.get("mode") or "half_court",
        "amount": int(p.get("amount") or 0),
        "month_cap": int(p.get("month_cap") or 0),
        "to": int(part["to"]),
        "to_name": names.get(int(part["to"]), ""),
        "covers": {str(k): int(v) for k, v in part["covers"].items()},
        "total": int(part["total"]),
    }
