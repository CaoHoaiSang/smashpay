"""Đợt 8.5 Hàng chờ chung trên mọi máy.

The Chia cặp state used to live on one phone. Now the group keeps one board per evening on
the server: every phone in the group reads it (polling every few seconds while the court
tab is open) and writes it with the version it last saw. Two phones changing it at once:
the second gets 409 with the newer board and redraws, nothing is merged blindly.
The board is for today only (Asia/Ho_Chi_Minh); yesterday's board reads as empty.
"""

import hashlib
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import push_notify
from api.deps import require_access
from api.routes_push import notify_turns
from database import db_cursor
from notices import vn_today

router = APIRouter()

MAX_BOARD_CHARS = 60_000


class BoardIn(BaseModel):
    data: Dict[str, Any]
    base_version: int = 0


def _board(cur, group_id: int) -> Dict[str, Any]:
    today = vn_today().isoformat()
    cur.execute("SELECT day, data, version, updated_at FROM pairing_boards WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    if not row:
        return {"day": today, "version": 0, "data": None}
    data: Optional[Dict[str, Any]] = None
    if row["day"] == today:
        try:
            data = json.loads(row["data"])
        except ValueError:
            data = None
    return {"day": today, "version": int(row["version"]), "data": data, "updated_at": row["updated_at"]}


@router.get("/api/pairing-board")
def get_board(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _board(cur, access["group_id"])


@router.put("/api/pairing-board")
def put_board(
    payload: BoardIn,
    background: BackgroundTasks,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(default=None),
):
    """Any phone of the group runs the rotation (as with Chia cặp before), with the version it saw.
    A newly locked round pushes "Đến lượt bạn" to the phones that asked (routes_push), after
    the answer is sent, skipping the phone that made the change."""
    today = vn_today().isoformat()
    data = {**payload.data, "day": today}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_BOARD_CHARS:
        raise HTTPException(status_code=413, detail="Hàng chờ tối nay quá dài — bấm “Bắt đầu lại từ lượt 1”.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        current = _board(cur, group_id)
        if current["data"] is not None and int(payload.base_version) != current["version"]:
            return JSONResponse(status_code=409, content={"detail": "Máy khác vừa đổi hàng chờ.", "board": current})
        version = current["version"] + 1
        cur.execute(
            """
            INSERT INTO pairing_boards (group_id, day, data, version, updated_at)
            VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(group_id) DO UPDATE SET day = excluded.day, data = excluded.data,
                version = excluded.version, updated_at = excluded.updated_at
            """,
            (group_id, today, text, version),
        )
    calls = push_notify.new_turns(current["data"], data)
    if calls and push_notify.enabled():
        writer = hashlib.sha256(x_device_key.strip().encode()).hexdigest()[:16] if x_device_key and x_device_key.strip() else ""
        background.add_task(notify_turns, group_id, calls, writer)
    return {"day": today, "version": version}
