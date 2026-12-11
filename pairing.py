"""Balanced court rotation for one evening (pure functions, no DB).

Given who is at the venue, their group Elo ratings and what already happened this
evening, plan_round() picks who plays the next round and how they pair up:

1. Who plays: people who sat out the most so far go first, then those who played
   the fewest games, then a random tie-break. Everyone else waits on the bench.
2. Which court: players are sorted by rating and taken in blocks (court 1 gets the
   strongest block), so each match is between people of a similar level. A small
   random wobble (re-roll) lets the club get a different but still fair line-up.
3. Who partners whom (doubles): of the three ways to split four people, choose the
   one with the closest team averages, with a penalty for partners who already
   played together tonight.
"""

import random
from itertools import combinations
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from rating import BASE_RATING, expected_score

# Points of rating difference a repeated partnership "costs" when choosing a split.
REPEAT_PARTNER_PENALTY = 60
# Re-roll wobble added to ratings before courts are formed (keeps levels close).
REROLL_WOBBLE = 45
MAX_COURTS = 8


def _pair_key(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a <= b else (b, a)


def _partner_counts(partners: Iterable[Sequence[int]]) -> Dict[Tuple[int, int], int]:
    counts: Dict[Tuple[int, int], int] = {}
    for pair in partners or []:
        if len(pair) != 2:
            continue
        a, b = int(pair[0]), int(pair[1])
        if a == b:
            continue
        key = _pair_key(a, b)
        counts[key] = counts.get(key, 0) + 1
    return counts


def _avg(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def best_doubles_split(
    four: Sequence[Dict[str, Any]], repeats: Dict[Tuple[int, int], int], rng: Optional[random.Random] = None
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], float]:
    """Split four players into two pairs: closest averages, avoiding repeat partners."""
    ids = [0, 1, 2, 3]
    options = []
    for first in combinations(ids[1:], 1):
        side_a = [0, first[0]]
        side_b = [i for i in ids if i not in side_a]
        a = [four[i] for i in side_a]
        b = [four[i] for i in side_b]
        gap = abs(_avg([p["rating"] for p in a]) - _avg([p["rating"] for p in b]))
        repeat = repeats.get(_pair_key(a[0]["id"], a[1]["id"]), 0) + repeats.get(_pair_key(b[0]["id"], b[1]["id"]), 0)
        options.append((gap + REPEAT_PARTNER_PENALTY * repeat, a, b))
    best = min(cost for cost, _, _ in options)
    # Re-rolls may pick any split that is (almost) as good as the best one.
    near = [opt for opt in options if opt[0] <= best + (12 if rng else 0)]
    cost, side_a, side_b = rng.choice(near) if rng and len(near) > 1 else min(options, key=lambda o: o[0])
    return side_a, side_b, cost


def _court_payload(index: int, side_a: List[Dict[str, Any]], side_b: List[Dict[str, Any]]) -> Dict[str, Any]:
    rating_a = _avg([p["rating"] for p in side_a])
    rating_b = _avg([p["rating"] for p in side_b])
    chance_a = expected_score(rating_a, rating_b)
    return {
        "court": index,
        "side_a": side_a,
        "side_b": side_b,
        "rating_a": int(round(rating_a)),
        "rating_b": int(round(rating_b)),
        "win_a": int(round(100 * chance_a)),
        "win_b": 100 - int(round(100 * chance_a)),
    }


def plan_round(
    players: Sequence[Dict[str, Any]],
    courts: int,
    mode: str = "doubles",
    sat_out: Optional[Dict[int, int]] = None,
    played: Optional[Dict[int, int]] = None,
    partners: Optional[Iterable[Sequence[int]]] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Plan one round. players: [{"id", "rating", ...any extra fields kept}].

    Returns {"courts": [...], "bench": [...], "courts_used", "per_court", "note"}.
    With no seed the plan is deterministic (ties broken by id); a seed gives a fair re-roll.
    """
    per_court = 2 if mode == "singles" else 4
    sat_out = {int(k): int(v) for k, v in (sat_out or {}).items()}
    played = {int(k): int(v) for k, v in (played or {}).items()}
    repeats = _partner_counts(partners or [])
    rng = random.Random(seed) if seed is not None else None

    people = []
    seen = set()
    for p in players:
        pid = int(p["id"])
        if pid in seen:
            continue
        seen.add(pid)
        people.append({**p, "id": pid, "rating": float(p.get("rating") or BASE_RATING)})

    courts = max(0, min(int(courts or 0), MAX_COURTS, len(people) // per_court))
    note = ""
    if courts == 0:
        need = per_court
        note = f"Cần ít nhất {need} người để xếp {'đánh đơn' if per_court == 2 else 'đánh đôi'}."
        return {"courts": [], "bench": people, "courts_used": 0, "per_court": per_court, "note": note}

    def tiebreak(p: Dict[str, Any]) -> float:
        return rng.random() if rng else p["id"]

    order = sorted(people, key=lambda p: (-sat_out.get(p["id"], 0), played.get(p["id"], 0), tiebreak(p)))
    slots = courts * per_court
    playing, bench = order[:slots], order[slots:]

    def level(p: Dict[str, Any]) -> float:
        wobble = rng.uniform(-REROLL_WOBBLE, REROLL_WOBBLE) if rng else 0.0
        return p["rating"] + wobble

    keyed = sorted(playing, key=lambda p: (-level(p), p["id"]))
    plan = []
    for index in range(courts):
        block = keyed[index * per_court : (index + 1) * per_court]
        if per_court == 2:
            side_a, side_b = [block[0]], [block[1]]
        else:
            side_a, side_b, _ = best_doubles_split(block, repeats, rng)
        plan.append(_court_payload(index + 1, side_a, side_b))

    bench.sort(key=lambda p: (-p["rating"], p["id"]))
    return {"courts": plan, "bench": bench, "courts_used": courts, "per_court": per_court, "note": note}
