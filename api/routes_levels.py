"""Đợt 8.8: people who played with a guest rate the level the app shows for them.

One person rates one guest once per evening (they may change their answer); one phone
speaks for one person. Nobody sees who rated whom: the API gives counts and the phone's own
answer only.
"""

import hashlib
from datetime import date, timedelta
from typing import Any, Dict, Iterable, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import require_access, require_owner
from database import db_cursor
from guest_levels import (
    CROWD_DAYS,
    DEFAULT_ANCHOR,
    LEVEL_SCALE,
    LEVEL_STEP,
    MIN_VOTES,
    VOTE_DAYS,
    VOTES,
    crowd_level,
    implied_level,
    level_bands,
    sheet_anchor,
)
from monetization import record_monetization_event, today_vn

router = APIRouter()


class LevelVoteIn(BaseModel):
    voter_member_id: int
    vote: str = Field(..., max_length=8)


def _device_hash(access: Dict[str, Any]) -> str:
    raw = str(access.get("device_key") or access.get("token") or "")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def crowd_levels(cur, group_id: int, member_ids: Optional[Iterable[int]] = None) -> Dict[int, Dict[str, Any]]:
    """{member_id: {level, votes, agree}} for guests the crowd has rated enough."""
    since = (today_vn() - timedelta(days=CROWD_DAYS)).isoformat()
    cur.execute(
        """
        SELECT v.guest_member_id, v.implied FROM level_votes v JOIN sessions s ON s.id = v.session_id
        WHERE s.group_id = ? AND substr(s.played_at, 1, 10) >= ? ORDER BY v.created_at DESC
        """,
        (group_id, since),
    )
    wanted = set(int(i) for i in member_ids) if member_ids is not None else None
    by_guest: Dict[int, list] = {}
    for r in cur.fetchall():
        gid = int(r["guest_member_id"])
        if wanted is None or gid in wanted:
            by_guest.setdefault(gid, []).append(r["implied"])
    out = {}
    for gid, levels in by_guest.items():
        found = crowd_level(levels)
        if found:
            out[gid] = found
    return out


def shown_levels(cur, group_id: int, guests: Dict[int, str]) -> Dict[int, Dict[str, Any]]:
    """The level to show for each guest ({id: name}): the crowd's when rated enough,
    otherwise what the host wrote in the guest book, otherwise what they ticked on a sheet."""
    from api.routes_signups import name_key  # late import: routes_signups imports this module

    if not guests:
        return {}
    ids = list(guests)
    marks = ",".join("?" * len(ids))
    cur.execute(f"SELECT member_id, level FROM guest_book WHERE group_id = ? AND member_id IN ({marks})", (group_id, *ids))
    book = {int(r["member_id"]): r["level"] or "" for r in cur.fetchall()}
    cur.execute(
        """
        SELECT e.name_key, e.level FROM signup_entries e JOIN signups s ON s.id = e.signup_id
        WHERE s.group_id = ? AND e.level != '' ORDER BY e.id ASC
        """,
        (group_id,),
    )
    sheet = {r["name_key"]: r["level"] for r in cur.fetchall()}  # the latest wins
    crowd = crowd_levels(cur, group_id, ids)
    out = {}
    for gid, name in guests.items():
        if gid in crowd:
            c = crowd[gid]
            out[gid] = {"level": c["level"], "from": "crowd", "votes": c["votes"], "agree": c["agree"]}
        elif book.get(gid):
            out[gid] = {"level": book[gid], "from": "host", "votes": 0, "agree": 0}
        elif sheet.get(name_key(name)):
            out[gid] = {"level": sheet[name_key(name)], "from": "sheet", "votes": 0, "agree": 0}
        else:
            out[gid] = {"level": "", "from": "", "votes": 0, "agree": 0}
    return out


def _session(cur, session_id: int, group_id: int):
    cur.execute("SELECT id, played_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
    return row


def _window(played_at: str):
    day = date.fromisoformat(str(played_at)[:10])
    today = today_vn()
    return day, day + timedelta(days=VOTE_DAYS), day <= today <= day + timedelta(days=VOTE_DAYS)


def _view(cur, session, group_id: int, access: Dict[str, Any]) -> Dict[str, Any]:
    cur.execute(
        """
        SELECT m.id, m.name FROM session_participants sp JOIN members m ON m.id = sp.member_id
        WHERE sp.session_id = ? AND sp.is_guest = 1 ORDER BY m.name COLLATE NOCASE
        """,
        (session["id"],),
    )
    guests = {int(r["id"]): r["name"] for r in cur.fetchall()}
    shown = shown_levels(cur, group_id, guests)
    cur.execute(
        "SELECT guest_member_id, COUNT(*) AS n FROM level_votes WHERE session_id = ? GROUP BY guest_member_id",
        (session["id"],),
    )
    here = {int(r["guest_member_id"]): int(r["n"]) for r in cur.fetchall()}
    cur.execute(
        "SELECT guest_member_id, vote, voter_member_id FROM level_votes WHERE session_id = ? AND device_hash = ?",
        (session["id"], _device_hash(access)),
    )
    mine = {int(r["guest_member_id"]): {"vote": r["vote"], "as": int(r["voter_member_id"])} for r in cur.fetchall()}
    start, end, is_open = _window(session["played_at"])
    return {
        "open": is_open,
        "opens_on": start.isoformat(),
        "closes_on": end.isoformat(),
        "min_votes": MIN_VOTES,
        "guests": [
            {
                "member_id": gid,
                "name": name,
                "level": shown[gid]["level"],
                "level_from": shown[gid]["from"],
                "crowd_votes": shown[gid]["votes"],
                "votes_here": here.get(gid, 0),
                "mine": mine.get(gid, {}).get("vote", ""),
                "mine_as": mine.get(gid, {}).get("as"),
            }
            for gid, name in guests.items()
        ],
    }


@router.get("/api/sessions/{session_id}/guest-levels")
def session_guest_levels(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        session = _session(cur, session_id, access["group_id"])
        return _view(cur, session, access["group_id"], access)


@router.post("/api/sessions/{session_id}/guest-levels/{guest_id}")
def vote_guest_level(session_id: int, guest_id: int, payload: LevelVoteIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    if payload.vote not in VOTES and payload.vote not in LEVEL_SCALE:
        raise HTTPException(status_code=400, detail="Chọn Đúng trình, Cao hơn hoặc Thấp hơn nhé.")
    with db_cursor() as cur:
        session = _session(cur, session_id, group_id)
        start, end, is_open = _window(session["played_at"])
        if not is_open:
            raise HTTPException(
                status_code=403,
                detail="Đánh giá trình mở từ ngày đánh tới " + end.strftime("%d/%m") + "." if today_vn() < start else "Đã quá hạn đánh giá buổi này.",
            )
        cur.execute("SELECT member_id, is_guest FROM session_participants WHERE session_id = ?", (session_id,))
        people = {int(r["member_id"]): int(r["is_guest"] or 0) for r in cur.fetchall()}
        if not people.get(guest_id):
            raise HTTPException(status_code=404, detail="Người này không phải khách vãng lai của buổi.")
        voter = int(payload.voter_member_id)
        if voter not in people:
            raise HTTPException(status_code=403, detail="Chỉ người chơi trong buổi mới đánh giá được — chọn đúng tên bạn nhé.")
        if voter == guest_id:
            raise HTTPException(status_code=400, detail="Không tự đánh giá mình được 🙂")
        dev = _device_hash(access)
        cur.execute(
            "SELECT voter_member_id, device_hash FROM level_votes WHERE session_id = ? AND guest_member_id = ? AND (voter_member_id = ? OR device_hash = ?)",
            (session_id, guest_id, voter, dev),
        )
        for row in cur.fetchall():
            if int(row["voter_member_id"]) == voter and row["device_hash"] != dev:
                raise HTTPException(status_code=409, detail="Tên này đã đánh giá khách này từ máy khác rồi.")
            if int(row["voter_member_id"]) != voter and row["device_hash"] == dev:
                raise HTTPException(status_code=409, detail="Máy này đã đánh giá khách này cho một người khác rồi — mỗi người một máy nhé.")
        cur.execute("SELECT name FROM members WHERE id = ?", (guest_id,))
        name = cur.fetchone()["name"]
        shown = shown_levels(cur, group_id, {guest_id: name})[guest_id]["level"]
        cur.execute("SELECT shown_level FROM level_votes WHERE session_id = ? AND guest_member_id = ? AND voter_member_id = ?", (session_id, guest_id, voter))
        old = cur.fetchone()
        if old is not None:
            shown = old["shown_level"]  # changing an answer keeps the level it was given against
        level = implied_level(shown, payload.vote)
        if not level:
            raise HTTPException(status_code=400, detail="Khách này chưa có trình — chọn một mức trình nhé.")
        cur.execute(
            """
            INSERT INTO level_votes (session_id, guest_member_id, voter_member_id, device_hash, shown_level, vote, implied, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(session_id, guest_member_id, voter_member_id)
            DO UPDATE SET vote = excluded.vote, implied = excluded.implied, created_at = excluded.created_at
            """,
            (session_id, guest_id, voter, dev, shown, payload.vote, level),
        )
        if old is None:
            record_monetization_event(cur, "guest_level", payload.vote if payload.vote in VOTES else "pick", group_id=group_id)
        return _view(cur, session, group_id, access)


# ---------- Đợt 8.10: trình chuẩn của nhóm (mốc cho nhãn trình cạnh Elo) ----------


def group_anchor(cur, group_id: int) -> Dict[str, Any]:
    """{level, from: host|sheet|default, step, bands} for the label next to Elo."""
    cur.execute("SELECT level_anchor FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    level, source = (row["level_anchor"] if row else "") or "", "host"
    if level not in LEVEL_SCALE:
        cur.execute(
            """
            SELECT level_min, level_max FROM signups
            WHERE group_id = ? AND (COALESCE(level_min, '') != '' OR COALESCE(level_max, '') != '')
            ORDER BY id DESC LIMIT 1
            """,
            (group_id,),
        )
        sheet = cur.fetchone()
        level, source = (sheet_anchor(sheet["level_min"] or "", sheet["level_max"] or "") if sheet else ""), "sheet"
    if level not in LEVEL_SCALE:
        level, source = DEFAULT_ANCHOR, "default"
    return {"level": level, "from": source, "step": LEVEL_STEP, "bands": level_bands(level)}


class LevelAnchorIn(BaseModel):
    level: str = Field(default="", max_length=4)  # '' = back to automatic


@router.put("/api/group/level-anchor")
def set_level_anchor(payload: LevelAnchorIn, access: Dict[str, Any] = Depends(require_owner)):
    level = payload.level.strip()
    if level and level not in LEVEL_SCALE:
        raise HTTPException(status_code=400, detail="Trình không hợp lệ.")
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET level_anchor = ? WHERE id = ?", (level, access["group_id"]))
        return group_anchor(cur, access["group_id"])
