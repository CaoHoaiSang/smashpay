"""Notices by occasion for a group: GET /api/notices (every device of the group).

Which notices apply today is decided here by the Vietnam calendar (notices.py,
holidays.json); how often a phone shows them is decided on the phone (static/app.js,
`noticeAllowed`). The owner can turn every greeting and milestone off for the group
("Lời chúc & kỷ niệm"); system notices about money are never switched off.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

import notices
from api.deps import require_access, require_owner
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()


class NoticeSwitchIn(BaseModel):
    enabled: bool


def _device_age_minutes(cur, token: str) -> float:
    cur.execute(
        "SELECT (julianday('now', 'localtime') - julianday(created_at)) * 1440 AS age FROM access_tokens WHERE token = ?",
        (token,),
    )
    row = cur.fetchone()
    return float(row["age"]) if row and row["age"] is not None else 1e9


@router.get("/api/notices")
def list_notices(access: Dict[str, Any] = Depends(require_access)):
    today = notices.vn_today()
    group_id = access["group_id"]
    found = []
    with db_cursor() as cur:
        cur.execute("SELECT notices_off FROM groups WHERE id = ?", (group_id,))
        row = cur.fetchone()
        enabled = not (row and int(row["notices_off"] or 0))
        holdout = notices.in_holdout(group_id)
        quiet = _device_age_minutes(cur, access["token"]) < notices.QUIET_MINUTES
        if enabled and not holdout:
            window = notices.year_review_window(today)
            if window:
                cur.execute(
                    "SELECT COUNT(*) AS n FROM sessions WHERE group_id = ? AND is_template = 0 AND substr(played_at, 1, 4) = ?",
                    (group_id, str(window["year"])),
                )
                found.append(notices.year_review_notice(today, int(cur.fetchone()["n"] or 0)))
            cur.execute(
                "SELECT 1 FROM signups WHERE group_id = ? AND repeat_weekly = 1 AND status = 'open' LIMIT 1",
                (group_id,),
            )
            facts = {"weekly_signups": bool(cur.fetchone())}
            found.extend(notices.occasion_notices(today, access.get("name") or "", access["role"], facts=facts))
    listed = notices.pick(found)
    # Hints for the "Tạo buổi" form (Tất niên, Trung thu) are not banners: they never take the
    # one-notice-per-open slot and show only to whoever is creating a session.
    hints = [n for n in listed if n.get("place") == "session_create"]
    listed = [n for n in listed if n.get("place") != "session_create"]
    greeting = next((n for n in listed if n.get("zalo_line")), None)
    return {
        "today": today.isoformat(),
        "enabled": enabled,
        "holdout": holdout,
        "quiet": quiet,
        "notices": listed,
        "session_hints": hints,
        # A line for the message sent to the group on Zalo (the owner can untick it there).
        "greeting": {"id": greeting["id"], "zalo_line": greeting["zalo_line"]} if greeting else None,
    }


@router.put("/api/group/notices")
def switch_notices(payload: NoticeSwitchIn, access: Dict[str, Any] = Depends(require_owner)):
    """"Lời chúc & kỷ niệm" on / off for every device of the group."""
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET notices_off = ? WHERE id = ?", (0 if payload.enabled else 1, access["group_id"]))
        record_monetization_event(cur, "notice_switch", "on" if payload.enabled else "off", group_id=access["group_id"])
    return {"enabled": payload.enabled}
