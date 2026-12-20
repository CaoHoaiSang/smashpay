"""Tiềm năng (20/12/2026, chủ web duyệt mẫu TN1–TN5 bản 2). Numbers in potential.py.

GET  /api/admin/potential?mine=0|1          site owner: the Tiềm năng page (mine=1 = "Bỏ nhóm bạn mời":
                                            groups the owner invited are left out of every number
                                            except "Nhóm mới đến từ đâu"). Only counts, never a group
                                            name, person, code or token.
PUT  /api/admin/groups/{id}/invited {on}    the owner's switch "Nhóm bạn mời" in a group's detail.

GET  /api/group/survey                      {ask}: whether this phone (Trưởng nhóm only) should see
                                            the Sean Ellis question now — the group has used the app
                                            for 2 weeks and played in the last 2 weeks, has not
                                            answered, and is not snoozed. The phone shows it only
                                            after a session whose money is all collected.
POST /api/group/survey {answer, benefit}    once per group (409 after). "na" = no longer use.
POST /api/group/survey/later                × "Để sau": ask again in 7 days, at most 3 times in all.

The site owner's invite link (/?moi=<code>, code kept in app_settings) marks groups made from it as
"Bạn mời"; links of other groups (?ref=) and public pages of other groups (pay page, sign-up sheet,
tournament…) are remembered on the phone and sent once when the group is made (groups.came_from).
"""

import secrets
from datetime import date, timedelta
from typing import Dict, Iterable, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import potential as pt
from api.deps import require_access, require_admin, require_admin_write, require_leader
from database import db_cursor
from login_providers import public_url
from monetization import today_vn

router = APIRouter()

INVITE_KEY = "owner_invite_code"
SNOOZE_DAYS = 7
MAX_ASKS = 3  # the first time + 2 more after "Để sau"
USED_DAYS = 14  # Sean Ellis: people who used the product for at least 2 weeks …
RECENT_DAYS = 14  # … and used it in the last 2 weeks

# A real session: not a template, at least 2 people, some money written (the mockup's definition).
REAL_SESSIONS = """SELECT s.id AS id, s.group_id AS g, substr(s.played_at, 1, 10) AS d FROM sessions s
    WHERE s.group_id IS NOT NULL AND COALESCE(s.is_template, 0) = 0 AND substr(s.played_at, 1, 10) <= ?
      AND (SELECT COUNT(*) FROM session_participants sp WHERE sp.session_id = s.id) >= 2
      AND EXISTS (SELECT 1 FROM expenses e WHERE e.session_id = s.id AND e.total_amount > 0)"""


def _day(text: str) -> Optional[date]:
    try:
        return date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None


def real_days(cur, today: date, group_id: Optional[int] = None) -> Dict[int, List[date]]:
    sql, args = REAL_SESSIONS, [today.isoformat()]
    if group_id is not None:
        sql += " AND s.group_id = ?"
        args.append(group_id)
    cur.execute(sql, args)
    out: Dict[int, set] = {}
    for r in cur.fetchall():
        d = _day(r["d"])
        if d:
            out.setdefault(r["g"], set()).add(d)
    return {g: sorted(days) for g, days in out.items()}


def invite_code(cur, create: bool = False) -> str:
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (INVITE_KEY,))
    row = cur.fetchone()
    if row and row["value"]:
        return row["value"]
    if not create:
        return ""
    code = secrets.token_hex(4)
    cur.execute(
        "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', 'localtime')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (INVITE_KEY, code),
    )
    return code


def creation_source(cur, referred: bool, came: Optional[str], invite: Optional[str]) -> tuple:
    """(came_from, owner_invited) for a group being made. An invite code that does not match the
    owner's current one counts as nothing (the link might be old or typed)."""
    code = invite_code(cur)
    owner = bool(came == "owner" and code and secrets.compare_digest(str(invite or ""), code))
    if referred:
        return "ref", int(owner)
    if owner:
        return "owner", 1
    if came == "page":
        return "page", 0
    return "", 0


def _engagement(cur, today: date, keep: Iterable[int]) -> dict:
    """Real sessions of the last 30 days where someone tapped on their own phone: "Mình đã
    chuyển" or a QR check-in (data the app already keeps; nothing new is tracked for this)."""
    keep = set(keep)
    since = today - timedelta(days=pt.NEW_DAYS - 1)
    cur.execute(
        REAL_SESSIONS + """ AND substr(s.played_at, 1, 10) >= ?""",
        (today.isoformat(), since.isoformat()),
    )
    ids = [(r["id"], r["g"]) for r in cur.fetchall() if r["g"] in keep]
    acted = 0
    for sid, _ in ids:
        cur.execute(
            "SELECT EXISTS (SELECT 1 FROM settlement_claims WHERE session_id = ?) "
            "OR EXISTS (SELECT 1 FROM session_checkins WHERE session_id = ?) AS x",
            (sid, sid),
        )
        acted += int(cur.fetchone()["x"] or 0)
    return {"acted": acted, "total": len(ids), "pct": round(acted * 100 / len(ids)) if ids else None}


@router.get("/api/admin/potential")
def admin_potential(mine: int = 0, _key: str = Depends(require_admin)):
    today = today_vn()
    with db_cursor() as cur:
        cur.execute("SELECT id, created_at, came_from, owner_invited, referred_by FROM groups")
        groups = cur.fetchall()
        all_sources = {g["id"]: pt.source_of(g["owner_invited"], g["came_from"], g["referred_by"]) for g in groups}
        all_created = {g["id"]: _day(g["created_at"]) or today for g in groups}
        keep = {g for g, s in all_sources.items() if not (mine and s == "owner")}
        days = {g: d for g, d in real_days(cur, today).items() if g in keep}
        cur.execute("SELECT group_id, answer, benefit FROM group_surveys WHERE answer != ''")
        answers = [(r["answer"], r["benefit"]) for r in cur.fetchall() if r["group_id"] in keep]
        engagement = _engagement(cur, today, keep)
        code = invite_code(cur, create=True)
    report = pt.report(
        days,
        {g: c for g, c in all_created.items() if g in keep},
        {g: s for g, s in all_sources.items() if g in keep},
        answers,
        today,
        all_created=all_created,
        all_sources=all_sources,
    )
    report["engagement"] = engagement
    report["invite_url"] = f"{public_url()}/?moi={code}"
    report["exclude_invited"] = bool(mine)
    report["invited_groups"] = sum(1 for s in all_sources.values() if s == "owner")
    return report


class InvitedIn(BaseModel):
    on: bool


@router.put("/api/admin/groups/{group_id}/invited")
def admin_group_invited(group_id: int, payload: InvitedIn, _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET owner_invited = ? WHERE id = ?", (int(payload.on), group_id))
        if not cur.rowcount:
            raise HTTPException(404, "Không tìm thấy nhóm.")
        cur.execute("SELECT came_from, owner_invited, referred_by FROM groups WHERE id = ?", (group_id,))
        g = cur.fetchone()
    return {"owner_invited": bool(g["owner_invited"]), "source": pt.source_of(g["owner_invited"], g["came_from"], g["referred_by"])}


# ---------- Câu hỏi cho Trưởng nhóm (Sean Ellis) ----------


def _survey_row(cur, group_id: int):
    cur.execute("SELECT answer, skips, snooze_until FROM group_surveys WHERE group_id = ?", (group_id,))
    return cur.fetchone()


def _used_enough(cur, group_id: int, today: date) -> bool:
    days = real_days(cur, today, group_id).get(group_id) or []
    return bool(days) and days[0] <= today - timedelta(days=USED_DAYS) and days[-1] >= today - timedelta(days=RECENT_DAYS - 1)


def _may_ask(cur, group_id: int, today: date, ignore_snooze: bool = False) -> bool:
    row = _survey_row(cur, group_id)
    if row and row["answer"]:
        return False
    if row and not ignore_snooze:
        if int(row["skips"] or 0) >= MAX_ASKS:
            return False
        if row["snooze_until"] and row["snooze_until"] > today.isoformat():
            return False
    return _used_enough(cur, group_id, today)


@router.get("/api/group/survey")
def group_survey(access: Dict = Depends(require_access)):
    if not access.get("is_leader"):
        return {"ask": False}
    with db_cursor() as cur:
        return {"ask": _may_ask(cur, access["group_id"], today_vn())}


class SurveyIn(BaseModel):
    answer: Literal["very", "somewhat", "not", "na"]
    benefit: Literal["", "split", "ask", "signup", "fund", "stock", "rank", "other"] = ""


@router.post("/api/group/survey")
def group_survey_answer(payload: SurveyIn, access: Dict = Depends(require_leader)):
    gid = access["group_id"]
    today = today_vn()
    with db_cursor() as cur:
        row = _survey_row(cur, gid)
        if row and row["answer"]:
            raise HTTPException(409, "Nhóm đã trả lời câu này rồi. Cảm ơn bạn!")
        if not _may_ask(cur, gid, today, ignore_snooze=True):
            raise HTTPException(409, "Chưa tới lúc hỏi câu này.")
        benefit = "" if payload.answer == "na" else payload.benefit
        cur.execute(
            """INSERT INTO group_surveys (group_id, answer, benefit, answered_at) VALUES (?, ?, ?, datetime('now', 'localtime'))
               ON CONFLICT(group_id) DO UPDATE SET answer = excluded.answer, benefit = excluded.benefit,
                   answered_at = excluded.answered_at""",
            (gid, payload.answer, benefit),
        )
    return {"ok": True}


@router.post("/api/group/survey/later")
def group_survey_later(access: Dict = Depends(require_leader)):
    gid = access["group_id"]
    until = (today_vn() + timedelta(days=SNOOZE_DAYS)).isoformat()
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO group_surveys (group_id, skips, snooze_until) VALUES (?, 1, ?)
               ON CONFLICT(group_id) DO UPDATE SET skips = skips + 1, snooze_until = excluded.snooze_until""",
            (gid, until),
        )
    return {"ok": True, "until": until}
