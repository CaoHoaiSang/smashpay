"""Tiềm năng (20/12/2026, chủ web duyệt mẫu TN1–TN5 bản 2): pure numbers for /quan-tri → Số liệu → Tiềm năng.

Everything is counted per group (the group is the customer: the Trưởng nhóm buys PRO), never per person,
and uses the standard ways to measure an early product — the owner asked for standard methods over
home-made ones:

- Nhóm đang dùng = weekly active groups: a group with at least one real session (≥ 2 people, money
  written) in a window of 7 days. Windows are rolling and end today, so the last bar is "the last 7
  days" and is never a half-finished calendar week.
- Giữ chân = N-week cohort retention (Amplitude "Return on", Mixpanel, PostHog): the cohort row is
  the calendar week (Monday) of the group's first real session; week 0 is the 7 days from that first
  session (always 100%), week N is days 7N … 7N+6. A group counts in week N only once that window
  is over (the denominator holds only groups that had a complete week N). The "Tất cả" row and the
  curve weight every cohort by its size.
- Câu hỏi Sean Ellis: "How would you feel if you could no longer use …?" — very / somewhat / not
  disappointed, plus "no longer use" which is left out of the score; product–market fit when ≥ 40%
  of the counted answers are "very disappointed", read only from 40 answers on.

The goals (50 active groups, 40% at week 8, 1/3 of new groups not invited by the owner) are the
owner's own marks for deciding when to register a business, not a standard; the page says so.
"""

from bisect import bisect_left
from collections import Counter
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

GOAL_GROUPS = 50
RETAIN_WEEK = 8
RETAIN_GOAL = 40
PMF_GOAL = 40
PMF_MIN = 40
WEEKS = 12
COHORT_WEEKS = 12
NEW_DAYS = 30
ACTIVATION_DAYS = 7

SOURCES = ("owner", "ref", "page", "direct")
ANSWERS = ("very", "somewhat", "not", "na")
BENEFITS = ("split", "ask", "signup", "fund", "stock", "rank", "other")


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def source_of(owner_invited: int, came_from: str, referred_by: Optional[int]) -> str:
    """Bạn mời (the owner's own invite link or the owner's switch) wins over everything else."""
    if owner_invited:
        return "owner"
    if came_from in ("ref", "page"):
        return came_from
    if referred_by:
        return "ref"
    return "direct"


def _any_between(days: Sequence[date], start: date, end: date) -> bool:
    i = bisect_left(days, start)
    return i < len(days) and days[i] <= end


def windows(today: date, n: int = WEEKS) -> List[Tuple[date, date]]:
    """n rolling windows of 7 days, oldest first; the last one ends today."""
    out = []
    for k in range(n - 1, -1, -1):
        end = today - timedelta(days=7 * k)
        out.append((end - timedelta(days=6), end))
    return out


def weekly_active(days_by_group: Dict[int, Sequence[date]], sources: Dict[int, str], today: date, n: int = WEEKS) -> List[dict]:
    rows = []
    for start, end in windows(today, n):
        counts = {s: 0 for s in SOURCES}
        for g, days in days_by_group.items():
            if _any_between(days, start, end):
                counts[sources.get(g, "direct")] += 1
        rows.append({"start": start.isoformat(), "end": end.isoformat(), "total": sum(counts.values()), **counts})
    return rows


def growth(rows: Sequence[dict]) -> dict:
    """This window against the one before, how many of the last 4 steps went up, and the average
    weekly growth over those 4 steps (compound, the way growth per week is usually quoted)."""
    totals = [r["total"] for r in rows]
    last = totals[-1] if totals else 0
    prev = totals[-2] if len(totals) > 1 else 0
    steps = totals[-5:]
    rises = sum(1 for a, b in zip(steps, steps[1:]) if b > a)
    base = steps[0] if len(steps) == 5 else 0
    rate = round(((last / base) ** 0.25 - 1) * 100) if base > 0 and last > 0 else None
    return {"last": last, "prev": prev, "delta": last - prev, "rises": rises, "steps": max(len(steps) - 1, 0), "rate": rate}


def cohorts(days_by_group: Dict[int, Sequence[date]], today: date, weeks: int = COHORT_WEEKS, max_week: int = RETAIN_WEEK) -> dict:
    """N-week retention by the week of the first real session (see the module note)."""
    first_monday = monday(today) - timedelta(days=7 * (weeks - 1))
    by_cohort: Dict[date, List[int]] = {}
    for g, days in days_by_group.items():
        if days and monday(days[0]) >= first_monday:
            by_cohort.setdefault(monday(days[0]), []).append(g)
    total_active = [0] * (max_week + 1)
    total_eligible = [0] * (max_week + 1)
    rows = []
    for start in sorted(by_cohort):
        groups = by_cohort[start]
        cells = []
        for n in range(max_week + 1):
            eligible = active = 0
            for g in groups:
                days = days_by_group[g]
                first = days[0]
                w_start = first + timedelta(days=7 * n)
                w_end = w_start + timedelta(days=6)
                if n and w_end > today:
                    continue  # week N is not over yet for this group
                eligible += 1
                if n == 0 or _any_between(days, w_start, w_end):
                    active += 1
            total_eligible[n] += eligible
            total_active[n] += active
            cells.append({"pct": round(active * 100 / eligible), "active": active, "eligible": eligible} if eligible else None)
        rows.append({"start": start.isoformat(), "groups": len(groups), "cells": cells})
    avg = [
        {"pct": round(total_active[n] * 100 / total_eligible[n]), "active": total_active[n], "eligible": total_eligible[n]}
        if total_eligible[n] else None
        for n in range(max_week + 1)
    ]
    return {"rows": rows, "avg": avg, "groups": sum(r["groups"] for r in rows)}


def new_sources(created: Dict[int, date], sources: Dict[int, str], today: date, days: int = NEW_DAYS) -> dict:
    since = today - timedelta(days=days - 1)
    counts = Counter(sources.get(g, "direct") for g, d in created.items() if since <= d <= today)
    total = sum(counts.values())
    not_invited = total - counts.get("owner", 0)
    return {
        "total": total,
        "counts": {s: counts.get(s, 0) for s in SOURCES},
        "not_invited": not_invited,
        "not_invited_pct": round(not_invited * 100 / total) if total else None,
    }


def activation(created: Dict[int, date], days_by_group: Dict[int, Sequence[date]], today: date) -> dict:
    """Groups made 7–36 days ago (so each had its full first week): how many played a real session
    in the 7 days after they were made."""
    lo = today - timedelta(days=NEW_DAYS + ACTIVATION_DAYS - 1)
    hi = today - timedelta(days=ACTIVATION_DAYS)
    total = played = 0
    for g, made in created.items():
        if not lo <= made <= hi:
            continue
        total += 1
        days = days_by_group.get(g) or ()
        if days and days[0] <= made + timedelta(days=ACTIVATION_DAYS - 1):
            played += 1
    return {"played": played, "total": total, "pct": round(played * 100 / total) if total else None}


def survey(answers: Iterable[Tuple[str, str]]) -> dict:
    """Sean Ellis: "no longer use" answers are left out of the score."""
    rows = [(a, b) for a, b in answers if a in ANSWERS]
    counts = Counter(a for a, _ in rows)
    counted = sum(counts.get(a, 0) for a in ("very", "somewhat", "not"))
    very = counts.get("very", 0)
    benefits = Counter(b for a, b in rows if a == "very" and b in BENEFITS)
    return {
        "counted": counted,
        "na": counts.get("na", 0),
        "counts": {a: counts.get(a, 0) for a in ("very", "somewhat", "not")},
        "pct": {a: (round(counts.get(a, 0) * 100 / counted) if counted else None) for a in ("very", "somewhat", "not")},
        "very_pct": round(very * 100 / counted) if counted else None,
        "benefits": [{"key": k, "n": n} for k, n in sorted(benefits.items(), key=lambda kv: (-kv[1], BENEFITS.index(kv[0])))],
    }


def verdict(active_now: int, retention: Optional[dict], sources: dict, grow: dict, pmf: dict) -> dict:
    """Each check: ok (✓), bad (✗), warn (! — meets the mark on too few answers / almost there),
    none (– no number yet). Whether groups pay stays grey until PRO is sold after registering."""
    checks = {}
    if retention:
        checks["retain"] = "ok" if retention["pct"] >= RETAIN_GOAL else "bad"
    else:
        checks["retain"] = "none"
    if sources["total"]:
        checks["organic"] = "ok" if sources["not_invited"] * 3 >= sources["total"] else "bad"
    else:
        checks["organic"] = "none"
    if grow["steps"] < 4 or (grow["last"] == 0 and grow["prev"] == 0):
        checks["growth"] = "none"
    else:
        checks["growth"] = "ok" if grow["rises"] == 4 else "warn" if grow["rises"] == 3 else "bad"
    if not pmf["counted"]:
        checks["pmf"] = "none"
    elif pmf["counted"] < PMF_MIN:
        checks["pmf"] = "warn"
    else:
        checks["pmf"] = "ok" if pmf["very_pct"] >= PMF_GOAL else "bad"
    checks["pay"] = "off"
    if active_now < GOAL_GROUPS:
        state = "early"
    elif all(checks[k] == "ok" for k in ("retain", "organic", "growth", "pmf")):
        state = "good"
    else:
        state = "notyet"
    return {"state": state, "active": active_now, "goal": GOAL_GROUPS, "checks": checks}


def report(days_by_group: Dict[int, Sequence[date]], created: Dict[int, date], sources: Dict[int, str],
           answers: Iterable[Tuple[str, str]], today: date, all_created: Optional[Dict[int, date]] = None,
           all_sources: Optional[Dict[int, str]] = None) -> dict:
    """The whole page. `days_by_group` holds sorted real-session days per group (already filtered
    when "Bỏ nhóm bạn mời" is on); the sources of new groups are always over every group."""
    weekly = weekly_active(days_by_group, sources, today)
    grow = growth(weekly)
    coh = cohorts(days_by_group, today)
    retention = coh["avg"][RETAIN_WEEK]
    src = new_sources(all_created if all_created is not None else created, all_sources if all_sources is not None else sources, today)
    pmf = survey(answers)
    return {
        "today": today.isoformat(),
        "weekly": weekly,
        "growth": grow,
        "cohorts": coh,
        "sources": src,
        "activation": activation(created, days_by_group, today),
        "survey": pmf,
        "verdict": verdict(grow["last"], retention, src, grow, pmf),
        "goals": {"groups": GOAL_GROUPS, "retain": RETAIN_GOAL, "retain_week": RETAIN_WEEK, "organic": "1/3",
                  "pmf": PMF_GOAL, "pmf_min": PMF_MIN},
    }
