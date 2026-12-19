"""Tủ đồ của tôi + Tính năng đang dùng (19/12/2026).

GET /api/me/play?member_id=&since=YYYY-MM-DD   every phone of the group: how many sessions that
    name played since a day (and hours, from sessions that have both times). Tủ đồ lives on the
    phone (localStorage); it asks each saved group how often "Bạn là ai" played since the
    strings were done, so a reminder comes after N sessions, not after N calendar days. Only
    what the group's own session list already shows (who came to which session).

GET /api/admin/feature-usage                   site owner: for each feature, how many groups used
    it in the last 30 days and the 30 before, and the features nobody used for 60 days — the
    owner decides what to hide or remove (nothing is removed automatically).
"""

import sqlite3
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query

from api.deps import require_access, require_admin
from database import db_cursor
from monetization import today_vn

router = APIRouter()

MAX_DAYS = 800


def _minutes(start: str, end: str) -> int:
    try:
        sh, sm = (int(x) for x in str(start).split(":"))
        eh, em = (int(x) for x in str(end).split(":"))
    except ValueError:
        return 0
    span = (eh * 60 + em) - (sh * 60 + sm)
    if span <= 0:
        span += 24 * 60  # past midnight
    return span if span <= 8 * 60 else 0


@router.get("/api/me/play")
def my_play(
    member_id: int = Query(..., ge=1),
    since: str = Query(..., min_length=10, max_length=10),
    access: Dict[str, Any] = Depends(require_access),
):
    try:
        start = date.fromisoformat(since)
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày phải có dạng YYYY-MM-DD.")
    today = today_vn()
    if start > today or (today - start).days > MAX_DAYS:
        raise HTTPException(status_code=400, detail="Ngày không hợp lệ.")
    with db_cursor() as cur:
        cur.execute("SELECT 1 FROM members WHERE id = ? AND group_id = ?", (member_id, access["group_id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không có tên này trong nhóm.")
        cur.execute(
            """
            SELECT substr(s.played_at, 1, 10) AS day, COALESCE(s.start_time, '') AS st, COALESCE(s.end_time, '') AS et
            FROM sessions s JOIN session_participants p ON p.session_id = s.id
            WHERE s.group_id = ? AND p.member_id = ? AND COALESCE(s.is_template, 0) = 0
              AND substr(s.played_at, 1, 10) >= ? AND substr(s.played_at, 1, 10) <= ?
            ORDER BY s.played_at
            """,
            (access["group_id"], member_id, start.isoformat(), today.isoformat()),
        )
        rows = cur.fetchall()
    minutes = sum(_minutes(r["st"], r["et"]) for r in rows if r["st"] and r["et"])
    return {
        "sessions": len(rows),
        "hours": round(minutes / 60, 1),
        "timed": sum(1 for r in rows if r["st"] and r["et"]),
        "last": rows[-1]["day"] if rows else None,
    }


# ---------- Tính năng đang dùng ----------

# (key, label, SQL giving distinct group ids active between ? and ? (YYYY-MM-DD, inclusive))
FEATURES: List[Tuple[str, str, str]] = [
    ("sessions", "Chia tiền buổi chơi",
     "SELECT DISTINCT s.group_id FROM sessions s JOIN expenses e ON e.session_id = s.id WHERE COALESCE(s.is_template, 0) = 0 AND substr(s.played_at, 1, 10) BETWEEN ? AND ?"),
    ("checkin", "Điểm danh QR",
     "SELECT DISTINCT s.group_id FROM session_checkins c JOIN sessions s ON s.id = c.session_id WHERE substr(c.checked_at, 1, 10) BETWEEN ? AND ?"),
    ("matches", "Xếp hạng & lưu trận",
     "SELECT DISTINCT group_id FROM matches WHERE substr(played_at, 1, 10) BETWEEN ? AND ?"),
    ("stock", "Kho cầu",
     "SELECT DISTINCT group_id FROM shuttle_batches WHERE substr(COALESCE(created_at, bought_on), 1, 10) BETWEEN ? AND ? "
     "UNION SELECT DISTINCT s.group_id FROM shuttle_usage u JOIN sessions s ON s.id = u.session_id WHERE substr(s.played_at, 1, 10) BETWEEN ? AND ?"),
    ("fund", "Quỹ nhóm",
     "SELECT DISTINCT group_id FROM fund_entries WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
    ("signups", "Lịch ghi tên",
     "SELECT DISTINCT group_id FROM signups WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
    ("tournaments", "Giải mini",
     "SELECT DISTINCT group_id FROM tournaments WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
    ("open_tours", "Giải đấu mở có lệ phí",
     "SELECT DISTINCT group_id FROM open_tours WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
    ("passes", "Thẻ 10 buổi",
     "SELECT DISTINCT group_id FROM session_passes WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
    ("pairing", "Chia cặp trên sân",
     "SELECT DISTINCT group_id FROM pairing_boards WHERE day BETWEEN ? AND ?"),
    ("autopay", "Tự đánh dấu khi tiền về (SePay)",
     "SELECT DISTINCT group_id FROM bank_events WHERE substr(received_at, 1, 10) BETWEEN ? AND ?"),
    ("stories", "Tin của nhóm",
     "SELECT DISTINCT group_id FROM group_stories WHERE substr(created_at, 1, 10) BETWEEN ? AND ?"),
]

# Used without a group (or the group is not recorded): counted as times opened.
EVENTS: List[Tuple[str, str, str]] = [
    ("advisor", "Tư vấn", "advisor_open"),
    ("voice", "Nhập điểm bằng giọng nói", "voice"),
]


def _groups(cur, sql: str, start: date, end: date) -> Optional[set]:
    args = (start.isoformat(), end.isoformat()) * sql.count("BETWEEN")
    try:
        cur.execute(sql, args)
    except sqlite3.OperationalError:
        return None  # a table that is made on first use and does not exist yet
    return {int(r[0]) for r in cur.fetchall() if r[0] is not None}


def _events(cur, kind: str, start: date, end: date) -> int:
    cur.execute(
        "SELECT COUNT(*) AS n FROM monetization_events WHERE event_type = ? AND substr(created_at, 1, 10) BETWEEN ? AND ?",
        (kind, start.isoformat(), end.isoformat()),
    )
    return int(cur.fetchone()["n"] or 0)


@router.get("/api/admin/feature-usage")
def feature_usage(_: str = Depends(require_admin)):
    today = today_vn()
    now_from, prev_to, prev_from = today - timedelta(days=29), today - timedelta(days=30), today - timedelta(days=59)
    rows, quiet = [], []
    with db_cursor() as cur:
        active = _groups(cur, FEATURES[0][2], now_from, today) or set()
        for key, label, sql in FEATURES:
            now = _groups(cur, sql, now_from, today)
            if now is None:
                quiet.append({"key": key, "label": label, "unit": "groups", "now": 0, "note": "Chưa nhóm nào dùng"})
                continue
            before = _groups(cur, sql, prev_from, prev_to) or set()
            item = {"key": key, "label": label, "unit": "groups", "now": len(now), "before": len(before)}
            (rows if now or before else quiet).append(item)
        for key, label, kind in EVENTS:
            now, before = _events(cur, kind, now_from, today), _events(cur, kind, prev_from, prev_to)
            item = {"key": key, "label": label, "unit": "opens", "now": now, "before": before}
            (rows if now or before else quiet).append(item)
    rows.sort(key=lambda r: (-r["now"], r["label"]))
    return {"days": 30, "active_groups": len(active), "features": rows, "quiet": quiet, "quiet_days": 60}
