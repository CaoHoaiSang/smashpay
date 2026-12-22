"""Match results saved from the scoreboard and the group's Elo leaderboard ("🏆 Xếp hạng nhóm")."""

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from api.deps import login_required_error, require_access, require_owner
from api.ledger import _assert_members_in_group
from api.routes_levels import group_anchor
from api.schemas import MatchIn, PairingIn
from database import db_cursor
import milestones
import notices
from monetization import VN_TZ, feature_on, pro_is_active, record_monetization_event
from pairing import plan_round
from sports import BADMINTON, PICKLEBALL, clean_sport, clean_sports
from level_passport import pairing_rating
from training import PROGRESS_DAYS, coach_notes, progress_board
from rating import (
    BASE_RATING,
    K_FACTOR,
    MIN_PAIR_MATCHES,
    PROVISIONAL_MATCHES,
    compute_ratings,
    leaderboard,
    player_profile,
    rated_only,
    summarize_sets,
)

router = APIRouter()

# The one switch for a future PRO perk: set to False and only PRO groups see match
# history older than FREE_HISTORY_DAYS. Ratings always count every match either way.
FULL_MATCH_HISTORY_FREE = True
FREE_HISTORY_DAYS = 30
# Saving the same result twice this soon (double tap, flaky network retry) returns the first one.
DUPLICATE_WINDOW_SECONDS = 120
_TIME_FMT = "%Y-%m-%d %H:%M:%S"
MAX_BACKDATE_DAYS = 30
BACKDATE_TIME = "21:00:00"
# The device that saved a match may take it back this long without the owner.
UNDO_WINDOW_SECONDS = 10 * 60


def full_history_allowed(access: Dict[str, Any]) -> bool:
    return FULL_MATCH_HISTORY_FREE or pro_is_active(access.get("plan"), access.get("pro_until"))


def _now_vn() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _side(row, first: str, second: str) -> List[int]:
    return [int(row[first])] + ([int(row[second])] if row[second] is not None else [])


def _load_matches(cur, group_id: int, sport: str = BADMINTON) -> List[Dict[str, Any]]:
    """One sport's matches (đợt 3): Elo, streaks and profiles are worked out per sport, so a
    pickleball match never moves anyone's badminton rating. Every caller that does not say
    otherwise gets badminton, as before."""
    cur.execute(
        """
        SELECT id, played_at, a1_id, a2_id, b1_id, b2_id, sets_a, sets_b, set_scores, winner, friendly
        FROM matches WHERE group_id = ? AND sport = ?
        ORDER BY played_at ASC, id ASC
        """,
        (group_id, clean_sport(sport)),
    )
    matches = []
    for row in cur.fetchall():
        try:
            set_scores = json.loads(row["set_scores"] or "[]")
        except ValueError:
            set_scores = []
        matches.append(
            {
                "id": int(row["id"]),
                "played_at": row["played_at"],
                "side_a": _side(row, "a1_id", "a2_id"),
                "side_b": _side(row, "b1_id", "b2_id"),
                "sets_a": int(row["sets_a"]),
                "sets_b": int(row["sets_b"]),
                "set_scores": set_scores,
                "winner": row["winner"],
                "friendly": bool(row["friendly"]),
            }
        )
    return matches


def _undo_seconds_left(saved_by: Optional[str], saved_at: Optional[str], device_key: Optional[str]) -> int:
    """Seconds this device still has to undo its own save (0 = no undo)."""
    if not saved_by or not saved_at or not device_key or saved_by != device_key:
        return 0
    try:
        saved = datetime.strptime(saved_at, _TIME_FMT)
    except ValueError:
        return 0
    left = UNDO_WINDOW_SECONDS - (_now_vn() - saved).total_seconds()
    return max(0, int(left))


def _undoable(cur, group_id: int, device_key: Optional[str]) -> Dict[int, int]:
    """{match id: seconds left} for matches this device saved in the undo window."""
    if not device_key:
        return {}
    since = (_now_vn() - timedelta(seconds=UNDO_WINDOW_SECONDS)).strftime(_TIME_FMT)
    cur.execute(
        "SELECT id, saved_by, saved_at FROM matches WHERE group_id = ? AND saved_by = ? AND saved_at >= ?",
        (group_id, device_key, since),
    )
    left = {int(r["id"]): _undo_seconds_left(r["saved_by"], r["saved_at"], device_key) for r in cur.fetchall()}
    return {mid: secs for mid, secs in left.items() if secs > 0}


def _member_names(cur, group_id: int) -> Dict[int, Dict[str, Any]]:
    cur.execute("SELECT id, name, is_active FROM members WHERE group_id = ?", (group_id,))
    return {int(r["id"]): {"name": r["name"], "is_active": int(r["is_active"]) == 1} for r in cur.fetchall()}


def _public_match(match: Dict[str, Any], delta: Dict[str, Any], members: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    def people(ids: List[int]) -> List[Dict[str, Any]]:
        return [{"id": mid, "name": members.get(mid, {}).get("name", "?")} for mid in ids]

    return {
        **match,
        "side_a": people(match["side_a"]),
        "side_b": people(match["side_b"]),
        "points_a": delta["a"],
        "points_b": delta["b"],
        "rating_a": delta["rating_a"],
        "rating_b": delta["rating_b"],
    }


@router.get("/api/matches")
def list_matches(
    limit: int = Query(default=50, ge=1, le=500),
    sport: str = Query(default=BADMINTON, max_length=20),
    access: Dict[str, Any] = Depends(require_access),
):
    group_id = access["group_id"]
    sport = clean_sport(sport)
    from api.routes_levels import group_anchor
    from guest_levels import level_from_elo

    with db_cursor() as cur:
        matches = _load_matches(cur, group_id, sport)
        members = _member_names(cur, group_id)
        undo = _undoable(cur, group_id, access.get("device_key"))
        anchor = group_anchor(cur, group_id)
    result = compute_ratings(matches)
    # Hidden members keep shaping everyone's rating but leave the table.
    active_players = {mid: stats for mid, stats in result["players"].items() if members.get(mid, {}).get("is_active")}
    ratings = leaderboard(active_players, {mid: info["name"] for mid, info in members.items()})
    for row in ratings:  # Đợt 8.10: no label until the rating has settled a little
        row["level"] = "" if row.get("provisional") else level_from_elo(row["rating"], anchor["level"])
    # Bảng tiến bộ: points gained in the last 30 days, so a newer or weaker player who
    # keeps improving can top it.
    since = (_now_vn() - timedelta(days=PROGRESS_DAYS)).strftime(_TIME_FMT)
    progress = progress_board(rated_only(matches), result["deltas"], since, active_players.keys())
    for row in progress:
        row["name"] = members.get(row["member_id"], {}).get("name", "?")

    full = full_history_allowed(access)
    visible = matches
    older_hidden = 0
    if not full:
        cutoff = (_now_vn() - timedelta(days=FREE_HISTORY_DAYS)).strftime(_TIME_FMT)
        visible = [m for m in matches if m["played_at"] >= cutoff]
        older_hidden = len(matches) - len(visible)
    newest = list(reversed(visible))[:limit]
    return {
        "sport": sport,
        "ratings": ratings,
        "progress": progress,
        "progress_days": PROGRESS_DAYS,
        "matches": [
            {**_public_match(m, result["deltas"][m["id"]], members), "undo_seconds": undo.get(m["id"], 0)}
            for m in newest
        ],
        "undo_window_seconds": UNDO_WINDOW_SECONDS,
        "total_matches": len(matches),
        "visible_matches": len(visible),
        "full_history": full,
        "history_days": FREE_HISTORY_DAYS,
        "older_hidden": older_hidden,
        "base_rating": BASE_RATING,
        "k_factor": K_FACTOR,
        "provisional_matches": PROVISIONAL_MATCHES,
        "level_anchor": anchor,
    }


@router.get("/api/matches/players/{member_id}")
def get_player_profile(member_id: int, sport: str = Query(default=BADMINTON, max_length=20), access: Dict[str, Any] = Depends(require_access)):
    """One member's rating line, partners, opponents and recent matches (group only)."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        members = _member_names(cur, group_id)
        if member_id not in members:
            raise HTTPException(status_code=404, detail="Không tìm thấy thành viên trong nhóm.")
        matches = rated_only(_load_matches(cur, group_id, sport))  # giao hữu is not part of a profile
    result = compute_ratings(matches)
    profile = player_profile(matches, result["deltas"], member_id)
    stats = result["players"].get(member_id)

    def named(row):
        return {**row, "name": members.get(row["member_id"], {}).get("name", "?")} if row else None

    history = profile["history"]
    full = full_history_allowed(access)
    if not full:
        cutoff = (_now_vn() - timedelta(days=FREE_HISTORY_DAYS)).strftime(_TIME_FMT)
        history = [h for h in history if (h["played_at"] or "") >= cutoff]
    mine = {h["match_id"] for h in history}
    recent = [m for m in reversed(matches) if m["id"] in mine][:10]
    return {
        "member_id": member_id,
        "name": members[member_id]["name"],
        "rating": stats["rating"] if stats else BASE_RATING,
        "peak": stats["peak"] if stats else BASE_RATING,
        "matches": stats["matches"] if stats else 0,
        "wins": stats["wins"] if stats else 0,
        "win_rate": stats["win_rate"] if stats else 0,
        "provisional": stats["provisional"] if stats else True,
        "history": history,
        "history_trimmed": len(history) < len(profile["history"]),
        "records": profile["records"],
        "streak": profile["streak"],
        "best_win_streak": profile["best_win_streak"],
        "best_partner": named(profile["best_partner"]),
        "toughest_opponent": named(profile["toughest_opponent"]),
        "favourite_opponent": named(profile["favourite_opponent"]),
        "partners": [named(r) for r in profile["partners"][:8]],
        "opponents": [named(r) for r in profile["opponents"][:8]],
        "recent": [_public_match(m, result["deltas"][m["id"]], members) for m in recent],
        "min_pair_matches": MIN_PAIR_MATCHES,
        "base_rating": BASE_RATING,
        "coach": coach_notes(
            matches,
            result["deltas"],
            member_id,
            members[member_id]["name"],
            (_now_vn() - timedelta(days=PROGRESS_DAYS)).strftime(_TIME_FMT),
        ),
    }


def _find_recent_duplicate(
    cur, group_id: int, side_a: List[int], side_b: List[int], set_scores_json: str, played_at: str = "", sport: str = BADMINTON
) -> Optional[int]:
    """Same people and same scores: within 2 minutes, or on the same back-dated time."""
    if played_at:
        where, value = "played_at = ?", played_at
    else:
        where, value = "played_at >= ?", (_now_vn() - timedelta(seconds=DUPLICATE_WINDOW_SECONDS)).strftime(_TIME_FMT)
    cur.execute(
        f"""
        SELECT id, a1_id, a2_id, b1_id, b2_id FROM matches
        WHERE group_id = ? AND {where} AND set_scores = ? AND sport = ?
        ORDER BY id DESC
        """,
        (group_id, value, set_scores_json, clean_sport(sport)),
    )
    for row in cur.fetchall():
        if sorted(_side(row, "a1_id", "a2_id")) == sorted(side_a) and sorted(_side(row, "b1_id", "b2_id")) == sorted(side_b):
            return int(row["id"])
    return None


def group_sports(cur, group_id: int) -> List[str]:
    """The sports a group plays; badminton only while the multi_sport switch is off."""
    if not feature_on("multi_sport"):
        return [BADMINTON]
    cur.execute("SELECT sports FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    return clean_sports(row["sports"] if row else "")


def ensure_sport(cur, group_id: int, sport: str) -> None:
    if sport not in group_sports(cur, group_id):
        raise HTTPException(status_code=403, detail="Nhóm chưa bật môn này (Nhóm → Cài đặt → Nhóm dùng những gì).")


def _match_sport(cur, match_id: int) -> str:
    cur.execute("SELECT sport FROM matches WHERE id = ?", (match_id,))
    row = cur.fetchone()
    return clean_sport(row["sport"] if row else "")


def _match_response(cur, group_id: int, match_id: int, device_key: Optional[str] = None) -> Dict[str, Any]:
    sport = _match_sport(cur, match_id)
    matches = _load_matches(cur, group_id, sport)
    members = _member_names(cur, group_id)
    result = compute_ratings(matches)
    match = next(m for m in matches if m["id"] == match_id)
    delta = result["deltas"][match_id]
    players = []
    for side, points in (("side_a", delta["a"]), ("side_b", delta["b"])):
        for mid in match[side]:
            players.append(
                {
                    "id": mid,
                    "name": members.get(mid, {}).get("name", "?"),
                    "points": points,
                    "rating": result["players"][mid]["rating"],
                }
            )
    undo = _undoable(cur, group_id, device_key)
    return {
        "match": {**_public_match(match, delta, members), "undo_seconds": undo.get(match_id, 0)},
        "players": players,
        "undo_seconds": undo.get(match_id, 0),
    }


@router.post("/api/matches", status_code=201)
def create_match(payload: MatchIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    side_a = [int(m) for m in payload.side_a]
    side_b = [int(m) for m in payload.side_b]
    if len(side_a) != len(side_b):
        raise HTTPException(status_code=400, detail="Hai đội phải cùng số người: đánh đơn 1–1 hoặc đánh đôi 2–2.")
    if len(set(side_a + side_b)) != len(side_a) + len(side_b):
        raise HTTPException(status_code=400, detail="Mỗi người chỉ được chọn một lần trong trận.")
    sport = clean_sport(payload.sport)
    try:
        summary = summarize_sets(payload.set_scores, payload.points, sport)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    set_scores_json = json.dumps(summary["set_scores"], separators=(",", ":"))
    now = _now_vn()
    played_at, backdated = now.strftime(_TIME_FMT), ""
    if payload.played_on and payload.played_on != now.date().isoformat():
        try:
            day = datetime.strptime(payload.played_on, "%Y-%m-%d").date()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Ngày đánh không hợp lệ.") from exc
        if day > now.date():
            raise HTTPException(status_code=400, detail="Ngày đánh không thể ở tương lai.")
        if (now.date() - day).days > MAX_BACKDATE_DAYS:
            raise HTTPException(status_code=400, detail=f"Chỉ nhập được trận trong {MAX_BACKDATE_DAYS} ngày gần đây.")
        # Evening of that day; the Elo replays matches in played_at order.
        played_at = backdated = f"{day.isoformat()} {BACKDATE_TIME}"

    device_key = access.get("device_key")
    with db_cursor() as cur:
        if sport != BADMINTON:
            ensure_sport(cur, group_id, sport)
        _assert_members_in_group(cur, side_a + side_b, group_id)
        duplicate = _find_recent_duplicate(cur, group_id, side_a, side_b, set_scores_json, backdated, sport)
        if duplicate is not None:
            return JSONResponse(
                {**_match_response(cur, group_id, duplicate, device_key), "duplicate": True}, status_code=200
            )
        cur.execute(
            """
            INSERT INTO matches (group_id, played_at, a1_id, a2_id, b1_id, b2_id, sets_a, sets_b, set_scores, winner,
                                 saved_by, saved_at, friendly, sport)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                played_at,
                side_a[0],
                side_a[1] if len(side_a) > 1 else None,
                side_b[0],
                side_b[1] if len(side_b) > 1 else None,
                summary["sets_a"],
                summary["sets_b"],
                set_scores_json,
                summary["winner"],
                device_key or None,
                now.strftime(_TIME_FMT),
                1 if payload.friendly else 0,
                sport,
            ),
        )
        match_id = int(cur.lastrowid)
        kind = ("pb_" if sport == PICKLEBALL else "") + ("doubles" if len(side_a) == 2 else "singles")
        record_monetization_event(cur, "match_save", f"{kind}_friendly" if payload.friendly else kind, group_id=group_id)
        response = _match_response(cur, group_id, match_id, device_key)
        moments = [] if backdated or sport != BADMINTON else _match_moments(cur, group_id, match_id, summary["set_scores"], payload.points)
        return {**response, "duplicate": False, "moments": moments}


def _match_moments(cur, group_id: int, match_id: int, set_scores, points: int) -> List[Dict[str, Any]]:
    """Đợt 5.7: a game tied at the last point, a player passing 1100 / 1200 / 1300 for the
    first time. Shown as a line in the "Đã lưu" bar, never as a banner during play. Off with
    the group's "Lời chúc & kỷ niệm" switch and in the comparison group."""
    cur.execute("SELECT notices_off FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    if (row and int(row["notices_off"] or 0)) or notices.in_holdout(group_id):
        return []
    out: List[Dict[str, Any]] = []
    tight = milestones.thriller(set_scores, points)
    if tight:
        a, b = tight["score"]
        tie = tight["tie"]
        label = f"ván {tight['set']}" if len(set_scores) > 1 else "ván đấu"
        out.append({"kind": "thriller", "text": f"🔥 Trận nghẹt thở: {label} hòa {tie}-{tie} rồi mới ngã ngũ {a}-{b}!"})
    matches = _load_matches(cur, group_id)
    index = next((i for i, m in enumerate(matches) if m["id"] == match_id), -1)
    if index == len(matches) - 1:
        before = compute_ratings(matches[:index])["players"]
        after = compute_ratings(matches)["players"]
        match = matches[index]
        ids = [*match["side_a"], *match["side_b"]]
        members = _member_names(cur, group_id)
        peaks = {pid: before[pid]["peak"] for pid in ids if pid in before}
        now = {pid: after[pid]["rating"] for pid in ids if pid in after}
        for hit in milestones.elo_marks(peaks, now):
            name = members.get(hit["id"], {}).get("name", "")
            if name:
                out.append({"kind": "elo_mark", "member_id": hit["id"], "text": f"🎉 {name} lần đầu chạm mốc {hit['mark']} điểm!"})
    return out


@router.post("/api/matches/pairing")
def plan_pairing(payload: PairingIn, access: Dict[str, Any] = Depends(require_access)):
    """Balanced line-up for the next round, from the group's Elo (unrated = BASE_RATING)."""
    group_id = access["group_id"]
    player_ids = list(dict.fromkeys(int(pid) for pid in payload.player_ids))
    with db_cursor() as cur:
        _assert_members_in_group(cur, player_ids, group_id)
        matches = _load_matches(cur, group_id, payload.sport)
        members = _member_names(cur, group_id)
        if payload.seed is None:
            record_monetization_event(cur, "pairing_plan", payload.mode, group_id)
        # Đợt 2: a guest who brought a Hộ chiếu trình độ starts from it until they have 5 matches here.
        passports: Dict[int, str] = {}
        if player_ids and feature_on("passport"):
            marks = ",".join("?" * len(player_ids))
            # Rà 20/12/2026 (F03): turning "Gửi kèm" off stops tonight's seed too, not only the host's view.
            cur.execute(
                f"""
                SELECT m.id, m.passport_level FROM members m JOIN account_profiles a ON a.account_id = m.passport_account
                WHERE m.group_id = ? AND m.id IN ({marks}) AND COALESCE(m.passport_level, '') != '' AND a.passport_share = 1
                """,
                (group_id, *player_ids),
            )
            passports = {int(r["id"]): r["passport_level"] for r in cur.fetchall()}
        anchor = group_anchor(cur, group_id)["level"] if passports else ""
    stats = compute_ratings(matches)["players"]
    players = []
    for pid in player_ids:
        info = stats.get(pid)
        rating = info["rating"] if info else BASE_RATING
        played = info["matches"] if info else 0
        if pid in passports:
            rating = pairing_rating(rating, played, passports[pid], anchor)
        players.append(
            {
                "id": pid,
                "name": members.get(pid, {}).get("name", ""),
                "rating": rating,
                "matches": played,
                "provisional": played < PROVISIONAL_MATCHES,
                "passport": passports.get(pid, "") if played < PROVISIONAL_MATCHES else "",
            }
        )
    # Bound the counters to people in this plan so a stale browser state cannot grow the work.
    keep = set(player_ids)

    def counts(raw: Dict[int, int]) -> Dict[int, int]:
        return {int(k): max(0, min(int(v), 200)) for k, v in raw.items() if int(k) in keep}

    partners = [pair[:2] for pair in payload.partners if len(pair) >= 2 and pair[0] in keep and pair[1] in keep]
    with db_cursor() as cur:
        rules = _pairing_rules(cur, group_id)
    return plan_round(
        players,
        payload.courts,
        mode=payload.mode,
        sat_out=counts(payload.sat_out),
        played=counts(payload.played),
        partners=partners,
        seed=payload.seed,
        together=[(r["a_id"], r["b_id"]) for r in rules if r["kind"] == "together"],
        apart=[(r["a_id"], r["b_id"]) for r in rules if r["kind"] == "apart"],
    )


# ----- Đợt 8.4 Giữ cặp / tách người khi chia cặp -----
MAX_PAIRING_RULES = 30


class PairingRuleIn(BaseModel):
    a_id: int
    b_id: int
    kind: str


def _pairing_rules(cur, group_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT r.a_id, r.b_id, r.kind, ma.name AS a_name, mb.name AS b_name
        FROM pairing_rules r
        JOIN members ma ON ma.id = r.a_id
        JOIN members mb ON mb.id = r.b_id
        WHERE r.group_id = ? ORDER BY r.created_at, r.a_id
        """,
        (group_id,),
    )
    return [dict(r) for r in cur.fetchall()]


@router.get("/api/matches/pairing-rules")
def get_pairing_rules(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return {"rules": _pairing_rules(cur, access["group_id"])}


@router.post("/api/matches/pairing-rules")
def add_pairing_rule(payload: PairingRuleIn, access: Dict[str, Any] = Depends(require_owner)):
    """Host: two people always partners ('together') or never partners ('apart'). A new rule
    for the same two people replaces the old one."""
    if payload.kind not in ("together", "apart"):
        raise HTTPException(status_code=400, detail="Chọn “luôn chung đội” hoặc “không chung đội”.")
    a, b = sorted((int(payload.a_id), int(payload.b_id)))
    if a == b:
        raise HTTPException(status_code=400, detail="Chọn 2 người khác nhau.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        _assert_members_in_group(cur, [a, b], group_id)
        cur.execute("SELECT COUNT(*) AS n FROM pairing_rules WHERE group_id = ?", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_PAIRING_RULES:
            raise HTTPException(status_code=409, detail=f"Tối đa {MAX_PAIRING_RULES} luật ghim / tách — bỏ bớt luật cũ trước.")
        if payload.kind == "together":
            cur.execute(
                """
                SELECT ma.name FROM pairing_rules r JOIN members ma ON ma.id = CASE WHEN r.a_id IN (?, ?) THEN r.a_id ELSE r.b_id END
                WHERE r.group_id = ? AND r.kind = 'together' AND (r.a_id IN (?, ?) OR r.b_id IN (?, ?))
                  AND NOT (r.a_id = ? AND r.b_id = ?)
                """,
                (a, b, group_id, a, b, a, b, a, b),
            )
            clash = cur.fetchone()
            if clash:
                raise HTTPException(status_code=409, detail=f"{clash['name']} đã được ghim chung đội với người khác. Bỏ luật cũ trước nhé.")
        cur.execute(
            """
            INSERT INTO pairing_rules (group_id, a_id, b_id, kind) VALUES (?, ?, ?, ?)
            ON CONFLICT(group_id, a_id, b_id) DO UPDATE SET kind = excluded.kind
            """,
            (group_id, a, b, payload.kind),
        )
        return {"rules": _pairing_rules(cur, group_id)}


@router.delete("/api/matches/pairing-rules/{a_id}/{b_id}")
def delete_pairing_rule(a_id: int, b_id: int, access: Dict[str, Any] = Depends(require_owner)):
    a, b = sorted((int(a_id), int(b_id)))
    with db_cursor() as cur:
        cur.execute("DELETE FROM pairing_rules WHERE group_id = ? AND a_id = ? AND b_id = ?", (access["group_id"], a, b))
        return {"rules": _pairing_rules(cur, access["group_id"])}


@router.delete("/api/matches/{match_id}")
def delete_match(match_id: int, access: Dict[str, Any] = Depends(require_access)):
    """The owner deletes any match; the device that saved one may undo it for a few minutes."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT saved_by, saved_at FROM matches WHERE id = ? AND group_id = ?", (match_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy trận này.")
        undo = _undo_seconds_left(row["saved_by"], row["saved_at"], access.get("device_key")) > 0
        if access["role"] != "owner" and not undo:
            if access.get("host_needs_login"):
                raise login_required_error()
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Chỉ chủ nhóm xóa được trận này. Máy đã lưu trận chỉ hoàn tác được "
                    f"trong {UNDO_WINDOW_SECONDS // 60} phút đầu."
                ),
            )
        cur.execute("DELETE FROM matches WHERE id = ? AND group_id = ?", (match_id, group_id))
        if undo:
            record_monetization_event(cur, "match_undo", "", group_id=group_id)
    return {"ok": True, "undone": undo}
