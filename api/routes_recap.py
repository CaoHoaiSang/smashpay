"""Group recap for a month or a year ("Nhìn lại"): GET /api/group/recap?period=YYYY-MM|YYYY.

Every device of the group can open it. The numbers come from the same places as the
rest of the app (session totals from the calculator, Elo replayed from all matches), so
the recap always agrees with the History tab and the ranking. Logic lives in recap.py.
"""

import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query

import recap
from api.deps import require_access
from api.ledger import _load_session_full
from api.routes_matches import _load_matches, _member_names
from api.routes_tournaments import _view as _tournament_view
from database import db_cursor
from monetization import today_vn
from rating import compute_ratings, rated_only

router = APIRouter()

MAX_SESSIONS = 400  # a very busy year is ~300 evenings
MAX_MONTHS = 24


def _session_input(full: Dict[str, Any]) -> Dict[str, Any]:
    present = {int(p["id"]) for p in full["participants"]}
    summary = full["summary"]
    return {
        "id": int(full["session"]["id"]),
        "date": full["session"]["played_at"],
        "start_time": full["session"].get("start_time") or "",
        "end_time": full["session"].get("end_time") or "",
        "total": int(summary.get("total_spent") or 0),
        "categories": summary.get("category_totals") or {},
        "members": [
            {
                "member_id": int(ms["member_id"]),
                "name": ms.get("name", ""),
                "consumed": int(ms.get("consumed") or 0),
                "paid": int(ms.get("paid") or 0),
                "present": int(ms["member_id"]) in present,
            }
            for ms in summary.get("member_summaries") or []
        ],
    }


def _available(cur, group_id: int, today) -> Dict[str, List[Dict[str, str]]]:
    """Months and years that have evenings or matches (newest first), plus the current ones."""
    cur.execute(
        """
        SELECT substr(played_at, 1, 7) AS ym FROM sessions WHERE group_id = ?
        UNION
        SELECT substr(played_at, 1, 7) AS ym FROM matches WHERE group_id = ?
        """,
        (group_id, group_id),
    )
    months = {str(r["ym"]) for r in cur.fetchall() if recap.MONTH_RE.match(str(r["ym"] or ""))}
    months = {m for m in months if m <= today.strftime("%Y-%m")}
    months.add(today.strftime("%Y-%m"))
    ordered = sorted(months, reverse=True)[:MAX_MONTHS]
    years = sorted({m[:4] for m in months}, reverse=True)
    return {
        "months": [{"key": m, "label": f"Tháng {int(m[5:])}/{m[:4]}"} for m in ordered],
        "years": [{"key": y, "label": f"Năm {y}"} for y in years],
    }


def _named(row, names: Dict[int, Dict[str, Any]]):
    if not row:
        return None
    return {**row, "name": names.get(int(row["member_id"]), {}).get("name", "")}


def _side_names(ids, names: Dict[int, Dict[str, Any]]) -> str:
    return " & ".join(names.get(int(i), {}).get("name", "?") for i in ids)


def _own_payments(cur, group_id: int, start: str, end: str) -> List[Dict[str, Any]]:
    """Transfers each person marked as paid in the period, minus those the group fund covered."""
    cur.execute(
        """
        SELECT st.id, st.from_member_id, st.paid_at, s.played_at, s.fund_marked_ids
        FROM settlements st
        JOIN sessions s ON s.id = st.session_id
        WHERE s.group_id = ? AND s.is_template = 0 AND st.is_paid = 1 AND st.paid_at IS NOT NULL
          AND substr(s.played_at, 1, 10) BETWEEN ? AND ?
        LIMIT 20000
        """,
        (group_id, start, end),
    )
    rows = []
    for r in cur.fetchall():
        try:
            by_fund = {int(i) for i in json.loads(r["fund_marked_ids"] or "[]")}
        except (TypeError, ValueError):
            by_fund = set()
        if int(r["id"]) in by_fund:
            continue
        rows.append({"member_id": int(r["from_member_id"]), "played_at": r["played_at"], "paid_at": r["paid_at"]})
    return rows


@router.get("/api/group/recap")
def group_recap(
    period: str = Query(default="", max_length=7),
    access: Dict[str, Any] = Depends(require_access),
):
    today = today_vn()
    try:
        span = recap.parse_period(period, today)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    group_id = access["group_id"]
    with db_cursor() as cur:
        names = _member_names(cur, group_id)
        cur.execute(
            """
            SELECT id FROM sessions
            WHERE group_id = ? AND substr(played_at, 1, 10) BETWEEN ? AND ?
            ORDER BY played_at ASC, id ASC
            LIMIT ?
            """,
            (group_id, span["start"], span["end"], MAX_SESSIONS),
        )
        session_ids = [int(r["id"]) for r in cur.fetchall()]
        sessions = [_session_input(_load_session_full(cur, sid, group_id)) for sid in session_ids]

        matches = rated_only(_load_matches(cur, group_id))  # giao hữu: no wins, streaks or Elo
        games = recap.match_recap(matches, compute_ratings(matches)["deltas"], span["start"], span["end"])

        cur.execute(
            """
            SELECT COALESCE(SUM(u.count), 0) AS n FROM shuttle_usage u
            JOIN sessions s ON s.id = u.session_id
            WHERE u.group_id = ? AND substr(s.played_at, 1, 10) BETWEEN ? AND ?
            """,
            (group_id, span["start"], span["end"]),
        )
        shuttles = int(cur.fetchone()["n"] or 0)

        cur.execute(
            """
            SELECT * FROM tournaments
            WHERE group_id = ? AND substr(created_at, 1, 10) BETWEEN ? AND ?
            ORDER BY created_at ASC, id ASC
            LIMIT 20
            """,
            (group_id, span["start"], span["end"]),
        )
        tournaments = []
        for row in cur.fetchall():
            try:
                view = _tournament_view(cur, row)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue  # a damaged tournament should not break the recap
            if view["champion"]:
                tournaments.append({"title": view["title"], "champion": view["champion"]["name"], "format": view["format"]})
        available = _available(cur, group_id, today)
        payments = _own_payments(cur, group_id, span["start"], span["end"])

    money = recap.money_recap(sessions, span["kind"])
    for row in money["members"]:
        row["name"] = names.get(row["member_id"], {}).get("name", row["name"])
    if money["top_backer"]:
        money["top_backer"]["name"] = names.get(money["top_backer"]["member_id"], {}).get("name", money["top_backer"]["name"])
    for key in ("most_wins", "most_played", "climber", "best_streak"):
        games[key] = _named(games[key], names)
    if games["best_pair"]:
        games["best_pair"]["name"] = _side_names(games["best_pair"]["members"], names)
    if games["thriller"]:
        t = games["thriller"]
        t["a_name"], t["b_name"] = _side_names(t["side_a"], names), _side_names(t["side_b"], names)
    fastest = recap.fastest_payer(payments)
    story = {
        "fastest_payer": _named(fastest, names),
        "companions": {
            str(mid): [{**c, "name": names.get(c["member_id"], {}).get("name", "")} for c in rows]
            for mid, rows in recap.companions(sessions).items()
        },
        "titles": [
            {**t, "name": names.get(t["member_id"], {}).get("name", "")}
            for t in recap.story_titles(money, games, fastest)
        ],
    }
    return {
        "period": span,
        "group_name": access.get("name", ""),
        "has_data": bool(money["sessions"] or games["matches"]),
        "money": money,
        "matches": games,
        "shuttles": shuttles,
        "tournaments": tournaments,
        "available": available,
        "story": story,
    }


@router.get("/api/sessions/{session_id}/highlights")
def session_highlights(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    """"Tối nay có gì" for one evening: moments on court that day, first-timers, who
    fronted the money, and the next open sign-up sheet (link for next week)."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT id, played_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi chơi.")
        day = str(row["played_at"] or "")[:10]
        names = _member_names(cur, group_id)

        matches = rated_only(_load_matches(cur, group_id))
        night = recap.night_highlights(recap.match_recap(matches, compute_ratings(matches)["deltas"], day, day))

        # First-timers: in this evening and in no earlier evening of the group. On the
        # group's very first evening everyone is new, so nobody is singled out.
        cur.execute("SELECT member_id FROM session_participants WHERE session_id = ?", (session_id,))
        present = [int(r["member_id"]) for r in cur.fetchall()]
        cur.execute(
            """
            SELECT DISTINCT sp.member_id FROM session_participants sp
            JOIN sessions s ON s.id = sp.session_id
            WHERE s.group_id = ? AND (substr(s.played_at, 1, 10) < ? OR (substr(s.played_at, 1, 10) = ? AND s.id < ?))
            """,
            (group_id, day, day, session_id),
        )
        seen_before = {int(r["member_id"]) for r in cur.fetchall()}
        newcomers = [names[m]["name"] for m in present if m not in seen_before and m in names] if seen_before else []

        cur.execute(
            "SELECT payer_id, category, SUM(total_amount) AS amount FROM expenses WHERE session_id = ? GROUP BY payer_id, category",
            (session_id,),
        )
        thanks = recap.session_thanks([dict(r) for r in cur.fetchall()])

        cur.execute(
            """
            SELECT token, title, starts_at FROM signups
            WHERE group_id = ? AND status = 'open' AND session_id IS NULL
              AND substr(starts_at, 1, 10) > ? AND substr(starts_at, 1, 10) >= ?
            ORDER BY starts_at ASC, id ASC LIMIT 1
            """,
            (group_id, day, today_vn().isoformat()),
        )
        nxt = cur.fetchone()

    for key in ("most_wins", "best_streak", "climber"):
        night[key] = _named(night[key], names)
    if night["thriller"]:
        t = night["thriller"]
        t["a_name"], t["b_name"] = _side_names(t["side_a"], names), _side_names(t["side_b"], names)
    for t in thanks:
        t["name"] = names.get(t["member_id"], {}).get("name", "")
    return {
        "date": day,
        **night,
        "newcomers": newcomers,
        "thanks": [t for t in thanks if t["name"]],
        "next_signup": dict(nxt) if nxt else None,
    }
