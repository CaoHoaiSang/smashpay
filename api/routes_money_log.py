"""Đợt 8.7: read the money log, unlock an old session for a while (with a reason)."""

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import require_access, require_owner
from api.ledger import _load_session_full
from api.money_log import UNLOCK_HOURS, actor_of, add_log, is_locked, read_log, unlock_until
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()


class UnlockIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=200)


@router.get("/api/sessions/{session_id}/money-log")
def session_money_log(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Every change to this session's money: who, when, from → to. The whole group sees it."""
    with db_cursor() as cur:
        _load_session_full(cur, session_id, access["group_id"])  # 404 for another group; logs pending changes
        return {"entries": read_log(cur, access["group_id"], session_id)}


@router.get("/api/money-log")
def group_money_log(access: Dict[str, Any] = Depends(require_access)):
    """The group's latest money changes, deleted sessions included."""
    with db_cursor() as cur:
        return {"entries": read_log(cur, access["group_id"], None, 100)}


@router.post("/api/sessions/{session_id}/unlock")
def unlock_session(session_id: int, payload: UnlockIn, access: Dict[str, Any] = Depends(require_owner)):
    reason = " ".join(payload.reason.split())
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Ghi lý do mở khóa nhé (VD: nhập nhầm tiền sân).")
    with db_cursor() as cur:
        full = _load_session_full(cur, session_id, access["group_id"])
        if not is_locked(full["session"]):
            raise HTTPException(status_code=409, detail="Buổi này chưa khóa — sửa bình thường được.")
        until = unlock_until()
        cur.execute("UPDATE sessions SET unlocked_until = ?, unlock_reason = ? WHERE id = ?", (until, reason, session_id))
        add_log(
            cur,
            access["group_id"],
            session_id,
            full["session"]["title"],
            full["session"]["played_at"],
            actor_of(access),
            [f"🔓 Mở khóa {UNLOCK_HOURS} giờ để sửa — lý do: {reason}"],
        )
        record_monetization_event(cur, "money_log", "unlock", group_id=access["group_id"])
        return _load_session_full(cur, session_id, access["group_id"])
