"""Thi đua giữa các nhóm (Đợt 9) — behind features.open_discovery, like Tìm kèo.

GET /api/league is public: only groups whose host joined, with the group name and totals,
never a person's name or an internal id. GET /api/league/mine shows a group its own month
and where it would stand, joined or not. PUT /api/league/join is the host's switch.

Scores are rebuilt from the sessions every time (like Elo). Only the shuttles a finished
month's top groups won are stored (league_awards); they join the group's Tích cầu once the
site owner approved them (GET /api/admin/league-awards, POST …/{month}/approve,
POST …/{month}/{group_id}/drop). What counts is in league.py and evidence.py.
"""

import hashlib
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

import evidence as ev
import league
import shuttle_points as sp
from api import evidence_data as evd
from api.deps import require_access, require_admin, require_admin_write, require_owner
from api.schemas import LeagueJoinIn
from database import db_cursor
from monetization import VN_TZ, feature_on, record_monetization_event, today_vn

router = APIRouter()

MAX_SESSIONS = 400
BOARD_ROWS = 50
CACHE_SECONDS = 60
_cache: Dict[str, Any] = {}


def _gate() -> None:
    if not feature_on("open_discovery"):
        raise HTTPException(status_code=403, detail="Thi đua giữa các nhóm chưa mở.")


def _month(text: Optional[str], today: date) -> str:
    try:
        return league.parse_month(text, today)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _key(group_id: int) -> str:
    return hashlib.sha256(f"league:{group_id}".encode("utf-8")).hexdigest()[:10]


def _day(text: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None


def _paid_day(text: Any) -> Optional[date]:
    """paid_at is written both as Vietnam local time and as UTC with a Z: read both as a Vietnam date."""
    raw = str(text or "").strip()
    if not raw:
        return None
    try:
        moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return _day(raw)
    if moment.tzinfo is not None:
        moment = moment.astimezone(VN_TZ)
    return moment.date()


def group_month(cur, group_id: int, month: str, today: date) -> Dict[str, Any]:
    first, last = league.month_bounds(month)
    cur.execute(
        """
        SELECT s.id, s.played_at,
               (SELECT COALESCE(SUM(e.total_amount), 0) FROM expenses e WHERE e.session_id = s.id) AS spent
        FROM sessions s
        WHERE s.group_id = ? AND s.is_template = 0 AND substr(s.played_at, 1, 10) BETWEEN ? AND ?
        ORDER BY s.id LIMIT ?
        """,
        (group_id, first.isoformat(), last.isoformat(), MAX_SESSIONS),
    )
    sessions = []
    for r in cur.fetchall():
        day = _day(r["played_at"])
        if day:
            sessions.append({"id": int(r["id"]), "day": day, "spent": int(r["spent"] or 0), "players": [], "devices": 0})
    by_id = {s["id"]: s for s in sessions}
    transfers: List[Dict[str, Any]] = []
    if by_id:
        # Who came = whose own QR check-in counts; how many phones checked in.
        devices = evd.session_devices(cur, by_id)
        for sid, members in evd.session_members(cur, by_id).items():
            by_id[sid]["players"] = sorted(members)
        for sid, phones in devices.items():
            by_id[sid]["devices"] = len(phones)
        proven = evd.proven_transfers(cur, by_id)
        marks = ",".join("?" for _ in by_id)
        cur.execute(
            f"SELECT session_id, from_member_id, to_member_id, is_paid, paid_at FROM settlements WHERE amount > 0 AND session_id IN ({marks})",
            tuple(by_id),
        )
        for r in cur.fetchall():
            paid = _paid_day(r["paid_at"]) if int(r["is_paid"] or 0) else None
            if int(r["is_paid"] or 0):
                key = (int(r["session_id"]), int(r["from_member_id"]), int(r["to_member_id"]))
                if key not in proven:
                    continue  # ticked by the host only: no proof either way, left out
                if paid is None:
                    paid = today  # marked paid with no time: count it from now on, never as early
            transfers.append({"session_id": int(r["session_id"]), "paid_day": paid})
    cur.execute(
        "SELECT id, created_at FROM members WHERE group_id = ? AND is_regular = 1 AND is_active = 1",
        (group_id,),
    )
    regulars = []
    for r in cur.fetchall():
        joined = _day(r["created_at"]) or first
        if joined <= last:
            regulars.append({"id": int(r["id"]), "joined": joined})
    end = min(today, last)
    cur.execute("SELECT created_at FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    born = _day(row["created_at"]) if row else None
    facts = {
        "age_days": (end - born).days if born else 0,
        "devices": len(evd.group_devices(cur, [group_id], end - timedelta(days=ev.LOOKBACK_DAYS)).get(group_id, ())),
    }
    return league.group_month(sessions, regulars, transfers, today, facts=facts, min_devices=ev.MIN_CHECKINS)


def board(cur, month: str, today: date, joined_by: Optional[date] = None) -> List[Dict[str, Any]]:
    """The ranked groups that joined (and, for closing a month, joined before it ended)."""
    cache_key = f"{month}|{joined_by}|{today}"
    hit = _cache.get(cache_key)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    cur.execute("SELECT id, name, league_on_at FROM groups WHERE league_on = 1 ORDER BY id")
    entries = []
    for g in cur.fetchall():
        if joined_by and (_day(g["league_on_at"]) or today) > joined_by:
            continue
        stats = group_month(cur, int(g["id"]), month, today)
        entries.append({**stats, "group_id": int(g["id"]), "name": league.clean_name(g["name"])})
    ranked = league.rank(entries)
    if ranked:
        _, last = league.month_bounds(month)
        end = min(today, last)
        phones = evd.group_devices(cur, [e["group_id"] for e in ranked], end - timedelta(days=ev.LOOKBACK_DAYS))
        roots = ev.clusters(phones)
        ranked = [{**e, "cluster": roots.get(e["group_id"], e["group_id"])} for e in ranked]
    _cache[cache_key] = (time.monotonic(), ranked)
    return ranked


def clear_cache() -> None:
    _cache.clear()


def _setting(cur, key: str) -> str:
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
    row = cur.fetchone()
    return row["value"] if row else ""


def close_months(cur, today: Optional[date] = None) -> None:
    """Give out the last finished month's shuttles once (on day 4 of the next month).

    Only that one month is judged: a backlog of older months (the switch was off, the app was
    new) is skipped, never awarded late. Awards start with Tích cầu (SMASHPAY_POINTS_FROM).
    """
    today = today or today_vn()
    target = league.previous_month(today.strftime("%Y-%m"))
    if today < league.closes_on(target):
        target = league.previous_month(target)
    if _setting(cur, "league_closed") >= target:
        return
    if feature_on("open_discovery") and target >= sp.count_from().strftime("%Y-%m"):
        _, last = league.month_bounds(target)
        ranked = board(cur, target, today, joined_by=last)
        names = {e["group_id"]: e for e in ranked}
        now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
        for a in league.awards(ranked, {e["group_id"]: e.get("cluster", e["group_id"]) for e in ranked}):
            e = names[a["group_id"]]
            cur.execute(
                """
                INSERT OR IGNORE INTO league_awards (month, group_id, rank, points, score, name, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (target, a["group_id"], a["rank"], a["points"], e["score"], e["name"], now),
            )
            record_monetization_event(cur, "league_award", f"rank_{a['rank']}", group_id=a["group_id"])
    cur.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES ('league_closed', ?, datetime('now', 'localtime'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (target,),
    )


def league_points(cur, group_id: int) -> int:
    """Shuttles the group won in the board (for Tích cầu)."""
    cur.execute("SELECT COALESCE(SUM(points), 0) AS n FROM league_awards WHERE group_id = ? AND approved_at IS NOT NULL", (group_id,))
    return int(cur.fetchone()["n"] or 0)


def _pct(part: int, whole: int) -> Optional[int]:
    return round(100 * part / whole) if whole else None


def _public_row(e: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "key": _key(e["group_id"]),
        "rank": e["rank"],
        "name": e["name"],
        "score": e["score"],
        "sessions": e["sessions"],
        "regulars": e["regulars"],
        "keen_pct": _pct(e["keen"], e["regulars"]),
        "on_time_pct": _pct(e["on_time"], e["due"]),
    }


def _rules() -> Dict[str, Any]:
    return {
        "weights": league.WEIGHTS,
        "session_cap": league.SESSION_CAP,
        "week_cap": league.WEEK_CAP,
        "min_players": league.MIN_PLAYERS,
        "min_sessions": league.MIN_SESSIONS,
        "min_regulars": league.MIN_REGULARS,
        "min_transfers": league.MIN_TRANSFERS,
        "on_time_days": league.ON_TIME_DAYS,
        "awards": {str(k): v for k, v in league.AWARDS.items()},
        "min_board": league.MIN_BOARD_FOR_AWARDS,
        "min_checkins": ev.MIN_CHECKINS,
        "min_age_days": ev.LEAGUE_MIN_AGE_DAYS,
        "min_devices": ev.LEAGUE_MIN_DEVICES,
        "awards_from": sp.count_from().strftime("%Y-%m"),
    }


def _winners(cur, month: str) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT rank, points, name, group_id FROM league_awards WHERE month = ? AND approved_at IS NOT NULL ORDER BY rank, name",
        (month,),
    )
    return [{"rank": int(r["rank"]), "points": int(r["points"]), "name": r["name"], "key": _key(int(r["group_id"]))} for r in cur.fetchall()]


@router.get("/api/league")
def league_board(month: Optional[str] = Query(default=None)):
    _gate()
    today = today_vn()
    month = _month(month, today)
    with db_cursor() as cur:
        close_months(cur, today)
        ranked = board(cur, month, today)
        last_month = league.previous_month(today.strftime("%Y-%m"))
        return {
            "month": month,
            "this_month": month == today.strftime("%Y-%m"),
            "final": today >= league.closes_on(month),
            "closes_on": league.closes_on(month).isoformat(),
            "groups": len(ranked),
            "rows": [_public_row(e) for e in ranked[:BOARD_ROWS]],
            "awards_ready": len({e.get("cluster", e["group_id"]) for e in ranked}) >= league.MIN_BOARD_FOR_AWARDS,
            "winners": _winners(cur, month),
            "last_month": last_month,
            "last_winners": _winners(cur, last_month) if month != last_month else [],
            "rules": _rules(),
        }


@router.get("/api/league/mine")
def league_mine(month: Optional[str] = Query(default=None), access: Dict[str, Any] = Depends(require_access)):
    _gate()
    today = today_vn()
    month = _month(month, today)
    gid = access["group_id"]
    with db_cursor() as cur:
        close_months(cur, today)
        cur.execute("SELECT name, league_on, league_on_at FROM groups WHERE id = ?", (gid,))
        g = cur.fetchone()
        mine = group_month(cur, gid, month, today)
        ranked = board(cur, month, today)
        joined = bool(g and int(g["league_on"] or 0))
        on_board = next((e for e in ranked if e["group_id"] == gid), None)
        others = [e for e in ranked if e["group_id"] != gid]
        cur.execute(
            "SELECT month, rank, points, approved_at FROM league_awards WHERE group_id = ? ORDER BY month DESC LIMIT 6",
            (gid,),
        )
        history = [
            {"month": r["month"], "rank": int(r["rank"]), "points": int(r["points"]), "approved": r["approved_at"] is not None}
            for r in cur.fetchall()
        ]
        return {
            "month": month,
            "name": league.clean_name(g["name"]) if g else "",
            "key": _key(gid),
            "joined": joined,
            "joined_at": g["league_on_at"] if g and joined else None,
            "can_join": access.get("role") == "owner",
            "stats": {
                **mine,
                "keen_pct": _pct(mine["keen"], mine["regulars"]),
                "on_time_pct": _pct(mine["on_time"], mine["due"]),
            },
            "rank": on_board["rank"] if on_board else None,
            "would_rank": None if on_board else league.place_among(others, mine),
            "board_size": len(ranked) + (0 if on_board or not mine["ranked"] else 1),
            "awards": history,
            "points_total": sum(h["points"] for h in history if h["approved"]),
            "rules": _rules(),
        }


@router.put("/api/league/join")
def league_join(payload: LeagueJoinIn, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    gid = access["group_id"]
    with db_cursor() as cur:
        if payload.on:
            cur.execute(
                "UPDATE groups SET league_on = 1, league_on_at = COALESCE(league_on_at, ?) WHERE id = ? AND league_on = 0",
                (datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S"), gid),
            )
        else:
            cur.execute("UPDATE groups SET league_on = 0, league_on_at = NULL WHERE id = ?", (gid,))
        changed = cur.rowcount
        if changed:
            record_monetization_event(cur, "league_join", "on" if payload.on else "off", group_id=gid)
    clear_cache()
    return {"joined": bool(payload.on)}


# ---------- Site owner: approve a month's awards before they reach Tích cầu ----------


@router.get("/api/admin/league-awards")
def admin_league_awards(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        close_months(cur)
        cur.execute(
            """
            SELECT month, group_id, rank, points, score, name, created_at, approved_at FROM league_awards
            WHERE approved_at IS NULL OR approved_at >= datetime('now', 'localtime', '-60 days')
            ORDER BY month DESC, rank, group_id LIMIT 60
            """
        )
        rows = [dict(r) for r in cur.fetchall()]
        months: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            m = months.setdefault(r["month"], {"month": r["month"], "pending": False, "awards": []})
            m["pending"] = m["pending"] or r["approved_at"] is None
            m["awards"].append({k: r[k] for k in ("group_id", "rank", "points", "score", "name", "approved_at")})
        today = today_vn()
        for m in months.values():
            if m["pending"]:
                # How many separate clusters stood on that month's board (the 5-cluster threshold).
                _, last = league.month_bounds(m["month"])
                ranked = board(cur, m["month"], today, joined_by=last)
                m["clusters"] = len({e.get("cluster", e["group_id"]) for e in ranked})
    return {"months": list(months.values())}


@router.post("/api/admin/league-awards/{month}/approve")
def admin_approve_league(month: str, _: str = Depends(require_admin_write)):
    now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    with db_cursor() as cur:
        cur.execute("UPDATE league_awards SET approved_at = ? WHERE month = ? AND approved_at IS NULL", (now, month))
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Tháng này không có thưởng chờ duyệt.")
        record_monetization_event(cur, "league_award", "approve")
    clear_cache()
    return {"ok": True}


@router.post("/api/admin/league-awards/{month}/{group_id}/drop")
def admin_drop_league(month: str, group_id: int, _: str = Depends(require_admin_write)):
    """Leave one place out (the place is not handed down). Only before approval."""
    with db_cursor() as cur:
        cur.execute("DELETE FROM league_awards WHERE month = ? AND group_id = ? AND approved_at IS NULL", (month, group_id))
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không có thưởng chờ duyệt này.")
        record_monetization_event(cur, "league_award", "drop", group_id=group_id)
    clear_cache()
    return {"ok": True}
