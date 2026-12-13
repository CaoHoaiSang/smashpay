"""Đợt 8.6 Điểm danh bằng QR tại sân.

The host opens the session's QR (`POST /api/sessions/{id}/checkin`); players scan it with
the phone camera, which opens `/?diemdanh=<token>`, pick their name once and are marked
here (`session_checkins`). A check-in adds the person to the session (so the money split
counts them, as does the 4-person rule of Tích cầu) and to every "chia đều" expense that
already covered everyone. The host still edits the list by hand as before.

Rules: the code works only inside the session's time window (`checkin_window`); one phone
marks one name per session and one name is marked once, so scanning twice never counts
twice. Device keys are stored hashed only.
"""

import hashlib
import re
import secrets
import string
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

import qr
from api.deps import _checkin_limiter, _client_ip, require_access, require_owner
from api.routes_autopay import _public_url
from api.ledger import _load_session_full
from api.routes_signups import name_key
from database import db_cursor
from monetization import VN_TZ, record_monetization_event

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_LEN = 10
EARLY = timedelta(minutes=60)  # the QR opens an hour before the start time
LATE = timedelta(minutes=60)  # and closes an hour after the end time
DEFAULT_LENGTH = timedelta(hours=3)  # start time but no end time
MAX_NEW_NAMES = 20  # names typed in at the court (new guests) per session
CLOCK_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
ORIGIN_RE = re.compile(r"^https?://[A-Za-z0-9.\-]{1,80}(:\d{2,5})?$")


class CheckinOpenIn(BaseModel):
    rotate: bool = False
    origin: Optional[str] = Field(default=None, max_length=100)


class CheckinIn(BaseModel):
    member_id: Optional[int] = None
    name: Optional[str] = Field(default=None, max_length=40)


def clean_clock(value: Optional[str]) -> Optional[str]:
    """'' clears a time, None keeps it; anything else must be HH:MM."""
    if value is None:
        return None
    value = value.strip()
    if value and not CLOCK_RE.match(value):
        raise HTTPException(status_code=400, detail="Giờ chơi ghi dạng 19:30 nhé.")
    return value


def checkin_window(played_at: str, start: str = "", end: str = "") -> Tuple[datetime, datetime]:
    """When the QR works, in Vietnam time (naive). With a start time: an hour before it until
    an hour after the end (or start + 3 h). Without: the whole play day until 02:00 next day."""
    day = date.fromisoformat(str(played_at)[:10])
    if start and CLOCK_RE.match(start):
        begin = datetime.combine(day, time(int(start[:2]), int(start[3:])))
        if end and CLOCK_RE.match(end):
            finish = datetime.combine(day, time(int(end[:2]), int(end[3:])))
            if finish <= begin:  # past midnight
                finish += timedelta(days=1)
        else:
            finish = begin + DEFAULT_LENGTH
        return begin - EARLY, finish + LATE
    return datetime.combine(day, time(0, 0)), datetime.combine(day + timedelta(days=1), time(2, 0))


def _now() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _window_state(session) -> Dict[str, Any]:
    begin, finish = checkin_window(session["played_at"], session["start_time"] or "", session["end_time"] or "")
    now = _now()
    state = "early" if now < begin else "closed" if now >= finish else "open"
    fmt = lambda moment: moment.strftime("%H:%M %d/%m")  # noqa: E731
    return {"state": state, "from": fmt(begin), "to": fmt(finish), "timed": bool(session["start_time"])}


def _device_hash(key: str) -> str:
    return hashlib.sha256(str(key or "").encode()).hexdigest()[:16]


def _checkins(cur, session_id: int):
    cur.execute(
        """
        SELECT c.member_id, m.name, c.checked_at, c.new_name
        FROM session_checkins c JOIN members m ON m.id = c.member_id
        WHERE c.session_id = ? ORDER BY c.checked_at, c.member_id
        """,
        (session_id,),
    )
    return [
        {"member_id": int(r["member_id"]), "name": r["name"], "at": str(r["checked_at"])[11:16], "new_name": bool(r["new_name"])}
        for r in cur.fetchall()
    ]


def _session(cur, session_id: int, group_id: int):
    cur.execute("SELECT * FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
    return row


def _host_view(cur, session, owner: bool, origin: Optional[str] = None) -> Dict[str, Any]:
    cur.execute("SELECT COUNT(*) AS n FROM session_participants WHERE session_id = ?", (session["id"],))
    participants = int(cur.fetchone()["n"])
    view = {
        "session_id": int(session["id"]),
        "window": _window_state(session),
        "checkins": _checkins(cur, int(session["id"])),
        "participants": participants,
    }
    token = session["checkin_token"]
    if owner and token:
        base = origin.rstrip("/") if origin and ORIGIN_RE.match(origin.rstrip("/")) else _public_url()
        view["token"] = token
        view["url"] = f"{base}/?diemdanh={token}"
        view["svg"] = qr.svg(view["url"])
    return view


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(TOKEN_LEN))
        cur.execute("SELECT 1 FROM sessions WHERE checkin_token = ?", (token,))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được mã điểm danh. Thử lại.")


@router.post("/api/sessions/{session_id}/checkin")
def open_checkin(session_id: int, payload: CheckinOpenIn, access: Dict[str, Any] = Depends(require_owner)):
    """Host: show (or change, `rotate`) the session's check-in QR. A new code kills the old one."""
    with db_cursor() as cur:
        session = _session(cur, session_id, access["group_id"])
        if payload.rotate or not session["checkin_token"]:
            cur.execute("UPDATE sessions SET checkin_token = ? WHERE id = ?", (_new_token(cur), session_id))
            if not session["checkin_token"]:
                record_monetization_event(cur, "checkin", "open", group_id=access["group_id"])
            session = _session(cur, session_id, access["group_id"])
        return _host_view(cur, session, True, payload.origin)


@router.get("/api/sessions/{session_id}/checkin")
def get_checkin(session_id: int, origin: Optional[str] = None, access: Dict[str, Any] = Depends(require_access)):
    """Who has checked in (every phone of the group); the QR itself only for the host."""
    with db_cursor() as cur:
        session = _session(cur, session_id, access["group_id"])
        return _host_view(cur, session, access.get("role") == "owner", origin)


def _public_session(cur, token: str):
    clean = re.sub(r"[^A-Z0-9]", "", str(token or "").upper())
    cur.execute(
        """
        SELECT s.*, g.name AS group_name FROM sessions s JOIN groups g ON g.id = s.group_id
        WHERE s.checkin_token = ?
        """,
        (clean,),
    )
    row = cur.fetchone()
    if not clean or not row:
        raise HTTPException(status_code=404, detail="Mã điểm danh đã đổi hoặc không còn. Nhờ host mở lại mã nhé.")
    return row


def _public_view(cur, session, device_key: str) -> Dict[str, Any]:
    window = _window_state(session)
    checkins = _checkins(cur, int(session["id"]))
    here = {c["member_id"] for c in checkins}
    view: Dict[str, Any] = {
        "group_name": session["group_name"],
        "title": session["title"],
        "played_at": session["played_at"],
        "start_time": session["start_time"] or "",
        "end_time": session["end_time"] or "",
        "window": window,
        "count": len(checkins),
        "mine": None,
        "names": [],
    }
    if device_key:
        cur.execute(
            """
            SELECT c.member_id, m.name, c.checked_at FROM session_checkins c JOIN members m ON m.id = c.member_id
            WHERE c.session_id = ? AND c.device_hash = ?
            """,
            (session["id"], _device_hash(device_key)),
        )
        mine = cur.fetchone()
        if mine:
            view["mine"] = {"member_id": int(mine["member_id"]), "name": mine["name"], "at": str(mine["checked_at"])[11:16]}
    if window["state"] == "open" and not view["mine"]:
        # Names to tap: people in this session plus the group's active members (no money, no contacts).
        cur.execute(
            """
            SELECT m.id, m.name, MAX(sp.session_id IS NOT NULL) AS in_session
            FROM members m
            LEFT JOIN session_participants sp ON sp.member_id = m.id AND sp.session_id = ?
            WHERE m.group_id = ? AND (m.is_active = 1 OR sp.session_id IS NOT NULL)
            GROUP BY m.id ORDER BY in_session DESC, m.name COLLATE NOCASE
            """,
            (session["id"], session["group_id"]),
        )
        view["names"] = [
            {"member_id": int(r["id"]), "name": r["name"], "here": int(r["id"]) in here, "in_session": bool(r["in_session"])}
            for r in cur.fetchall()
        ]
    return view


@router.get("/api/public/checkin/{token}")
def public_checkin(token: str, x_device_key: str = Header(default="")):
    with db_cursor() as cur:
        return _public_view(cur, _public_session(cur, token), x_device_key)


def _join_session(cur, session, member_id: int) -> None:
    """Put a checked-in person into the session and into "chia đều" expenses that covered everyone."""
    session_id = int(session["id"])
    cur.execute("SELECT member_id FROM session_participants WHERE session_id = ?", (session_id,))
    before = {int(r["member_id"]) for r in cur.fetchall()}
    if member_id in before:
        return
    cur.execute("SELECT is_regular FROM members WHERE id = ?", (member_id,))
    regular = cur.fetchone()
    cur.execute(
        "INSERT OR IGNORE INTO session_participants (session_id, member_id, payer_member_id, is_guest) VALUES (?, ?, NULL, ?)",
        (session_id, member_id, 0 if regular and int(regular["is_regular"]) == 1 else 1),
    )
    if not before:
        return
    cur.execute("SELECT id FROM expenses WHERE session_id = ? AND split_type = 'equal_split'", (session_id,))
    for expense in cur.fetchall():
        cur.execute("SELECT member_id FROM expense_participants WHERE expense_id = ?", (expense["id"],))
        covered = {int(r["member_id"]) for r in cur.fetchall()}
        if before <= covered:
            cur.execute(
                "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
                (expense["id"], member_id),
            )


@router.post("/api/public/checkin/{token}")
def check_in(token: str, payload: CheckinIn, request: Request, x_device_key: str = Header(default="")):
    if len(x_device_key) < 8:
        raise HTTPException(status_code=400, detail="Mở lại link bằng trình duyệt của điện thoại nhé.")
    with db_cursor() as cur:
        session = _public_session(cur, token)
        window = _window_state(session)
        if window["state"] != "open":
            when = "chưa tới giờ" if window["state"] == "early" else "đã hết giờ"
            raise HTTPException(status_code=403, detail=f"Mã điểm danh {when} — dùng được từ {window['from']} tới {window['to']}.")
        device = _device_hash(x_device_key)
        cur.execute(
            """
            SELECT c.member_id, m.name, c.checked_at FROM session_checkins c JOIN members m ON m.id = c.member_id
            WHERE c.session_id = ? AND c.device_hash = ?
            """,
            (session["id"], device),
        )
        mine = cur.fetchone()
        if mine:
            # Scanning again from the same phone: nothing is counted twice.
            return {**_public_view(cur, session, x_device_key), "already": True}
        if not _checkin_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
        group_id = int(session["group_id"])
        new_name = False
        if payload.member_id:
            cur.execute("SELECT id, name FROM members WHERE id = ? AND group_id = ?", (payload.member_id, group_id))
            member = cur.fetchone()
            if not member:
                raise HTTPException(status_code=404, detail="Không thấy tên này trong nhóm.")
        else:
            name = " ".join(str(payload.name or "").split())[:40]
            if not name:
                raise HTTPException(status_code=400, detail="Chọn tên của bạn hoặc gõ tên nhé.")
            cur.execute("SELECT id, name FROM members WHERE group_id = ?", (group_id,))
            member = next((m for m in cur.fetchall() if name_key(m["name"]) == name_key(name)), None)
            if not member:
                cur.execute("SELECT COUNT(*) AS n FROM session_checkins WHERE session_id = ? AND new_name = 1", (session["id"],))
                if int(cur.fetchone()["n"]) >= MAX_NEW_NAMES:
                    raise HTTPException(status_code=409, detail="Buổi này đã thêm nhiều tên mới — nhờ host thêm tay giúp nhé.")
                cur.execute("INSERT INTO members (name, is_regular, group_id) VALUES (?, 0, ?)", (name, group_id))
                member = {"id": cur.lastrowid, "name": name}
                new_name = True
        cur.execute("SELECT 1 FROM session_checkins WHERE session_id = ? AND member_id = ?", (session["id"], member["id"]))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail=f"{member['name']} đã điểm danh rồi (máy khác). Không phải bạn thì báo host nhé.")
        cur.execute(
            "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name) VALUES (?, ?, ?, ?, ?)",
            (session["id"], member["id"], device, _now().strftime("%Y-%m-%d %H:%M:%S"), 1 if new_name else 0),
        )
        _join_session(cur, session, int(member["id"]))
        _load_session_full(cur, int(session["id"]), group_id, actor=f"{member['name']} (điểm danh QR)")
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session["id"],),
        )
        record_monetization_event(cur, "checkin", "new_name" if new_name else "scan", group_id=group_id)
        return {**_public_view(cur, session, x_device_key), "already": False}
