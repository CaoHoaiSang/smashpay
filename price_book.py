"""Bảng giá của nhóm + giá riêng của một buổi (18/12/2026, mẫu G1–G5 chủ web duyệt).

The host sets the group's usual prices once: court (court_rates.py keeps the price bands),
how many courts, where the shuttles come from (the Kho cầu, bought loose at the court at a
price per shuttle, both on the same evening, or included in the court price), parking per
person and who pays it. A
session starts from these and may change any of them for that evening only (`plan`): only the
keys that differ are kept, so a later change to the group's prices still reaches sessions that
did not change that price.

Pure functions, no database.
"""

from typing import Any, Dict

# both = tubes from Kho cầu and shuttles bought at the court, the same evening.
SHUTTLE_MODES = ("stock", "buy", "included", "both")
# court = paid together with the court bill (the court payer is paid back), payer = one
# person paid everybody's parking, self = each pays at the gate (nothing to split).
PARKING_MODES = ("court", "payer", "self")

MAX_COURTS = 20
MAX_COURT_PRICE = 5_000_000
MAX_SHUTTLE_PRICE = 500_000
MAX_SHUTTLE_COUNT = 300
MAX_PARKING = 200_000
MAX_COURT_TOTAL = 50_000_000

DEFAULT_BOOK = {
    "courts": 1,
    "shuttle_mode": "stock",
    "shuttle_price": 0,
    "shuttle_count": 0,
    "parking": 5000,
    "parking_mode": "self",
}

# What a session may change for itself: court_price = one price per court-hour for that evening,
# court_total = the court bill typed as one number ("Gõ tổng tiền sân": no rounding of a price).
PLAN_KEYS = ("courts", "court_price", "court_total", "shuttle_mode", "shuttle_price", "shuttle_count", "parking_mode")


def _int(value: Any, low: int, high: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        raise ValueError("not a number") from None
    if number < low or number > high:
        raise ValueError("out of range")
    return number


def _clean_value(key: str, value: Any) -> Any:
    """One price-book value, checked; ValueError when it cannot be used."""
    if key == "courts":
        return _int(value, 1, MAX_COURTS)
    if key == "court_price":
        return _int(value, 0, MAX_COURT_PRICE)
    if key == "court_total":
        return _int(value, 0, MAX_COURT_TOTAL)
    if key == "shuttle_price":
        return _int(value, 0, MAX_SHUTTLE_PRICE)
    if key == "shuttle_count":
        return _int(value, 0, MAX_SHUTTLE_COUNT)
    if key == "parking":
        return _int(value, 0, MAX_PARKING)
    if key == "shuttle_mode":
        if value not in SHUTTLE_MODES:
            raise ValueError("unknown shuttle mode")
        return value
    if key == "parking_mode":
        if value not in PARKING_MODES:
            raise ValueError("unknown parking mode")
        return value
    raise ValueError("unknown key")


def clean_book(raw: Any) -> Dict[str, Any]:
    """The group's prices: every key of DEFAULT_BOOK, a bad or missing value falls back to the
    default. {} when nothing was given (the group has not saved a price book)."""
    if not isinstance(raw, dict) or not raw:
        return {}
    book = dict(DEFAULT_BOOK)
    for key in DEFAULT_BOOK:
        if key in raw:
            try:
                book[key] = _clean_value(key, raw[key])
            except ValueError:
                pass
    return book


def check_book(raw: Any) -> Dict[str, Any]:
    """Like clean_book but for what the host typed: a bad value is an error, not a default."""
    if not isinstance(raw, dict):
        raise ValueError("Bảng giá không hợp lệ.")
    book = dict(DEFAULT_BOOK)
    labels = {
        "courts": f"Số sân phải từ 1 đến {MAX_COURTS}.",
        "shuttle_price": "Giá 1 quả cầu không hợp lệ.",
        "shuttle_count": "Số quả mỗi buổi không hợp lệ.",
        "parking": "Tiền gửi xe không hợp lệ.",
        "shuttle_mode": "Chọn cầu nhóm lấy ở đâu.",
        "parking_mode": "Chọn cách trả tiền gửi xe.",
    }
    for key in DEFAULT_BOOK:
        if key in raw:
            try:
                book[key] = _clean_value(key, raw[key])
            except ValueError:
                raise ValueError(labels[key]) from None
    return book


def clean_plan(raw: Any) -> Dict[str, Any]:
    """A session's own prices: only known keys with usable values. court_price / court_total 0 =
    the group's."""
    if not isinstance(raw, dict):
        return {}
    plan: Dict[str, Any] = {}
    for key in PLAN_KEYS:
        if key in raw and raw[key] is not None:
            try:
                value = _clean_value(key, raw[key])
            except ValueError:
                continue
            if key in ("court_price", "court_total") and not value:
                continue
            plan[key] = value
    return plan


def session_prices(book: Dict[str, Any], plan: Dict[str, Any], parking_fee: int) -> Dict[str, Any]:
    """What a session uses: its own value where it has one, else the group's, else the default.
    `own` lists the keys the session changed (the card marks them "giá buổi này")."""
    base = dict(DEFAULT_BOOK)
    base.update(clean_book(book) or {})
    plan = clean_plan(plan)
    out = {**base, **plan}
    out["court_price"] = plan.get("court_price", 0)
    out["court_total"] = plan.get("court_total", 0)
    out["parking"] = max(0, int(parking_fee or 0))
    out["own"] = sorted(plan)
    return out
