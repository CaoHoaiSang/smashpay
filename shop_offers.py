"""Shop gần sân (đợt 3, mẫu SH1–SH4): pure rules, no database, no network.

A shop near the courts shows a few items (shuttle tubes first) with stock read from its own
sales software (KiotViet). A group whose shuttle stock is low can ask the shop to hold some
tubes and pays at the counter: SmashPay never takes money.
- Stock older than STALE_MINUTES is not shown: an old count sends people to an empty shelf.
- A hold the shop has not confirmed in CONFIRM_MINUTES lapses by itself.
- A confirmed hold lapses PICK_GRACE_MINUTES after its pick-up time.
"""
import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

STALE_MINUTES = 30
SYNC_MINUTES = 5
CONFIRM_MINUTES = 60
PICK_GRACE_MINUTES = 30
MAX_TUBES = 10
MAX_ITEMS_SHOWN = 12
ITEM_KINDS = ("shuttle", "grip", "string", "service", "other")
UNITS = {"shuttle": "ống", "grip": "cuộn", "string": "", "service": "", "other": ""}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    return re.sub(r"\s+", " ", "".join(ch for ch in text if unicodedata.category(ch) != "Mn")).strip()


def guess_kind(name: str) -> str:
    n = _plain(name)
    if re.search(r"\b(dan|cang) (cuoc|vot)\b", n):
        return "service"
    if re.search(r"\b(ong cau|cau long|qua cau|hop cau)\b|\bcau\b.*\b(sao|so)\b", n) or n.startswith("cau "):
        return "shuttle"
    if re.search(r"\b(quan can|grip|cuon can)\b", n):
        return "grip"
    if re.search(r"\b(cuoc|bg ?\d|string)\b", n):
        return "string"
    return "other"


def parse_products(payload: Dict[str, Any], branch_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """KiotViet GET /products?includeInventory=true → our item rows. Stock is the sum over the
    branches (or the one branch the shop picked). Rows without a name or a price are left out."""
    out = []
    for p in (payload or {}).get("data") or []:
        if not isinstance(p, dict):
            continue
        name = " ".join(str(p.get("name") or p.get("fullName") or "").split())[:80]
        try:
            price = int(round(float(p.get("basePrice") or p.get("BasePrice") or 0)))
        except (TypeError, ValueError):
            price = 0
        if not name or price <= 0 or p.get("isActive") is False:
            continue
        stock = 0.0
        for inv in p.get("inventories") or p.get("Inventories") or []:
            if not isinstance(inv, dict):
                continue
            bid = inv.get("branchId", inv.get("BranchId"))
            if branch_id and str(bid) != str(branch_id):
                continue
            try:
                stock += float(inv.get("onHand", inv.get("OnHand")) or 0) - float(inv.get("reserved", inv.get("Reserved")) or 0)
            except (TypeError, ValueError):
                continue
        out.append(
            {
                "ext_id": str(p.get("id") or p.get("Id") or "")[:40],
                "code": str(p.get("code") or "")[:40],
                "name": name,
                "unit": " ".join(str(p.get("unit") or "").split())[:20],
                "price": min(price, 50_000_000),
                "on_hand": max(0, int(stock)),
                "kind": guess_kind(name),
            }
        )
    return out


def fresh(synced_at: str, now: datetime, minutes: int = STALE_MINUTES) -> bool:
    try:
        at = datetime.strptime(str(synced_at)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    return timedelta(0) <= now - at <= timedelta(minutes=minutes) or (at > now and at - now < timedelta(minutes=2))


def minutes_ago(synced_at: str, now: datetime) -> Optional[int]:
    try:
        at = datetime.strptime(str(synced_at)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return max(0, int((now - at).total_seconds() // 60))


def pick_choices(now: datetime, open_until: str, count: int = 4) -> List[str]:
    """"Lấy trước": the next half hours from one hour from now until the shop closes."""
    try:
        h, m = (int(x) for x in str(open_until or "21:00").split(":"))
    except ValueError:
        h, m = 21, 0
    close = now.replace(hour=min(h, 23), minute=min(m, 59), second=0, microsecond=0)
    t = (now + timedelta(minutes=60)).replace(second=0, microsecond=0)
    t += timedelta(minutes=(30 - t.minute % 30) % 30)
    out = []
    while t <= close and len(out) < count:
        out.append(t.strftime("%H:%M"))
        t += timedelta(minutes=30)
    return out


def hold_lapse(status: str, created_at: str, day: str, pick_before: str, now: datetime) -> Optional[str]:
    """The status a hold falls to by itself, or None."""
    if status == "pending":
        try:
            made = datetime.strptime(str(created_at)[:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return "expired"
        return "expired" if now - made > timedelta(minutes=CONFIRM_MINUTES) else None
    if status == "held":
        try:
            due = datetime.strptime(f"{day} {pick_before}", "%Y-%m-%d %H:%M")
        except ValueError:
            return "lapsed"
        return "lapsed" if now > due + timedelta(minutes=PICK_GRACE_MINUTES) else None
    return None


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", str(phone or ""))
    if len(digits) < 7:
        return ""
    return f"{digits[:2]}•• ••• {digits[-3:]}"


def clean_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", str(phone or ""))
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits if re.fullmatch(r"0\d{9}", digits) else ""


def near_rank(shop_area: str, near_note: str, venues: Iterable[str]) -> int:
    """0 when the shop sits by a court the group plays at (area or court name in the note), else 1."""
    area = _plain(shop_area)
    note = _plain(near_note)
    for v in venues:
        pv = _plain(v)
        if not pv:
            continue
        if (area and area in pv) or (pv and note and pv in note):
            return 0
    return 1
