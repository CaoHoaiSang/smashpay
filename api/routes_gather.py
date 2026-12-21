"""Cả nhóm chuyển hết cho một người (mockups GM1–GM2, 21/12/2026).

GET  /api/sessions/{id}/gather  what each choice would look like (any device of the group)
PUT  /api/sessions/{id}/gather  choose who gathers, or go back to paying each fronter

Choosing who receives everybody's money is the Trưởng / Phó nhóm's (AGENTS.md 4.5), it goes in
the money log, and it is fixed once somebody has sent or reported anything.
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import gathering
from api.deps import ensure_host, require_access
from api.ledger import ROUND_UNIT, _guard_fresh, _load_session_full
from api.money_log import actor_of, add_log, guard_session
from calculator import simplify_debts
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

MOVED = "Đã có bạn chuyển tiền rồi nên buổi này giữ cách chuyển cũ."
IN_FUND = "Buổi này đã trừ quỹ nhóm nên không ai phải chuyển khoản."


class GatherIn(BaseModel):
    member_id: int = Field(default=0, ge=0)  # 0 = everyone pays whoever fronted the money
    next: bool = False  # "Buổi sau cũng vậy"
    base_updated_at: Optional[str] = None


def _bank(member: Dict[str, Any]) -> str:
    number = "".join(str(member.get("account_no") or "").split())
    return f"{member.get('bank_id')} ••{number[-4:]}" if number and member.get("bank_id") else ""


def _group_choice(cur, group_id: int) -> int:
    cur.execute("SELECT gather_member_id FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    return int(row["gather_member_id"] or 0) if row else 0


@router.get("/api/sessions/{session_id}/gather")
def gather_choices(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        full = _load_session_full(cur, session_id, access["group_id"])
        group_choice = _group_choice(cur, access["group_id"])
    session, sums = full["session"], full["summary"]["member_summaries"]
    names = {int(m["member_id"]): m["name"] for m in sums}
    banks = {int(p["id"]): _bank(p) for p in full["participants"]}
    people: List[Dict[str, Any]] = []
    for m in gathering.candidates(sums):
        mid = int(m["member_id"])
        if mid not in banks or not gathering.applies(sums, mid):
            continue
        rows = gathering.transfers(sums, mid)
        if session.get("rounds"):
            gathering.round_up(rows, mid, ROUND_UNIT)
        ins = [r for r in rows if r["to_member_id"] == mid]
        people.append(
            {
                "member_id": mid,
                "name": m["name"],
                "paid": int(m["paid"] or 0),
                "bank": banks[mid],
                "in_total": sum(r["amount"] for r in ins),
                "senders": [{"id": r["from_member_id"], "name": names.get(r["from_member_id"], "")} for r in ins],
                "back": [
                    {"id": r["to_member_id"], "name": names.get(r["to_member_id"], ""), "amount": r["amount"]}
                    for r in rows
                    if r["from_member_id"] == mid
                ],
            }
        )
    return {
        "current": int((session.get("gather") or {}).get("member_id") or 0),
        "group": group_choice,
        "open": bool(session["gather_open"]),
        # Who would have to send twice or more when everyone pays each fronter.
        "twice": [{**t, "name": names.get(t["member_id"], "")} for t in gathering.twice(simplify_debts(sums))],
        "people": people,
    }


@router.put("/api/sessions/{session_id}/gather")
def choose_gatherer(session_id: int, payload: GatherIn, access: Dict[str, Any] = Depends(require_access)):
    ensure_host(access, "Chỉ Trưởng nhóm, Phó nhóm chọn được người gom tiền.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT updated_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        full = _load_session_full(cur, session_id, group_id)
        session, sums = full["session"], full["summary"]["member_summaries"]
        if session.get("fund_applied_at"):
            raise HTTPException(status_code=409, detail=IN_FUND)
        if not session["gather_open"]:
            raise HTTPException(status_code=409, detail=MOVED)
        who = int(payload.member_id)
        name = ""
        if who:
            here = {int(p["id"]) for p in full["participants"]}
            name = next((m["name"] for m in gathering.candidates(sums) if int(m["member_id"]) == who and who in here), "")
            if not name:
                raise HTTPException(status_code=400, detail="Người gom tiền phải là người đi buổi này.")
            if not gathering.applies(sums, who):
                raise HTTPException(status_code=400, detail="Buổi này mỗi bạn chỉ phải chuyển 1 lần rồi, không cần gom.")
        was = session.get("gather") or {}
        before = int(was.get("member_id") or 0)
        lines = []
        if before != who:
            say = lambda n: f"chuyển hết cho {n}" if n else "chuyển cho từng người ứng"  # noqa: E731
            lines.append(f"Cách chuyển tiền: {say(was.get('name'))} → {say(name)}")
        cur.execute(
            "UPDATE sessions SET gather_member_id = ?, updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (who, session_id),
        )
        # "Buổi sau cũng vậy": on = new evenings start with this choice; off = it was only for
        # tonight, so the group's choice stays, unless it is the very person just switched off.
        group_choice = _group_choice(cur, group_id)
        after = who if payload.next else 0 if group_choice == who else group_choice
        if after != group_choice:
            cur.execute("UPDATE groups SET gather_member_id = ? WHERE id = ?", (after, group_id))
            lines.append(f"Các buổi sau: cả nhóm chuyển hết cho {name}" if after else "Các buổi sau: chuyển cho từng người ứng")
        if lines:
            add_log(cur, group_id, session_id, session["title"], session["played_at"], actor_of(access), lines)
            record_monetization_event(cur, "gather", ("next" if after == who and who else "on") if who else "off", group_id=group_id)
        return _load_session_full(cur, session_id, group_id, actor=actor_of(access))
