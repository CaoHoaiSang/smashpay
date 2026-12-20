"""Sân trống giờ chót (đợt 3, mẫu ST1–ST9, thiết kế lại sau lượt rà 20/12/2026). Pure part.

A partner court posts empty court-hours at a price no higher than its approved price board. A
group whose sign-up sheet has people waiting sees them, asks to hold one, the court says yes or
no, the player pays the court directly (never SmashPay) if the court asks for money up front,
and the sheet opens more seats. Everything here is arithmetic on plain values; the routes are in
api/routes_courts.py.

Rules from the review (kept private: .claude/kiem-thu/dot3-ra-soat.md):
- S1  a court the site owner has not switched on is never shown; a new court (under NEW_DAYS
      days or NEW_HOLDS holds) may not ask for the whole price up front, and at most
      NEW_MAX_PCT % as a deposit.
- S2  once the player says "Mình đã chuyển", the hold never expires by itself: only the court
      ("Chưa thấy tiền", with a reason) or the player can end it.
- S4  one waiting request and two upcoming holds per player; NO_SHOW_LIMIT no-shows in
      NO_SHOW_DAYS days → that player must pay a deposit at courts that take payment at the venue.
- S5  the struck-through price is the approved board price, never typed by the court.
- S6  the payment / refund rules are copied onto the hold when it is asked for.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPLY_MINUTES = 15  # the court answers a request within this, else it expires
PAY_MINUTES = 15  # default time to send the deposit after the court says yes
CLAIM_STALE_MINUTES = 30  # "Mình đã chuyển" not answered by the court → told to the site owner
MAX_WAITING = 1
MAX_UPCOMING = 2
NEW_DAYS = 30
NEW_HOLDS = 10
NEW_MAX_PCT = 30
NO_SHOW_DAYS = 60
NO_SHOW_LIMIT = 2
PHONE_KEEP_DAYS = 30
SEATS_PER_COURT = 4
MAX_BOARD_ROWS = 8
MAX_SLOT_HOURS = 6
BOOK_MINUTES = 120  # a group's evening when the form has no end time
MIN_SHOW_MINUTES = 60  # a leftover piece shorter than this is not shown to players
HIDE_BEFORE_MINUTES = (0, 15, 30, 60, 120)

PAY_MODES = ("venue", "deposit", "full")
DAY_KINDS = ("all", "weekday", "weekend")

OPEN = ("requested", "confirmed", "paid_claimed")  # still waiting for something
LIVE = OPEN + ("held",)  # the court is (or may be) kept for the player
CLOSED = ("declined", "cancelled", "expired", "no_show", "done")


def _hm(text: Any) -> Optional[int]:
    """'19:30' -> minutes from midnight; None when not a time."""
    parts = str(text or "").strip().split(":")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return None
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m):
        return None
    return h * 60 + m


def hm_text(minutes: int) -> str:
    minutes = max(0, min(24 * 60, int(minutes)))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def clean_board(rows: Any) -> List[Dict[str, Any]]:
    """The court's price list as the site owner approved it from a photo of the board.
    [{from, to, price (đ/giờ), days all|weekday|weekend}] — bad rows are dropped."""
    out: List[Dict[str, Any]] = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        a, b = _hm(r.get("from")), _hm(r.get("to"))
        try:
            price = int(r.get("price") or 0)
        except (TypeError, ValueError):
            continue
        days = r.get("days") if r.get("days") in DAY_KINDS else "all"
        if a is None or b is None or a >= b or not (10_000 <= price <= 2_000_000):
            continue
        out.append({"from": hm_text(a), "to": hm_text(b), "price": price, "days": days})
        if len(out) >= MAX_BOARD_ROWS:
            break
    return out


def board_price(board: List[Dict[str, Any]], day: date, start: str) -> int:
    """The approved price per hour for a court-hour starting at `start` on `day` (0 = none)."""
    at = _hm(start)
    if at is None:
        return 0
    weekend = day.weekday() >= 5
    best = 0
    for r in board:
        if r["days"] == "weekday" and weekend or r["days"] == "weekend" and not weekend:
            continue
        if _hm(r["from"]) <= at < _hm(r["to"]):
            best = max(best, int(r["price"]))
    return best


def hours_of(start: str, end: str) -> float:
    a, b = _hm(start), _hm(end)
    if a is None or b is None or b <= a:
        return 0.0
    return (b - a) / 60


def amount_for(price_per_hour: int, start: str, end: str) -> int:
    """The court's money for the slot, rounded to 1.000đ."""
    raw = int(price_per_hour) * hours_of(start, end)
    return int(round(raw / 1000.0)) * 1000


def merge_cells(cells: Iterable[Tuple[str, int]]) -> List[Tuple[str, int, int]]:
    """Grid cells (court label, start hour) → one slot per run of hours on the same court:
    Sân 1 at 6, 7, 8, 9 → ('Sân 1', 6, 10). Hours 0–23, max MAX_SLOT_HOURS per slot."""
    by_court: Dict[str, List[int]] = {}
    for court, hour in cells:
        label = " ".join(str(court or "").split())[:24]
        try:
            h = int(hour)
        except (TypeError, ValueError):
            continue
        if label and 0 <= h <= 23:
            by_court.setdefault(label, []).append(h)
    out: List[Tuple[str, int, int]] = []
    for label in sorted(by_court, key=lambda x: (len(x), x)):
        hours = sorted(set(by_court[label]))
        start = prev = hours[0]
        for h in hours[1:] + [None]:
            if h is not None and h == prev + 1 and h - start < MAX_SLOT_HOURS:
                prev = h
                continue
            out.append((label, start, prev + 1))
            if h is not None:
                start = prev = h
    return out


def check_price(list_price: int, price: int) -> Optional[str]:
    """None when the posted price may be shown, else why not (S5)."""
    if list_price <= 0:
        return "Chưa có bảng giá được duyệt cho khung giờ này — gửi ảnh bảng giá cho SmashPay trước."
    if price <= 0:
        return "Giá phải lớn hơn 0."
    if price > list_price:
        return f"Giá giờ chót không được cao hơn giá niêm yết ({list_price:,}đ/giờ).".replace(",", ".")
    return None


def discount_pct(list_price: int, price: int) -> int:
    if list_price <= 0 or price >= list_price:
        return 0
    return int(round((list_price - price) * 100 / list_price))


def clean_booking(raw: Any) -> Dict[str, Any]:
    """How the court takes holds (ST9). Unknown keys dropped, numbers clamped."""
    b = raw if isinstance(raw, dict) else {}
    mode = b.get("pay_mode") if b.get("pay_mode") in PAY_MODES else "venue"
    try:
        pct = int(b.get("deposit_pct") or 0)
    except (TypeError, ValueError):
        pct = 0
    try:
        fixed = int(b.get("deposit_fixed") or 0)
    except (TypeError, ValueError):
        fixed = 0
    try:
        minutes = int(b.get("pay_minutes") or PAY_MINUTES)
    except (TypeError, ValueError):
        minutes = PAY_MINUTES
    try:
        cancel = int(b.get("cancel_hours") if b.get("cancel_hours") is not None else 24)
    except (TypeError, ValueError):
        cancel = 24
    pct = max(0, min(100, pct))
    fixed = max(0, min(2_000_000, fixed))
    if mode == "deposit" and not pct and not fixed:
        pct = 50
    return {
        "pay_mode": mode,
        "deposit_pct": pct if mode == "deposit" and not fixed else 0,
        "deposit_fixed": fixed if mode == "deposit" else 0,
        "pay_minutes": max(5, min(60, minutes)),
        "cancel_hours": max(0, min(72, cancel)),
        "refund": bool(b.get("refund", True)),
        "zalo": bool(b.get("zalo", True)),
        "messenger": bool(b.get("messenger", False)),
        "sms": bool(b.get("sms", False)),
    }


def is_new(approved_at: str, held_count: int, today: date) -> bool:
    """S1: a court the app has little history with."""
    try:
        since = date.fromisoformat(str(approved_at or "")[:10])
    except ValueError:
        return True
    return (today - since).days < NEW_DAYS or held_count < NEW_HOLDS


def payment(booking: Dict[str, Any], amount: int, new_court: bool, player_strikes: int = 0) -> Dict[str, Any]:
    """What the player sends before the evening and what is left for the venue.
    {mode, deposit, at_venue, note} — S1 caps new courts; S4 asks a deposit from players with
    NO_SHOW_LIMIT no-shows even where the court takes payment at the venue."""
    mode = booking["pay_mode"]
    note = ""
    if new_court and mode == "full":
        mode, note = "deposit", "new_full"
        deposit = int(amount * NEW_MAX_PCT / 100 // 1000) * 1000
    elif mode == "full":
        deposit = amount
    elif mode == "deposit":
        deposit = booking["deposit_fixed"] or int(round(amount * booking["deposit_pct"] / 100.0 / 1000.0)) * 1000
        cap = amount
        if new_court:
            cap = int(amount * NEW_MAX_PCT / 100 // 1000) * 1000
            if deposit > cap:
                note = note or "new_cap"
        deposit = min(deposit, cap)
    else:
        deposit = 0
        if player_strikes >= NO_SHOW_LIMIT:
            deposit = int(amount * NEW_MAX_PCT / 100 // 1000) * 1000
            mode, note = "deposit", "strikes"
    deposit = max(0, min(amount, deposit))
    if mode != "venue" and deposit <= 0:
        mode = "venue"
    return {"mode": mode, "deposit": deposit, "at_venue": amount - deposit, "note": note}


def starts_at(day: str, start: str) -> Optional[datetime]:
    try:
        d = date.fromisoformat(str(day or ""))
    except ValueError:
        return None
    m = _hm(start)
    if m is None:
        return None
    return datetime(d.year, d.month, d.day) + timedelta(minutes=m)


def _at(text: Any) -> Optional[datetime]:
    try:
        return datetime.strptime(str(text or "")[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def swept(hold: Dict[str, Any], now: datetime) -> Optional[str]:
    """The status a hold moves to with time alone, or None. Never touches 'paid_claimed' (S2)."""
    status = hold.get("status")
    if status == "requested":
        asked = _at(hold.get("requested_at"))
        if asked and now > asked + timedelta(minutes=REPLY_MINUTES):
            return "expired"
    if status == "confirmed":
        due = _at(hold.get("pay_deadline"))
        if due and now > due:
            return "expired"
    if status in ("held", "paid_claimed"):
        begin = starts_at(hold.get("day"), hold.get("start"))
        end = starts_at(hold.get("day"), hold.get("end"))
        if status == "held" and end and now > end + timedelta(hours=6):
            return "done"
    return None


def claim_stale(hold: Dict[str, Any], now: datetime) -> bool:
    """S2: the player said they paid and the court has not answered for a while."""
    if hold.get("status") != "paid_claimed":
        return False
    said = _at(hold.get("claimed_at"))
    return bool(said and now > said + timedelta(minutes=CLAIM_STALE_MINUTES))


def refund_due(policy: Dict[str, Any], day: str, start: str, now: datetime) -> bool:
    """S6: the rules copied onto the hold decide, not today's settings of the court."""
    begin = starts_at(day, start)
    if not begin or not policy.get("refund"):
        return False
    return now <= begin - timedelta(hours=int(policy.get("cancel_hours") or 0))


def limits(player_holds: List[Dict[str, Any]], now: datetime) -> Optional[str]:
    """S4: None when this player may ask for another court, else why not."""
    waiting = [h for h in player_holds if h.get("status") in ("requested", "confirmed")]
    if len(waiting) >= MAX_WAITING:
        return "Bạn đang có một yêu cầu giữ sân chờ sân trả lời — đợi xong rồi xin tiếp."
    upcoming = []
    for h in player_holds:
        if h.get("status") in ("held", "paid_claimed"):
            begin = starts_at(h.get("day"), h.get("start"))
            if begin and begin > now:
                upcoming.append(h)
    if len(upcoming) >= MAX_UPCOMING:
        return f"Bạn đang giữ {len(upcoming)} sân chưa tới giờ — mỗi người giữ tối đa {MAX_UPCOMING}."
    return None


def strikes(player_holds: List[Dict[str, Any]], today: date) -> int:
    since = today - timedelta(days=NO_SHOW_DAYS)
    n = 0
    for h in player_holds:
        if h.get("status") == "no_show":
            try:
                if date.fromisoformat(str(h.get("day") or "")) >= since:
                    n += 1
            except ValueError:
                continue
    return n


_PLACE_WORDS = {"san", "cau", "long", "clb", "nha", "thi", "dau", "ngo", "so", "duong", "pho", "quan", "phuong", "badminton"}


def _plain(text: str) -> List[str]:
    import unicodedata

    t = unicodedata.normalize("NFD", str(text or "").lower().replace("đ", "d"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return ["".join(ch for ch in w if ch.isalnum()) for w in t.split()]


def same_place(venue: str, name: str, address: str) -> bool:
    """ST1 "cùng sân nhóm": the sheet's venue names this court (accents, case and the usual
    words "sân cầu lông" aside)."""
    have = set(_plain(venue))
    if not have:
        return False
    for text in (name, address):
        words = [w for w in _plain(text) if w and not w.isdigit() and w not in _PLACE_WORDS]
        if words and all(w in have for w in words):
            return True
    return False


def place_matches(query: str, name: str, address: str, area: str = "") -> int:
    """SS1b: how well a court fits what the host is typing under "Sân / địa chỉ" (accents and case
    aside, the last word may be half typed). 0 = not at all, 2 = every word is in its name,
    1 = some only in its address / district."""
    words = [w for w in _plain(query) if w]
    if not words:
        return 0
    in_name = [w for w in _plain(name) if w]
    in_rest = in_name + [w for w in _plain(address) + _plain(area) if w]

    def has(pool: List[str], w: str, last: bool) -> bool:
        return any(p == w or (last and p.startswith(w)) for p in pool)

    if not all(has(in_rest, w, i == len(words) - 1) for i, w in enumerate(words)):
        return 0
    return 2 if all(has(in_name, w, i == len(words) - 1) for i, w in enumerate(words)) else 1


# SS3 "Khi nào": the parts of the day a player picks (start time inside).
PARTS = {"morning": (5 * 60, 12 * 60), "afternoon": (12 * 60, 17 * 60), "evening": (17 * 60, 24 * 60)}


def book_window(slot_start: str, slot_end: str, want_start: str, want_end: str = "") -> Tuple[str, str]:
    """Cách A (chủ web chọn 20/12/2026): a group books its own hours inside a longer free window,
    not the whole window — the rest stays open for other groups. The hours keep their length and
    move inside the window as little as possible (19:00–21:00 in 19:30–21:30 → 19:30–21:30); a
    window no longer than the group's evening is booked whole."""
    a, b = _hm(slot_start), _hm(slot_end)
    if a is None or b is None or b <= a:
        return slot_start, slot_end  # past midnight: never split
    g0 = _hm(want_start)
    if g0 is None:
        return slot_start, slot_end
    g1 = _hm(want_end) if want_end else None
    if g1 is None:
        g1 = g0 + BOOK_MINUTES
    elif g1 <= g0:
        g1 += 24 * 60
    length = g1 - g0
    if length >= b - a:
        return slot_start, slot_end
    start = min(max(g0, a), b - length)
    return hm_text(start), hm_text(start + length)


def split_rest(slot_start: str, slot_end: str, part_start: str, part_end: str) -> List[Tuple[str, str]]:
    """The pieces of a free window left open around the booked part (before, after)."""
    a, b, p0, p1 = _hm(slot_start), _hm(slot_end), _hm(part_start), _hm(part_end)
    if None in (a, b, p0, p1) or b <= a or not (a <= p0 < p1 <= b):
        return []
    out = []
    if p0 > a:
        out.append((slot_start, part_start))
    if p1 < b:
        out.append((part_end, slot_end))
    return out


def inside(start: str, end: str, outer_start: str, outer_end: str) -> bool:
    a, b, o0, o1 = _hm(start), _hm(end), _hm(outer_start), _hm(outer_end)
    return None not in (a, b, o0, o1) and o0 <= a and b <= o1


def moved_hide_at(hide_at: str, day: str, old_start: str, new_start: str) -> str:
    """A piece of a window hides the same time before its own start as the window did."""
    hide, old, new = _at(hide_at) if hide_at else None, starts_at(day, old_start), starts_at(day, new_start)
    if not hide or not old or not new:
        return hide_at or ""
    return (new - (old - hide)).strftime("%Y-%m-%d %H:%M:%S")


def _bookable(s: Dict[str, Any], now: datetime) -> bool:
    if s.get("status") != "open":
        return False
    a, b = _hm(s.get("start")), _hm(s.get("end"))
    if a is not None and b is not None and b > a and b - a < MIN_SHOW_MINUTES:
        return False
    begin = starts_at(s["day"], s["start"])
    hide_at = _at(s.get("hide_at")) if s.get("hide_at") else None
    return bool(begin) and begin > now and not (hide_at and now >= hide_at)


def search_slots(
    slots: List[Dict[str, Any]], day: str, now: datetime, part: str = "", at: str = "", window_minutes: int = 90, until: str = ""
) -> List[Dict[str, Any]]:
    """SS3 Sân trống: open slots on `day` that start in the chosen part of the day (or reach an
    hour into it), or within `window_minutes` of `at` ("Tự chọn") or around it; nothing past or
    already hidden. Each carries the hours a group would book (Cách A: `book_start`–`book_end`,
    `until` = the group's end when known, else two hours). Earliest first."""
    want = _hm(at) if at else None
    lo, hi = PARTS.get(part, (0, 24 * 60))
    out = []
    for s in slots:
        if s.get("day") != day or not _bookable(s, now):
            continue
        begin, finish = _hm(s["start"]), _hm(s["end"])
        if begin is None or finish is None:
            continue
        if finish <= begin:
            finish += 24 * 60
        if want is not None:
            if abs(begin - want) > window_minutes and not begin <= want < finish:
                continue
            from_ = at
        else:
            if min(finish, hi) - max(begin, lo) < min(60, finish - begin):
                continue
            from_ = hm_text(max(begin, lo))
        w0, w1 = book_window(s["start"], s["end"], from_, until)
        out.append(dict(s, book_start=w0, book_end=w1))
    out.sort(key=lambda s: (s["book_start"], int(s.get("price") or 0)))
    return out


def overlap_offers(slots: List[Dict[str, Any]], day: str, start: str, end: str, now: datetime) -> List[Dict[str, Any]]:
    """SS2 "Đặt thêm sân cho N người đang chờ": open slots at the sheet's own court that share
    most of the group's hours (at least an hour, or the whole evening when it is shorter).
    `shift` = minutes the slot starts after (+) or before (−) the group."""
    g0 = _hm(start)
    if g0 is None:
        return []
    g1 = _hm(end) if end else None
    if g1 is None or g1 <= g0:
        g1 = g0 + 120 if g1 is None else g1 + 24 * 60
    need = min(60, g1 - g0)
    out = []
    for s in slots:
        if s.get("day") != day or not _bookable(s, now):
            continue
        a, b = _hm(s["start"]), _hm(s["end"])
        if a is None or b is None:
            continue
        if b <= a:
            b += 24 * 60
        if min(b, g1) - max(a, g0) < need:
            continue
        w0, w1 = book_window(s["start"], s["end"], start, end)
        out.append(dict(s, shift=(_hm(w0) or 0) - g0, book_start=w0, book_end=w1))
    out.sort(key=lambda s: (abs(s["shift"]), s["start"], int(s.get("price") or 0)))
    return out


def mask_phone(phone: str) -> str:
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    if len(digits) < 6:
        return ""
    return f"{digits[:2]}•• ••• {digits[-3:]}"


def clean_phone(phone: Any) -> str:
    """Vietnamese phone, digits only (0 + 9 digits, or +84 → 0)."""
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits if len(digits) == 10 and digits.startswith("0") else ""


def offers_for(slots: List[Dict[str, Any]], day: str, start: str, now: datetime, window_minutes: int = 90) -> List[Dict[str, Any]]:
    """ST1: open slots on the sheet's day that start near the sheet's time, earliest first."""
    want = _hm(start)
    out = []
    for s in slots:
        if s.get("status") != "open" or s.get("day") != day:
            continue
        begin = starts_at(s["day"], s["start"])
        hide_at = _at(s.get("hide_at")) if s.get("hide_at") else None
        if not begin or begin <= now or (hide_at and now >= hide_at):
            continue
        at = _hm(s["start"])
        if want is not None and at is not None and abs(at - want) > window_minutes:
            continue
        out.append(s)
    out.sort(key=lambda s: (s["start"], int(s.get("price") or 0)))
    return out


def message_text(court: str, player: str, label: str, day: str, start: str, end: str, code: str, deposit: int, note: str) -> str:
    """ST3b: what the player pastes into Zalo / Messenger for the court. No link, no ad."""
    try:
        d = date.fromisoformat(day)
        when = f"{['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'CN'][d.weekday()]} {d.day}/{d.month}"
    except ValueError:
        when = day
    text = f"Chào {court}, mình là {player}. Mình giữ {label}, {start}–{end} {when} qua SmashPay, mã giữ {code}."
    if deposit:
        text += f" Mình đã chuyển cọc {deposit:,}đ, nội dung {note}.".replace(",", ".")
    return text + " Cảm ơn sân!"
