"""Mini tournament of a group (Giải mini): one open tournament at a time, every device of
the group can enter scores; results can count towards the group's Elo ranking."""

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException

from api.deps import require_access
from api.ledger import _assert_members_in_group
from api.routes_matches import _TIME_FMT, _load_matches, _member_names, _now_vn
from api.schemas import TournamentIn, TournamentScoreIn
from database import db_cursor
from monetization import record_monetization_event
from rating import BASE_RATING, compute_ratings, summarize_sets
from tournament import (
    KNOCKOUT,
    ROUND_ROBIN,
    blocking_matches,
    build_knockout,
    build_schedule,
    champion,
    check_team_count,
    group_done,
    has_third_place,
    knockout_champion,
    knockout_placements,
    knockout_sources,
    make_teams,
    round_name,
    standings,
    sync_final,
    sync_knockout,
)

router = APIRouter()

RECENT_FINISHED = 5


def _team_name(team: Dict[str, Any], members: Dict[int, Dict[str, Any]]) -> str:
    return " & ".join(members.get(int(mid), {}).get("name", f"#{mid}") for mid in team["members"])


def _format(data: Dict[str, Any]) -> str:
    return KNOCKOUT if data.get("format") == KNOCKOUT else ROUND_ROBIN


def _match_view(m: Dict[str, Any], names: Dict[int, str], rounds: int, fmt: str, sources) -> Dict[str, Any]:
    view = {
        "no": int(m["no"]),
        "round": int(m["round"]),
        "stage": m["stage"],
        "a": int(m["a"]) if m.get("a") is not None else None,
        "b": int(m["b"]) if m.get("b") is not None else None,
        "a_name": names.get(int(m["a"]), "") if m.get("a") is not None else "",
        "b_name": names.get(int(m["b"]), "") if m.get("b") is not None else "",
        "score_a": m.get("score_a"),
        "score_b": m.get("score_b"),
    }
    if fmt == KNOCKOUT:
        view["slot"] = int(m.get("slot", 0))
        view["round_name"] = round_name(int(m["round"]), rounds, m["stage"])
        for side in ("a", "b"):
            source = sources.get((int(m["no"]), side))
            if view[side] is None and source:
                view[f"{side}_hint"] = f"{'Thắng' if source[1] == 'winner' else 'Thua'} trận {source[0]}"
    else:
        view["round_name"] = "Chung kết" if m["stage"] == "final" else f"Lượt {int(m['round'])}"
    return view


def _lots_key(row) -> str:
    """Seed for the drawing of lots on a full tie (tournament.standings): fixed per tournament."""
    return f"giai-mini-{int(row['id'])}"


def _view(cur, row) -> Dict[str, Any]:
    data = json.loads(row["data"] or "{}")
    fmt = _format(data)
    teams = data.get("teams", [])
    matches = data.get("matches", [])
    members = _member_names(cur, int(row["group_id"]))
    names = {int(t["id"]): _team_name(t, members) for t in teams}
    rounds = max((int(m["round"]) for m in matches), default=1)
    if fmt == KNOCKOUT:
        table = []
        winner = knockout_champion(matches)
        placements = [{**p, "name": names.get(p["team_id"], "")} for p in knockout_placements(teams, matches)]
        sources = knockout_sources(matches)
    else:
        table = standings(teams, matches, _lots_key(row))
        winner = champion(teams, matches, bool(row["with_final"]), _lots_key(row))
        placements = []
        sources = {}
    done = sum(1 for m in matches if m.get("score_a") is not None)
    return {
        "id": int(row["id"]),
        "title": row["title"],
        "mode": row["mode"],
        "points": int(row["points"]),
        "with_final": bool(row["with_final"]),
        "save_elo": bool(row["save_elo"]),
        "format": fmt,
        "third_place": bool(data.get("third_place")),
        "rounds": rounds,
        "status": row["status"],
        "created_at": row["created_at"],
        "teams": [
            {
                "id": int(t["id"]),
                "name": names[int(t["id"])],
                "rating": t.get("rating"),
                "members": [{"id": int(mid), "name": members.get(int(mid), {}).get("name", "")} for mid in t["members"]],
            }
            for t in teams
        ],
        "matches": [_match_view(m, names, rounds, fmt, sources) for m in matches],
        "standings": [{**r, "name": names.get(r["team_id"], "")} for r in table],
        "placements": placements,
        "champion": {"team_id": winner, "name": names.get(winner, "")} if winner else None,
        "group_done": fmt == ROUND_ROBIN and group_done(matches),
        "progress": {"done": done, "total": len(matches)},
    }


def _tournament(cur, tournament_id: int, group_id: int):
    cur.execute("SELECT * FROM tournaments WHERE id = ? AND group_id = ?", (tournament_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy giải đấu.")
    return row


def _save(cur, row, data: Dict[str, Any], status: Optional[str] = None) -> None:
    cur.execute(
        "UPDATE tournaments SET data = ?, status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (json.dumps(data, separators=(",", ":")), status or row["status"], row["id"]),
    )


def _drop_elo(cur, group_id: int, match: Dict[str, Any]) -> None:
    if match.get("elo_match_id"):
        cur.execute("DELETE FROM matches WHERE id = ? AND group_id = ?", (int(match["elo_match_id"]), group_id))
    match["elo_match_id"] = None


def _record_elo(cur, group_id: int, teams: Dict[int, Dict[str, Any]], match: Dict[str, Any], points: int) -> None:
    side_a = [int(x) for x in teams[int(match["a"])]["members"]]
    side_b = [int(x) for x in teams[int(match["b"])]["members"]]
    summary = summarize_sets([[int(match["score_a"]), int(match["score_b"])]], points)
    cur.execute(
        """
        INSERT INTO matches (group_id, played_at, a1_id, a2_id, b1_id, b2_id, sets_a, sets_b, set_scores, winner)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            group_id,
            _now_vn().strftime(_TIME_FMT),
            side_a[0],
            side_a[1] if len(side_a) > 1 else None,
            side_b[0],
            side_b[1] if len(side_b) > 1 else None,
            summary["sets_a"],
            summary["sets_b"],
            json.dumps(summary["set_scores"], separators=(",", ":")),
            summary["winner"],
        ),
    )
    match["elo_match_id"] = int(cur.lastrowid)


@router.get("/api/tournaments")
def list_tournaments(access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT * FROM tournaments WHERE group_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (group_id,))
        active = cur.fetchone()
        cur.execute(
            "SELECT * FROM tournaments WHERE group_id = ? AND status = 'finished' ORDER BY id DESC LIMIT ?",
            (group_id, RECENT_FINISHED),
        )
        finished = cur.fetchall()
        return {"active": _view(cur, active) if active else None, "recent": [_view(cur, r) for r in finished]}


@router.post("/api/tournaments", status_code=201)
def create_tournament(payload: TournamentIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    member_ids = list(dict.fromkeys(int(m) for m in payload.member_ids))
    per_team = 2 if payload.mode == "doubles" else 1
    fmt = payload.format
    with db_cursor() as cur:
        cur.execute("SELECT id FROM tournaments WHERE group_id = ? AND status = 'open' LIMIT 1", (group_id,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="Nhóm đang có giải chưa kết thúc. Kết thúc hoặc xóa giải đó trước.")
        _assert_members_in_group(cur, member_ids, group_id)
        stats = compute_ratings(_load_matches(cur, group_id))["players"]
        rating = {mid: (stats[mid]["rating"] if mid in stats else BASE_RATING) for mid in member_ids}
        try:
            if payload.teams:
                flat = [int(m) for team in payload.teams for m in team]
                if any(len(team) != per_team for team in payload.teams):
                    raise ValueError("Mỗi đội đánh đôi cần 2 người, đánh đơn 1 người.")
                if len(flat) != len(set(flat)) or set(flat) != set(member_ids):
                    raise ValueError("Các đội phải gồm đúng những người đã chọn, mỗi người một lần.")
                check_team_count(len(payload.teams), fmt)
                teams = [
                    {"id": i, "members": [int(m) for m in team], "rating": round(sum(rating[int(m)] for m in team) / per_team)}
                    for i, team in enumerate(payload.teams, start=1)
                ]
            else:
                teams = make_teams([{"id": mid, "rating": rating[mid]} for mid in member_ids], payload.mode, fmt)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        title = payload.title.strip() or f"Giải mini {_now_vn().strftime('%d/%m')}"
        if fmt == KNOCKOUT:
            third = has_third_place(len(teams), payload.third_place)
            data = {"format": KNOCKOUT, "third_place": third, "teams": teams, "matches": build_knockout(teams, third)}
            with_final = False
        else:
            data = {"format": ROUND_ROBIN, "teams": teams, "matches": build_schedule(teams)}
            with_final = payload.with_final
        cur.execute(
            """
            INSERT INTO tournaments (group_id, title, mode, points, with_final, save_elo, data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, title, payload.mode, payload.points, int(with_final), int(payload.save_elo), json.dumps(data)),
        )
        tournament_id = int(cur.lastrowid)
        record_monetization_event(
            cur, "tournament_create", f"{payload.mode}_ko" if fmt == KNOCKOUT else payload.mode, group_id=group_id
        )
        return _view(cur, _tournament(cur, tournament_id, group_id))


def _match(data: Dict[str, Any], match_no: int) -> Dict[str, Any]:
    match = next((m for m in data.get("matches", []) if int(m["no"]) == match_no), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy trận này trong giải.")
    return match


def _check_knockout_edit(data: Dict[str, Any], match: Dict[str, Any], scoring: bool) -> None:
    """Knockout: both teams must be known, and a later match built on this result must
    not have a score yet (its teams would change under it)."""
    if _format(data) != KNOCKOUT:
        return
    if scoring and (match.get("a") is None or match.get("b") is None):
        raise HTTPException(status_code=409, detail="Trận này chưa đủ 2 đội — chờ kết quả vòng trước.")
    later = sorted(int(m["no"]) for m in blocking_matches(data["matches"], match))
    if later:
        nos = " và ".join(str(no) for no in later)
        raise HTTPException(
            status_code=409,
            detail=f"Trận {nos} đã có tỷ số và phụ thuộc kết quả trận này. Xóa tỷ số trận {nos} trước rồi sửa.",
        )


def _sync(data: Dict[str, Any], row) -> None:
    if _format(data) == KNOCKOUT:
        data["matches"] = sync_knockout(data["matches"])
    else:
        data["matches"] = sync_final(data["teams"], data["matches"], bool(row["with_final"]), _lots_key(row))


@router.put("/api/tournaments/{tournament_id}/matches/{match_no}")
def score_match(tournament_id: int, match_no: int, payload: TournamentScoreIn, access: Dict[str, Any] = Depends(require_access)):
    if payload.score_a == payload.score_b:
        raise HTTPException(status_code=400, detail="Một trận không thể hòa — nhập tỷ số có đội thắng.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        row = _tournament(cur, tournament_id, group_id)
        if row["status"] != "open":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc, không sửa tỷ số được nữa.")
        data = json.loads(row["data"])
        match = _match(data, match_no)
        _check_knockout_edit(data, match, scoring=True)
        try:
            summarize_sets([[payload.score_a, payload.score_b]], row["points"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _drop_elo(cur, group_id, match)
        match["score_a"], match["score_b"] = payload.score_a, payload.score_b
        if row["save_elo"]:
            _record_elo(cur, group_id, {int(t["id"]): t for t in data["teams"]}, match, row["points"])
        _sync(data, row)
        _save(cur, row, data)
        return _view(cur, _tournament(cur, tournament_id, group_id))


@router.delete("/api/tournaments/{tournament_id}/matches/{match_no}")
def clear_match(tournament_id: int, match_no: int, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        row = _tournament(cur, tournament_id, group_id)
        if row["status"] != "open":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc, không sửa tỷ số được nữa.")
        data = json.loads(row["data"])
        match = _match(data, match_no)
        _check_knockout_edit(data, match, scoring=False)
        _drop_elo(cur, group_id, match)
        match["score_a"] = match["score_b"] = None
        _sync(data, row)
        _save(cur, row, data)
        return _view(cur, _tournament(cur, tournament_id, group_id))


@router.post("/api/tournaments/{tournament_id}/finish")
def finish_tournament(tournament_id: int, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        row = _tournament(cur, tournament_id, group_id)
        cur.execute("UPDATE tournaments SET status = 'finished', updated_at = datetime('now', 'localtime') WHERE id = ?", (tournament_id,))
        return _view(cur, _tournament(cur, row["id"], group_id))


@router.delete("/api/tournaments/{tournament_id}")
def delete_tournament(tournament_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Remove the tournament; results already counted in the Elo stay (they were real matches)."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        _tournament(cur, tournament_id, group_id)
        cur.execute("DELETE FROM tournaments WHERE id = ? AND group_id = ?", (tournament_id, group_id))
    return {"ok": True}
