"""Sign-up sheets for the next session ("Đăng ký buổi tới").

The group creates a sheet and shares /?dk=<token> in its Zalo chat. Anyone with the link
sees the time, place and who is coming, and adds a name; past the slot count names go to
the waiting list. When the evening comes, the group turns the confirmed names into a
session (matching existing members by name, adding the rest as drop-in players).

Weekly sheets (repeat_weekly) open next week's sheet once the evening has passed or the
sheet became a session, so the group pins one link in its chat: an old link follows
next_id to the nearest evening still to come.

When a place frees up (a cancel, a removal, more places) the first names on the waiting
list move up and are marked promoted_at, so their page and the organiser's list say so
and the organiser can tell them in the chat. The public link also serves a calendar file
(.ics) so players get a reminder on their phone.

Cọc giữ chỗ (a PRO tool unless the owner switches pro.deposit_pro_only off): the sheet
asks a deposit per place, paid by VietQR straight to one member's account. The organiser
ticks who paid; turning the sheet into a session records those deposits as prepayments,
so each player's transfer is lower by what they already paid (calculator._apply_prepayments).
The app never holds money.

Tuyển vãng lai (Đợt 3.2–3.3): a sheet can carry a male (guest_fee) and female (fee_female)
drop-in price, the wanted level range on the usual scale (Y … K), the number of courts,
what the price covers and the shuttle. Players pick their own gender and level when they
sign up; only the organiser's view shows them, with off_level set for anyone outside the
wanted range. The recruit post (image + text) is drawn in the browser from these fields.
"""

import hashlib
import json
import os
import re
import secrets
import string
import unicodedata
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from court_rates import clean_plan, clean_rates, court_cost, plan_price
from price_book import MAX_COURTS

import api.cost_lock as cost_lock
import api.pay_marks as pay_marks
from api import consents, routes_passport
from api.deps import _client_ip, _signup_entry_limiter, ensure_leader, login_account_id, login_required_error, require_access, require_owner
from api.ledger import _load_session_full
from api.paycodes import deposit_codes
from api.routes_pro import _selling
from api.routes_sessions import create_session
from api.schemas import (
    LEVEL_SCALE,
    SessionCreate,
    MarkRemoveIn,
    SignupCancelIn,
    SignupEntryIn,
    SignupIn,
    SignupMineIn,
    SignupNoShowIn,
    SignupPaidIn,
    SignupUpdate,
)
from api.money_log import actor_of, add_log, guard_session, now_vn_text
from database import db_cursor
from monetization import VN_TZ, pro_is_active, pro_settings, record_monetization_event, today_vn

router = APIRouter()

MAX_ENTRIES = 200
TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_RE = re.compile(r"^[A-Z0-9]{6,16}$")
# Sheets stay in the group's list until two days after the evening.
KEEP_DAYS = 2
# A sheet nobody turned into an evening: a week after its day it stops taking room in "Cần làm"
# and in the MAX_OPEN count (a session that old is locked for money edits as well).
STALE_DAYS = 7
# 21/12/2026: a sheet is run (seats, price, who is on it, deleting it) by Trưởng / Phó nhóm and the
# phone that opened it. Any member phone could delete the leader's sheet with strangers on it.
# Everyone in the group still opens a sheet of their own, adds a name and sends the link.
SHEET_NOT_YOURS = "Lịch này do Trưởng nhóm, Phó nhóm hoặc người mở lịch quản lý."
MAX_OPEN = 10


def name_key(name: str) -> str:
    """Compare names the way people type them: no accents, case or extra spaces."""
    text = unicodedata.normalize("NFD", str(name or "")).replace("đ", "d").replace("Đ", "D")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.lower().split())


def _clean_name(name: str) -> str:
    cleaned = " ".join(str(name or "").split())[:40]
    if not cleaned:
        raise HTTPException(status_code=400, detail="Hãy nhập tên.")
    return cleaned


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(10))
        cur.execute("SELECT 1 FROM signups WHERE token = ?", (token,))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được link đăng ký. Thử lại.")


def _entries(cur, signup: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    cur.execute(
        """
        SELECT id, name, name_key, device_key, created_at, promoted_at, paid_amount, gender, level, confirmed_at, with_entry_id,
               passport_account
        FROM signup_entries WHERE signup_id = ? ORDER BY created_at ASC, id ASC
        """,
        (signup["id"],),
    )
    rows = [
        {
            "id": int(r["id"]),
            "name": r["name"],
            "created_at": r["created_at"],
            "promoted": bool(r["promoted_at"]),
            "paid_amount": int(r["paid_amount"] or 0),
            "gender": r["gender"] or "",
            "level": r["level"] or "",
            "confirmed": bool(r["confirmed_at"]),
            "with_id": int(r["with_entry_id"]) if r["with_entry_id"] else None,
            # Internal only: the views below copy the fields they show, never these two.
            "name_key": r["name_key"] or name_key(r["name"]),
            "device_key": r["device_key"] or "",
            "passport_account": int(r["passport_account"]) if r["passport_account"] else None,
        }
        for r in cur.fetchall()
    ]
    names = {r["id"]: r["name"] for r in rows}
    for r in rows:  # "đi cùng Hoa" while Hoa is still on the sheet
        r["with_name"] = names.get(r["with_id"]) if r["with_id"] else None
    slots = int(signup["slots"] or 0)
    if slots <= 0:
        return {"going": rows, "waitlist": []}
    return {"going": rows[:slots], "waitlist": rows[slots:]}


def _deposit_receiver(cur, signup: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Where the deposit goes, or None when the sheet asks none (or the member is gone)."""
    if not int(signup.get("deposit") or 0) or not signup.get("deposit_member_id"):
        return None
    cur.execute(
        "SELECT id, name, bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
        (signup["deposit_member_id"], signup["group_id"]),
    )
    row = cur.fetchone()
    if not row or not str(row["account_no"] or "").strip():
        return None
    return {
        "member_id": int(row["id"]),
        "name": row["name"],
        "bank_id": row["bank_id"] or "",
        "account_no": row["account_no"],
        "account_name": row["account_name"] or "",
    }


# Signing up is a promise to the group. Players who cannot come give their place up
# ("nhường chỗ") at least this many hours before the start, so a waiting player can
# still come. Giving it up later is still allowed and never punished.
GIVE_UP_NOTICE_HOURS = 6


def hours_before_start(starts_at: str, now: Optional[datetime] = None) -> Optional[float]:
    """Hours from now (VN time) to the start, negative once it began; None without a time."""
    try:
        start = datetime.strptime(str(starts_at or ""), "%Y-%m-%d %H:%M").replace(tzinfo=VN_TZ)
    except ValueError:
        return None
    now = now or datetime.now(VN_TZ)
    return (start - now).total_seconds() / 3600


# ---------- Hạn báo bận + sổ độ tin cậy (Đợt 4.1–4.2) ----------
# The book only looks back this far, so one bad month is forgiven.
STRIKE_DAYS = 90
LATE_CANCEL_DAYS = 30  # Late give-ups and no-shows stop counting after 30 days.
MARK_FIELDS = {"late_cancel": "late", "no_show": "no_show", "early_cancel": "early"}


def _is_past(signup) -> bool:
    """The evening was yesterday or earlier."""
    day = _sheet_date(signup)
    return day is not None and day < today_vn()


def _is_owner(access: Dict[str, Any]) -> bool:
    return access.get("role") == "owner"


def _phone_of(access: Dict[str, Any]) -> str:
    key = str(access.get("device_key") or "")
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16] if key else ""


def _runs_sheet(access: Dict[str, Any], signup) -> bool:
    if _is_owner(access):
        return True
    mine = _phone_of(access)
    return bool(mine) and mine == (signup["opened_by"] or "")


def _ensure_runs(access: Dict[str, Any], signup) -> None:
    if not _runs_sheet(access, signup):
        if access.get("host_needs_login"):
            raise login_required_error()
        raise HTTPException(status_code=403, detail=SHEET_NOT_YOURS)


def _now_text() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _cancel_hours(signup) -> int:
    try:
        return max(1, int(signup["cancel_hours"] or GIVE_UP_NOTICE_HOURS))
    except (KeyError, IndexError, TypeError, ValueError):
        return GIVE_UP_NOTICE_HOURS


def _has_started(signup) -> bool:
    hours = hours_before_start(signup["starts_at"])
    if hours is not None:
        return hours < 0
    day = _sheet_date(signup)
    return day is not None and day <= today_vn()


def _record_mark(cur, signup, entry_id: int, name: str, kind: str, hours: Optional[float]) -> None:
    cur.execute(
        """
        INSERT INTO reliability_marks (group_id, signup_id, entry_id, name, name_key, kind, hours_before, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            signup["group_id"],
            signup["id"],
            entry_id,
            name,
            name_key(name),
            kind,
            None if hours is None else round(hours, 2),
            _now_text(),
        ),
    )


def _trust_book(cur, group_id: int, keys: Set[str]) -> Dict[str, Dict[str, int]]:
    """Per name key: late give-ups and no-shows of the last 30 days, early give-ups of
    the last 90, and evenings kept/promised in the last 90 days. All 90-day no-shows
    reduce kept; those older than 30 days also leave promised, so they leave the ratio."""
    keys = {k for k in keys if k}
    if not keys:
        return {}
    since = (today_vn() - timedelta(days=STRIKE_DAYS)).isoformat()
    late_since = (today_vn() - timedelta(days=LATE_CANCEL_DAYS)).isoformat()
    book = {k: {"late": 0, "no_show": 0, "early": 0, "kept": 0, "promised": 0} for k in keys}
    no_shows_90 = {}
    marks = ",".join("?" * len(keys))
    cur.execute(
        f"""
        SELECT name_key, kind, COUNT(*) AS n,
               SUM(CASE WHEN substr(created_at, 1, 10) >= ? THEN 1 ELSE 0 END) AS recent_n
        FROM reliability_marks
        WHERE group_id = ? AND removed_at IS NULL AND name_key IN ({marks})
          AND substr(created_at, 1, 10) >= ?
        GROUP BY name_key, kind
        """,
        (late_since, group_id, *keys, since),
    )
    for r in cur.fetchall():
        if r["kind"] in MARK_FIELDS:
            book[r["name_key"]][MARK_FIELDS[r["kind"]]] = int(r["n"] if r["kind"] == "early_cancel" else r["recent_n"])
        if r["kind"] == "no_show":
            no_shows_90[r["name_key"]] = int(r["n"])
    cur.execute(
        "SELECT * FROM signups WHERE group_id = ? AND substr(starts_at, 1, 10) >= ? AND substr(starts_at, 1, 10) <= ?",
        (group_id, since, today_vn().isoformat()),
    )
    for sheet in cur.fetchall():
        if not _has_started(sheet):
            continue
        for e in _entries(cur, dict(sheet))["going"]:
            if e["name_key"] in book:
                book[e["name_key"]]["promised"] += 1
                book[e["name_key"]]["kept"] += 1
    for key, b in book.items():
        absent = no_shows_90.get(key, 0)
        b["promised"] += b["late"] - (absent - b["no_show"])
        b["kept"] = max(0, b["kept"] - absent)
    return book


def _strikes(trust: Optional[Dict[str, int]]) -> int:
    return int((trust or {}).get("late", 0)) + int((trust or {}).get("no_show", 0))


def _needs_deposit(signup, trust: Optional[Dict[str, int]]) -> bool:
    """Everyone pays the deposit, or (rule on) only players with enough strikes."""
    if not int(signup["deposit"] or 0):
        return False
    limit = int(signup["deposit_strikes"] or 0)
    return not limit or _strikes(trust) >= limit


def _mine(cur, signup, device_key: str) -> List[Dict[str, Any]]:
    """This phone's places on the sheet: confirmed?, deposit owed?, its pay code. Only the
    phone itself learns whether the "2 lần thì phải cọc" rule caught it."""
    key = str(device_key or "")
    if len(key) < 8:
        return []
    signup = dict(signup)
    lists = _entries(cur, signup)
    mine = [e for e in lists["going"] if e["device_key"] == key]
    if not mine:
        return []
    keys = {e["id"]: e["name_key"] for e in lists["going"] + lists["waitlist"]}
    trust_key = lambda e: keys.get(e["with_id"], e["name_key"]) if e["with_id"] else e["name_key"]  # noqa: E731
    rule = int(signup["deposit_strikes"] or 0)
    trust = _trust_book(cur, int(signup["group_id"]), {trust_key(e) for e in mine}) if rule else {}
    receiver = _deposit_receiver(cur, signup)
    out, due = [], []
    for e in mine:
        needs = bool(receiver) and _needs_deposit(signup, trust.get(trust_key(e)))
        out.append({"id": e["id"], "confirmed": e["confirmed"], "paid": e["paid_amount"] > 0, "needs_deposit": needs})
        if needs and not e["paid_amount"]:
            due.append(e["id"])
    if due and signup["status"] == "open":
        codes = deposit_codes(cur, int(signup["group_id"]), receiver["member_id"], due)
        for item in out:
            if item["id"] in codes:
                item["pay_code"] = codes[item["id"]]
    return out


# Không khí nhóm: tags the organiser can show, in display order.
SIGNUP_TAGS = ("welcome", "balanced", "shuttles", "rackets")


def clean_tags(tags) -> str:
    wanted = {str(t).strip() for t in (tags or [])}
    return ",".join(t for t in SIGNUP_TAGS if t in wanted)


def _tag_list(value) -> List[str]:
    return [t for t in str(value or "").split(",") if t in SIGNUP_TAGS]


def level_range(low: str, high: str):
    """(min index, max index) on LEVEL_SCALE, or None when the sheet wants any level."""
    if low not in LEVEL_SCALE and high not in LEVEL_SCALE:
        return None
    lo = LEVEL_SCALE.index(low) if low in LEVEL_SCALE else 0
    hi = LEVEL_SCALE.index(high) if high in LEVEL_SCALE else len(LEVEL_SCALE) - 1
    return (min(lo, hi), max(lo, hi))


def off_level(level: str, low: str, high: str) -> bool:
    """True when a player gave a level outside the wanted range (no level given = not flagged)."""
    rng = level_range(low, high)
    if rng is None or level not in LEVEL_SCALE:
        return False
    idx = LEVEL_SCALE.index(level)
    return idx < rng[0] or idx > rng[1]


def _recruit_fields(signup: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "fee_female": int(signup.get("fee_female") or 0),
        "level_min": signup.get("level_min") or "",
        "level_max": signup.get("level_max") or "",
        "courts": int(signup.get("courts") or 0),
        "includes": signup.get("includes") or "",
        "shuttle": signup.get("shuttle") or "",
    }


def _public_view(cur, signup) -> Dict[str, Any]:
    signup = dict(signup)
    lists = _entries(cur, signup)
    cur.execute("SELECT name FROM groups WHERE id = ?", (signup["group_id"],))
    group = cur.fetchone()
    receiver = _deposit_receiver(cur, signup)
    deposit = int(signup.get("deposit") or 0) if receiver else 0
    # With "bùng N lần thì phải cọc" the public list says nothing about deposits: who owes
    # one would tell everyone who cancelled late. Each phone asks for its own (_mine).
    rule = int(signup.get("deposit_strikes") or 0) if deposit else 0
    codes = (
        deposit_codes(cur, int(signup["group_id"]), receiver["member_id"], [e["id"] for e in lists["going"] if not e["paid_amount"]])
        if deposit and not rule and signup.get("status") == "open"
        else {}
    )
    paid = (lambda e: {}) if rule else (lambda e: {"paid": e["paid_amount"] > 0})
    return {
        "token": signup["token"],
        "title": signup["title"],
        "starts_at": signup["starts_at"],
        "end_time": _end_of(signup),
        "venue": signup["venue"],
        "slots": int(signup["slots"] or 0),
        "guest_fee": int(signup["guest_fee"] or 0),
        "note": signup["note"],
        "status": signup["status"],
        "repeat_weekly": bool(signup.get("repeat_weekly")),
        "group_name": group["name"] if group else "",
        "going": [
            {
                "id": e["id"],
                "name": e["name"],
                "promoted": e["promoted"],
                **({"with": e["with_name"]} if e["with_name"] else {}),
                **paid(e),
                **({"pay_code": codes[int(e["id"])]} if int(e["id"]) in codes else {}),
            }
            for e in lists["going"]
        ],
        "waitlist": [
            {"id": e["id"], "name": e["name"], **({"with": e["with_name"]} if e["with_name"] else {}), **paid(e)}
            for e in lists["waitlist"]
        ],
        "deposit": deposit,
        "deposit_to": receiver,
        "deposit_strikes": rule,
        "notice_hours": _cancel_hours(signup),
        "confirmed_count": sum(1 for e in lists["going"] if e["confirmed"]),
        "level": signup.get("level") or "",
        "tags": _tag_list(signup.get("tags")),
        **_recruit_fields(signup),
    }


def _crowd_by_name(cur, group_id: int) -> Dict[str, Dict[str, Any]]:
    from api.routes_levels import crowd_levels

    rated = crowd_levels(cur, group_id)
    if not rated:
        return {}
    marks = ",".join("?" * len(rated))
    cur.execute(f"SELECT id, name FROM members WHERE group_id = ? AND id IN ({marks})", (group_id, *rated))
    return {name_key(r["name"]): rated[int(r["id"])] for r in cur.fetchall()}


def _group_view(cur, signup, access: Dict[str, Any]) -> Dict[str, Any]:
    view = _public_view(cur, signup)
    owner = _is_owner(access)
    view["can_manage"] = _runs_sheet(access, signup)
    # Gender and level are for the organiser only: the public page never lists them per person.
    lists = _entries(cur, dict(signup))
    extra = {e["id"]: e for e in lists["going"] + lists["waitlist"]}
    low, high = signup["level_min"] or "", signup["level_max"] or ""
    crowd = _crowd_by_name(cur, int(signup["group_id"]))
    for entry in view["going"] + view["waitlist"]:
        src = extra.get(entry["id"], {})
        entry["gender"] = src.get("gender", "")
        entry["self_level"] = src.get("level", "")
        rated = crowd.get(src.get("name_key", ""))
        # Đợt 8.8: the crowd's level (once enough people rated) over the ticked one.
        entry["level"] = rated["level"] if rated else entry["self_level"]
        entry["level_from"] = "crowd" if rated else ("self" if entry["self_level"] else "")
        entry["off_level"] = off_level(entry["level"], low, high)
        entry["confirmed"] = bool(src.get("confirmed"))
        entry["paid"] = int(src.get("paid_amount") or 0) > 0
    view["cancel_hours"] = _cancel_hours(signup)
    view["deposit_strikes"] = int(signup["deposit_strikes"] or 0)
    view["is_owner"] = owner
    if owner:
        # Sổ độ tin cậy: only the group owner's phone ever receives it.
        group_id = int(signup["group_id"])
        keys = {e["name_key"] for e in lists["going"] + lists["waitlist"]}
        book = _trust_book(cur, group_id, keys)
        cur.execute(
            "SELECT entry_id FROM reliability_marks WHERE signup_id = ? AND kind = 'no_show' AND removed_at IS NULL",
            (signup["id"],),
        )
        absent = {int(r["entry_id"]) for r in cur.fetchall() if r["entry_id"]}
        checked = _checked_in_keys(cur, signup)
        view["checkins"] = None if checked is None else len(checked)
        for entry in view["going"] + view["waitlist"]:
            key = extra.get(entry["id"], {}).get("name_key", "")
            trust = book.get(key)
            entry["trust"] = trust
            entry["needs_deposit"] = _needs_deposit(signup, trust)
            entry["no_show"] = entry["id"] in absent
            entry["checked_in"] = bool(checked and key in checked)
            # Đợt 2: Hộ chiếu trình độ — only when the player ticked it and still shares it.
            summary = routes_passport.shared_summary(cur, extra.get(entry["id"], {}).get("passport_account"))
            entry["passport"] = summary
            if summary and entry["level_from"] != "crowd":
                entry["level"] = summary["level"] or summary["low"]
                entry["level_from"] = "passport"
                entry["off_level"] = off_level(entry["level"], low, high)
        view["marks"] = _marks_for(cur, group_id, keys)
    view["off_level"] = sum(1 for e in view["going"] + view["waitlist"] if e["off_level"])
    view["id"] = int(signup["id"])
    view["session_id"] = signup["session_id"]
    view["deposit_member_id"] = signup["deposit_member_id"]
    view["deposit_paid"] = sum(1 for e in view["going"] if e["paid"])
    view["created_at"] = signup["created_at"]
    nxt = _existing_next(cur, signup)
    view["next"] = {"id": int(nxt["id"]), "starts_at": nxt["starts_at"]} if nxt else None
    view["partner"] = None
    if _partner_of(signup):
        # Đợt 3 (SS1c): the partner court this sheet is played at (court_partners on only).
        from api import routes_courts

        view["partner"] = routes_courts.place_view(cur, _partner_of(signup))
    return view


def _partner_of(signup) -> Optional[int]:
    try:
        pid = signup["partner_id"]
    except (KeyError, IndexError):
        return None
    return int(pid) if pid else None


def _marks_for(cur, group_id: int, keys: Set[str]) -> List[Dict[str, Any]]:
    """Late give-ups and no-shows within 30 days, newest first, so the owner can take
    one back when there was a good reason."""
    keys = {k for k in keys if k}
    if not keys:
        return []
    late_since = (today_vn() - timedelta(days=LATE_CANCEL_DAYS)).isoformat()
    marks = ",".join("?" * len(keys))
    cur.execute(
        f"""
        SELECT m.id, m.name, m.kind, m.created_at, m.hours_before, s.title, s.starts_at
        FROM reliability_marks m LEFT JOIN signups s ON s.id = m.signup_id
        WHERE m.group_id = ? AND m.removed_at IS NULL AND m.kind IN ('late_cancel', 'no_show')
          AND substr(m.created_at, 1, 10) >= ?
          AND m.name_key IN ({marks})
        ORDER BY m.created_at DESC, m.id DESC
        LIMIT 30
        """,
        (group_id, late_since, *keys),
    )
    return [
        {
            "id": int(r["id"]),
            "name": r["name"],
            "kind": r["kind"],
            "created_at": r["created_at"],
            "hours_before": r["hours_before"],
            "sheet": r["title"] or "",
            "starts_at": r["starts_at"] or "",
        }
        for r in cur.fetchall()
    ]


def _signup_for_group(cur, signup_id: int, group_id: int):
    cur.execute("SELECT * FROM signups WHERE id = ? AND group_id = ?", (signup_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch đăng ký.")
    return row


def _end_of(signup) -> str:
    """The sheet's end time ("HH:MM") or '' (sheets made before 17/12/2026 have none)."""
    return str((signup["end_time"] if "end_time" in signup.keys() else "") or "")


def _clean_end(start: str, end: str) -> str:
    """'' or "HH:MM": an end time needs a start time and cannot equal it (past midnight is fine)."""
    end = (end or "").strip()
    if not end:
        return ""
    if not TIME_RE.match(end):
        raise HTTPException(status_code=400, detail="Giờ kết thúc không hợp lệ.")
    if not TIME_RE.match((start or "").strip()):
        raise HTTPException(status_code=400, detail="Chọn giờ bắt đầu trước khi chọn giờ kết thúc.")
    if end == start.strip():
        raise HTTPException(status_code=400, detail="Giờ kết thúc phải khác giờ bắt đầu.")
    return end


def _sheet_date(signup) -> Optional[date]:
    try:
        return date.fromisoformat(str(signup["starts_at"])[:10])
    except ValueError:
        return None


def _existing_next(cur, signup):
    next_id = signup["next_id"] if "next_id" in signup.keys() else None
    if not next_id:
        return None
    cur.execute("SELECT * FROM signups WHERE id = ? AND group_id = ?", (next_id, signup["group_id"]))
    return cur.fetchone()


def _open_count(cur, group_id: int) -> int:
    cur.execute(
        "SELECT COUNT(*) AS n FROM signups WHERE group_id = ? AND status = 'open' AND session_id IS NULL",
        (group_id,),
    )
    return int(cur.fetchone()["n"])


def _create_next(cur, signup):
    """Next week's copy of a sheet (same weekday, time, place, slots, price), or the one
    made before. Never in the past: weeks are skipped up to today. None at the open limit."""
    existing = _existing_next(cur, signup)
    if existing:
        return existing
    start = _sheet_date(signup)
    if start is None or _open_count(cur, signup["group_id"]) >= MAX_OPEN:
        return None
    today = today_vn()
    new_day = start + timedelta(days=7)
    while new_day < today:
        new_day += timedelta(days=7)
    time_part = str(signup["starts_at"])[10:]
    old_dm, new_dm = start.strftime("%d/%m"), new_day.strftime("%d/%m")
    # A partner court added for one evening (đợt 3, ST3) does not repeat next week.
    try:
        extra = len(json.loads(signup["price_plan"] or "{}").get("extra_courts") or [])
    except (TypeError, ValueError, AttributeError, KeyError, IndexError):
        extra = 0
    base_courts = max(0, int(signup["courts"] or 0) - extra)
    base_slots = max(0, int(signup["slots"] or 0) - extra * 4) if int(signup["slots"] or 0) else 0
    title = str(signup["title"]).replace(old_dm, new_dm)[:120]
    cur.execute(
        """
        INSERT INTO signups (group_id, token, title, starts_at, venue, slots, guest_fee, note, repeat_weekly,
                             deposit, deposit_member_id, level, tags,
                             fee_female, level_min, level_max, courts, includes, shuttle,
                             cancel_hours, deposit_strikes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            signup["group_id"],
            _new_token(cur),
            title,
            new_day.isoformat() + time_part,
            signup["venue"],
            base_slots,
            signup["guest_fee"],
            signup["note"],
            int(bool(signup["repeat_weekly"])),
            int(signup["deposit"] or 0),
            signup["deposit_member_id"],
            signup["level"] or "",
            signup["tags"] or "",
            int(signup["fee_female"] or 0),
            signup["level_min"] or "",
            signup["level_max"] or "",
            base_courts,
            signup["includes"] or "",
            signup["shuttle"] or "",
            _cancel_hours(signup),
            int(signup["deposit_strikes"] or 0),
        ),
    )
    next_id = int(cur.lastrowid)
    cur.execute("UPDATE signups SET next_id = ? WHERE id = ?", (next_id, signup["id"]))
    cur.execute(
        "UPDATE signups SET end_time = ?, partner_id = ?, opened_by = ? WHERE id = ?",
        (_end_of(signup), _partner_of(signup), signup["opened_by"] or "", next_id),
    )
    _reprice(cur, signup, next_id, new_day, time_part.strip())
    cur.execute("SELECT * FROM signups WHERE id = ?", (next_id,))
    return cur.fetchone()


def _reprice(cur, signup, next_id: int, day: date, clock: str) -> None:
    """Đợt 8.10: a sheet priced with the calculator carries its inputs to next week; with the
    group's court prices saved, next week's price follows them (VD the court raised the
    peak price). A sheet priced by hand keeps its price."""
    try:
        plan = clean_plan(json.loads(signup["price_plan"] or "{}"))
    except (KeyError, IndexError, ValueError):
        plan = {}
    if not plan:
        return
    cur.execute("SELECT court_rates FROM groups WHERE id = ?", (signup["group_id"],))
    row = cur.fetchone()
    try:
        rates = clean_rates(json.loads((row["court_rates"] if row else "") or "{}"))
    except ValueError:
        rates = {}
    cur.execute("UPDATE signups SET price_plan = ? WHERE id = ?", (json.dumps(plan), next_id))
    if not rates:
        return
    cost = court_cost(rates, day, clock, plan["hours"], int(plan["courts"]))
    price = plan_price(plan, cost["total"])
    if price["price"]:
        cur.execute("UPDATE signups SET guest_fee = ?, fee_female = ? WHERE id = ?", (price["price"], price["price_female"], next_id))


def _roll_weekly(cur, signup):
    """For a weekly sheet whose evening has passed: the sheet people should see now."""
    for _ in range(60):
        start = _sheet_date(signup)
        if not signup["repeat_weekly"] or start is None or start >= today_vn():
            return signup
        nxt = _create_next(cur, signup)
        if nxt is None:
            return signup
        # The evening is over: the old sheet stops taking names and leaves the open count.
        cur.execute("UPDATE signups SET status = 'closed' WHERE id = ? AND status = 'open'", (signup["id"],))
        signup = nxt
    return signup


def _waiting_ids(cur, signup) -> Set[int]:
    return {e["id"] for e in _entries(cur, dict(signup))["waitlist"]}


def _promote(cur, signup, waiting_before: Set[int]) -> List[str]:
    """Names that were waiting and now have a place: mark them (once) and return them."""
    cur.execute("SELECT * FROM signups WHERE id = ?", (signup["id"],))
    fresh = cur.fetchone()
    moved = [e for e in _entries(cur, dict(fresh))["going"] if e["id"] in waiting_before]
    if moved:
        now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
        cur.executemany(
            "UPDATE signup_entries SET promoted_at = ? WHERE id = ? AND promoted_at IS NULL",
            [(now, e["id"]) for e in moved],
        )
    return [e["name"] for e in moved]


def _add_entry(cur, signup, name: str, device_key: str, gender: str = "", level: str = "") -> Dict[str, Any]:
    cleaned = _clean_name(name)
    key = name_key(cleaned)
    cur.execute("SELECT id FROM signup_entries WHERE signup_id = ? AND name_key = ?", (signup["id"], key))
    existing = cur.fetchone()
    if existing:
        return {"entry_id": int(existing["id"]), "duplicate": True}
    gender = gender if gender in ("m", "f") else ""
    level = level if level in LEVEL_SCALE else ""
    cur.execute("SELECT COUNT(*) AS n FROM signup_entries WHERE signup_id = ?", (signup["id"],))
    if int(cur.fetchone()["n"]) >= MAX_ENTRIES:
        raise HTTPException(status_code=409, detail="Danh sách đã quá dài, nhờ trưởng nhóm kiểm tra lại.")
    cur.execute(
        "INSERT INTO signup_entries (signup_id, name, name_key, device_key, gender, level) VALUES (?, ?, ?, ?, ?, ?)",
        (signup["id"], cleaned, key, str(device_key or "")[:64], gender, level),
    )
    return {"entry_id": int(cur.lastrowid), "duplicate": False}


MAX_COMPANIONS = 3


def _add_companions(cur, signup, entry_id: int, names: List[str], device_key: str) -> List[int]:
    """Đợt 8.10: friends coming with entry_id's person — a seat each (after them in line, so
    some may land on the waiting list), same phone, marked with_entry_id. A blank name
    becomes "Bạn của <tên>"; a name already on the sheet gets a number."""
    cur.execute("SELECT name FROM signup_entries WHERE id = ?", (entry_id,))
    owner = cur.fetchone()
    if not owner:
        return []
    cur.execute("SELECT name_key FROM signup_entries WHERE signup_id = ?", (signup["id"],))
    taken = {r["name_key"] for r in cur.fetchall()}
    cur.execute("SELECT COUNT(*) AS n FROM signup_entries WHERE signup_id = ?", (signup["id"],))
    room = MAX_ENTRIES - int(cur.fetchone()["n"])
    added: List[int] = []
    for raw in list(names)[:MAX_COMPANIONS]:
        if room <= 0:
            break
        raw = " ".join(str(raw or "").split())
        base = _clean_name(raw) if raw else _clean_name(f"Bạn của {owner['name']}")[:40]
        name, n = base, 1
        while name_key(name) in taken:
            n += 1
            name = _clean_name(f"{base} {n}")
        taken.add(name_key(name))
        cur.execute(
            "INSERT INTO signup_entries (signup_id, name, name_key, device_key, with_entry_id) VALUES (?, ?, ?, ?, ?)",
            (signup["id"], name, name_key(name), str(device_key or "")[:64], entry_id),
        )
        added.append(int(cur.lastrowid))
        room -= 1
    return added


# ---------- Group side ----------


def deposit_access(access: Dict[str, Any]) -> Dict[str, bool]:
    pro = pro_settings()
    pro_only = bool(pro.get("deposit_pro_only", True)) and _selling(pro)
    can_set = (not pro_only) or pro_is_active(access.get("plan"), access.get("pro_until"))
    return {"pro_only": pro_only, "can_set": can_set}


def _deposit_settings(cur, access: Dict[str, Any], deposit: int, member_id: Optional[int]):
    """(deposit, receiver id) to store; 402 for a group that needs PRO, 400 for a bad receiver."""
    if not deposit:
        return 0, member_id
    if not deposit_access(access)["can_set"]:
        raise HTTPException(
            status_code=402,
            detail="Cọc giữ chỗ dành cho nhóm PRO. Trưởng nhóm nâng cấp ở thẻ ⭐ PRO trong tab Thành viên (có dùng thử).",
        )
    if not member_id:
        raise HTTPException(status_code=400, detail="Chọn người nhận tiền cọc.")
    cur.execute(
        "SELECT account_no FROM members WHERE id = ? AND group_id = ?",
        (member_id, access["group_id"]),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Người nhận cọc không thuộc nhóm này.")
    if not str(row["account_no"] or "").strip():
        raise HTTPException(status_code=400, detail="Người nhận cọc chưa có số tài khoản. Thêm STK ở tab Thành viên trước nhé.")
    return int(deposit), int(member_id)


DEPOSIT_HOST_ONLY = "Chỉ Trưởng nhóm đặt hoặc đổi cọc giữ chỗ và người nhận cọc."


def _paid_deposits(cur, signup_id: int) -> Tuple[int, int]:
    """(people, đồng) already paid on a sheet that has not become a session yet."""
    cur.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(paid_amount), 0) AS total FROM signup_entries WHERE signup_id = ? AND paid_amount > 0",
        (signup_id,),
    )
    row = cur.fetchone()
    return int(row["n"]), int(row["total"])


def _deposit_log(cur, access: Dict[str, Any], line: str) -> None:
    add_log(cur, access["group_id"], None, "Cọc giữ chỗ", now_vn_text()[:10], actor_of(access), [line])


@router.get("/api/signups")
def list_signups(access: Dict[str, Any] = Depends(require_access)):
    since = (today_vn() - timedelta(days=KEEP_DAYS)).isoformat()
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT * FROM signups
            WHERE group_id = ? AND repeat_weekly = 1 AND next_id IS NULL AND substr(starts_at, 1, 10) < ?
            """,
            (access["group_id"], today_vn().isoformat()),
        )
        for row in cur.fetchall():
            _roll_weekly(cur, row)
        # Left open long after its evening: closed, unless it holds deposits somebody paid
        # (this line is the only trace of that money until it goes into an evening).
        cur.execute(
            """
            UPDATE signups SET status = 'closed'
            WHERE group_id = ? AND status = 'open' AND session_id IS NULL AND substr(starts_at, 1, 10) < ?
              AND NOT EXISTS (SELECT 1 FROM signup_entries e WHERE e.signup_id = signups.id AND COALESCE(e.paid_amount, 0) > 0)
            """,
            (access["group_id"], (today_vn() - timedelta(days=STALE_DAYS)).isoformat()),
        )
        cur.execute(
            """
            SELECT * FROM signups
            WHERE group_id = ? AND (substr(starts_at, 1, 10) >= ? OR (status = 'open' AND session_id IS NULL AND next_id IS NULL))
            ORDER BY starts_at ASC, id ASC
            LIMIT 10
            """,
            (access["group_id"], since),
        )
        return [_group_view(cur, row, access=access) for row in cur.fetchall()]


@router.post("/api/signups", status_code=201)
def create_signup(payload: SignupIn, access: Dict[str, Any] = Depends(require_access)):
    starts_at = f"{payload.date} {payload.time}".strip()
    end_time = _clean_end(payload.time, payload.end_time)
    with db_cursor() as cur:
        if _open_count(cur, access["group_id"]) >= MAX_OPEN:
            raise HTTPException(status_code=409, detail="Nhóm đang mở 10 lịch đăng ký. Đóng bớt lịch cũ trước nhé.")
        deposit, receiver = _deposit_settings(cur, access, payload.deposit, payload.deposit_member_id)
        if deposit:
            # A deposit asks people outside the group to send money to a named account.
            ensure_leader(access, DEPOSIT_HOST_ONLY)
        cur.execute(
            """
            INSERT INTO signups (group_id, token, title, starts_at, venue, slots, guest_fee, note, repeat_weekly,
                                 deposit, deposit_member_id, level, tags,
                                 fee_female, level_min, level_max, courts, includes, shuttle,
                                 cancel_hours, deposit_strikes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                access["group_id"],
                _new_token(cur),
                payload.title.strip(),
                starts_at,
                payload.venue.strip(),
                payload.slots,
                payload.guest_fee,
                payload.note.strip(),
                int(payload.repeat_weekly),
                deposit,
                receiver,
                payload.level,
                clean_tags(payload.tags),
                payload.fee_female,
                payload.level_min,
                payload.level_max,
                payload.courts,
                payload.includes.strip(),
                payload.shuttle.strip(),
                payload.cancel_hours,
                payload.deposit_strikes,
            ),
        )
        signup_id = int(cur.lastrowid)
        cur.execute("UPDATE signups SET opened_by = ? WHERE id = ?", (_phone_of(access), signup_id))
        if end_time:
            cur.execute("UPDATE signups SET end_time = ? WHERE id = ?", (end_time, signup_id))
        plan = clean_plan(payload.price_plan)
        if plan:
            cur.execute("UPDATE signups SET price_plan = ? WHERE id = ?", (json.dumps(plan), signup_id))
        if payload.partner_id:
            # Đợt 3 (SS1): the court picked from the suggestions; unknown / hidden = not linked.
            from api import routes_courts

            cur.execute("UPDATE signups SET partner_id = ? WHERE id = ?", (routes_courts.place_id(cur, payload.partner_id), signup_id))
        record_monetization_event(cur, "signup_create", "deposit" if deposit else "", group_id=access["group_id"])
        return _group_view(cur, _signup_for_group(cur, signup_id, access["group_id"]), access=access)


@router.patch("/api/signups/{signup_id}")
def update_signup(signup_id: int, payload: SignupUpdate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        _ensure_runs(access, row)
        waiting = _waiting_ids(cur, row)
        status = payload.status or row["status"]
        slots = payload.slots if payload.slots is not None else row["slots"]
        repeat = int(payload.repeat_weekly) if payload.repeat_weekly is not None else int(row["repeat_weekly"])
        deposit, receiver = int(row["deposit"] or 0), row["deposit_member_id"]
        if payload.deposit is not None or payload.deposit_member_id is not None:
            deposit, receiver = _deposit_settings(
                cur,
                access,
                payload.deposit if payload.deposit is not None else deposit,
                payload.deposit_member_id if payload.deposit_member_id is not None else receiver,
            )
        was_deposit, was_receiver = int(row["deposit"] or 0), row["deposit_member_id"]
        receiver_moved = bool(deposit) and bool(was_deposit) and receiver != was_receiver
        if deposit != was_deposit or (deposit and receiver != was_receiver):
            ensure_leader(access, DEPOSIT_HOST_ONLY)
            people, total = _paid_deposits(cur, signup_id) if not row["session_id"] else (0, 0)
            if people and (receiver_moved or not deposit):
                # The money already sits in the first receiver's account: a new receiver would be
                # charged for it, and with the deposit off nobody would be credited at all.
                raise HTTPException(
                    status_code=409,
                    detail=f"Đã có {people} người cọc ({total:,}đ)".replace(",", ".")
                    + ". Hoàn cọc rồi bỏ đánh dấu “Đã cọc”, hoặc tạo buổi chơi từ danh sách, trước khi "
                    + ("đổi người nhận cọc." if receiver_moved else "tắt cọc."),
                )
            _deposit_log(
                cur,
                access,
                f"Phiếu “{row['title']}”: cọc {was_deposit:,}đ → {deposit:,}đ".replace(",", ".")
                + (" · đổi người nhận cọc" if receiver != was_receiver else ""),
            )
        level = payload.level if payload.level is not None else (row["level"] or "")
        tags = clean_tags(payload.tags) if payload.tags is not None else (row["tags"] or "")

        def keep(value, column):
            return value if value is not None else row[column]

        cur.execute(
            """
            UPDATE signups SET status = ?, slots = ?, repeat_weekly = ?, deposit = ?, deposit_member_id = ?,
                               level = ?, tags = ?, guest_fee = ?, fee_female = ?, level_min = ?, level_max = ?,
                               courts = ?, includes = ?, shuttle = ?, cancel_hours = ?, deposit_strikes = ?
            WHERE id = ?
            """,
            (
                status,
                slots,
                repeat,
                deposit,
                receiver,
                level,
                tags,
                keep(payload.guest_fee, "guest_fee"),
                keep(payload.fee_female, "fee_female"),
                keep(payload.level_min, "level_min"),
                keep(payload.level_max, "level_max"),
                keep(payload.courts, "courts"),
                payload.includes.strip() if payload.includes is not None else row["includes"],
                payload.shuttle.strip() if payload.shuttle is not None else row["shuttle"],
                keep(payload.cancel_hours, "cancel_hours"),
                keep(payload.deposit_strikes, "deposit_strikes"),
                signup_id,
            ),
        )
        if payload.partner_id is not None:
            from api import routes_courts

            cur.execute(
                "UPDATE signups SET partner_id = ? WHERE id = ?",
                (routes_courts.place_id(cur, payload.partner_id) if payload.partner_id else None, signup_id),
            )
        _promote(cur, row, waiting)
        return _group_view(cur, _signup_for_group(cur, signup_id, access["group_id"]), access=access)


@router.post("/api/signups/{signup_id}/next", status_code=201)
def next_week_signup(signup_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Copy a sheet to the same weekday next week (or return the copy made before)."""
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        _ensure_runs(access, row)
        nxt = _create_next(cur, row)
        if nxt is None:
            raise HTTPException(status_code=409, detail="Nhóm đang mở 10 lịch đăng ký. Đóng bớt lịch cũ trước nhé.")
        return _group_view(cur, nxt, access=access)


@router.delete("/api/signups/{signup_id}")
def delete_signup(signup_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        _ensure_runs(access, row)
        people, total = _paid_deposits(cur, signup_id) if not row["session_id"] else (0, 0)
        if people:
            # Deleting the sheet would wipe who paid and make the public link 404.
            raise HTTPException(
                status_code=409,
                detail=f"Phiếu này có {people} người đã cọc ({total:,}đ)".replace(",", ".")
                + ". Tạo buổi chơi từ danh sách để tiền cọc được trừ vào tiền buổi, hoặc hoàn cọc rồi bỏ đánh dấu “Đã cọc” trước khi xóa.",
            )
        cur.execute("DELETE FROM signup_entries WHERE signup_id = ?", (signup_id,))
        cur.execute("DELETE FROM signups WHERE id = ?", (signup_id,))
    return {"ok": True}


@router.post("/api/signups/{signup_id}/entries", status_code=201)
def add_signup_entry_by_group(signup_id: int, payload: SignupEntryIn, access: Dict[str, Any] = Depends(require_access)):
    """The organiser adds someone who answered in the chat instead of using the link."""
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        result = _add_entry(cur, row, payload.name, "", payload.gender, payload.level)
        if payload.companions and not result["duplicate"]:
            _add_companions(cur, row, result["entry_id"], payload.companions, "")
        return _group_view(cur, row, access=access)


@router.delete("/api/signups/{signup_id}/entries/{entry_id}")
def remove_signup_entry(
    signup_id: int, entry_id: int, late: bool = False, access: Dict[str, Any] = Depends(require_access)
):
    """late=1: the owner removes someone who told them after the deadline (goes in the book)."""
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        _ensure_runs(access, row)
        waiting = _waiting_ids(cur, row)
        cur.execute("SELECT name, paid_amount FROM signup_entries WHERE id = ? AND signup_id = ?", (entry_id, signup_id))
        entry = cur.fetchone()
        if entry and int(entry["paid_amount"] or 0) > 0 and not row["session_id"]:
            # B40: the deposit is in the receiver's account; this line is the only trace of it.
            raise HTTPException(
                status_code=409,
                detail=f"{entry['name']} đã cọc {int(entry['paid_amount']):,}đ".replace(",", ".")
                + ". Hoàn cọc rồi bỏ đánh dấu “Đã cọc” trước khi xoá tên.",
            )
        if entry and late and _is_owner(access) and entry_id not in waiting:
            _record_mark(cur, row, entry_id, entry["name"], "late_cancel", hours_before_start(row["starts_at"]))
        cur.execute("DELETE FROM signup_entries WHERE id = ? AND signup_id = ?", (entry_id, signup_id))
        _promote(cur, row, waiting)
        return _group_view(cur, row, access=access)


def _ensure_deposit_marker(cur, access: Dict[str, Any], account_id, row) -> None:
    """Soát tiền 20/12/2026 (B39, B41): who may say a deposit arrived, take that back, or drop a
    deposit from a session — the receiver of the deposits, the Trưởng nhóm, the Phó nhóm (as for
    a transfer of a session, R1–R4). Any other phone in the group only reads it."""
    to_id = int(row["deposit_member_id"] or 0) if row is not None else 0
    name = ""
    if to_id:
        cur.execute("SELECT name FROM members WHERE id = ?", (to_id,))
        found = cur.fetchone()
        name = found["name"] if found else ""
    pay_marks.ensure_can_mark(cur, access, account_id, to_id, name)


@router.post("/api/signups/{signup_id}/entries/{entry_id}/paid")
def mark_signup_paid(
    signup_id: int, entry_id: int, payload: SignupPaidIn, request: Request, access: Dict[str, Any] = Depends(require_access)
):
    """The organiser saw the deposit arrive (or ticked it by mistake)."""
    account_id = login_account_id(request)
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        _ensure_deposit_marker(cur, access, account_id, row)
        amount = int(row["deposit"] or 0)
        if payload.paid and not amount:
            raise HTTPException(status_code=400, detail="Lịch này không thu cọc.")
        if row["session_id"]:
            raise HTTPException(status_code=409, detail="Lịch đã thành buổi chơi — sửa khoản cọc trong buổi đó.")
        cur.execute(
            "UPDATE signup_entries SET paid_amount = ? WHERE id = ? AND signup_id = ?",
            (amount if payload.paid else 0, entry_id, signup_id),
        )
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không tìm thấy tên này trong danh sách.")
        cur.execute("SELECT name FROM signup_entries WHERE id = ?", (entry_id,))
        who = cur.fetchone()["name"]
        _deposit_log(
            cur,
            access,
            (f"Đánh dấu đã cọc: {who} {amount:,}đ".replace(",", ".") if payload.paid else f"Bỏ đánh dấu đã cọc: {who}")
            + f" · phiếu “{row['title']}”",
        )
        if payload.paid:
            record_monetization_event(cur, "signup_deposit", "paid", group_id=access["group_id"])
        return _group_view(cur, row, access=access)


def _checked_in_keys(cur, signup):
    """Đợt 8.6: names (name_key) checked in by QR at the session made from this sheet; None
    when nobody used the QR (then the host's list is the only source, as before)."""
    if not signup["session_id"]:
        return None
    cur.execute(
        "SELECT m.name FROM session_checkins c JOIN members m ON m.id = c.member_id WHERE c.session_id = ?",
        (signup["session_id"],),
    )
    names = [r["name"] for r in cur.fetchall()]
    return {name_key(n) for n in names} if names else None


@router.post("/api/signups/{signup_id}/entries/{entry_id}/no-show")
def mark_no_show(signup_id: int, entry_id: int, payload: SignupNoShowIn, access: Dict[str, Any] = Depends(require_owner)):
    """Sổ độ tin cậy: the owner marks (or un-marks) someone on the list who did not come."""
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        cur.execute("SELECT name FROM signup_entries WHERE id = ? AND signup_id = ?", (entry_id, signup_id))
        entry = cur.fetchone()
        if not entry:
            raise HTTPException(status_code=404, detail="Không tìm thấy tên này trong danh sách.")
        if entry_id in _waiting_ids(cur, row):
            raise HTTPException(status_code=409, detail="Người trong danh sách chờ không có chỗ nên không tính vắng.")
        if not _has_started(row):
            raise HTTPException(status_code=409, detail="Chưa tới giờ chơi — tới giờ rồi mới ghi được “không đến”.")
        checked = _checked_in_keys(cur, row)
        if payload.no_show and checked and name_key(entry["name"]) in checked:
            raise HTTPException(status_code=409, detail=f"{entry['name']} đã điểm danh QR tại sân — không ghi vắng được.")
        cur.execute(
            "SELECT id FROM reliability_marks WHERE signup_id = ? AND entry_id = ? AND kind = 'no_show' AND removed_at IS NULL",
            (signup_id, entry_id),
        )
        existing = cur.fetchone()
        if payload.no_show and not existing:
            _record_mark(cur, row, entry_id, entry["name"], "no_show", hours_before_start(row["starts_at"]))
            record_monetization_event(cur, "reliability", "no_show", group_id=access["group_id"])
        elif not payload.no_show and existing:
            cur.execute("DELETE FROM reliability_marks WHERE id = ?", (existing["id"],))
        return _group_view(cur, row, access=access)


@router.post("/api/reliability/marks/{mark_id}/remove")
def remove_reliability_mark(mark_id: int, payload: MarkRemoveIn, access: Dict[str, Any] = Depends(require_owner)):
    """Take a late give-up / no-show back (ốm, kẹt việc gấp…): kept with the reason, no longer counted."""
    with db_cursor() as cur:
        cur.execute(
            "UPDATE reliability_marks SET removed_at = ?, removed_note = ? WHERE id = ? AND group_id = ? AND removed_at IS NULL",
            (_now_text(), payload.note.strip(), mark_id, access["group_id"]),
        )
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không tìm thấy ghi chú này.")
        record_monetization_event(cur, "reliability", "remove", group_id=access["group_id"])
        return {"ok": True}


@router.post("/api/signups/{signup_id}/session")
def signup_to_session(signup_id: int, access: Dict[str, Any] = Depends(require_access)):
    """Turn the confirmed names (not the waiting list) into a session of this group."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cost_lock.ensure_new_session_writer(cur, access)
        row = _signup_for_group(cur, signup_id, group_id)
        signup = dict(row)
        going = _entries(cur, signup)["going"]
        if not going:
            raise HTTPException(status_code=400, detail="Chưa có ai đăng ký.")
        cur.execute("SELECT id, name, is_active, is_regular FROM members WHERE group_id = ?", (group_id,))
        members = [dict(r) for r in cur.fetchall()]
        by_key: Dict[str, Dict[str, Any]] = {}
        # Active members win over hidden ones with the same name.
        for member in sorted(members, key=lambda m: (int(m["is_active"]), -int(m["id"]))):
            by_key[name_key(member["name"])] = member
        participant_ids: List[int] = []
        added: List[str] = []
        deposits: List[Dict[str, int]] = []
        member_of: Dict[int, int] = {}  # entry id -> member id
        receiver = _deposit_receiver(cur, signup)
        for entry in going:
            member = by_key.get(name_key(entry["name"]))
            if member is None:
                cur.execute(
                    "INSERT INTO members (name, is_regular, group_id, gender) VALUES (?, 0, ?, ?)",
                    (entry["name"], group_id, entry["gender"]),
                )
                member = {"id": int(cur.lastrowid), "name": entry["name"], "is_active": 1, "is_regular": 0}
                by_key[name_key(entry["name"])] = member
                added.append(entry["name"])
            elif not int(member["is_active"]):
                cur.execute("UPDATE members SET is_active = 1 WHERE id = ?", (member["id"],))
            if entry["gender"]:
                # Fill a missing gender only: never overwrite what the group set itself.
                cur.execute(
                    "UPDATE members SET gender = ? WHERE id = ? AND COALESCE(gender, '') = ''",
                    (entry["gender"], member["id"]),
                )
            if member["id"] not in participant_ids:
                participant_ids.append(int(member["id"]))
            member_of[entry["id"]] = int(member["id"])
            routes_passport.attach_to_guest(cur, int(member["id"]), bool(int(member.get("is_regular") or 0)), entry.get("passport_account"))
        covered: Dict[int, int] = {}  # friend's member id -> registrant's member id
        for entry in going:
            host_member = member_of.get(entry["with_id"]) if entry["with_id"] else None
            if host_member and host_member != member_of[entry["id"]]:
                covered[member_of[entry["id"]]] = host_member
        for entry in going:
            payer = covered.get(member_of[entry["id"]], member_of[entry["id"]])
            if receiver and entry["paid_amount"] > 0 and payer != receiver["member_id"]:
                deposits.append({"from": payer, "amount": entry["paid_amount"]})
    extra_courts = []
    try:
        sheet_plan = json.loads(signup.get("price_plan") or "{}")
        extra_courts = [x for x in (sheet_plan.get("extra_courts") or []) if isinstance(x, dict) and int(x.get("amount") or 0) > 0][:6]
    except (TypeError, ValueError, AttributeError):
        extra_courts = []
    main_court = None
    with db_cursor() as cur:
        # Đợt 3 (SS1c): the sheet's own court booked through the app and kept by the court.
        cur.execute(
            "SELECT h.*, p.name AS partner_name FROM court_holds h JOIN partners p ON p.id = h.partner_id WHERE h.signup_id = ? AND h.main = 1 AND h.status IN ('held', 'done') ORDER BY h.id DESC LIMIT 1",
            (signup_id,),
        )
        row = cur.fetchone()
        if row:
            main_court = {"hold_id": int(row["id"]), "label": f"{row['court']} · {row['partner_name']}", "amount": int(row["amount"])}
    own_courts = max(0, int(signup.get("courts") or 0) - len(extra_courts) - (1 if main_court else 0))
    full = create_session(
        SessionCreate(
            title=signup["title"],
            played_at=signup["starts_at"][:10],
            start_time=signup["starts_at"][11:16] if TIME_RE.match(signup["starts_at"][11:16]) else "",
            end_time=_end_of(signup) if TIME_RE.match(signup["starts_at"][11:16]) else "",
            guest_fee=int(signup["guest_fee"] or 0),
            guest_fee_female=int(signup.get("fee_female") or 0),
            notes=signup["venue"],
            participant_ids=participant_ids,
            # The courts typed on the sheet are tonight's courts (the cost row prefills them); a
            # partner court added for the people waiting (đợt 3, ST3) is its own expense below.
            price_plan={"courts": min(MAX_COURTS, own_courts)} if own_courts > 0 else {},
        ),
        access,
    )
    next_view = None
    with db_cursor() as cur:
        session_id = int(full["session"]["id"])
        cur.execute(
            "UPDATE signups SET session_id = ?, status = 'closed' WHERE id = ?",
            (session_id, signup_id),
        )
        if covered:
            cur.executemany(
                "UPDATE session_participants SET payer_member_id = ? WHERE session_id = ? AND member_id = ?",
                [(payer, session_id, friend) for friend, payer in covered.items()],
            )
        if deposits:
            cur.executemany(
                "INSERT INTO session_prepayments (session_id, from_member_id, to_member_id, amount, note) VALUES (?, ?, ?, ?, ?)",
                [(session_id, d["from"], receiver["member_id"], d["amount"], "Cọc giữ chỗ") for d in deposits],
            )
        booked = ([dict(main_court, main=True)] if main_court else []) + list(extra_courts)
        if booked and participant_ids:
            payer = _extra_court_payer(cur, group_id, participant_ids, booked)
            for x in booked:
                cur.execute(
                    """
                    INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee)
                    VALUES (?, 'court', ?, 'equal_split', ?, ?, NULL, 0)
                    """,
                    (session_id, f"{'Tiền sân' if x.get('main') else 'Sân thêm'} · {str(x.get('label') or '')[:60]}", payer, int(x["amount"])),
                )
                expense_id = int(cur.lastrowid)
                cur.executemany(
                    "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
                    [(expense_id, int(mid)) for mid in participant_ids],
                )
        if covered or deposits or booked:
            full = _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        if signup.get("repeat_weekly"):
            row = _signup_for_group(cur, signup_id, group_id)
            nxt = _create_next(cur, row)
            if nxt is not None:
                next_view = _group_view(cur, nxt, access=access)
    return {
        "session": full,
        "new_members": added,
        "next": next_view,
        "deposits": {"count": len(deposits), "total": sum(d["amount"] for d in deposits)},
    }


def _extra_court_payer(cur, group_id: int, participant_ids, extra_courts) -> int:
    """Who pays the partner court at the venue: the host who held it (their approved name in
    this group), else the first person of the evening — the host fixes it like any expense."""
    hold_ids = [int(x.get("hold_id") or 0) for x in extra_courts]
    if hold_ids:
        cur.execute(
            f"""
            SELECT c.member_id FROM court_holds h JOIN name_claims c ON c.account_id = h.account_id AND c.group_id = ? AND c.status = 'approved'
            WHERE h.id IN ({','.join('?' * len(hold_ids))}) LIMIT 1
            """,
            (group_id, *hold_ids),
        )
        row = cur.fetchone()
        if row and int(row["member_id"]) in {int(m) for m in participant_ids}:
            return int(row["member_id"])
    return int(participant_ids[0])


@router.delete("/api/sessions/{session_id}/prepayments/{prepayment_id}")
def delete_prepayment(session_id: int, prepayment_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """Drop a deposit recorded by mistake (or refunded outside the app)."""
    account_id = login_account_id(request)
    with db_cursor() as cur:
        _load_session_full(cur, session_id, access["group_id"])  # 404 for another group's session
        guard_session(cur, session_id)
        cur.execute("SELECT p.to_member_id, m.name FROM session_prepayments p LEFT JOIN members m ON m.id = p.to_member_id WHERE p.id = ? AND p.session_id = ?", (prepayment_id, session_id))
        prepaid = cur.fetchone()
        if prepaid is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản cọc này.")
        # B41: dropping a deposit makes the person who paid it owe it again.
        pay_marks.ensure_can_mark(cur, access, account_id, int(prepaid["to_member_id"] or 0), prepaid["name"] or "")
        cur.execute("DELETE FROM session_prepayments WHERE id = ? AND session_id = ?", (prepayment_id, session_id))
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản cọc này.")
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


# ---------- Public link ----------


def _public_signup(cur, token: str):
    code = str(token or "").strip().upper()
    if not TOKEN_RE.match(code):
        raise HTTPException(status_code=404, detail="Link đăng ký không đúng hoặc đã bị xóa.")
    cur.execute("SELECT * FROM signups WHERE token = ?", (code,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link đăng ký không đúng hoặc đã bị xóa.")
    return _roll_weekly(cur, row)


@router.get("/api/public/signups/{token}")
def public_signup(token: str):
    with db_cursor() as cur:
        row = _public_signup(cur, token)
        view = _public_view(cur, row)
        if _is_past(row):
            view.update(status="closed", past=True)
        return view


@router.post("/api/public/signups/{token}/entries", status_code=201)
def public_add_entry(token: str, payload: SignupEntryIn, request: Request):
    with db_cursor() as cur:
        row = _public_signup(cur, token)
        if row["status"] != "open":
            raise HTTPException(status_code=409, detail="Lịch này đã đóng đăng ký.")
        if _is_past(row):
            raise HTTPException(status_code=409, detail="Buổi này đã qua, không ghi tên được nữa. Hỏi trưởng nhóm link buổi tới nhé.")
        consents.require(cur, request, payload.device_key)
        if not _signup_entry_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Máy này đã đăng ký nhiều tên trong 1 giờ. Thử lại sau.")
        result = _add_entry(cur, row, payload.name, payload.device_key, payload.gender, payload.level)
        if payload.passport and not result["duplicate"]:
            account_id = login_account_id(request)
            if account_id and routes_passport.shared_summary(cur, account_id):
                cur.execute("UPDATE signup_entries SET passport_account = ? WHERE id = ?", (int(account_id), result["entry_id"]))
                record_monetization_event(cur, "passport", "signup", int(row["group_id"]))
        friends: List[int] = []
        if payload.companions and not result["duplicate"]:
            friends = _add_companions(cur, row, result["entry_id"], payload.companions, payload.device_key)
        view = _public_view(cur, row)
        view["mine"] = _mine(cur, row, payload.device_key)
    place = next((i + 1 for i, e in enumerate(view["going"]) if e["id"] == result["entry_id"]), 0)
    wait = next((i + 1 for i, e in enumerate(view["waitlist"]) if e["id"] == result["entry_id"]), 0)
    going_ids = {e["id"] for e in view["going"]}
    return {
        **view,
        "entry_id": result["entry_id"],
        "duplicate": result["duplicate"],
        "place": place,
        "waitlist_place": wait,
        "companion_ids": friends,
        "companions_going": sum(1 for f in friends if f in going_ids),
    }


@router.post("/api/public/signups/{token}/entries/{entry_id}/cancel")
def public_cancel_entry(token: str, entry_id: int, payload: SignupCancelIn):
    with db_cursor() as cur:
        row = _public_signup(cur, token)
        cur.execute(
            "SELECT name, device_key, paid_amount, with_entry_id FROM signup_entries WHERE id = ? AND signup_id = ?",
            (entry_id, row["id"]),
        )
        entry = cur.fetchone()
        if not entry or not entry["device_key"] or entry["device_key"] != payload.device_key:
            raise HTTPException(status_code=403, detail="Chỉ máy đã đăng ký tên này mới hủy được. Nhờ trưởng nhóm xóa giúp nhé.")
        # Đợt 8.10: giving up your place gives up your friends' places too (same phone).
        cur.execute(
            "SELECT id, paid_amount FROM signup_entries WHERE signup_id = ? AND with_entry_id = ? AND device_key = ?",
            (row["id"], entry_id, payload.device_key),
        )
        friends = [dict(r) for r in cur.fetchall()]
        if int(entry["paid_amount"] or 0) > 0 or any(int(f["paid_amount"] or 0) > 0 for f in friends):
            # The organiser keeps the deposit book: they cancel and hand the deposit back.
            raise HTTPException(status_code=409, detail="Bạn đã cọc rồi — nhắn trưởng nhóm để hủy và nhận lại tiền cọc nhé.")
        waiting = _waiting_ids(cur, row)
        was_going = entry_id not in waiting
        cur.execute("DELETE FROM signup_entries WHERE id = ?", (entry_id,))
        if friends:
            cur.executemany("DELETE FROM signup_entries WHERE id = ?", [(f["id"],) for f in friends])
        moved_up = _promote(cur, row, waiting)
        hours = hours_before_start(row["starts_at"])
        late = was_going and hours is not None and hours < _cancel_hours(row)
        # A friend's place given back is the registrant's business: only their own counts.
        if was_going and not entry["with_entry_id"]:
            # Early and late give-ups are both written down, differently: only late ones count.
            _record_mark(cur, row, entry_id, entry["name"], "late_cancel" if late else "early_cancel", hours)
        record_monetization_event(
            cur, "signup_cancel", "wait" if not was_going else "late" if late else "early", row["group_id"]
        )
        return {
            **_public_view(cur, row),
            "mine": _mine(cur, row, payload.device_key),
            "gave_up": {"was_going": was_going, "late": late, "moved_up": moved_up},
        }


@router.post("/api/public/signups/{token}/mine")
def public_signup_mine(token: str, payload: SignupMineIn):
    """This phone's own places (confirmed, deposit owed): the key stays in the body, never the URL."""
    with db_cursor() as cur:
        row = _public_signup(cur, token)
        return {"token": row["token"], "mine": _mine(cur, row, payload.device_key)}


@router.post("/api/public/signups/{token}/entries/{entry_id}/confirm")
def public_confirm_entry(token: str, entry_id: int, payload: SignupCancelIn):
    """"Mình vẫn đi": the player answers the organiser's reminder before the deadline."""
    with db_cursor() as cur:
        row = _public_signup(cur, token)
        cur.execute(
            "SELECT device_key, confirmed_at FROM signup_entries WHERE id = ? AND signup_id = ?",
            (entry_id, row["id"]),
        )
        entry = cur.fetchone()
        if not entry or not entry["device_key"] or entry["device_key"] != payload.device_key:
            raise HTTPException(status_code=403, detail="Chỉ máy đã đăng ký tên này mới xác nhận được.")
        if entry_id in _waiting_ids(cur, row):
            raise HTTPException(status_code=409, detail="Bạn đang ở danh sách chờ — có chỗ rồi mới cần xác nhận.")
        if _has_started(row):
            raise HTTPException(status_code=409, detail="Buổi đã bắt đầu rồi.")
        if not entry["confirmed_at"]:
            cur.execute("UPDATE signup_entries SET confirmed_at = ? WHERE id = ?", (_now_text(), entry_id))
            record_monetization_event(cur, "signup_confirm", "ok", row["group_id"])
        return {**_public_view(cur, row), "mine": _mine(cur, row, payload.device_key)}


# ---------- Calendar file (Thêm vào lịch) ----------

DEFAULT_PUBLIC_URL = "https://smashpay.bot-keep.xyz"
EVENT_HOURS = 2
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _public_base() -> str:
    url = os.environ.get("SMASHPAY_PUBLIC_URL", "").strip()
    return url if url.startswith("https://") else DEFAULT_PUBLIC_URL


def _ics_escape(value: Any) -> str:
    text = str(value or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "")


def _ics_fold(line: str) -> List[str]:
    """RFC 5545: lines over 75 bytes continue on the next line after one space."""
    parts, current, size = [], "", 0
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > 74:
            parts.append(current)
            current, size = " ", 1
        current += ch
        size += width
    parts.append(current)
    return parts


def calendar_ics(view: Dict[str, Any], link: str, now: Optional[datetime] = None) -> str:
    """One VEVENT for the evening (to the end time, else 2 hours; reminder 2 hours before);
    no time = all day."""
    starts_at = str(view.get("starts_at") or "")
    day = date.fromisoformat(starts_at[:10])
    clock = TIME_RE.match(starts_at[11:16])
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SmashPay//Dang ky buoi toi//VI",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:signup-{view['token']}-{day.strftime('%Y%m%d')}@smashpay",
        f"DTSTAMP:{stamp}",
    ]
    if clock:
        # Vietnam has no daylight saving: local = UTC+7 all year.
        start = datetime(day.year, day.month, day.day, int(clock.group(1)), int(clock.group(2))) - timedelta(hours=7)
        end_clock = TIME_RE.match(str(view.get("end_time") or ""))
        if end_clock:
            end = datetime(day.year, day.month, day.day, int(end_clock.group(1)), int(end_clock.group(2))) - timedelta(hours=7)
            if end <= start:
                end += timedelta(days=1)  # 22:00–00:30
        else:
            end = start + timedelta(hours=EVENT_HOURS)
        lines += [f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}", f"DTEND:{end.strftime('%Y%m%dT%H%M%SZ')}"]
    else:
        lines += [f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}", f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}"]
    details = [view.get("group_name") or "", view.get("note") or "", f"Danh sách: {link}"]
    lines += [
        f"SUMMARY:{_ics_escape('🏸 ' + str(view.get('title') or 'Cầu lông'))}",
        f"LOCATION:{_ics_escape(view.get('venue'))}",
        f"DESCRIPTION:{_ics_escape(chr(10).join(d for d in details if d))}",
        f"URL:{link}",
    ]
    if clock:
        lines += ["BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_escape(view.get('title'))}", "END:VALARM"]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    folded: List[str] = []
    for line in lines:
        folded += _ics_fold(line)
    return "\r\n".join(folded) + "\r\n"


@router.get("/api/public/signups/{token}/calendar.ics", include_in_schema=False)
def public_signup_calendar(token: str):
    with db_cursor() as cur:
        view = _public_view(cur, _public_signup(cur, token))
    try:
        body = calendar_ics(view, f"{_public_base()}/?dk={view['token']}")
    except ValueError:
        raise HTTPException(status_code=404, detail="Lịch này chưa có ngày đánh.")
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'inline; filename="smashpay-{view["token"].lower()}.ics"',
            "Cache-Control": "no-store",
        },
    )
