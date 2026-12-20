"""Môn chơi của nhóm (đợt 3, mẫu PB1–PB5; công tắc `multi_sport`, tắt sẵn).

Pure helpers: which sports a group plays, and whether a finished pickleball game is a real score.
Badminton stays the default everywhere: a group with no choice saved plays badminton only, and a
match saved without a sport is a badminton match.
"""
from typing import Any, Iterable, List

BADMINTON = "badminton"
PICKLEBALL = "pickleball"
SPORTS = (BADMINTON, PICKLEBALL)
LABELS = {BADMINTON: "Cầu lông", PICKLEBALL: "Pickleball"}
# Pickleball games: 11 (most play), 15 or 21 in some events; always win by 2, no cap.
PICKLEBALL_TARGETS = (11, 15, 21)


def clean_sports(raw: Any) -> List[str]:
    """Known sports in a stable order, at least one; nothing known = badminton only."""
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",")]
    seen = []
    for item in raw if isinstance(raw, (list, tuple)) else []:
        key = str(item or "").strip().lower()
        if key in SPORTS and key not in seen:
            seen.append(key)
    ordered = [s for s in SPORTS if s in seen]
    return ordered or [BADMINTON]


def stored(sports: Iterable[str]) -> str:
    """What goes in groups.sports: '' for the default (badminton only)."""
    clean = clean_sports(list(sports))
    return "" if clean == [BADMINTON] else ",".join(clean)


def clean_sport(raw: Any) -> str:
    key = str(raw or "").strip().lower()
    return key if key in SPORTS else BADMINTON


def pickleball_game_valid(a: int, b: int, points: int = 0) -> bool:
    """A finished pickleball game: the winner reached the target and leads by 2; after the
    target it ends exactly 2 ahead (13–11, 16–14…). No cap. points 0 = any of 11 / 15 / 21."""
    a, b = int(a), int(b)
    if a == b or min(a, b) < 0:
        return False
    if points == 0:
        return any(pickleball_game_valid(a, b, t) for t in PICKLEBALL_TARGETS)
    if points not in PICKLEBALL_TARGETS:
        return False
    winner, loser = max(a, b), min(a, b)
    if winner < points or winner - loser < 2:
        return False
    return winner == points or winner - loser == 2


def pickleball_rule(points: int) -> str:
    if points in PICKLEBALL_TARGETS:
        return f"Ván pickleball tới {points}, phải hơn 2 điểm (VD {points}–{points - 2}, {points + 2}–{points})."
    return "Ván pickleball tới 11, 15 hoặc 21 và phải hơn 2 điểm."
