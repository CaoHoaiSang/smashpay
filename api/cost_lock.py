"""Khoá chi phí (mockups L4–L5, 19/12/2026).

Who writes the costs of an evening (court, shuttles, drinks, who fronted what):
- Trưởng nhóm and Phó nhóm, always (a locked old evening still needs the host's unlock).
- A member phone only while the evening is not "Chốt" yet, and only when the group's switch
  "Máy thành viên được ghi và sửa chi phí" is on (groups.member_costs, on by default: groups
  that existed before keep working as they did).
After "Chốt" the costs are closed to every member phone, whatever the switch: the group was
told the amounts. Trưởng / Phó nhóm press "Mở lại chi phí" to change them.

A member still adds their own drink on the pay link (routes_self_items) and still reports
"Mình đã chuyển": neither goes through here.
"""

import hashlib
import json
from typing import Any, Dict, Optional

from fastapi import HTTPException

from api.deps import login_required_error

CLOSED_DETAIL = "Buổi đã chốt tiền. Trưởng nhóm, Phó nhóm bấm “Mở lại chi phí” để sửa."
OFF_DETAIL = "Chi phí do Trưởng nhóm, Phó nhóm ghi. Thiếu món của bạn? Thêm ở link trả tiền sau khi chốt."


def member_costs_on(cur, group_id: int) -> bool:
    cur.execute("SELECT member_costs FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    return row is None or row["member_costs"] is None or int(row["member_costs"]) == 1


def _refuse(access: Dict[str, Any], detail: str) -> None:
    if access.get("host_needs_login"):
        raise login_required_error()
    raise HTTPException(status_code=403, detail=detail)


def ensure_cost_writer(cur, access: Dict[str, Any], session_id: int) -> None:
    """403 for a member phone that may not write this evening's costs. Call it before
    writing an expense, the shuttles taken from stock, the prices of the evening, who
    fronted the court, or how shuttles are split."""
    if access.get("role") == "owner":
        return
    cur.execute("SELECT closed_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
    row = cur.fetchone()
    if row is None:
        return  # the route answers 404 itself
    if row["closed_at"]:
        _refuse(access, CLOSED_DETAIL)
    if not member_costs_on(cur, access["group_id"]):
        _refuse(access, OFF_DETAIL)


def ensure_new_session_writer(cur, access: Dict[str, Any]) -> None:
    """A new evening carries people and prices (and, from a template, its costs): the same
    switch as the costs of an evening that is still open (19/12/2026 review)."""
    if access.get("role") == "owner":
        return
    if not member_costs_on(cur, access["group_id"]):
        _refuse(access, "Buổi mới do Trưởng nhóm, Phó nhóm tạo.")


def ensure_people_writer(cur, access: Dict[str, Any], session_id: int) -> None:
    """Ai đi after "Chốt": who came changes every share, so it is closed to member phones
    too. Before "Chốt" anyone in the group fixes who came (check-in QR does it as well)."""
    if access.get("role") == "owner":
        return
    cur.execute("SELECT closed_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
    row = cur.fetchone()
    if row is not None and row["closed_at"]:
        _refuse(access, CLOSED_DETAIL)


def money_sig(full: Dict[str, Any]) -> str:
    """A short fingerprint of what each person was told to send (who → whom, how much)."""
    rows = sorted(
        (int(s["from_member_id"]), int(s["to_member_id"]), int(s["amount"] or 0)) for s in full.get("settlements") or []
    )
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()[:16]


def note_chot(cur, session_id: int, full: Dict[str, Any], when: str) -> Optional[Dict[str, Any]]:
    """Called when an evening is "Chốt". Remembers the total and the transfers. When an
    earlier "Chốt" told different amounts, chot_changed = {"from", "to", "at"}: the page
    asks the host to send the new message to the group again."""
    total = int((full.get("summary") or {}).get("total_spent") or 0)
    sig = money_sig(full)
    cur.execute("SELECT chot_total, chot_sig FROM sessions WHERE id = ?", (session_id,))
    row = cur.fetchone()
    changed = ""
    if row is not None and row["chot_sig"] and row["chot_sig"] != sig:
        changed = json.dumps({"from": int(row["chot_total"] or 0), "to": total, "at": when})
    elif row is not None and row["chot_sig"] == sig:
        changed = None  # keep what was there: the second "Chốt" changed nothing new
    if changed is None:
        cur.execute("UPDATE sessions SET chot_total = ?, chot_sig = ? WHERE id = ?", (total, sig, session_id))
    else:
        cur.execute(
            "UPDATE sessions SET chot_total = ?, chot_sig = ?, chot_changed = ? WHERE id = ?",
            (total, sig, changed, session_id),
        )
    return json.loads(changed) if changed else None


def chot_changed(value: Any) -> Optional[Dict[str, Any]]:
    if not value:
        return None
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None
