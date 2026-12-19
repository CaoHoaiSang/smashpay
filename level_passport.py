"""Hộ chiếu trình độ (đợt 2, 19/12/2026, owner approved mockups P1–P3) — pure functions.

A player's level comes from what the app itself recorded, never from what they typed:
- Elo: the group where they hold a name and have played the most rated matches (≥ 5), read
  on that group's own scale (guest_levels.level_from_elo with the group's anchor);
- the crowd: the levels guests' votes implied when they visited other groups (≥ MIN_VOTES).
Their own pick is shown next to it but never moves it. Two sources that agree = "chắc chắn";
sources that disagree = a range ("TB – TB+"), shown to the host as such.
"""

from typing import Any, Dict, Iterable, Optional

from guest_levels import DEFAULT_ANCHOR, LEVEL_SCALE, LEVEL_STEP, MIN_VOTES, crowd_level

MIN_MATCHES = 5  # same as the "Mới" label next to Elo


def _idx(level: str) -> int:
    return LEVEL_SCALE.index(level)


def combine(elo_level: str, crowd: Optional[Dict[str, Any]], self_level: str = "") -> Dict[str, Any]:
    """{level, low, high, sure, sources, agree, label}. level is '' when the sources disagree
    (then low/high give the range) or when there is no source at all."""
    found = [lv for lv in (elo_level, (crowd or {}).get("level", "")) if lv in LEVEL_SCALE]
    if not found:
        return {"level": "", "low": "", "high": "", "sure": False, "sources": 0, "agree": 0, "label": ""}
    order = sorted(_idx(lv) for lv in found)
    low, high = LEVEL_SCALE[order[0]], LEVEL_SCALE[order[-1]]
    level = low if low == high else ""
    agree = sum(1 for lv in found if lv == level) + (1 if level and self_level == level else 0)
    return {
        "level": level,
        "low": low,
        "high": high,
        "sure": bool(level) and len(found) >= 2,
        "sources": len(found),
        "agree": agree,
        "label": level or f"{low} – {high}",
    }


def crowd(levels: Iterable[str]) -> Optional[Dict[str, Any]]:
    return crowd_level(list(levels))


def seed_rating(level: str, anchor: str = DEFAULT_ANCHOR) -> int:
    """The Elo a passport level stands for on a group's scale (1000 = the group's anchor)."""
    if level not in LEVEL_SCALE:
        return 1000
    base = anchor if anchor in LEVEL_SCALE else DEFAULT_ANCHOR
    return 1000 + (_idx(level) - _idx(base)) * LEVEL_STEP


def pairing_rating(rating: int, matches: int, passport_level: str, anchor: str) -> int:
    """Until a guest has MIN_MATCHES rated matches here, pairing starts them from their passport
    level instead of 1000 (what they won or lost here still moves them)."""
    if matches >= MIN_MATCHES or passport_level not in LEVEL_SCALE:
        return int(rating)
    return seed_rating(passport_level, anchor) + int(rating) - 1000


__all__ = ["MIN_MATCHES", "MIN_VOTES", "combine", "crowd", "seed_rating", "pairing_rating"]
