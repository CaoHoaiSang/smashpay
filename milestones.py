"""Milestones, coming back after a while and the weekly streak (Đợt 4.7): pure functions.

Every function takes plain dates and numbers and returns notices in the shape of
notices.occasion_notices, so GET /api/notices can mix them with greetings. Days are
always Vietnam days (notices.vn_today).

Rules from the handoff doc:
- each milestone shows exactly once: the id never changes, the phone keeps a log of
  ids it has shown (max_views 1), and a milestone is only on show for a few days after
  the group reached it (a device that joins a group of 120 evenings does not get
  "Buổi thứ 100!");
- no blaming ("Sao lâu vậy?"), no amount per person, money only as the group total
  every member already sees in Lịch sử;
- at most one streak reminder a week, to the owner only.
"""

from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

import lunar
import notices

SESSION_MILESTONES = (10, 25, 50, 100, 200, 300, 500)
BIG_SESSION_MILESTONE = 50  # 50 buổi and more: a modal for the owner, a banner for the rest
MONEY_MILESTONES = (1_000_000, 5_000_000, 10_000_000, 50_000_000, 100_000_000)
PERSONAL_MILESTONES = (20, 50, 100)
MILESTONE_DAYS = 10  # a milestone stays on show for 10 days after it is reached
ANNIVERSARY_DAYS = 7  # "Tròn 1 năm": on show for 7 days
ANNIVERSARY_MIN_SESSIONS = 3

COMEBACK_GROUP_DAYS = 14  # no new evening for 14 days: a nudge for the owner
COMEBACK_DEVICE_DAYS = 21  # this device has not opened the app for 21 days
COMEBACK_NEWS_DAYS = 60  # 60 days: plus up to 3 "có gì mới"
COMEBACK_NEWS_MAX = 3
TET_COMEBACK_DAYS = 14  # first open from mùng 1 to Rằm tháng Giêng: a New Year line instead

STREAK_MIN = 3  # "3 tuần liền" and more is worth showing
STREAK_LEAVE_PER_YEAR = 3  # weeks off a year that do not break the streak (mưa bão, đi xa…)
STREAK_TET_WEEKS = 2  # the week of mùng 1 and the next one are always free
STREAK_MILESTONES = (8, 12, 26, 52)
STREAK_REMIND_FROM_WEEKDAY = 2  # Wednesday: "giữa tuần chưa có buổi"


def _d(value: Any) -> Optional[date]:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def money_text(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def _notice(nid: str, kind: str, title: str, body: str = "", cta: Optional[Dict[str, str]] = None, **extra) -> Dict[str, Any]:
    out = {
        "id": nid,
        "kind": kind,
        "place": extra.pop("place", "session_top"),
        "priority": extra.pop("priority", notices.KIND_PRIORITY.get(kind, notices.PRIORITY_MOMENT)),
        "max_views": extra.pop("max_views", 1),
        "icon": extra.pop("icon", "cup"),
        "title": title,
        "body": body,
        "cta": cta,
        "zalo_line": "",
    }
    out.update(extra)
    return out


def _recap_year(today: date) -> str:
    """Year to look back on from a CTA: the last one in the first half of the year."""
    return str(today.year if today.month >= 7 else today.year - 1)


def referral_thanks(gift: Dict[str, Any], group_id: int) -> Optional[Dict[str, Any]]:
    """Đợt 5.6: both groups got a PRO month because an invited group played its first evenings."""
    days = int(gift.get("days") or 0)
    if int(gift.get("referred_group_id") or 0) == int(group_id):
        title = f"Quà chào nhóm mới: {days} ngày PRO 🎁"
        body = f"Nhóm đã chơi đủ buổi đầu — cảm ơn {gift.get('referrer_name') or 'nhóm đã mời bạn'} đã giới thiệu. Nhóm ấy cũng được quà."
    else:
        # No name of the other group: it never agreed to be named to anyone.
        title = "Cảm ơn bạn đã giới thiệu SmashPay! 🎁"
        body = f"Một nhóm bạn mời đã chơi đủ buổi đầu — nhóm bạn được thêm {days} ngày PRO."
    return _notice(
        f"qua-gioi-thieu-{gift.get('referred_group_id')}",
        "moment",
        title,
        body,
        None,
        icon="gift",
        audience="owner",
    )


# ---------- Group milestones ----------


def _ordered(sessions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Evenings in the order they were added ("created"), the date a milestone is reached."""
    rows = [s for s in sessions if _d(s.get("created"))]
    return sorted(rows, key=lambda s: (_d(s["created"]), int(s.get("id") or 0)))


def _fresh(reached: date, today: date, days: int = MILESTONE_DAYS) -> bool:
    return reached <= today <= reached + timedelta(days=days - 1)


def session_milestone(sessions: Sequence[Dict[str, Any]], today: date, group: str, role: str) -> Optional[Dict[str, Any]]:
    """10, 25, 50, 100… evenings: the highest one reached in the last MILESTONE_DAYS days."""
    rows = _ordered(sessions)
    for count in sorted(SESSION_MILESTONES, reverse=True):
        if len(rows) < count:
            continue
        reached = _d(rows[count - 1]["created"])
        if not _fresh(reached, today):
            return None  # a higher milestone reached earlier wins; an old one never comes back
        name = group or "Nhóm"
        if count >= BIG_SESSION_MILESTONE:
            title, body = f"Buổi thứ {count}! 🏆", f"{name} đều đặn thật, giữ phong độ nhé."
        elif count == SESSION_MILESTONES[0]:
            title, body = f"{name} đã chơi {count} buổi cùng SmashPay! 🎉", "Xem ai chăm nhất trong Nhìn lại."
        else:
            title, body = f"Buổi thứ {count} của {name}! 🎉", "Nhóm đều đặn ghê. Xem ai chăm nhất trong Nhìn lại."
        big = count >= BIG_SESSION_MILESTONE and role == "owner"
        return _notice(
            f"moc-buoi-{count}",
            "moment",
            title,
            body,
            {"label": "Nhìn lại", "action": "recap", "arg": "month"},
            place="modal" if big else "session_top",
            icon="cup" if count >= BIG_SESSION_MILESTONE else "calendar",
        )
    return None


def money_milestone(sessions: Sequence[Dict[str, Any]], today: date, group: str) -> Optional[Dict[str, Any]]:
    """The group split 1, 5, 10, 50… million đồng in total (every member sees totals in Lịch sử)."""
    running = 0
    crossed: Dict[int, date] = {}
    for s in _ordered(sessions):
        running += max(0, int(s.get("total") or 0))
        for mark in MONEY_MILESTONES:
            if running >= mark and mark not in crossed:
                crossed[mark] = _d(s["created"])
    if not crossed:
        return None
    mark = max(crossed)
    if not _fresh(crossed[mark], today):
        return None
    return _notice(
        f"moc-tien-{mark}",
        "moment",
        f"Đã chia gọn {money_text(mark)}! 💸",
        f"SmashPay đã giúp {group or 'nhóm'} chia hết {money_text(mark)} tiền sân, cầu… không ai phải nhớ ai nợ ai.",
        icon="piggy",
    )


def anniversary(created: Any, today: date, group: str, role: str, session_count: int) -> Optional[Dict[str, Any]]:
    """"Tròn N năm": 7 days from the day the group was created, N years later."""
    start = _d(created)
    if not start or session_count < ANNIVERSARY_MIN_SESSIONS:
        return None
    years = today.year - start.year
    if years < 1:
        return None
    try:
        day = start.replace(year=today.year)
    except ValueError:  # created on 29/2
        day = date(today.year, 3, 1)
    if not _fresh(day, today, ANNIVERSARY_DAYS):
        return None
    return _notice(
        f"tron-nam-{years}",
        "moment",
        f"Tròn {years} năm {group or 'nhóm'} dùng SmashPay! 🎂",
        "Cùng xem lại năm qua nhé.",
        {"label": "Nhìn lại cả năm", "action": "recap", "arg": _recap_year(today)},
        place="modal" if role == "owner" else "session_top",
        icon="recap",
    )


def personal_milestone(member_id: int, dates_added: Sequence[Any], today: date) -> Optional[Dict[str, Any]]:
    """"Buổi thứ 20 của bạn": only for the device that told us which member it is."""
    days = sorted(d for d in (_d(x) for x in dates_added) if d)
    for count in sorted(PERSONAL_MILESTONES, reverse=True):
        if len(days) >= count:
            if not _fresh(days[count - 1], today):
                return None
            return _notice(
                f"moc-ban-{member_id}-{count}",
                "moment",
                f"Buổi thứ {count} của bạn với nhóm! 🙌",
                "Chăm ghê! Hẹn bạn ở buổi tới nhé.",
                icon="medal",
            )
    return None


# ---------- Weekly streak ----------


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def tet_weeks(years: Iterable[int]) -> Set[date]:
    """Mondays of the week of mùng 1 Tết and the next one, for each year."""
    out: Set[date] = set()
    for year in years:
        try:
            first = lunar.lunar_to_solar(1, 1, year)
        except Exception:  # noqa: BLE001 - a year outside the table
            continue
        if not first:
            continue
        monday = week_start(first)
        for k in range(STREAK_TET_WEEKS):
            out.add(monday + timedelta(days=7 * k))
    return out


def weekly_streak(play_dates: Iterable[Any], today: date) -> Dict[str, Any]:
    """Weeks in a row with at least one evening, counted back from this week.

    This week does not break the streak before it is over. A week without an evening
    is a week off ("nghỉ phép") when it is a Tết week or the year still has some of its
    STREAK_LEAVE_PER_YEAR weeks; weeks off only count when an evening comes after them.
    """
    played = {week_start(d) for d in (_d(x) for x in play_dates) if d and d <= today}
    current = week_start(today)
    this_week = current in played
    result = {
        "weeks": 0,
        "this_week": this_week,
        "leave_used": 0,
        "tet_weeks": 0,
        "leave_left": STREAK_LEAVE_PER_YEAR,
        "last_played": None,
        # for the flame badge (17/12/2026): no evening last week either, yet the streak holds
        # (a week off / Tết) -> the flame rests ("resting"); this week is a Tết week ("tet_now")
        "resting": False,
        "tet_now": False,
    }
    if not played:
        return result
    first = min(played)
    free = tet_weeks(range(first.year, today.year + 1))
    used_by_year: Dict[int, int] = {}  # allowance taken while walking back
    kept_by_year: Dict[int, int] = {}  # weeks off that really sit between two evenings
    weeks = leave = tet = 0
    pending: List[tuple] = []
    last_played = None
    monday = current if this_week else current - timedelta(days=7)
    while monday >= first:
        if monday in played:
            weeks += 1
            last_played = last_played or monday
            for kind, year in pending:
                if kind == "tet":
                    tet += 1
                else:
                    leave += 1
                    kept_by_year[year] = kept_by_year.get(year, 0) + 1
            pending = []
        elif monday in free:
            pending.append(("tet", monday.year))
        elif used_by_year.get(monday.year, 0) < STREAK_LEAVE_PER_YEAR:
            used_by_year[monday.year] = used_by_year.get(monday.year, 0) + 1
            pending.append(("leave", monday.year))
        else:
            break
        monday -= timedelta(days=7)
    result.update(
        weeks=weeks,
        leave_used=leave,
        tet_weeks=tet,
        leave_left=max(0, STREAK_LEAVE_PER_YEAR - kept_by_year.get(today.year, 0)),
        last_played=last_played.isoformat() if last_played else None,
        resting=bool(weeks and not this_week and last_played and last_played < current - timedelta(days=7)),
        tet_now=current in free,
    )
    return result


def streak_notices(streak: Dict[str, Any], today: date, group: str, role: str, has_upcoming: bool) -> List[Dict[str, Any]]:
    """"8 tuần liền" once (everybody), and a mid-week nudge for the owner, once a week."""
    out: List[Dict[str, Any]] = []
    weeks = int(streak.get("weeks") or 0)
    last = _d(streak.get("last_played"))
    current = week_start(today)
    if weeks in STREAK_MILESTONES and last and last >= current - timedelta(days=7):
        out.append(
            _notice(
                f"chuoi-{weeks}-{last.isoformat()}",
                "moment",
                f"{group or 'Nhóm'} đã chơi {weeks} tuần liền!",
                "Nề nếp ghê! Giữ lửa tuần tới nhé.",
                icon="flame",
            )
        )
    if (
        role == "owner"
        and weeks >= STREAK_MIN
        and not streak.get("this_week")
        and not has_upcoming
        and today.weekday() >= STREAK_REMIND_FROM_WEEKDAY
    ):
        left = int(streak.get("leave_left") or 0)
        body = "Tạo lịch đăng ký để mọi người tự ghi tên."
        if left:
            body += f" Tuần này có nghỉ thì chuỗi vẫn giữ (năm nay còn {left} tuần nghỉ phép)."
        out.append(
            _notice(
                f"chuoi-nhac-{current.isoformat()}",
                "moment",
                f"Chuỗi {weeks} tuần: tuần này nhóm chưa có buổi",
                body,
                {"label": "Tạo lịch đăng ký", "action": "signup"},
                icon="flame",
            )
        )
    return out


# ---------- Coming back ----------


def tet_window(today: date) -> Optional[tuple]:
    """(mùng 1, Rằm tháng Giêng) of the lunar year today falls in, or None outside it."""
    for year in (today.year, today.year - 1):
        try:
            first = lunar.lunar_to_solar(1, 1, year)
        except Exception:  # noqa: BLE001
            continue
        if first and first <= today <= first + timedelta(days=TET_COMEBACK_DAYS):
            return first, first + timedelta(days=TET_COMEBACK_DAYS)
    return None


def group_comeback(last_created: Any, today: date, has_upcoming: bool, role: str) -> Optional[Dict[str, Any]]:
    """No new evening for 14 days: the owner gets one nudge per gap (not during Tết)."""
    last = _d(last_created)
    if role != "owner" or not last or has_upcoming or tet_window(today):
        return None
    days = (today - last).days
    if days < COMEBACK_GROUP_DAYS:
        return None
    weeks = days // 7
    return _notice(
        f"quay-lai-nhom-{last.isoformat()}",
        "comeback",
        f"Nhóm nghỉ {weeks} tuần rồi 🏸",
        "Tạo lịch đăng ký buổi tới rồi gửi link vào Zalo nhé?",
        {"label": "Tạo lịch đăng ký", "action": "signup"},
        icon="calendar",
    )


# ---------- Khoảnh khắc cầu lông (Đợt 5.7) ----------

WEEKEND_SHARE = 0.6  # "hay chơi cuối tuần": at least 60% of the recent evenings on T7 / CN
WEEKEND_MIN_SESSIONS = 4
WEEKEND_RECENT = 8
RECORD_MIN_PEOPLE = 6
RECORD_MIN_SESSIONS = 5
RECORD_DAYS = 3
SHUTTLE_TUBE = 12
MONTH_RECAP_MIN = 3
ELO_MARKS = (1100, 1200, 1300)
GAME_TARGETS = (11, 15, 21)


def weekend_nudge(play_days: Iterable[Any], today: date, role: str, weekend_planned: bool) -> Optional[Dict[str, Any]]:
    """Thứ 5 / thứ 6, a group that mostly plays at the weekend and has nothing set for this
    one yet: the owner gets one nudge to put up a sign-up sheet."""
    if role != "owner" or weekend_planned or today.weekday() not in (3, 4) or tet_window(today):
        return None
    days = sorted({d for d in (_d(x) for x in play_days) if d and d <= today}, reverse=True)[:WEEKEND_RECENT]
    if len(days) < WEEKEND_MIN_SESSIONS:
        return None
    weekend = sum(1 for d in days if d.weekday() >= 5)
    if weekend / len(days) < WEEKEND_SHARE:
        return None
    saturday = today + timedelta(days=5 - today.weekday())
    return _notice(
        f"keo-cuoi-tuan-{saturday.isoformat()}",
        "moment",
        "Cuối tuần lên kèo không? 🏸",
        "Nhóm hay đánh thứ 7, chủ nhật. Tạo lịch rồi gửi link vào Zalo để mọi người ghi tên.",
        {"label": "Tạo lịch đăng ký", "action": "signup"},
        icon="calendar",
    )


def record_crowd(sessions: Sequence[Dict[str, Any]], today: date) -> Optional[Dict[str, Any]]:
    """The newest evening (played in the last 3 days) has more players than any before it."""
    rows = [s for s in _ordered(sessions) if int(s.get("people") or 0) > 0]
    if len(rows) < RECORD_MIN_SESSIONS:
        return None
    last = rows[-1]
    played = _d(last.get("played")) or _d(last.get("created"))
    people = int(last.get("people") or 0)
    if not played or not 0 <= (today - played).days <= RECORD_DAYS or people < RECORD_MIN_PEOPLE:
        return None
    if people <= max(int(s.get("people") or 0) for s in rows[:-1]):
        return None
    return _notice(
        f"dong-ky-luc-{last.get('id')}",
        "moment",
        f"Buổi đông nhất từ trước tới giờ: {people} người! 🎉",
        "Kỷ lục mới của nhóm. Lần tới đông vậy nhớ đặt thêm sân nhé.",
        {"label": "Nhìn lại", "action": "recap", "arg": "month"},
        icon="pairs",
    )


def shuttle_low(
    stock: int, has_batches: bool, used_recently: bool, role: str, today: date, need: Optional[int] = None
) -> Optional[Dict[str, Any]]:
    """The shuttle stock no longer covers one evening (`need` = what the group usually uses;
    one tube when unknown) while the group still uses it. Owner only; the card it opens
    carries the labelled shop link, the notice itself never does."""
    if role != "owner" or not has_batches or not used_recently or stock >= (need or SHUTTLE_TUBE):
        return None
    week = week_start(today)
    if stock <= 0:
        title = "Kho cầu hết rồi 🏸"
    elif need:
        title = f"Kho cầu còn {stock} quả — chưa đủ 1 buổi (~{need} quả)"
    else:
        title = f"Kho cầu còn {stock} quả — chưa tới 1 ống"
    return _notice(
        f"kho-cau-thap-{week.isoformat()}",
        "moment",
        title,
        "Mua thêm trước buổi tới để khỏi thiếu cầu nhé.",
        {"label": "Xem kho cầu", "action": "shuttles"},
        icon="tube",
    )


def month_recap(sessions: Sequence[Dict[str, Any]], today: date) -> Optional[Dict[str, Any]]:
    """Last 3 days of a month (or the first 3 of the next, for the month just gone) with at
    least 3 evenings: an invitation to look back on it."""
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    if (next_month - today).days <= 3:
        month = today.replace(day=1)
    elif today.day <= 3:
        month = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    else:
        return None
    key = month.isoformat()[:7]
    count = sum(1 for s in sessions if str(s.get("played") or "")[:7] == key)
    if count < MONTH_RECAP_MIN:
        return None
    return _notice(
        f"tong-ket-thang-{key}",
        "moment",
        f"Tháng {month.month} nhóm chơi {count} buổi! 🏸",
        "Ai chăm nhất, trận nào kịch tính nhất? Xem rồi gửi ảnh vào nhóm.",
        {"label": "Nhìn lại tháng", "action": "recap", "arg": key},
        icon="recap",
    )


def _target(winner: int, points: int) -> int:
    if points in GAME_TARGETS:
        return points
    # Typed in by hand: the usual game length the winning score fits.
    for target in sorted(GAME_TARGETS, reverse=True):
        if winner >= target:
            return target
    return 0


def thriller(set_scores: Sequence[Sequence[int]], points: int = 0) -> Optional[Dict[str, Any]]:
    """The first game tied at the last point (20-20 in a 21-point game, 14-14 at 15…)."""
    for index, pair in enumerate(set_scores or []):
        try:
            a, b = int(pair[0]), int(pair[1])
        except (TypeError, ValueError, IndexError):
            continue
        winner, loser = max(a, b), min(a, b)
        target = _target(winner, points)
        if target and a != b and loser >= target - 1 and winner > loser:
            return {"set": index + 1, "score": [a, b], "tie": target - 1}
    return None


def elo_marks(before: Dict[int, int], after: Dict[int, int]) -> List[Dict[str, int]]:
    """Players whose rating passes 1100 / 1200 / 1300 for the first time.
    before: each player's highest rating before this match; after: rating now."""
    reached = []
    for pid, rating in after.items():
        peak = int(before.get(pid, 1000))
        crossed = [m for m in ELO_MARKS if peak < m <= int(rating)]
        if crossed:
            reached.append({"id": int(pid), "mark": max(crossed)})
    return reached


def device_comeback(
    since: Any,
    today: date,
    sessions_since: int,
    unpaid: Optional[int],
    news: Sequence[Dict[str, Any]] = (),
) -> Optional[Dict[str, Any]]:
    """This device has not opened SmashPay for 21 days or more.

    `unpaid`: evenings the member of this device has not marked paid, None when the
    device has not said which member it is. Neutral voice: what happened, what is left.
    """
    last = _d(since)
    if not last or (today - last).days < COMEBACK_DEVICE_DAYS:
        return None
    nid = f"quay-lai-{last.isoformat()}"
    tet = tet_window(today)
    if tet:
        return _notice(
            nid,
            "comeback",
            "Năm mới quay lại sân thôi! 🧧",
            f"Chúc bạn năm {notices.can_chi(tet[0].year)} nhiều trận thắng.",
            icon="lixi",
        )
    days = (today - last).days
    if days >= COMEBACK_NEWS_DAYS:
        fresh = [str(n.get("title") or "") for n in news if _d(n.get("date")) and _d(n.get("date")) > last]
        fresh = [t for t in fresh if t][:COMEBACK_NEWS_MAX]
        if fresh:
            body = "Từ lần trước có thêm: " + ", ".join(fresh) + "."
            if unpaid:
                body += f" Bạn còn {unpaid} buổi chưa đánh dấu chuyển khoản."
            cta = (
                {"label": "Xem các buổi", "action": "history"}
                if unpaid
                else {"label": "Xem có gì mới", "action": "tab", "arg": "discover"}
            )
            return _notice(nid, "comeback", "Chào mừng trở lại! ✨", body, cta, icon="gift")
    if unpaid:
        return _notice(
            nid,
            "comeback",
            "Lâu rồi không gặp! 👋",
            f"Bạn còn {unpaid} buổi chưa đánh dấu chuyển khoản.",
            {"label": "Xem các buổi", "action": "history"},
            icon="calendar",
        )
    if sessions_since > 0:
        body = f"Nhóm đã chơi {sessions_since} buổi từ lần cuối bạn ghé."
        if unpaid == 0:
            body += " Bạn đã trả hết các buổi trước 👍"
        return _notice(nid, "comeback", "Lâu rồi không gặp! 👋", body, icon="calendar")
    return _notice(nid, "comeback", "Chào bạn quay lại! 👋", "Buổi tới nhóm đánh thì nhớ ghi tên nhé.", icon="calendar")
