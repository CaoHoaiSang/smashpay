"""Giải mở có lệ phí (open tournament with an entry fee). Pure functions, no database.

An organiser (any SmashPay group) opens a tournament with a few events (Đôi nam, Đơn nữ...),
shares /?giai=<token>, and players from anywhere register a pair or a single player.
The fee goes by VietQR straight to one member's bank account (the app never holds money);
the organiser ticks who paid (or SePay marks it). Then each event is drawn into a knockout
bracket (tournament.build_knockout): the organiser's seeds first, everyone else by lot.

An event can also start with groups (vòng bảng): teams are dealt into groups like cards
(snake order, so seed 1 and seed 2 land in different groups), each group plays a round
robin, and the best one or two of every group go on to a knockout bracket. That bracket is
built at draw time with "Nhất bảng A" style placeholders, so everyone sees the path; the
places fill in as each group finishes (two teams of one group can only meet late).

`plan_schedule` puts every drawn match of the tournament on a court and a time slot.

Monetisation: a tournament takes `free_entries` registrations for free; past that the
organiser pays a one-off price to the site owner to unlock it (pro.tour_price).
"""

import random
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Tuple

from tournament import bracket_size, build_knockout, is_scored, round_robin, seed_order, standings, sync_knockout

MAX_EVENTS = 8
MAX_ENTRIES = 512  # per tournament, all events together
MIN_DRAW = 2
MAX_DRAW = 64

KNOCKOUT_FORMAT = "knockout"
GROUPS_FORMAT = "groups"
MAX_GROUPS = 16
GROUP_MIN = 3  # teams per group
GROUP_MAX = 8
PLACE_NAMES = {1: "Nhất", 2: "Nhì"}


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


# ---------- Groups, then knockout (vòng bảng → loại trực tiếp) ----------


def group_letter(index: int) -> str:
    return chr(ord("A") + index)


def suggest_groups(count: int, advance: int = 1) -> int:
    """About 4 teams a group, preferring 2/4/8/16 groups so the knockout needs no byes."""
    fits = [g for g in range(1, MAX_GROUPS + 1) if GROUP_MIN * g <= count <= GROUP_MAX * g and g * advance >= 2]
    if not fits:
        return 0
    return min(fits, key=lambda g: (abs(count / g - 4), g & (g - 1) != 0, g))


def check_groups(count: int, groups: int, advance: int) -> None:
    if advance not in (1, 2):
        raise ValueError("Mỗi bảng lấy 1 hoặc 2 đội đi tiếp.")
    if groups < 1 or groups > MAX_GROUPS:
        raise ValueError(f"Chia từ 1 đến {MAX_GROUPS} bảng.")
    if groups * advance < 2:
        raise ValueError("Cần ít nhất 2 đội vào vòng loại trực tiếp — lấy 2 đội mỗi bảng hoặc chia thêm bảng.")
    if count < GROUP_MIN * groups:
        raise ValueError(f"{count} đội chỉ đủ chia {max(1, count // GROUP_MIN)} bảng (mỗi bảng ít nhất {GROUP_MIN} đội).")
    if count > GROUP_MAX * groups:
        raise ValueError(f"Mỗi bảng tối đa {GROUP_MAX} đội — {count} đội cần ít nhất {-(-count // GROUP_MAX)} bảng.")


def deal_groups(team_ids: Sequence[int], groups: int) -> List[List[int]]:
    """Snake order (A B C D D C B A ...): the strongest teams land in different groups."""
    buckets: List[List[int]] = [[] for _ in range(groups)]
    for index, team_id in enumerate(team_ids):
        row, col = divmod(index, groups)
        buckets[col if row % 2 == 0 else groups - 1 - col].append(int(team_id))
    return buckets


def group_matches(groups: Sequence[Sequence[int]]) -> List[Dict[str, Any]]:
    """Round robin inside each group, numbered lượt by lượt across groups (order of play)."""
    plans = [round_robin(len(ids)) for ids in groups]
    matches: List[Dict[str, Any]] = []
    for r in range(max((len(p) for p in plans), default=0)):
        for g, ids in enumerate(groups):
            if r >= len(plans[g]):
                continue
            for a, b in plans[g][r]:
                matches.append(
                    {"no": len(matches) + 1, "round": r + 1, "stage": "group", "group": g, "a": ids[a], "b": ids[b], "score_a": None, "score_b": None}
                )
    return matches


def _meet_round(pos: Dict[int, int], s1: int, s2: int) -> int:
    """Earliest knockout round in which two seeds can meet (1 = first round)."""
    return (pos[s1] ^ pos[s2]).bit_length()


def qualifier_seeds(groups: int, advance: int) -> Dict[str, int]:
    """Knockout seed for each qualifier ("A1" = winner of group A). Winners take seeds
    1..groups (so they get the byes); runners-up are placed so that they meet their own
    group's winner as late as possible, never in the first round when it can be avoided."""
    seeds = {f"{group_letter(g)}1": g + 1 for g in range(groups)}
    if advance < 2:
        return seeds
    size = bracket_size(groups * 2)
    pos = {seed: index for index, seed in enumerate(seed_order(size))}
    free = list(range(groups + 1, groups * 2 + 1))
    assign: Dict[int, int] = {}
    for g in range(groups):
        best = max(free, key=lambda s: (_meet_round(pos, g + 1, s), -s))
        assign[g] = best
        free.remove(best)

    def quality(a: Dict[int, int]) -> List[int]:
        return sorted(_meet_round(pos, g + 1, a[g]) for g in range(groups))

    improved = True
    while improved:
        improved = False
        for i in range(groups):
            for j in range(i + 1, groups):
                swapped = dict(assign)
                swapped[i], swapped[j] = assign[j], assign[i]
                if quality(swapped) > quality(assign):
                    assign, improved = swapped, True
    seeds.update({f"{group_letter(g)}2": assign[g] for g in range(groups)})
    return seeds


def qualifier_label(code: str) -> str:
    """"B2" -> "Nhì bảng B"."""
    return f"{PLACE_NAMES.get(int(code[1:]), 'Hạng ' + code[1:])} bảng {code[0]}"


def make_group_bracket(
    entries: Sequence[Dict[str, Any]], groups: int, advance: int, third_place: bool, rng: Optional[random.Random] = None
) -> Dict[str, Any]:
    check_draw_size(len(entries))
    groups = groups or suggest_groups(len(entries), advance)
    check_groups(len(entries), groups, advance)
    teams = draw_teams(entries, rng)
    dealt = deal_groups([t["id"] for t in teams], groups)
    first = group_matches(dealt)
    seeds = qualifier_seeds(groups, advance)
    by_seed = {seed: code for code, seed in seeds.items()}
    # Placeholder teams -1, -2 ... stand for seeds 1, 2 ... until the groups are played.
    ko = build_knockout([{"id": -seed, "rating": len(seeds) - seed + 1} for seed in by_seed], third_place)
    for m in ko:
        m["no"] = int(m["no"]) + len(first)
        for side in ("a", "b"):
            if m.get(side) is not None and int(m[side]) < 0:
                m[f"{side}_src"] = by_seed[-int(m[side])]
                m[side] = None
    return {
        "format": GROUPS_FORMAT,
        "teams": teams,
        "groups": dealt,
        "advance": advance,
        "group_matches": first,
        "matches": ko,
        "size": bracket_size(len(seeds)),
    }


def group_tables(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per group: standings (BWF order, tournament.standings) and whether it is complete.
    Team ids are entry ids, unique across tours, so they alone seed the drawing of lots."""
    out = []
    for g, ids in enumerate(data.get("groups") or []):
        mine = [m for m in data.get("group_matches") or [] if int(m.get("group", -1)) == g]
        out.append(
            {
                "index": g,
                "name": group_letter(g),
                "rows": standings([{"id": i} for i in ids], mine),
                "done": bool(mine) and all(is_scored(m) for m in mine),
                "matches": mine,
            }
        )
    return out


def sync_bracket(data: Dict[str, Any]) -> Dict[str, Any]:
    """Fill knockout places from finished groups (an unfinished group leaves its places
    open), then move knockout winners on. Plain knockout brackets only do the second."""
    if data.get("format") == GROUPS_FORMAT:
        advance = int(data.get("advance") or 1)
        known: Dict[str, Optional[int]] = {}
        for table in group_tables(data):
            for place in range(1, advance + 1):
                row = table["rows"][place - 1] if table["done"] and len(table["rows"]) >= place else None
                known[f"{table['name']}{place}"] = int(row["team_id"]) if row else None
        for m in data["matches"]:
            for side in ("a", "b"):
                code = m.get(f"{side}_src")
                if code:
                    m[side] = known.get(code)
    data["matches"] = sync_knockout(data["matches"])
    return data


def all_matches(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(data.get("group_matches") or []) + list(data.get("matches") or [])


def group_lock(data: Dict[str, Any], group: int) -> List[int]:
    """Knockout matches already scored with a team that came from this group: clear those
    first, or the group result would change who played them."""
    letter = group_letter(group)
    return sorted(
        int(m["no"])
        for m in data.get("matches") or []
        if is_scored(m) and any(str(m.get(f"{side}_src") or "").startswith(letter) for side in ("a", "b"))
    )


# ---------- Court schedule (lịch thi đấu) ----------


def _clash(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    # Matches of one knockout round of one event never share a team, even when the
    # teams are still unknown (both sides "could be" someone from group A).
    if a.get("lane") is not None and a.get("lane") == b.get("lane"):
        return False
    return bool(a["people"] & b["people"])


def plan_schedule(jobs: Sequence[Dict[str, Any]], courts: int) -> Dict[Any, Tuple[int, int]]:
    """List scheduling on `courts` courts in fixed time slots. Each job is
    {"key", "deps": [keys that must finish first], "people": set, "prio": tuple, "lane"}.
    Nobody plays two matches at once; where possible nobody plays two slots in a row.
    Returns {key: (slot, court)} counted from 0."""
    courts = max(1, int(courts))
    pending = sorted(jobs, key=lambda j: j["prio"])
    placed: Dict[Any, Tuple[int, int]] = {}
    rested: frozenset = frozenset()
    slot = 0
    while pending:
        chosen: List[Dict[str, Any]] = []
        for strict in (True, False):
            for job in pending:
                if len(chosen) >= courts:
                    break
                if job in chosen or any(_clash(job, c) for c in chosen):
                    continue
                if any(d not in placed or placed[d][0] >= slot for d in job["deps"]):
                    continue
                if strict and job["people"] & rested:
                    continue
                chosen.append(job)
        if not chosen:
            break  # what is left waits on a match that can never be placed
        for court, job in enumerate(chosen):
            placed[job["key"]] = (slot, court)
        keys = {job["key"] for job in chosen}
        pending = [job for job in pending if job["key"] not in keys]
        rested = frozenset().union(*(job["people"] for job in chosen))
        slot += 1
    return placed


def slot_time(start: str, slot: int, minutes: int) -> str:
    """"07:30" + 3 slots of 20 minutes -> "08:30"; empty when the start time is unknown."""
    try:
        hours, mins = (int(x) for x in str(start).split(":"))
    except ValueError:
        return ""
    total = hours * 60 + mins + slot * max(1, int(minutes))
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


# ---------- Báo VĐV khi đã đóng trang (Web Push, 12/2026) ----------
# Two kinds, each sent once per match: "call" when a referee calls the match to a court, and
# "soon" when fewer matches are waiting before it than there are courts (so it goes on within
# about one match). "soon" needs a court schedule; "call" does not.


def player_alerts(rows: Sequence[Dict[str, Any]], mine: Sequence[int], courts: int, minutes: int) -> List[Dict[str, Any]]:
    """rows: every match of the tournament as the public page shows it (no, event_id,
    event_name, round_name, a, b, a_name, b_name, a_hint, b_hint, score_a, called_court,
    order, court, time). mine: the entry ids registered from one phone."""
    own = {int(e) for e in mine}
    open_rows = [r for r in rows if r.get("score_a") is None]
    playing = {int(r[side]) for r in open_rows if r.get("called_court") for side in ("a", "b") if r.get(side) is not None}
    waiting = sorted((r for r in open_rows if not r.get("called_court") and r.get("order") is not None), key=lambda r: r["order"])
    out: Dict[str, Dict[str, Any]] = {}

    def who(r: Dict[str, Any], side: str) -> str:
        return str(r.get(f"{side}_name") or r.get(f"{side}_hint") or "")

    def rival(r: Dict[str, Any], entry: int) -> str:
        return who(r, "b") if r.get("a") == entry else who(r, "a")

    for r in open_rows:
        if not r.get("called_court"):
            continue
        for entry in own:
            if entry in (r.get("a"), r.get("b")):
                key = f"call:{r['event_id']}:{r['no']}:{r['called_court']}"
                out[key] = {
                    "key": key,
                    "kind": "call",
                    "court": int(r["called_court"]),
                    "me": who(r, "a") if r.get("a") == entry else who(r, "b"),
                    "rival": rival(r, entry),
                    "event_name": r.get("event_name") or "",
                    "round_name": r.get("round_name") or "",
                }
    for entry in own - playing:
        nxt = next((r for r in waiting if entry in (r.get("a"), r.get("b"))), None)
        if nxt is None:
            continue
        ahead = sum(1 for r in waiting if r["order"] < nxt["order"])
        if ahead >= max(1, int(courts or 0)):
            continue
        key = f"soon:{nxt['event_id']}:{nxt['no']}"
        out.setdefault(
            key,
            {
                "key": key,
                "kind": "soon",
                "ahead": ahead,
                "wait_minutes": ((ahead + max(1, int(courts or 1)) - 1) // max(1, int(courts or 1))) * int(minutes or 20) if ahead else 0,
                "court": nxt.get("court"),
                "time": nxt.get("time") or "",
                "rival": rival(nxt, entry),
                "event_name": nxt.get("event_name") or "",
                "round_name": nxt.get("round_name") or "",
            },
        )
    return list(out.values())


def alert_message(alert: Dict[str, Any], title: str, url: str) -> Dict[str, Any]:
    """The notification for one alert. No links but the tournament's own page."""
    where = f"{alert['event_name']} · {alert['round_name']}".strip(" ·")
    if alert["kind"] == "call":
        body = f"{alert['me']} gặp {alert['rival']}" if alert.get("rival") else alert.get("me") or ""
        return {
            "title": f"🏸 Mời bạn vào Sân {alert['court']} ngay!",
            "body": f"{body} · {where}".strip(" ·")[:180],
            "tag": "ot-" + alert["key"].replace(":", "-"),
            "url": url,
        }
    lead = (
        "Bạn là trận kế tiếp — khởi động nhé!"
        if not alert["ahead"]
        else f"Còn {alert['ahead']} trận trước bạn (~{alert['wait_minutes']} phút)."
    )
    bits = [lead]
    if alert.get("court"):
        bits.append(f"Dự kiến Sân {alert['court']}")
    if alert.get("rival"):
        bits.append(f"gặp {alert['rival']}")
    return {
        "title": f"⏱ Sắp tới trận của bạn · {title}"[:80],
        "body": (" · ".join(bits) + (f" · {where}" if where else ""))[:180],
        "tag": "ot-" + alert["key"].replace(":", "-"),
        "url": url,
    }
