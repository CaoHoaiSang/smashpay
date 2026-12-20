"""Elo player ratings for a group, rebuilt from its saved matches (pure functions, no DB).

Everyone starts at BASE_RATING. After each match the winning side gains
round(K * (1 - expected)) points and the losing side loses the same amount, so
the group's total never drifts. Doubles use each pair's average rating to get
the expected result, and both partners move by the same amount. Ratings are
integers so the "+12 / -12" shown in the match history adds up to the table.
"""

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

BASE_RATING = 1000
K_FACTOR = 24
# Fewer matches than this: the rating is still settling, shown as "Mới" in the table.
PROVISIONAL_MATCHES = 5
FORM_LENGTH = 5
MAX_SETS = 5
MAX_SET_POINTS = 60


def _round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def expected_score(rating: float, opponent_rating: float) -> float:
    """Chance (0..1) that a side rated `rating` beats one rated `opponent_rating`."""
    return 1.0 / (1.0 + 10 ** ((opponent_rating - rating) / 400.0))


def team_rating(ratings: Sequence[float]) -> float:
    if not ratings:
        raise ValueError("A side needs at least one player.")
    return sum(ratings) / len(ratings)


def match_points(side_a_ratings: Sequence[float], side_b_ratings: Sequence[float], winner: str, k: int = K_FACTOR) -> int:
    """Points side A gains (positive) or loses (negative); side B moves by the opposite amount."""
    if winner not in ("A", "B"):
        raise ValueError("winner must be 'A' or 'B'.")
    rating_a = team_rating(side_a_ratings)
    rating_b = team_rating(side_b_ratings)
    if winner == "A":
        return _round_half_up(k * (1.0 - expected_score(rating_a, rating_b)))
    return -_round_half_up(k * (1.0 - expected_score(rating_b, rating_a)))


def game_valid(a: int, b: int, points: int) -> bool:
    """Whether a finished game obeys the target, deuce and cap rules."""
    if points == 0:
        return any(game_valid(a, b, target) for target in (11, 15, 21))
    if not 5 <= points <= 40:
        return False
    winner, loser = max(a, b), min(a, b)
    cap = {21: 30, 15: 21, 11: 15}.get(points, points + 9)
    return (
        (winner == points and 0 <= loser <= points - 2)
        or (points < winner <= cap and loser == winner - 2)
        or (winner == cap and loser == cap - 1)
    )


def summarize_sets(set_scores: Iterable[Sequence[int]], points: int = 0, sport: str = "badminton") -> Dict[str, Any]:
    """Validate per-game scores like [[21, 18], [19, 21], [21, 15]] and count games won.

    Raises ValueError (message in Vietnamese, shown to the user) for empty, tied or
    out-of-range input, or when both sides won the same number of games.
    """
    pairs: List[Tuple[int, int]] = []
    for raw in set_scores:
        if len(raw) != 2:
            raise ValueError("Mỗi ván cần đúng 2 tỷ số.")
        a, b = int(raw[0]), int(raw[1])
        if not (0 <= a <= MAX_SET_POINTS and 0 <= b <= MAX_SET_POINTS):
            raise ValueError("Tỷ số ván không hợp lệ.")
        if a == b:
            raise ValueError("Một ván không thể hòa.")
        if sport == "pickleball":
            from sports import pickleball_game_valid, pickleball_rule

            if not pickleball_game_valid(a, b, points if points in (11, 15, 21) else 0):
                raise ValueError(f"Ván {len(pairs) + 1}: tỷ số {a}–{b} không hợp lệ. {pickleball_rule(points)}")
        elif not game_valid(a, b, points):
            if points == 0:
                rule = "Ván phải đúng luật 11, 15 hoặc 21 điểm; ván 21 điểm cần hơn 2 điểm, chạm 30 là thắng."
            elif 5 <= points <= 40:
                cap = {21: 30, 15: 21, 11: 15}.get(points, points + 9)
                rule = (
                    f"Ván {points} điểm kết thúc ở {points} (đối thủ tối đa {points - 2}), "
                    f"hoặc hơn 2 điểm sau {points - 1}–{points - 1}, chạm {cap} là thắng."
                )
            else:
                rule = "Điểm thắng mỗi ván phải từ 5 đến 40."
            raise ValueError(f"Ván {len(pairs) + 1}: tỷ số {a}–{b} không hợp lệ. {rule}")
        pairs.append((a, b))
    if not pairs:
        raise ValueError("Cần ít nhất 1 ván đã đánh xong.")
    if len(pairs) > MAX_SETS:
        raise ValueError(f"Tối đa {MAX_SETS} ván một trận.")
    sets_a = sum(1 for a, b in pairs if a > b)
    sets_b = len(pairs) - sets_a
    if sets_a == sets_b:
        raise ValueError("Trận chưa có đội thắng (số ván thắng đang bằng nhau).")
    return {
        "set_scores": [list(p) for p in pairs],
        "sets_a": sets_a,
        "sets_b": sets_b,
        "winner": "A" if sets_a > sets_b else "B",
    }


def _blank_player() -> Dict[str, Any]:
    return {
        "rating": BASE_RATING,
        "peak": BASE_RATING,
        "matches": 0,
        "wins": 0,
        "losses": 0,
        "form": [],
        "last_played_at": None,
    }


def compute_ratings(matches: Iterable[Dict[str, Any]], k: int = K_FACTOR) -> Dict[str, Any]:
    """Replay matches (already in the order they were played) and return everyone's rating.

    Each match: {"id", "side_a": [member ids], "side_b": [member ids], "winner": "A"|"B",
    optional "played_at", optional "friendly"}. Returns {"players": {member_id: stats},
    "deltas": {match_id: {...}}} where a delta is {"a": points for side A, "b": points for
    side B, "rating_a"/"rating_b": side ratings before the match}.

    A friendly match ("giao hữu") gets a 0-point delta marked "friendly" and changes nobody's
    rating, match count, wins or form.
    """
    players: Dict[int, Dict[str, Any]] = {}
    deltas: Dict[Any, Dict[str, Any]] = {}

    def player(member_id: int) -> Dict[str, Any]:
        if member_id not in players:
            players[member_id] = _blank_player()
        return players[member_id]

    for match in matches:
        side_a = [int(m) for m in match["side_a"]]
        side_b = [int(m) for m in match["side_b"]]
        winner = match["winner"]
        before_a = [player(m)["rating"] for m in side_a]
        before_b = [player(m)["rating"] for m in side_b]
        if match.get("friendly"):
            deltas[match.get("id")] = {
                "a": 0,
                "b": 0,
                "rating_a": _round_half_up(team_rating(before_a)),
                "rating_b": _round_half_up(team_rating(before_b)),
                "friendly": True,
            }
            continue
        points_a = match_points(before_a, before_b, winner, k)
        deltas[match.get("id")] = {
            "a": points_a,
            "b": -points_a,
            "rating_a": _round_half_up(team_rating(before_a)),
            "rating_b": _round_half_up(team_rating(before_b)),
        }
        for side, points, won in ((side_a, points_a, winner == "A"), (side_b, -points_a, winner == "B")):
            for member_id in side:
                stats = player(member_id)
                stats["rating"] += points
                stats["peak"] = max(stats["peak"], stats["rating"])
                stats["matches"] += 1
                stats["wins" if won else "losses"] += 1
                stats["form"] = (stats["form"] + ["W" if won else "L"])[-FORM_LENGTH:]
                if match.get("played_at"):
                    stats["last_played_at"] = match["played_at"]

    for stats in players.values():
        stats["win_rate"] = round(100.0 * stats["wins"] / stats["matches"]) if stats["matches"] else 0
        stats["provisional"] = stats["matches"] < PROVISIONAL_MATCHES
    return {"players": players, "deltas": deltas}


def rated_only(matches: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The matches that count for Elo, wins, streaks and records (giao hữu left out)."""
    return [m for m in matches if not m.get("friendly")]


def leaderboard(players: Dict[int, Dict[str, Any]], names: Optional[Dict[int, str]] = None) -> List[Dict[str, Any]]:
    """Players who have played, best first (rating, then win rate, then more matches, then name)."""
    names = names or {}
    rows = [
        {"member_id": member_id, "name": names.get(member_id, ""), **stats}
        for member_id, stats in players.items()
        if stats["matches"] > 0
    ]
    rows.sort(key=lambda r: (-r["rating"], -r["win_rate"], -r["matches"], r["name"].lower(), r["member_id"]))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows


MIN_PAIR_MATCHES = 2  # a partner or opponent needs this many matches to be named "best"/"toughest"


def player_profile(matches: Iterable[Dict[str, Any]], deltas: Dict[Any, Dict[str, Any]], member_id: int) -> Dict[str, Any]:
    """One player's story from the replayed matches (same order as compute_ratings).

    Returns the rating after every match they played, partner and opponent records,
    singles/doubles records and streaks. Partners and opponents are member ids; the
    caller adds names.
    """
    member_id = int(member_id)
    rating = BASE_RATING
    history: List[Dict[str, Any]] = []
    partners: Dict[int, Dict[str, int]] = {}
    opponents: Dict[int, Dict[str, int]] = {}
    records = {"singles": {"played": 0, "wins": 0}, "doubles": {"played": 0, "wins": 0}}
    streak_kind, streak_len, best_win_streak = "", 0, 0
    for match in matches:
        if match.get("friendly"):
            continue  # giao hữu: not part of anyone's record
        side_a = [int(m) for m in match["side_a"]]
        side_b = [int(m) for m in match["side_b"]]
        if member_id in side_a:
            mine, theirs, key = side_a, side_b, "a"
        elif member_id in side_b:
            mine, theirs, key = side_b, side_a, "b"
        else:
            continue
        won = match["winner"] == key.upper()
        points = int(deltas[match.get("id")][key])
        rating += points
        history.append({"match_id": match.get("id"), "played_at": match.get("played_at"), "points": points, "rating": rating, "won": won})
        kind = "doubles" if len(mine) == 2 else "singles"
        records[kind]["played"] += 1
        records[kind]["wins"] += int(won)
        for pid in mine:
            if pid != member_id:
                rec = partners.setdefault(pid, {"played": 0, "wins": 0})
                rec["played"] += 1
                rec["wins"] += int(won)
        for oid in theirs:
            rec = opponents.setdefault(oid, {"played": 0, "wins": 0})
            rec["played"] += 1
            rec["wins"] += int(won)
        result = "W" if won else "L"
        streak_len = streak_len + 1 if result == streak_kind else 1
        streak_kind = result
        if result == "W":
            best_win_streak = max(best_win_streak, streak_len)

    def table(recs: Dict[int, Dict[str, int]]) -> List[Dict[str, Any]]:
        rows = [
            {"member_id": mid, **rec, "win_rate": round(100.0 * rec["wins"] / rec["played"]) if rec["played"] else 0}
            for mid, rec in recs.items()
        ]
        rows.sort(key=lambda r: (-r["played"], -r["win_rate"], r["member_id"]))
        return rows

    partner_rows, opponent_rows = table(partners), table(opponents)
    enough = lambda rows: [r for r in rows if r["played"] >= MIN_PAIR_MATCHES]  # noqa: E731
    best_partner = max(enough(partner_rows), key=lambda r: (r["win_rate"], r["wins"], -r["member_id"]), default=None)
    toughest = min(enough(opponent_rows), key=lambda r: (r["win_rate"], -r["played"], r["member_id"]), default=None)
    favourite = max(enough(opponent_rows), key=lambda r: (r["win_rate"], r["wins"], -r["member_id"]), default=None)
    if toughest and toughest["win_rate"] >= 50:
        toughest = None  # nobody they lose to more often than they win
    if favourite and favourite["win_rate"] <= 50:
        favourite = None  # nobody they beat more often than they lose to
    return {
        "history": history,
        "partners": partner_rows,
        "opponents": opponent_rows,
        "best_partner": best_partner,
        "toughest_opponent": toughest,
        "favourite_opponent": favourite,
        "records": records,
        "streak": {"kind": streak_kind, "length": streak_len},
        "best_win_streak": best_win_streak,
    }
