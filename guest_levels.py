"""Đợt 8.8 Trình khách theo số đông (pure functions).

After an evening, people who played with a guest press "đúng trình", "cao hơn" or
"thấp hơn" next to the level the app shows. Each vote names a level (the one shown, one
step up or one step down). The level the app shows is the most common of those, once
there are enough votes; until then the guest's own (or the host's) level, marked as such.
"""

from collections import Counter
from typing import Dict, Iterable, Optional

LEVEL_SCALE = ("Y", "TBY", "TB", "TB+", "TBK", "K")
VOTES = ("right", "higher", "lower")
MIN_VOTES = 3  # fewer votes than this: show the declared level, not the crowd's
VOTE_DAYS = 14  # voting stays open this many days after the play day
CROWD_DAYS = 365  # votes older than this no longer count

_STEP = {"right": 0, "higher": 1, "lower": -1}


def implied_level(shown: str, vote: str) -> str:
    """The level a vote stands for. With nothing shown, a vote is a level picked directly."""
    if vote in LEVEL_SCALE:
        return vote if shown not in LEVEL_SCALE else ""
    if vote not in _STEP or shown not in LEVEL_SCALE:
        return ""
    i = LEVEL_SCALE.index(shown) + _STEP[vote]
    return LEVEL_SCALE[max(0, min(len(LEVEL_SCALE) - 1, i))]


def crowd_level(levels: Iterable[str]) -> Optional[Dict[str, object]]:
    """Most common level among the votes ({level, votes, agree}); None below MIN_VOTES.
    A tie goes to the level nearest the middle vote."""
    vals = [lvl for lvl in levels if lvl in LEVEL_SCALE]
    if len(vals) < MIN_VOTES:
        return None
    counts = Counter(vals)
    top = max(counts.values())
    best = [lvl for lvl, c in counts.items() if c == top]
    if len(best) > 1:
        idx = sorted(LEVEL_SCALE.index(lvl) for lvl in vals)
        middle = idx[(len(idx) - 1) // 2]
        best.sort(key=lambda lvl: (abs(LEVEL_SCALE.index(lvl) - middle), LEVEL_SCALE.index(lvl)))
    level = best[0]
    return {"level": level, "votes": len(vals), "agree": counts[level]}
