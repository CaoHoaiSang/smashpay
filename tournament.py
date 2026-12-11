"""Mini tournament inside a group (Giải mini): balanced teams, round-robin, standings.

Pure functions; api/routes_tournaments.py stores the result as JSON per tournament.
A team is {"id": 1.., "members": [member ids]}; a match is
{"no", "round", "stage": "group"|"final", "a", "b", "score_a", "score_b", "elo_match_id"}.
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

MIN_TEAMS = 3
MAX_TEAMS = 10


def make_teams(players: Sequence[Dict[str, Any]], mode: str) -> List[Dict[str, Any]]:
    """Singles: one player per team. Doubles: strongest with weakest, second with second
    weakest... so every pair's total rating is about the same. Needs an even head count."""
    ranked = sorted(players, key=lambda p: (-float(p.get("rating") or 0), int(p["id"])))
    if mode == "singles":
        groups = [[p] for p in ranked]
    else:
        if len(ranked) % 2:
            raise ValueError("Đánh đôi cần số người chẵn — thêm hoặc bớt 1 người nhé.")
        half = len(ranked) // 2
        groups = [[ranked[i], ranked[len(ranked) - 1 - i]] for i in range(half)]
    teams = []
    for index, group in enumerate(groups, start=1):
        teams.append(
            {
                "id": index,
                "members": [int(p["id"]) for p in group],
                "rating": round(sum(float(p.get("rating") or 0) for p in group) / len(group)),
            }
        )
    check_team_count(len(teams))
    return teams


def check_team_count(count: int) -> None:
    if count < MIN_TEAMS:
        raise ValueError(f"Giải vòng tròn cần ít nhất {MIN_TEAMS} đội.")
    if count > MAX_TEAMS:
        raise ValueError(f"Tối đa {MAX_TEAMS} đội (đã {count}). Chia làm 2 giải nhé.")


def round_robin(count: int) -> List[List[Tuple[int, int]]]:
    """Circle method on team indexes 0..count-1; one bye per round when the count is odd.
    Every team meets every other team once, and sides alternate between rounds."""
    slots: List[Optional[int]] = list(range(count))
    if count % 2:
        slots.append(None)
    size = len(slots)
    rounds: List[List[Tuple[int, int]]] = []
    for r in range(size - 1):
        pairs = []
        for i in range(size // 2):
            a, b = slots[i], slots[size - 1 - i]
            if a is None or b is None:
                continue
            pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rounds.append(pairs)
        slots = [slots[0], slots[-1]] + slots[1:-1]
    return rounds


def build_schedule(teams: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ids = [int(t["id"]) for t in teams]
    matches = []
    no = 1
    for round_no, pairs in enumerate(round_robin(len(ids)), start=1):
        for a, b in pairs:
            matches.append(
                {"no": no, "round": round_no, "stage": "group", "a": ids[a], "b": ids[b], "score_a": None, "score_b": None, "elo_match_id": None}
            )
            no += 1
    return matches


def is_scored(match: Dict[str, Any]) -> bool:
    return match.get("score_a") is not None and match.get("score_b") is not None


def standings(teams: Sequence[Dict[str, Any]], matches: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group stage table: wins first, then point difference, then points scored."""
    rows = {int(t["id"]): {"team_id": int(t["id"]), "played": 0, "won": 0, "lost": 0, "points_for": 0, "points_against": 0} for t in teams}
    for m in matches:
        if m.get("stage") != "group" or not is_scored(m):
            continue
        a, b = rows.get(int(m["a"])), rows.get(int(m["b"]))
        if a is None or b is None:
            continue
        sa, sb = int(m["score_a"]), int(m["score_b"])
        for row, mine, theirs in ((a, sa, sb), (b, sb, sa)):
            row["played"] += 1
            row["points_for"] += mine
            row["points_against"] += theirs
            if mine > theirs:
                row["won"] += 1
            else:
                row["lost"] += 1
    table = list(rows.values())
    for row in table:
        row["diff"] = row["points_for"] - row["points_against"]
    table.sort(key=lambda r: (-r["won"], -r["diff"], -r["points_for"], r["team_id"]))
    for rank, row in enumerate(table, start=1):
        row["rank"] = rank
    return table


def group_done(matches: Sequence[Dict[str, Any]]) -> bool:
    group = [m for m in matches if m.get("stage") == "group"]
    return bool(group) and all(is_scored(m) for m in group)


def sync_final(teams: Sequence[Dict[str, Any]], matches: List[Dict[str, Any]], with_final: bool) -> List[Dict[str, Any]]:
    """Add (or refresh, while unplayed) the final between the top two once the group is done.
    An unplayed final disappears again if a group result is cleared."""
    final = next((m for m in matches if m.get("stage") == "final"), None)
    if not with_final:
        return matches
    if not group_done(matches):
        if final is not None and not is_scored(final):
            matches = [m for m in matches if m is not final]
        return matches
    table = standings(teams, matches)
    top_a, top_b = table[0]["team_id"], table[1]["team_id"]
    if final is None:
        last_round = max(int(m["round"]) for m in matches)
        matches = list(matches) + [
            {
                "no": max(int(m["no"]) for m in matches) + 1,
                "round": last_round + 1,
                "stage": "final",
                "a": top_a,
                "b": top_b,
                "score_a": None,
                "score_b": None,
                "elo_match_id": None,
            }
        ]
    elif not is_scored(final):
        final["a"], final["b"] = top_a, top_b
    return matches


def champion(teams: Sequence[Dict[str, Any]], matches: Sequence[Dict[str, Any]], with_final: bool) -> Optional[int]:
    if with_final:
        final = next((m for m in matches if m.get("stage") == "final"), None)
        if final is None or not is_scored(final):
            return None
        return int(final["a"]) if int(final["score_a"]) > int(final["score_b"]) else int(final["b"])
    if not group_done(matches):
        return None
    return standings(teams, matches)[0]["team_id"]
