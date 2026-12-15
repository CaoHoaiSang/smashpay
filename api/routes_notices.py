"""Notices by occasion for a group: GET /api/notices (every device of the group).

Which notices apply today is decided here by the Vietnam calendar (notices.py,
holidays.json); how often a phone shows them is decided on the phone (static/app.js,
`noticeAllowed`). The owner can turn every greeting and milestone off for the group
("Lời chúc & kỷ niệm"); system notices about money are never switched off.
"""

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

import milestones
import offers
import notices
from api.routes_shuttles import _batches as shuttle_batches, _recent_usage as shuttle_recent
from shuttle_stock import estimate as shuttle_estimate
from api.referral_gifts import gift_settings, recent_gifts
from api.deps import require_access, require_owner
from api.routes_discover import news_for
from database import db_cursor
from monetization import active_promo, live_partner_offers, pro_is_active, pro_plans, pro_settings, record_monetization_event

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


def _moments(cur, access: Dict[str, Any], today: date, since: Optional[date], me: Optional[int]) -> Dict[str, Any]:
    """Milestones, coming back and the weekly streak (Đợt 4.7) for this group and device."""
    group_id = access["group_id"]
    group = access.get("name") or ""
    role = access["role"]
    cur.execute(
        """
        SELECT s.id, substr(s.played_at, 1, 10) AS played, substr(s.created_at, 1, 10) AS created,
               COALESCE((SELECT SUM(e.total_amount) FROM expenses e WHERE e.session_id = s.id), 0) AS total,
               (SELECT COUNT(*) FROM session_participants sp WHERE sp.session_id = s.id) AS people
        FROM sessions s WHERE s.group_id = ? AND COALESCE(s.is_template, 0) = 0
        """,
        (group_id,),
    )
    sessions = [dict(r) for r in cur.fetchall()]
    week_end = milestones.week_start(today) + timedelta(days=6)
    cur.execute(
        "SELECT substr(starts_at, 1, 10) AS day FROM signups WHERE group_id = ? AND status = 'open' AND substr(starts_at, 1, 10) >= ?",
        (group_id, today.isoformat()),
    )
    upcoming = [r["day"] for r in cur.fetchall()]
    found: List[Optional[Dict[str, Any]]] = [
        milestones.session_milestone(sessions, today, group, role),
        milestones.money_milestone(sessions, today, group),
    ]
    cur.execute("SELECT created_at FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    found.append(milestones.anniversary(row["created_at"] if row else None, today, group, role, len(sessions)))
    streak = milestones.weekly_streak([s["played"] for s in sessions], today)
    found.extend(
        milestones.streak_notices(streak, today, group, role, any(d <= week_end.isoformat() for d in upcoming))
    )
    last_created = max((s["created"] for s in sessions), default=None)
    found.append(milestones.group_comeback(last_created, today, bool(upcoming), role))
    # Khoảnh khắc cầu lông (Đợt 5.7).
    found.append(milestones.record_crowd(sessions, today))
    found.append(milestones.month_recap(sessions, today))
    if role == "owner":
        saturday = today + timedelta(days=5 - today.weekday())
        weekend_planned = any(d in (saturday.isoformat(), (saturday + timedelta(days=1)).isoformat()) for d in upcoming)
        nudged = any(n and str(n.get("id", "")).startswith("chuoi-nhac-") for n in found)
        if not nudged:
            found.append(milestones.weekend_nudge([s["played"] for s in sessions], today, role, weekend_planned))
        batches = shuttle_batches(cur, group_id)
        if batches:
            # Same rule as the Kho cầu card and the pushes: short for one usual evening.
            recent = shuttle_recent(cur, group_id)
            used_recently = bool(recent) and str(recent[0]["played_at"] or "")[:10] >= (today - timedelta(days=30)).isoformat()
            stock = sum(b["remaining"] for b in batches)
            need = shuttle_estimate(stock, [r["count"] for r in recent])["need"]
            found.append(milestones.shuttle_low(stock, True, used_recently, role, today, need))
    if role == "owner":
        # Đợt 5.6 / 5.8: thank the owner when an invited group earned both groups a PRO month.
        for gift in recent_gifts(cur, group_id):
            found.append(milestones.referral_thanks(gift, group_id))

    unpaid: Optional[int] = None
    if me:
        cur.execute("SELECT 1 FROM members WHERE id = ? AND group_id = ?", (me, group_id))
        if cur.fetchone():
            cur.execute(
                """
                SELECT substr(s.created_at, 1, 10) AS created FROM session_participants sp
                JOIN sessions s ON s.id = sp.session_id
                WHERE sp.member_id = ? AND s.group_id = ?
                """,
                (me, group_id),
            )
            found.append(milestones.personal_milestone(me, [r["created"] for r in cur.fetchall()], today))
            cur.execute(
                """
                SELECT COUNT(DISTINCT st.session_id) AS n FROM settlements st
                JOIN sessions s ON s.id = st.session_id
                WHERE s.group_id = ? AND st.from_member_id = ? AND st.is_paid = 0
                """,
                (group_id, me),
            )
            unpaid = int(cur.fetchone()["n"] or 0)
    if since:
        since_iso = since.isoformat()
        count = sum(1 for s in sessions if (s["created"] or "") > since_iso)
        news = [n for n in news_for(today.isoformat()) if n["kind"] == "feature"]
        found.append(milestones.device_comeback(since, today, count, unpaid, news))
    return {"notices": [n for n in found if n], "streak": streak}


def _owner_offers(cur, access: Dict[str, Any], today: date) -> List[Optional[Dict[str, Any]]]:
    """Đợt 5.8, owner only: a PRO promo while one runs, PRO suggestions (25 evenings, 3
    sheets in a row with a no-show), partner offers (free groups only), and a thank-you
    when a new group starts from this group's ?ref= link."""
    group_id = access["group_id"]
    out: List[Optional[Dict[str, Any]]] = []
    pro = pro_settings()
    selling = bool(pro.get("enabled")) and bool(pro_plans(pro))
    cur.execute("SELECT plan, pro_until, pro_trial_until FROM groups WHERE id = ?", (group_id,))
    g = cur.fetchone()
    is_pro = bool(g) and pro_is_active(g["plan"], g["pro_until"])
    on_trial = bool(g) and is_pro and g["pro_trial_until"] and g["pro_trial_until"] == g["pro_until"]
    paid_pro = is_pro and not on_trial
    if selling and not paid_pro:
        out.append(offers.promo_notice(active_promo(pro, today)))
    if selling and not is_pro and pro.get("nudges", True):
        cur.execute(
            "SELECT substr(created_at, 1, 10) AS created FROM sessions WHERE group_id = ? AND COALESCE(is_template, 0) = 0",
            (group_id,),
        )
        out.append(offers.sessions_suggestion([r["created"] for r in cur.fetchall()], today))
        if pro.get("deposit_pro_only", True):
            cur.execute(
                """
                SELECT s.id, s.deposit,
                       EXISTS (SELECT 1 FROM reliability_marks r WHERE r.signup_id = s.id AND r.removed_at IS NULL
                               AND r.kind IN ('late_cancel', 'no_show')) AS flaked
                FROM signups s
                WHERE s.group_id = ? AND substr(s.starts_at, 1, 10) < ?
                ORDER BY s.starts_at DESC, s.id DESC LIMIT ?
                """,
                (group_id, today.isoformat(), offers.NOSHOW_RUN),
            )
            out.append(offers.noshow_suggestion([dict(r) for r in cur.fetchall()]))
    if not is_pro:
        out.extend(offers.partner_notice(o) for o in live_partner_offers(today))
    cur.execute(
        "SELECT id, created_at FROM groups WHERE referred_by = ? AND created_at >= ? ORDER BY id DESC LIMIT 3",
        (group_id, (today - timedelta(days=offers.WELCOME_DAYS)).isoformat()),
    )
    out.extend(offers.referral_welcome([dict(r) for r in cur.fetchall()], today, gift_settings()))
    return out


def _day(value: str) -> Optional[date]:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


@router.get("/api/notices")
def list_notices(
    since: str = Query(default="", max_length=10),
    me: int = Query(default=0, ge=0),
    access: Dict[str, Any] = Depends(require_access),
):
    """`since`: the day this device last opened the app (kept on the phone), `me`: the
    member this device said it is. Both optional; they only add "welcome back" and the
    personal milestone."""
    today = notices.vn_today()
    streak = None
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
            since_day = _day(since)
            moments = _moments(cur, access, today, since_day if since_day and since_day < today else None, me or None)
            found.extend(moments["notices"])
            streak = moments["streak"]
            if access["role"] == "owner":
                found.extend(_owner_offers(cur, access, today))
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
        # "🔥 N tuần liền" on Buổi chơi and Thành tích (hidden with the switch and in the holdout).
        "streak": streak if streak and streak["weeks"] >= milestones.STREAK_MIN else None,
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
