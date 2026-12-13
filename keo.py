"""Tìm kèo cho người lạ (Đợt 5.5). Pure functions.

A host lists a sign-up sheet; people outside the group see it in Khám phá → Tìm kèo
and ask to join, and the host approves. Each listing carries the host's record:
how many of the group's recent sign-up sheets really became an evening of play.
"""

import unicodedata
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Set

RECORD_DAYS = 180  # sheets older than this do not count for or against the host
LIST_AHEAD_DAYS = 14  # how far ahead a listing shows
REPORT_HIDE = 3  # listings reported from this many networks in 30 days are hidden


def fold(text: str) -> str:
    """Lowercase, no accents, đ → d: "Sân Tao Đàn" → "san tao dan"."""
    text = unicodedata.normalize("NFD", str(text or "").lower().replace("đ", "d"))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Mn").split())


def matches(query: str, *fields: str) -> bool:
    words = fold(query).split()
    if not words:
        return True
    hay = fold(" ".join(f for f in fields if f))
    return all(w in hay for w in words)


def host_record(sheets: Iterable[Dict[str, Any]], session_days: Set[str], today: date) -> Dict[str, int]:
    """How many of the group's past sheets (last RECORD_DAYS) became an evening of play.

    sheets: {"day": "YYYY-MM-DD", "session_id": int | None}. A sheet counts as kept when
    it was turned into a session, or the group played a session that same day."""
    start = (today - timedelta(days=RECORD_DAYS)).isoformat()
    past = [s for s in sheets if start <= str(s["day"]) < today.isoformat()]
    kept = sum(1 for s in past if s.get("session_id") or str(s["day"]) in session_days)
    return {"kept": kept, "total": len(past)}


def record_text(record: Dict[str, int]) -> str:
    total, kept = int(record.get("total") or 0), int(record.get("kept") or 0)
    if not total:
        return "Nhóm mới đăng lịch trên SmashPay"
    return f"Đúng hẹn {kept}/{total} buổi gần đây"


def seats_left(slots: int, going: int) -> Optional[int]:
    """None = no limit."""
    return None if int(slots or 0) <= 0 else max(0, int(slots) - int(going))
