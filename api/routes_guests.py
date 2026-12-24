"""Sổ khách vãng lai and "mời lại" (Đợt 5.1): only the host sees it.

Guests are the group's members marked "vãng lai" (is_regular = 0). The book adds what a
host keeps in their head: how to reach them (Zalo / phone), their level, how often they
came, whether they paid on time and kept their word on the sign-up sheets.

The contact lives in its own table, `guest_book`: the members table is read with
`SELECT m.*` by pages every device of the group sees, and a guest's phone number is for
the host only (never on a public page, never to the other members).
"""

import re
from datetime import timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import require_owner
from api.routes_signups import _has_started, _trust_book, name_key
from api.schemas import LevelCode
from api.routes_levels import crowd_levels
from database import db_cursor
from monetization import record_monetization_event, today_vn

router = APIRouter()

ON_TIME_DAYS = 3  # paid by the end of the second day after the evening
INVITE_AWAY_DAYS = 180  # "mời lại" lists guests seen in the last six months


class GuestIn(BaseModel):
    contact: str = Field(default="", max_length=60)
    level: LevelCode = ""


def zalo_url(contact: str) -> str:
    """https://zalo.me/<phone> when the contact is a Vietnamese phone number, else ""."""
    digits = re.sub(r"[^0-9+]", "", contact or "")
    if digits.startswith("+84"):
        digits = "0" + digits[3:]
    elif digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return f"https://zalo.me/{digits}" if re.fullmatch(r"0[0-9]{9}", digits) else ""


def _open_sheet(cur, group_id: int) -> Optional[Dict[str, Any]]:
    """The nearest open sign-up sheet that still has places, for the invite message."""
    cur.execute(
        """
        SELECT s.id, s.token, s.title, s.starts_at, s.venue, s.slots, s.guest_fee, s.fee_female,
               (SELECT COUNT(*) FROM signup_entries e WHERE e.signup_id = s.id) AS taken
        FROM signups s
        WHERE s.group_id = ? AND s.status = 'open' AND substr(s.starts_at, 1, 10) >= ?
        ORDER BY s.starts_at ASC, s.id ASC
        """,
        (group_id, today_vn().isoformat()),
    )
    for row in cur.fetchall():
        sheet = dict(row)
        if " " in (sheet["starts_at"] or "") and _has_started(sheet):
            continue  # already on court: invite to the next one
        free = None if not sheet["slots"] else max(0, sheet["slots"] - int(sheet["taken"] or 0))
        if free is None or free > 0:
            sheet["free"] = free
            sheet.pop("taken", None)
            return sheet
    return None


@router.get("/api/guests")
def guest_book(access: Dict[str, Any] = Depends(require_owner)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            "SELECT id, name, gender, is_active FROM members WHERE group_id = ? AND is_regular = 0 ORDER BY name COLLATE NOCASE",
            (group_id,),
        )
        guests = [dict(r) for r in cur.fetchall()]
        if not guests:
            return {"guests": [], "sheet": _open_sheet(cur, group_id), "on_time_days": ON_TIME_DAYS}
        ids = [g["id"] for g in guests]
        marks = ",".join("?" * len(ids))
        cur.execute(
            f"""
            SELECT sp.member_id, COUNT(*) AS n, MAX(substr(s.played_at, 1, 10)) AS last
            FROM session_participants sp JOIN sessions s ON s.id = sp.session_id
            WHERE s.group_id = ? AND COALESCE(s.is_template, 0) = 0 AND sp.member_id IN ({marks}) GROUP BY sp.member_id
            """,
            (group_id, *ids),
        )
        visits = {r["member_id"]: dict(r) for r in cur.fetchall()}
        cur.execute(
            f"""
            SELECT st.from_member_id AS member_id, COUNT(*) AS total, SUM(st.is_paid) AS paid,
                   SUM(CASE WHEN st.is_paid = 1 AND st.paid_at IS NOT NULL
                            AND julianday(st.paid_at) < julianday(substr(s.played_at, 1, 10)) + ? THEN 1 ELSE 0 END) AS on_time
            FROM settlements st JOIN sessions s ON s.id = st.session_id
            WHERE s.group_id = ? AND st.from_member_id IN ({marks}) GROUP BY st.from_member_id
            """,
            (ON_TIME_DAYS, group_id, *ids),
        )
        pays = {r["member_id"]: dict(r) for r in cur.fetchall()}
        cur.execute(f"SELECT member_id, contact, level FROM guest_book WHERE group_id = ? AND member_id IN ({marks})", (group_id, *ids))
        book = {r["member_id"]: dict(r) for r in cur.fetchall()}
        cur.execute(
            """
            SELECT e.name_key, e.level FROM signup_entries e JOIN signups s ON s.id = e.signup_id
            WHERE s.group_id = ? AND e.level != '' ORDER BY e.id ASC
            """,
            (group_id,),
        )
        sheet_levels = {r["name_key"]: r["level"] for r in cur.fetchall()}  # the latest wins
        crowd = crowd_levels(cur, group_id, ids)
        keys = {g["id"]: name_key(g["name"]) for g in guests}
        trust = _trust_book(cur, group_id, set(keys.values()))
        sheet = _open_sheet(cur, group_id)
        record_monetization_event(cur, "guest_book", "open", group_id=group_id)

    recent = (today_vn() - timedelta(days=INVITE_AWAY_DAYS)).isoformat()
    out = []
    for g in guests:
        v = visits.get(g["id"], {})
        p = pays.get(g["id"], {})
        b = book.get(g["id"], {})
        t = trust.get(keys[g["id"]], {})
        total, paid = int(p.get("total") or 0), int(p.get("paid") or 0)
        level = b.get("level") or sheet_levels.get(keys[g["id"]], "")
        late = int(t.get("late", 0)) + int(t.get("no_show", 0))
        row = {
            "id": g["id"],
            "name": g["name"],
            "gender": g["gender"] or "",
            "active": bool(g["is_active"]),
            "visits": int(v.get("n") or 0),
            "last_visit": v.get("last") or "",
            "transfers": total,
            "paid": paid,
            "on_time": int(p.get("on_time") or 0),
            "unpaid": total - paid,
            "late_or_absent": late,
            "kept": int(t.get("kept", 0)),
            "promised": int(t.get("promised", 0)),
            "contact": b.get("contact") or "",
            "zalo_url": zalo_url(b.get("contact") or ""),
            "level": level,
            "level_from": "host" if b.get("level") else ("sheet" if level else ""),
            "own_level": level,
            "crowd_votes": 0,
        }
        if g["id"] in crowd:
            # Đợt 8.8: what the people who played with them say wins over what was declared.
            row["level"] = crowd[g["id"]]["level"]
            row["level_from"] = "crowd"
            row["crowd_votes"] = crowd[g["id"]]["votes"]
        # "Mời lại": came at least once in the last six months, nothing left to pay, no late
        # give-up or no-show in the last 30 days (both expire then).
        row["invite"] = bool(row["visits"] and row["last_visit"] >= recent and not row["unpaid"] and not late)
        out.append(row)
    out.sort(
        key=lambda r: (not r["invite"], r["late_or_absent"], r["unpaid"], -int((r["last_visit"] or "0").replace("-", "")), -r["visits"])
    )
    return {"guests": out, "sheet": sheet, "on_time_days": ON_TIME_DAYS}


@router.put("/api/guests/{member_id}")
def save_guest(member_id: int, payload: GuestIn, access: Dict[str, Any] = Depends(require_owner)):
    contact = re.sub(r"\s+", " ", payload.contact or "").strip()
    with db_cursor() as cur:
        cur.execute("SELECT id FROM members WHERE id = ? AND group_id = ?", (member_id, access["group_id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không thấy người này trong nhóm.")
        cur.execute(
            """
            INSERT INTO guest_book (group_id, member_id, contact, level, updated_at)
            VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(member_id) DO UPDATE SET contact = excluded.contact, level = excluded.level,
                updated_at = excluded.updated_at
            """,
            (access["group_id"], member_id, contact, payload.level),
        )
    return {"ok": True, "contact": contact, "zalo_url": zalo_url(contact), "level": payload.level}
