"""Giải mở có lệ phí (open tournament with an entry fee). Pure functions, no database.

An organiser (any SmashPay group) opens a tournament with a few events (Đôi nam, Đơn nữ...),
shares /?giai=<token>, and players from anywhere register a pair or a single player.
The fee goes by VietQR straight to one member's bank account (the app never holds money);
the organiser ticks who paid (or SePay marks it). Then each event is drawn into a knockout
bracket (tournament.build_knockout): the organiser's seeds first, everyone else by lot.

Monetisation: a tournament takes `free_entries` registrations for free; past that the
organiser pays a one-off price to the site owner to unlock it (pro.tour_price).
"""

import random
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Tuple

from tournament import bracket_size, build_knockout

MAX_EVENTS = 8
MAX_ENTRIES = 512  # per tournament, all events together
MIN_DRAW = 2
MAX_DRAW = 64


def name_key(name: str) -> str:
    """Compare names the way people type them: no accents, case or extra spaces."""
    text = unicodedata.normalize("NFD", str(name or "")).replace("đ", "d").replace("Đ", "D")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.lower().split())


def entry_key(kind: str, player1: str, player2: str = "") -> str:
    """The same pair registered twice (in any order, any accents) has the same key."""
    names = [name_key(player1)]
    if kind == "doubles":
        names.append(name_key(player2))
    return "|".join(sorted(names))


def entry_name(entry: Dict[str, Any]) -> str:
    p2 = str(entry.get("player2") or "").strip()
    return f"{entry['player1']} & {p2}" if p2 else str(entry["player1"])


def split_entries(entries: Sequence[Dict[str, Any]], max_entries: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(in the draw, waiting list) in registration order; 0 places = no limit."""
    ordered = sorted(entries, key=lambda e: (str(e.get("created_at") or ""), int(e["id"])))
    if max_entries <= 0:
        return list(ordered), []
    return list(ordered[:max_entries]), list(ordered[max_entries:])


def cap_state(count: int, free_entries: int, price: int, unlocked: bool) -> Dict[str, Any]:
    """How many registrations the tournament may still take before it needs unlocking.
    free_entries 0 or price 0 means the owner does not sell unlocks: no limit."""
    selling = free_entries > 0 and price > 0
    limited = selling and not unlocked
    return {
        "selling": selling,
        "limit": free_entries if limited else 0,
        "left": max(0, free_entries - count) if limited else None,
        "blocked": limited and count >= free_entries,
        "near": limited and count >= max(1, free_entries - 4),
    }


def draw_teams(entries: Sequence[Dict[str, Any]], rng: Optional[random.Random] = None) -> List[Dict[str, Any]]:
    """Teams for build_knockout: seeded entries first (seed 1 best), the rest in a random
    order (bốc thăm). The rating is only an ordering key."""
    rng = rng or random.Random()
    seeded = sorted((e for e in entries if e.get("seed")), key=lambda e: (int(e["seed"]), int(e["id"])))
    others = [e for e in entries if not e.get("seed")]
    rng.shuffle(others)
    ordered = seeded + others
    total = len(ordered)
    return [{"id": int(e["id"]), "members": [], "rating": total - index} for index, e in enumerate(ordered)]


def check_draw_size(count: int) -> None:
    if count < MIN_DRAW:
        raise ValueError(f"Cần ít nhất {MIN_DRAW} đăng ký để bốc thăm.")
    if count > MAX_DRAW:
        raise ValueError(f"Mỗi nội dung tối đa {MAX_DRAW} đăng ký (đang {count}) — tách thành 2 nội dung nhé.")


def make_bracket(entries: Sequence[Dict[str, Any]], third_place: bool, rng: Optional[random.Random] = None) -> Dict[str, Any]:
    check_draw_size(len(entries))
    teams = draw_teams(entries, rng)
    return {"teams": teams, "matches": build_knockout(teams, third_place), "size": bracket_size(len(teams))}


def pay_cover(entries: Sequence[Dict[str, Any]], amount: int) -> Tuple[List[int], int]:
    """Entries one transfer pays for, in the given order (the coded entry first): whole
    fees only, stopping at the first that no longer fits. Returns (ids, amount used)."""
    ids: List[int] = []
    used = 0
    for e in entries:
        fee = int(e.get("fee") or 0)
        if fee <= 0 or used + fee > amount:
            break
        ids.append(int(e["id"]))
        used += fee
    return ids, used
