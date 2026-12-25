"""Look back on a month or a year of a group ("Nhìn lại"): pure functions.

The route loads plain data (sessions with their totals and per-member shares, the
group's matches in play order with their Elo changes) and these functions turn it into
what the recap card and the shared picture show: how many evenings, how much money,
who came most, who fronted the most money, and the stand-out moments on court.
"""

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence

MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
YEAR_RE = re.compile(r"^(\d{4})$")
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
TOP_PRESENT = 3
MIN_PAIR_MATCHES = 3  # a doubles pair needs this many matches together to be "ăn ý nhất"
MIN_STREAK = 3  # shorter win streaks are not worth a line
MIN_WEEKDAY_SESSIONS = 3
CLOCK_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
MIN_PLAY_MINUTES = 15  # shorter: a typo, not an evening
MAX_PLAY_MINUTES = 8 * 60  # longer: a typo too (a whole-day tournament is not an evening)


def play_minutes(start: Any, end: Any) -> Optional[int]:
    """Minutes on court from the session's own start and end ("HH:MM"); None when either is
    missing or the pair makes no sense. An end before the start means after midnight."""
    a, b = CLOCK_RE.match(str(start or "")), CLOCK_RE.match(str(end or ""))
    if not a or not b:
        return None
    minutes = (int(b.group(1)) * 60 + int(b.group(2))) - (int(a.group(1)) * 60 + int(a.group(2)))
    if minutes <= 0:
        minutes += 24 * 60
    return minutes if MIN_PLAY_MINUTES <= minutes <= MAX_PLAY_MINUTES else None


def play_hours(sessions: Sequence[Dict[str, Any]], kind: str = "month") -> Dict[str, Any]:
    """Đợt 8.10: hours on court by week (a month's recap) or by month (a year's), and per
    person. Only sessions with both a start and an end time count — nothing is guessed."""
    total = 0
    timed = 0
    buckets: Dict[str, Dict[str, Any]] = {}
    people: Dict[int, int] = {}
    for s in sessions:
        minutes = play_minutes(s.get("start_time"), s.get("end_time"))
        day = _day(s.get("date"))
        if minutes is None or not day:
            continue
        timed += 1
        total += minutes
        if kind == "year":
            key, label = day.strftime("%Y-%m"), f"Tháng {day.month}"
        else:
            monday = day - timedelta(days=day.weekday())
            sunday = monday + timedelta(days=6)
            key = monday.isoformat()
            label = f"{monday.day}/{monday.month}–{sunday.day}/{sunday.month}"
        row = buckets.setdefault(key, {"key": key, "label": label, "minutes": 0, "sessions": 0})
        row["minutes"] += minutes
        row["sessions"] += 1
        for m in s.get("members") or []:
            if m.get("present"):
                mid = int(m["member_id"])
                people[mid] = people.get(mid, 0) + minutes
    return {
        "minutes": total,
        "timed_sessions": timed,
        "untimed_sessions": len(sessions) - timed,
        "by": [buckets[k] for k in sorted(buckets)],
        "people": people,
    }


def parse_period(period: str, today: date) -> Dict[str, Any]:
    """'YYYY-MM' (a month) or 'YYYY' (a year); empty means this month. Raises ValueError."""
    text = str(period or "").strip() or today.strftime("%Y-%m")
    month = MONTH_RE.match(text)
    year = YEAR_RE.match(text)
    if month:
        y, m = int(month.group(1)), int(month.group(2))
        if not 1 <= m <= 12:
            raise ValueError("Tháng không hợp lệ.")
        start = date(y, m, 1)
        end = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
        kind, label = "month", f"Tháng {m}/{y}"
    elif year:
        y = int(year.group(1))
        start, end = date(y, 1, 1), date(y, 12, 31)
        kind, label = "year", f"Năm {y}"
    else:
        raise ValueError("Khoảng thời gian không hợp lệ (YYYY-MM hoặc YYYY).")
    if y < 2000 or start > today:
        raise ValueError("Khoảng thời gian này chưa tới.")
    return {"kind": kind, "key": text, "start": start.isoformat(), "end": end.isoformat(), "label": label}


def _day(value: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def money_recap(sessions: Sequence[Dict[str, Any]], kind: str = "month") -> Dict[str, Any]:
    """Evenings, money and attendance.

    Each session: {"id", "date": "YYYY-MM-DD", "total": int, "categories": {cat: amount},
    "members": [{"member_id", "name", "consumed", "paid", "present": bool}]}.
    """
    total = sum(int(s.get("total") or 0) for s in sessions)
    count = len(sessions)
    categories: Dict[str, int] = {}
    people: Dict[int, Dict[str, Any]] = {}
    weekdays: Dict[int, int] = {}
    months: Dict[str, int] = {}
    bars: Dict[str, int] = {}  # evenings per month (a year's recap) or per week, by its Monday (a month's)
    for s in sessions:
        for cat, amount in (s.get("categories") or {}).items():
            categories[cat] = categories.get(cat, 0) + int(amount or 0)
        for m in s.get("members") or []:
            mid = int(m["member_id"])
            row = people.setdefault(mid, {"member_id": mid, "name": m.get("name", ""), "sessions": 0, "consumed": 0, "paid": 0})
            row["consumed"] += int(m.get("consumed") or 0)
            row["paid"] += int(m.get("paid") or 0)
            row["sessions"] += int(bool(m.get("present")))
        day = _day(s.get("date"))
        if day:
            weekdays[day.weekday()] = weekdays.get(day.weekday(), 0) + 1
            months[day.strftime("%Y-%m")] = months.get(day.strftime("%Y-%m"), 0) + 1
            bar = day.strftime("%Y-%m") if kind == "year" else (day - timedelta(days=day.weekday())).isoformat()
            bars[bar] = bars.get(bar, 0) + 1

    members = sorted(
        (r for r in people.values() if r["sessions"] or r["consumed"] or r["paid"]),
        key=lambda r: (-r["sessions"], -r["consumed"], str(r["name"]).lower(), r["member_id"]),
    )
    hours = play_hours(sessions, kind)
    for r in members:
        r["avg"] = round(r["consumed"] / r["sessions"]) if r["sessions"] else 0
        r["rate"] = round(100 * r["sessions"] / count) if count else 0
        r["minutes"] = hours["people"].get(r["member_id"], 0)

    backer = max((r for r in members if r["paid"] > 0), key=lambda r: (r["paid"], -r["member_id"]), default=None)
    weekday = None
    if count >= MIN_WEEKDAY_SESSIONS and weekdays:
        wd, n = max(sorted(weekdays.items()), key=lambda kv: kv[1])  # ties: earlier in the week
        if n >= 2:
            weekday = {"weekday": wd, "label": WEEKDAYS[wd], "sessions": n}
    busiest = None
    if kind == "year" and len(months) >= 2:  # one busy month out of one says nothing
        ym, n = max(sorted(months.items()), key=lambda kv: kv[1])  # ties: the earlier month
        busiest = {"month": ym, "label": f"Tháng {int(ym[5:])}", "sessions": n}
    return {
        "sessions": count,
        "total": total,
        "avg_session": round(total / count) if count else 0,
        "categories": [
            {"category": cat, "amount": amount}
            for cat, amount in sorted(categories.items(), key=lambda kv: (-kv[1], kv[0]))
            if amount > 0
        ],
        "members": members,
        "most_present": [r for r in members if r["sessions"] > 0][:TOP_PRESENT],
        "top_backer": backer,
        "favourite_weekday": weekday,
        "busiest_month": busiest,
        "by": [{"key": k, "sessions": bars[k]} for k in sorted(bars)],
        "hours": {k: v for k, v in hours.items() if k != "people"},
    }


def match_recap(matches: Iterable[Dict[str, Any]], deltas: Dict[Any, Dict[str, Any]], start: str, end: str) -> Dict[str, Any]:
    """Stand-out moments on court between start and end (ISO dates, inclusive).

    matches: every match of the group in play order (compute_ratings input) so a streak
    or an Elo change counts only what happened inside the period. Players are ids.
    """
    players: Dict[int, Dict[str, Any]] = {}
    pairs: Dict[tuple, Dict[str, int]] = {}
    total = singles = doubles = 0
    thriller = None
    for match in matches:
        day = str(match.get("played_at") or "")[:10]
        if not start <= day <= end:
            continue
        total += 1
        side_a = [int(x) for x in match["side_a"]]
        side_b = [int(x) for x in match["side_b"]]
        if len(side_a) == 2:
            doubles += 1
        else:
            singles += 1
        delta = deltas.get(match.get("id")) or {"a": 0, "b": 0}
        for side, key in ((side_a, "a"), (side_b, "b")):
            won = match["winner"] == key.upper()
            for pid in side:
                p = players.setdefault(pid, {"member_id": pid, "played": 0, "wins": 0, "change": 0, "run": 0, "best_streak": 0})
                p["played"] += 1
                p["wins"] += int(won)
                p["change"] += int(delta.get(key) or 0)
                p["run"] = p["run"] + 1 if won else 0
                p["best_streak"] = max(p["best_streak"], p["run"])
            if len(side) == 2:
                rec = pairs.setdefault(tuple(sorted(side)), {"played": 0, "wins": 0})
                rec["played"] += 1
                rec["wins"] += int(won)
        games_played = []
        for score in match.get("set_scores") or []:
            try:
                games_played.append([int(score[0]), int(score[1])])
            except (TypeError, ValueError, IndexError):
                continue
        for game_no, (a, b) in enumerate(games_played, start=1):
            if abs(a - b) > 2 or a == b:
                continue
            # The longest close game wins; later matches break ties (fresher in memory).
            if thriller is None or a + b >= thriller["points"]:
                thriller = {
                    "match_id": match.get("id"),
                    "played_at": match.get("played_at"),
                    "side_a": side_a,
                    "side_b": side_b,
                    "score": [a, b],
                    "points": a + b,
                    # every game of that match, and which one it was (the story draws them as bars)
                    "sets": games_played,
                    "game": game_no,
                }

    rows = list(players.values())
    for p in rows:
        p["win_rate"] = round(100 * p["wins"] / p["played"]) if p["played"] else 0
        p.pop("run", None)
    most_wins = max((p for p in rows if p["wins"] > 0), key=lambda p: (p["wins"], p["win_rate"], -p["member_id"]), default=None)
    most_played = max(rows, key=lambda p: (p["played"], p["wins"], -p["member_id"]), default=None)
    climber = max((p for p in rows if p["change"] > 0), key=lambda p: (p["change"], p["wins"], -p["member_id"]), default=None)
    streak = max(
        (p for p in rows if p["best_streak"] >= MIN_STREAK),
        key=lambda p: (p["best_streak"], p["wins"], -p["member_id"]),
        default=None,
    )
    pair_rows = [
        {"members": list(key), **rec, "win_rate": round(100 * rec["wins"] / rec["played"])}
        for key, rec in pairs.items()
        if rec["played"] >= MIN_PAIR_MATCHES
    ]
    best_pair = max(
        (r for r in pair_rows if r["win_rate"] >= 50),
        key=lambda r: (r["win_rate"], r["wins"], r["played"], [-m for m in r["members"]]),
        default=None,
    )
    return {
        "matches": total,
        "singles": singles,
        "doubles": doubles,
        "players": len(rows),
        "most_wins": most_wins,
        "most_played": most_played,
        "climber": climber,
        "best_streak": streak,
        "best_pair": best_pair,
        "thriller": thriller,
    }


# ---------- One evening ("Tối nay có gì") ----------
# People remember an evening by its best moment and its end, not by its average. The
# session summary leads with these before the money (peak-end rule), greets newcomers
# and thanks whoever fronted the money.

CATEGORY_WORDS = {"court": "sân", "shuttle": "cầu", "drink": "nước", "snack": "bánh", "parking": "gửi xe", "other": "chi khác"}
MAX_THANKS = 2


def night_highlights(games: Dict[str, Any]) -> Dict[str, Any]:
    """Keep only the moments worth a line for one evening (match_recap of that day)."""
    most = games.get("most_wins")
    if most and (most["wins"] < 2 or games.get("matches", 0) < 2):
        most = None
    climber = games.get("climber")
    if climber and (games.get("matches", 0) < 2 or (most and climber["member_id"] == most["member_id"])):
        climber = None
    return {
        "matches": int(games.get("matches") or 0),
        "most_wins": most,
        "best_streak": games.get("best_streak"),
        "climber": climber,
        "thriller": games.get("thriller"),
    }


def session_thanks(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Who fronted the money, biggest first: rows of {payer_id, category, amount}."""
    payers: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        pid, amount = row.get("payer_id"), int(row.get("amount") or 0)
        if not pid or amount <= 0:
            continue
        rec = payers.setdefault(int(pid), {"member_id": int(pid), "amount": 0, "items": []})
        rec["amount"] += amount
        word = CATEGORY_WORDS.get(str(row.get("category") or ""), "chi khác")
        if word not in rec["items"]:
            rec["items"].append(word)
    ordered = sorted(payers.values(), key=lambda r: (-r["amount"], r["member_id"]))
    return ordered[:MAX_THANKS]


# ---------- Story cards ("Nhìn lại 2026" thẻ dọc gửi Zalo) ----------
# Only praise, never blame: there is no "slowest payer" or "most losses" card. Every
# number comes from what the group saved; a card whose number the app does not have is
# left out rather than guessed.

QUICK_DAYS = 1  # paid on the evening itself or the next day counts as "trả nhanh"
MIN_PAYMENTS = 3  # fewer transfers say nothing about how fast someone pays
MIN_QUICK_RATE = 50  # a "fastest payer" who is mostly late is no praise
REGULAR_RATE = 90  # "Chiến thần chuyên cần": at more than 90% of the evenings
MIN_REGULAR_SESSIONS = 6
MAX_REGULARS = 3
TOP_COMPANIONS = 3
VN_OFFSET = timedelta(hours=7)


def vn_day(stamp: Any) -> Optional[date]:
    """Vietnam calendar day of a stored paid_at ('...Z' UTC; a bare stamp is taken as UTC too)."""
    text = str(stamp or "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return (moment + VN_OFFSET).date()


def fastest_payer(payments: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Who settles up quickest: rows of {"member_id", "played_at", "paid_at"} (paid transfers
    the person made themselves; transfers the group fund covered are left out by the caller).
    """
    people: Dict[int, Dict[str, int]] = {}
    for row in payments:
        played, paid = _day(row.get("played_at")), vn_day(row.get("paid_at"))
        if not played or not paid or not row.get("member_id"):
            continue
        late = max(0, (paid - played).days)
        rec = people.setdefault(int(row["member_id"]), {"payments": 0, "quick": 0, "days": 0})
        rec["payments"] += 1
        rec["quick"] += int(late <= QUICK_DAYS)
        rec["days"] += late
    ranked = []
    for mid, rec in people.items():
        if rec["payments"] < MIN_PAYMENTS:
            continue
        rate = round(100 * rec["quick"] / rec["payments"])
        if rate < MIN_QUICK_RATE:
            continue
        ranked.append(
            {
                "member_id": mid,
                "payments": rec["payments"],
                "quick": rec["quick"],
                "quick_rate": rate,
                "avg_days": round(rec["days"] / rec["payments"], 1),
            }
        )
    ranked.sort(key=lambda r: (-r["quick_rate"], r["avg_days"], -r["payments"], r["member_id"]))
    return ranked[0] if ranked else None


def companions(sessions: Sequence[Dict[str, Any]]) -> Dict[int, List[Dict[str, int]]]:
    """For each member, who was at the same evenings most often (top 3, at least 2 together)."""
    pairs: Dict[int, Dict[int, int]] = {}
    for s in sessions:
        present = sorted({int(m["member_id"]) for m in s.get("members") or [] if m.get("present")})
        for a in present:
            row = pairs.setdefault(a, {})
            for b in present:
                if a != b:
                    row[b] = row.get(b, 0) + 1
    out: Dict[int, List[Dict[str, int]]] = {}
    for a, row in pairs.items():
        best = sorted(((b, n) for b, n in row.items() if n >= 2), key=lambda kv: (-kv[1], kv[0]))[:TOP_COMPANIONS]
        if best:
            out[a] = [{"member_id": b, "sessions": n} for b, n in best]
    return out


def story_titles(money: Dict[str, Any], games: Dict[str, Any], fastest: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rare-card titles, praise only. Each: {"member_id", "key", "title", "note"}."""
    titles: List[Dict[str, Any]] = []
    total = int(money.get("sessions") or 0)
    if total >= MIN_REGULAR_SESSIONS:
        regulars = [r for r in money.get("members") or [] if r["sessions"] * 100 > REGULAR_RATE * total]
        for r in regulars[:MAX_REGULARS]:
            titles.append(
                {"member_id": r["member_id"], "key": "regular", "title": "Chiến thần chuyên cần", "note": f"Có mặt {r['sessions']}/{total} buổi"}
            )
    if fastest:
        titles.append(
            {
                "member_id": fastest["member_id"],
                "key": "fast_payer",
                "title": "Thần tốc chuyển khoản",
                "note": f"{fastest['quick']}/{fastest['payments']} lần trả xong trong ngày hoặc sáng hôm sau",
            }
        )
    backer = money.get("top_backer")
    if backer and total >= 2:
        titles.append({"member_id": backer["member_id"], "key": "backer", "title": "Người giữ lửa", "note": "Ứng tiền trước cho cả nhóm nhiều nhất"})
    most = games.get("most_wins")
    if most and most.get("wins", 0) >= 3:
        titles.append({"member_id": most["member_id"], "key": "wins", "title": "Cỗ máy chiến thắng", "note": f"Thắng {most['wins']} trận"})
    climber = games.get("climber")
    if climber and climber.get("change", 0) > 0:
        titles.append({"member_id": climber["member_id"], "key": "climber", "title": "Ngôi sao tiến bộ", "note": f"+{climber['change']} điểm Elo"})
    streak = games.get("best_streak")
    if streak:
        titles.append({"member_id": streak["member_id"], "key": "streak", "title": "Chuỗi thắng rực lửa", "note": f"{streak['best_streak']} trận thắng liền"})
    return titles
