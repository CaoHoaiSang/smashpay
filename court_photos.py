"""Ảnh sân (đợt 3, mẫu AS1–AS7 bản 3, chủ web duyệt 20/12/2026; nằm sau công tắc court_partners).

Pure rules, no database:
- one photo per court ("Sân 5"), chosen before the shutter, plus up to four optional photos of the
  whole hall (toàn nhà, nhà vệ sinh, chỗ ngồi, gửi xe) and a few facts the court ticks;
- an offer only ever shows the photo of its own court — never another court's photo (a nicer court's
  photo on an older court's offer would mislead players about what they pay for);
- nothing is required: a court without a photo still posts, its offer says "Chưa có ảnh" and comes after
  offers with their own court's photo;
- photos age: a reminder from REMIND_DAYS, hidden from FRESH_DAYS;
- after an evening booked through the app, people who checked in by QR are asked once whether the court
  matched its photo; HIDE_REPORTS different phones saying "khác ảnh" within REPORT_DAYS hide that one
  photo until a new one is approved.
"""
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional

FRESH_DAYS = 90
REMIND_DAYS = 75
HIDE_REPORTS = 3
REPORT_DAYS = 30
ASK_DAYS = 3  # how long after the evening the question stays open
MAX_BYTES = 900 * 1024
MIN_SIDE = 480
MAX_SIDE = 2400
MAX_COURTS = 40

AMENITIES = (
    ("hall", "Toàn nhà"),
    ("wc", "Nhà vệ sinh"),
    ("seats", "Chỗ ngồi"),
    ("parking", "Gửi xe"),
)
AMENITY_KEYS = tuple(k for k, _ in AMENITIES)
FACTS = (
    ("wc_split", "Vệ sinh nam / nữ riêng"),
    ("parking", "Gửi xe"),
    ("drinks", "Bán nước"),
    ("cooling", "Quạt / điều hoà"),
)
FACT_KEYS = tuple(k for k, _ in FACTS)
# What a player can say after the evening. "wc_dirty" is about the toilets, the rest about the court.
PLAYER_REASONS = (
    ("older", "Cũ hơn ảnh"),
    ("dirty", "Bẩn"),
    ("dark", "Đèn tối"),
    ("mat", "Thảm rách, trơn"),
    ("wc_dirty", "Nhà vệ sinh bẩn"),
    ("not_this", "Không phải sân này"),
)
PLAYER_REASON_KEYS = tuple(k for k, _ in PLAYER_REASONS)
# Why the site owner sends a photo back; the court sees the words and retakes it.
REJECT_REASONS = (
    ("people", "Có người"),
    ("no_number", "Không thấy số sân"),
    ("wrong", "Không phải sân này"),
    ("text", "Có chữ"),
    ("wc_inside", "Chụp trong buồng vệ sinh"),
    ("plate", "Có biển số xe"),  # 20/12/2026: a licence plate is someone's personal data
)
REJECT_REASON_KEYS = tuple(k for k, _ in REJECT_REASONS)


def court_labels(courts: Any) -> List[str]:
    """The courts of a hall as the court page names them: "Sân 1" … "Sân N"."""
    try:
        n = int(courts or 0)
    except (TypeError, ValueError):
        n = 0
    return [f"Sân {i}" for i in range(1, max(0, min(n, MAX_COURTS)) + 1)]


def clean_slot(slot: Any, courts: Any) -> Optional[str]:
    """A court label of this hall ("Sân 5") or an amenity key; anything else is None."""
    text = " ".join(str(slot or "").split())
    if text in AMENITY_KEYS:
        return text
    return text if text in court_labels(courts) else None


def slot_label(slot: str) -> str:
    return dict(AMENITIES).get(slot, slot)


def is_court(slot: str) -> bool:
    return slot not in AMENITY_KEYS


def clean_facts(raw: Any) -> Dict[str, bool]:
    """Only known facts, as booleans; a fact never ticked stays out (unknown, not "no")."""
    out: Dict[str, bool] = {}
    if isinstance(raw, dict):
        for key in FACT_KEYS:
            if key in raw and raw[key] is not None:
                out[key] = bool(raw[key])
    return out


def fact_labels(facts: Dict[str, bool]) -> List[str]:
    return [label for key, label in FACTS if facts.get(key)]


def _day(text: Any) -> Optional[date]:
    try:
        return datetime.strptime(str(text or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def age_days(taken_at: Any, today: date) -> Optional[int]:
    d = _day(taken_at)
    return None if d is None else max(0, (today - d).days)


def freshness(taken_at: Any, today: date) -> str:
    """ok · old (remind the court) · expired (no longer shown)."""
    age = age_days(taken_at, today)
    if age is None or age >= FRESH_DAYS:
        return "expired"
    return "old" if age >= REMIND_DAYS else "ok"


def shown(photo: Optional[Dict[str, Any]], today: date) -> bool:
    """Players see a photo only when approved, not hidden by reports and younger than FRESH_DAYS."""
    return bool(
        photo
        and photo.get("status") == "ok"
        and not photo.get("hidden_at")
        and freshness(photo.get("taken_at"), today) != "expired"
    )


def for_offer(photos: Iterable[Dict[str, Any]], court: str, today: date) -> Dict[str, Any]:
    """What an offer of `court` may show: its own court's photo, else the hall photo marked as shared,
    else nothing. Amenity photos ride along for players to look at; they never stand in for a court."""
    by_slot: Dict[str, Dict[str, Any]] = {}
    for p in photos:
        if shown(p, today):
            slot = str(p.get("slot") or "")
            best = by_slot.get(slot)
            if not best or str(p.get("taken_at") or "") > str(best.get("taken_at") or ""):
                by_slot[slot] = p
    own = by_slot.get(court)
    hall = by_slot.get("hall")
    extras = [by_slot[k] for k in ("wc", "seats", "parking") if k in by_slot]
    if own:
        kind, main = "court", own
    elif hall:
        kind, main = "hall", hall
    else:
        kind, main = "none", None
    return {"kind": kind, "main": main, "hall": hall if own else None, "extras": extras}


def rank(kind: str) -> int:
    """Offers with their own court's photo first, then a shared hall photo, then none."""
    return {"court": 0, "hall": 1}.get(kind, 2)


def clean_reasons(raw: Any) -> List[str]:
    seen: List[str] = []
    for item in raw if isinstance(raw, (list, tuple)) else []:
        key = str(item or "")
        if key in PLAYER_REASON_KEYS and key not in seen:
            seen.append(key)
    return seen


def reason_target(reason: str) -> str:
    """Which photo a "khác ảnh" reason is about."""
    return "wc" if reason == "wc_dirty" else "court"


def should_hide(reports: Iterable[Dict[str, Any]], since: str, today: date) -> bool:
    """HIDE_REPORTS different phones said "khác ảnh" in REPORT_DAYS, counting only reports made after the
    photo was approved (a retaken photo starts from zero)."""
    devices = set()
    for r in reports:
        when = str(r.get("created_at") or "")
        d = _day(when)
        if d is None or (today - d).days > REPORT_DAYS or (since and when < since):
            continue
        devices.add(str(r.get("device_hash") or ""))
    devices.discard("")
    return len(devices) >= HIDE_REPORTS


def match_line(same: int, total: int) -> str:
    """"Đúng như ảnh · 11/12 người đã đánh Sân 5" — only once a few people answered."""
    if total < 3:
        return ""
    return f"{same}/{total}"


def missing_courts(labels: Iterable[str], have: Iterable[str]) -> List[str]:
    got = set(have)
    return [c for c in labels if c not in got]
