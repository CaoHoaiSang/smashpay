"""Notices by occasion for a group: GET /api/notices (every device of the group).

Which notices apply today is decided here by the Vietnam calendar (notices.py); how
often a phone shows them is decided on the phone (static/app.js, `noticeAllowed`).
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends

import notices
from api.deps import require_access
from database import db_cursor

router = APIRouter()


@router.get("/api/notices")
def list_notices(access: Dict[str, Any] = Depends(require_access)):
    today = notices.vn_today()
    group_id = access["group_id"]
    found = []
    window = notices.year_review_window(today)
    with db_cursor() as cur:
        if window:
            year = str(window["year"])
            cur.execute(
                "SELECT COUNT(*) AS n FROM sessions WHERE group_id = ? AND is_template = 0 AND substr(played_at, 1, 4) = ?",
                (group_id, year),
            )
            found.append(notices.year_review_notice(today, int(cur.fetchone()["n"] or 0)))
    return {"today": today.isoformat(), "notices": notices.pick(found)}
