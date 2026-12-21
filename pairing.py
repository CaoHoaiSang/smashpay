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
4. Host rules (doubles, Đợt 8.4): "luôn chung đội" pairs play or wait together and are
   always partners; "không chung đội" pairs are never partners (they may face each
   other). A rule that cannot be kept is reported in `note`, never silently broken.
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


def _split_allowed(side_a, side_b, mates: Dict[int, int], apart: set) -> bool:
    four = {p["id"] for p in side_a} | {p["id"] for p in side_b}
    for side in (side_a, side_b):
        ids = [p["id"] for p in side]
        if _pair_key(ids[0], ids[1]) in apart:
            return False
        for pid in ids:
            mate = mates.get(pid)
            if mate is not None and mate in four and mate not in ids:
                return False
    return True


def best_doubles_split(
    four: Sequence[Dict[str, Any]],
    repeats: Dict[Tuple[int, int], int],
    rng: Optional[random.Random] = None,
    mates: Optional[Dict[int, int]] = None,
    apart: Optional[set] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], float]:
    """Split four players into two pairs: closest averages, avoiding repeat partners.
    With host rules, only splits that keep them are considered; if none does, the cost
    is infinite (the caller then moves people between courts or reports it)."""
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
    if mates or apart:
        kept = [o for o in options if _split_allowed(o[1], o[2], mates or {}, apart or set())]
        if not kept:
            # Pinned partners are the stronger promise: keep them, report the rest.
            pool = [o for o in options if _split_allowed(o[1], o[2], mates or {}, set())] or options
            cost, a, b = min(pool, key=lambda o: o[0])
            return a, b, float("inf")
        options = kept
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


def _rules(people: List[Dict[str, Any]], together, apart) -> Tuple[Dict[int, int], set, List[str]]:
    """Host rules among the people here: {id: mate} for "luôn chung đội", a set of pair keys
    for "không chung đội", and notes for rules that contradict each other."""
    here = {p["id"]: p for p in people}
    name = lambda pid: str(here[pid].get("name") or f"#{pid}")  # noqa: E731
    apart_keys = set()
    for pair in apart or []:
        a, b = int(pair[0]), int(pair[1])
        if a != b and a in here and b in here:
            apart_keys.add(_pair_key(a, b))
    mates: Dict[int, int] = {}
    notes: List[str] = []
    for pair in together or []:
        a, b = int(pair[0]), int(pair[1])
        if a == b or a not in here or b not in here:
            continue
        if _pair_key(a, b) in apart_keys:
            notes.append(f"{name(a)} và {name(b)} vừa ghim chung đội vừa tách — bỏ qua cả hai.")
            apart_keys.discard(_pair_key(a, b))
            continue
        if a in mates or b in mates:
            taken = a if a in mates else b
            notes.append(f"{name(taken)} đã ghim chung đội với {name(mates[taken])}, không ghim thêm với người khác được.")
            continue
        mates[a], mates[b] = b, a
    return mates, apart_keys, notes


def _fix_blocks(blocks: List[List[Dict[str, Any]]], repeats, rng, mates, apart) -> List[int]:
    """Swap single players (not in a pinned pair) between courts until every court has a
    split that keeps the rules. Returns the indexes of courts still breaking a rule."""
    def cost(block):
        return best_doubles_split(block, repeats, None, mates, apart)[2]

    for index in range(len(blocks)):
        if cost(blocks[index]) != float("inf"):
            continue
        best = None
        for other in range(len(blocks)):
            if other == index:
                continue
            for i, p in enumerate(blocks[index]):
                if p["id"] in mates:
                    continue
                for j, q in enumerate(blocks[other]):
                    if q["id"] in mates:
                        continue
                    mine, theirs = list(blocks[index]), list(blocks[other])
                    mine[i], theirs[j] = q, p
                    total = cost(mine) + cost(theirs)
                    if total != float("inf") and (best is None or total < best[0]):
                        best = (total, other, mine, theirs)
        if best:
            _, other, mine, theirs = best
            blocks[index], blocks[other] = mine, theirs
    return [i for i, block in enumerate(blocks) if cost(block) == float("inf")]


def _ease_repeats(blocks: List[List[Dict[str, Any]]], repeats, mates, apart) -> None:
    """A pinned pair leaves the two across the net only each other: with the same four on that
    court they partnered round after round. Trade one player with another court when that
    breaks a repeated pair without making the games clearly less even."""

    def cost(block):
        ratings = [p["rating"] for p in block]
        return best_doubles_split(block, repeats, None, mates, apart)[2] + 0.25 * (max(ratings) - min(ratings))

    def repeated(block):
        a, b, _ = best_doubles_split(block, repeats, None, mates, apart)
        return any(repeats.get(_pair_key(s[0]["id"], s[1]["id"]), 0) and mates.get(s[0]["id"]) != s[1]["id"] for s in (a, b))

    for index in range(len(blocks)):
        if not repeated(blocks[index]):
            continue
        best = None
        for other in range(len(blocks)):
            if other == index:
                continue
            now = cost(blocks[index]) + cost(blocks[other])
            for i, p in enumerate(blocks[index]):
                for j, q in enumerate(blocks[other]):
                    if p["id"] in mates or q["id"] in mates:
                        continue
                    mine, theirs = list(blocks[index]), list(blocks[other])
                    mine[i], theirs[j] = q, p
                    gain = now - cost(mine) - cost(theirs)
                    if gain > 0 and (best is None or gain > best[0]):
                        best = (gain, other, mine, theirs)
        if best:
            _, other, mine, theirs = best
            blocks[index], blocks[other] = mine, theirs


def plan_round(
    players: Sequence[Dict[str, Any]],
    courts: int,
    mode: str = "doubles",
    sat_out: Optional[Dict[int, int]] = None,
    played: Optional[Dict[int, int]] = None,
    partners: Optional[Iterable[Sequence[int]]] = None,
    seed: Optional[int] = None,
    together: Optional[Iterable[Sequence[int]]] = None,
    apart: Optional[Iterable[Sequence[int]]] = None,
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
    mates, apart_keys, notes = _rules(people, together, apart) if per_court == 4 else ({}, set(), [])
    by_id = {p["id"]: p for p in people}

    def level(p: Dict[str, Any]) -> float:
        wobble = rng.uniform(-REROLL_WOBBLE, REROLL_WOBBLE) if rng else 0.0
        return p["rating"] + wobble

    if not mates and not apart_keys:
        playing, bench = order[:slots], order[slots:]
        keyed = sorted(playing, key=lambda p: (-level(p), p["id"]))
        blocks = [keyed[i * per_court : (i + 1) * per_court] for i in range(courts)]
        if notes:
            note = " ".join(notes)
    else:
        # Pinned pairs go on court (or wait) together, as one unit.
        units: List[List[Dict[str, Any]]] = []
        taken = set()
        for p in order:
            if p["id"] in taken:
                continue
            unit = [p] if p["id"] not in mates else [p, by_id[mates[p["id"]]]]
            taken.update(q["id"] for q in unit)
            units.append(unit)
        chosen: List[List[Dict[str, Any]]] = []
        filled = 0
        for unit in units:
            if filled + len(unit) <= slots:
                chosen.append(unit)
                filled += len(unit)
            if filled == slots:
                break
        while filled % per_court:
            filled -= len(chosen.pop())
        courts = filled // per_court
        if courts == 0:
            note = "Chưa đủ người để xếp sân mà vẫn giữ các cặp đã ghim."
            return {"courts": [], "bench": people, "courts_used": 0, "per_court": per_court, "note": note}
        on_court = {p["id"] for unit in chosen for p in unit}
        bench = [p for p in order if p["id"] not in on_court]
        # Strongest units first; a pair that does not fit the court being filled waits for the next one.
        pending = sorted(chosen, key=lambda u: (-_avg([level(p) for p in u]), u[0]["id"]))
        blocks, current = [], []
        while pending:
            space = per_court - len(current)
            pick = next(i for i, u in enumerate(pending) if len(u) <= space)
            current += pending.pop(pick)
            if len(current) == per_court:
                blocks.append(current)
                current = []
        broken = _fix_blocks(blocks, repeats, rng, mates, apart_keys)
        if not broken:
            _ease_repeats(blocks, repeats, mates, apart_keys)
        for index in broken:
            names = ", ".join(str(p.get("name") or p["id"]) for p in blocks[index])
            notes.append(f"Sân {index + 1} ({names}): không tách được hết các cặp “không chung đội” — đổi người giúp nhé.")
        note = " ".join(notes)

    plan = []
    for index, block in enumerate(blocks):
        if per_court == 2:
            side_a, side_b = [block[0]], [block[1]]
        else:
            side_a, side_b, _ = best_doubles_split(block, repeats, rng, mates, apart_keys)
        plan.append(_court_payload(index + 1, side_a, side_b))

    bench.sort(key=lambda p: (-p["rating"], p["id"]))
    return {"courts": plan, "bench": bench, "courts_used": len(plan), "per_court": per_court, "note": note}
