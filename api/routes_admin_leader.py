"""Cứu nhóm mất máy Trưởng nhóm (24/12/2026).

The Trưởng nhóm phone of an old group can be one nobody has any more: the browser was cleared,
the phone was sold. The seat then has no way out but the owner code, which only that phone shows.

GET  /api/admin/groups/{id}/leader                      who could take the seat (masked logins)
POST /api/admin/groups/{id}/leader {person, confirm_name}  move it

This hands over who may name the people that receive money, so it is narrow:
- never while a logged-in Trưởng nhóm holds the seat (they hand it over in the app);
- only to somebody the group already trusts twice: a Phó nhóm phone, and a name the Trưởng
  nhóm approved for that login;
- the owner code changes, the group's money log says it, every host sees it in the bell.
Names and full e-mails never leave the server here; the site owner compares the masked e-mail
with the one the person wrote from.
"""

import hashlib
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api import name_claims
from api.deps import require_admin, require_admin_write
from api.money_log import add_log, now_vn_text
from api.routes_groups import LEADER_MOVED_BY, RIGHTS_TITLE, _fresh_code
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

LOGGED_IN = "Trưởng nhóm đang đăng nhập. Nhờ họ mở Nhóm → Cài đặt → Quyền trong nhóm và tự chuyển."


class LeaderRescueIn(BaseModel):
    person: str = Field(..., min_length=10, max_length=10, pattern="^[0-9a-f]+$")
    confirm_name: str = Field(..., max_length=200)


def _person(group_id: int, account_id: Any) -> str:
    return hashlib.sha256(f"{group_id}:{account_id}".encode()).hexdigest()[:10]


def _state(cur, group_id: int) -> Dict[str, Any]:
    cur.execute(
        "SELECT token, account_id, is_leader, created_at FROM access_tokens WHERE group_id = ? AND status = 'active' AND role = 'owner' ORDER BY created_at ASC, rowid ASC",
        (group_id,),
    )
    hosts = [dict(r) for r in cur.fetchall()]
    leaders = [h for h in hosts if int(h["is_leader"] or 0) == 1]
    logged_in = any(h["account_id"] for h in leaders)
    people: List[Dict[str, Any]] = []
    if not logged_in:
        for account in dict.fromkeys(h["account_id"] for h in hosts if h["account_id"]):
            claim = name_claims.open_for_account(cur, group_id, account)
            if not claim or claim["status"] != "approved":
                continue
            who = name_claims.person(cur, account)
            people.append(
                {
                    "person": _person(group_id, account),
                    "provider": who["provider"],
                    "email": who["hint"],
                    "phones": sum(h["account_id"] == account for h in hosts),
                    "_account": account,
                    "_member": int(claim["member_id"]),
                }
            )
    return {
        "leader": {"phones": len(leaders), "logged_in": logged_in, "since": (leaders[0]["created_at"] or "")[:10] if leaders else ""},
        "people": people,
        "why": LOGGED_IN if logged_in else "" if people else "Chưa có Phó nhóm nào vừa đăng nhập vừa giữ tên đã được duyệt.",
    }


def _public(state: Dict[str, Any]) -> Dict[str, Any]:
    return {**state, "people": [{k: v for k, v in p.items() if not k.startswith("_")} for p in state["people"]]}


def _group(cur, group_id: int):
    cur.execute("SELECT id, name FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy nhóm.")
    return row


@router.get("/api/admin/groups/{group_id}/leader", dependencies=[Depends(require_admin)])
def leader_state(group_id: int):
    with db_cursor() as cur:
        _group(cur, group_id)
        return _public(_state(cur, group_id))


@router.post("/api/admin/groups/{group_id}/leader")
def rescue_leader(group_id: int, payload: LeaderRescueIn, _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("BEGIN IMMEDIATE")
        group = _group(cur, group_id)
        if payload.confirm_name != group["name"]:
            raise HTTPException(400, "Tên nhóm xác nhận chưa khớp. Chưa đổi gì.")
        state = _state(cur, group_id)
        if state["leader"]["logged_in"]:
            raise HTTPException(409, LOGGED_IN)
        taker = next((p for p in state["people"] if p["person"] == payload.person), None)
        if not taker:
            raise HTTPException(404, "Người này không còn là Phó nhóm có tên đã được duyệt.")
        cur.execute("UPDATE access_tokens SET is_leader = 0 WHERE group_id = ? AND status = 'active'", (group_id,))
        cur.execute(
            "UPDATE access_tokens SET is_leader = 1, role = 'owner' WHERE group_id = ? AND status = 'active' AND account_id = ?",
            (group_id, taker["_account"]),
        )
        now = now_vn_text()
        cur.execute("UPDATE groups SET owner_code = ? WHERE id = ?", (_fresh_code(cur, "owner_code", 10), group_id))
        cur.execute("UPDATE leader_offers SET status = 'cancelled', answered_at = ? WHERE group_id = ? AND status = 'pending'", (now, group_id))
        cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (taker["_member"], group_id))
        member = cur.fetchone()
        add_log(
            cur,
            group_id,
            None,
            RIGHTS_TITLE,
            now[:10],
            LEADER_MOVED_BY,
            [f"Trưởng nhóm giờ là {member['name'] if member else 'người đã đăng nhập'}", "Máy Trưởng nhóm cũ thành Phó nhóm, mã chủ nhóm đổi mới"],
        )
        record_monetization_event(cur, "leader", "admin", group_id=group_id)
        return _public(_state(cur, group_id))
