"""Mini tournament inside a group (Giải mini): balanced teams, round-robin or knockout.

Pure functions; api/routes_tournaments.py stores the result as JSON per tournament.
A team is {"id": 1.., "members": [member ids]}; a match is
{"no", "round", "stage", "a", "b", "score_a", "score_b", "elo_match_id"} where stage is
"group" | "final" for round-robin, and "ko" | "final" | "third" for knockout. Knockout
matches also carry "slot" (position in their round); a side is None until it is known.
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

MIN_TEAMS = 3
MAX_TEAMS = 10
KO_MAX_TEAMS = 16
ROUND_ROBIN = "round_robin"
KNOCKOUT = "knockout"


def make_teams(players: Sequence[Dict[str, Any]], mode: str, fmt: str = ROUND_ROBIN) -> List[Dict[str, Any]]:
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
    check_team_count(len(teams), fmt)
    return teams


def check_team_count(count: int, fmt: str = ROUND_ROBIN) -> None:
    if fmt == KNOCKOUT:
        if count < MIN_TEAMS:
            raise ValueError(f"Giải loại trực tiếp cần ít nhất {MIN_TEAMS} đội.")
        if count > KO_MAX_TEAMS:
            raise ValueError(f"Loại trực tiếp tối đa {KO_MAX_TEAMS} đội (đã {count}).")
        return
    if count < MIN_TEAMS:
        raise ValueError(f"Giải vòng tròn cần ít nhất {MIN_TEAMS} đội.")
    if count > MAX_TEAMS:
        raise ValueError(f"Vòng tròn tối đa {MAX_TEAMS} đội (đã {count}) — chọn Loại trực tiếp hoặc chia làm 2 giải nhé.")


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


# ---------- Knockout (loại trực tiếp) ----------


def bracket_size(count: int) -> int:
    size = 2
    while size < count:
        size *= 2
    return size


def seed_order(size: int) -> List[int]:
    """Seeds in bracket order, so 1 and 2 can only meet in the final: 4 -> [1, 4, 2, 3]."""
    order = [1, 2]
    while len(order) < size:
        total = len(order) * 2 + 1
        order = [x for seed in order for x in (seed, total - seed)]
    return order


def knockout_rounds(count: int) -> int:
    return bracket_size(count).bit_length() - 1


def has_third_place(count: int, wanted: bool) -> bool:
    """A third-place match needs two real semi-finals (not with 3 teams)."""
    return bool(wanted) and count >= 4


def build_knockout(teams: Sequence[Dict[str, Any]], third_place: bool = False) -> List[Dict[str, Any]]:
    """Seed by rating (best first); the top seeds get the byes when the count is not a
    power of two. A bye is not a match: the team starts in round 2."""
    seeded = sorted(teams, key=lambda t: (-float(t.get("rating") or 0), int(t["id"])))
    count = len(seeded)
    size = bracket_size(count)
    rounds = knockout_rounds(count)
    by_seed = {i + 1: int(t["id"]) for i, t in enumerate(seeded)}
    lines = [by_seed.get(seed) for seed in seed_order(size)]

    table: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for r in range(1, rounds + 1):
        for slot in range(size >> r):
            table[(r, slot)] = {"round": r, "slot": slot, "stage": "final" if r == rounds else "ko", "a": None, "b": None}
    byes = set()
    for slot in range(size // 2):
        a, b = lines[2 * slot], lines[2 * slot + 1]
        if a is not None and b is not None:
            table[(1, slot)].update(a=a, b=b)
            continue
        byes.add(slot)
        nxt = table[(2, slot // 2)]
        nxt["a" if slot % 2 == 0 else "b"] = a if a is not None else b

    ordered = [table[(r, s)] for r in range(1, rounds + 1) for s in range(size >> r) if not (r == 1 and s in byes)]
    if has_third_place(count, third_place):
        third = {"round": rounds, "slot": 1, "stage": "third", "a": None, "b": None}
        ordered.insert(len(ordered) - 1, third)  # played before the final
    matches = []
    for no, m in enumerate(ordered, start=1):
        matches.append({"no": no, **m, "score_a": None, "score_b": None, "elo_match_id": None})
    return matches


def _winner_loser(match: Dict[str, Any]) -> Tuple[Optional[int], Optional[int]]:
    if not is_scored(match) or match.get("a") is None or match.get("b") is None:
        return None, None
    a, b = int(match["a"]), int(match["b"])
    return (a, b) if int(match["score_a"]) > int(match["score_b"]) else (b, a)


def _ko_index(matches: Sequence[Dict[str, Any]]) -> Dict[Tuple[int, int], Dict[str, Any]]:
    return {(int(m["round"]), int(m["slot"])): m for m in matches if m.get("stage") in ("ko", "final")}


def knockout_feeds(matches: Sequence[Dict[str, Any]], match: Dict[str, Any]) -> List[Tuple[Dict[str, Any], str, str]]:
    """Where this match sends its teams: [(target match, side, "winner"|"loser")]."""
    if match.get("stage") not in ("ko",):
        return []
    index = _ko_index(matches)
    r, slot = int(match["round"]), int(match["slot"])
    side = "a" if slot % 2 == 0 else "b"
    feeds = []
    target = index.get((r + 1, slot // 2))
    if target is not None:
        feeds.append((target, side, "winner"))
        if target.get("stage") == "final":
            third = next((m for m in matches if m.get("stage") == "third"), None)
            if third is not None:
                feeds.append((third, side, "loser"))
    return feeds


def knockout_sources(matches: Sequence[Dict[str, Any]]) -> Dict[Tuple[int, str], Tuple[int, str]]:
    """{(match no, side): (feeding match no, "winner"|"loser")} for sides not yet known."""
    sources = {}
    for m in matches:
        for target, side, kind in knockout_feeds(matches, m):
            sources[(int(target["no"]), side)] = (int(m["no"]), kind)
    return sources


def sync_knockout(matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Move winners (and semi-final losers to the third-place match) into the next round.
    Sides fed by an unscored match go back to None; byes are never touched."""
    for m in sorted(matches, key=lambda x: (int(x["round"]), int(x.get("slot", 0)))):
        winner, loser = _winner_loser(m)
        for target, side, kind in knockout_feeds(matches, m):
            target[side] = winner if kind == "winner" else loser
    return matches


def blocking_matches(matches: Sequence[Dict[str, Any]], match: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Later matches that already have a score and depend on this one (clear those first)."""
    return [target for target, _side, _kind in knockout_feeds(matches, match) if is_scored(target)]


def round_name(round_no: int, rounds: int, stage: str = "ko") -> str:
    if stage == "third":
        return "Tranh hạng ba"
    left = 2 ** (rounds - round_no + 1)
    return {2: "Chung kết", 4: "Bán kết", 8: "Tứ kết"}.get(left, f"Vòng 1/{left // 2}")


def knockout_champion(matches: Sequence[Dict[str, Any]]) -> Optional[int]:
    final = next((m for m in matches if m.get("stage") == "final"), None)
    return _winner_loser(final)[0] if final else None


def knockout_placements(teams: Sequence[Dict[str, Any]], matches: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Final places as far as they are known: 1, 2, 3 (or two shared 3rds), 4, then the
    round each other team went out in (5th = lost a quarter-final, and so on)."""
    rounds = max((int(m["round"]) for m in matches), default=1)
    out: Dict[int, Dict[str, Any]] = {}
    final = next((m for m in matches if m.get("stage") == "final"), None)
    third = next((m for m in matches if m.get("stage") == "third"), None)
    fw, fl = _winner_loser(final) if final else (None, None)
    if fw is not None:
        out[fw] = {"team_id": fw, "place": 1, "label": "Vô địch"}
        out[fl] = {"team_id": fl, "place": 2, "label": "Á quân"}
    tw, tl = _winner_loser(third) if third else (None, None)
    if tw is not None:
        out[tw] = {"team_id": tw, "place": 3, "label": "Hạng ba"}
        out[tl] = {"team_id": tl, "place": 4, "label": "Hạng tư"}
    for m in matches:
        if m.get("stage") != "ko":
            continue
        _w, loser = _winner_loser(m)
        if loser is None or loser in out:
            continue
        left = 2 ** (rounds - int(m["round"]) + 1)
        if left == 4:
            out[loser] = {"team_id": loser, "place": 3, "label": "Đồng hạng ba"}
        else:
            out[loser] = {"team_id": loser, "place": left // 2 + 1, "label": f"Dừng ở {round_name(int(m['round']), rounds)}"}
    return sorted(out.values(), key=lambda p: (p["place"], p["team_id"]))
