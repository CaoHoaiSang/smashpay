"""Is this TikTok Shop listing really our product? (19/12/2026, AGENTS.md §0: automate, but
better than doing it by hand.)

Pure functions, no network: api/tiktok_feed.py feeds them what ACCESSTRADE's own product search
returns (GET /v2/tiktokshop_product_feeds) and acts on the answer.

A listing is put next to the Shopee button on its own only when every check passes:
- name: the title has the brand and every word of the model, in order, and the word after the
  model does not make it another model ("Astrox 88D" ≠ "Astrox 88D Pro", "BG65" ≠ "BG65 Titanium");
- kind: the first thing the title names is the right kind of product (a racket listing starts
  "Vợt …", a grip "Quấn cán …" is not a racket);
- price: inside the band of our reference price — far cheaper is how fakes look, far dearer is
  another pack (a box of 10 tubes, a 200 m reel);
- shop: for a branded product, the brand's own shop or a shop the site owner trusts (TikTok's data
  has no "Mall" flag); training gear has no brand, so it needs sales instead;
- stock: the listing has stock.
Anything less goes to the site owner's queue with the failed checks spelled out.
"""

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from product_images import fold_words, model_words

KIND_WORDS = {
    "rackets": {"vot", "racket", "racquet"},
    "strings": {"cuoc", "string", "strings", "day"},
    "shoes": {"giay", "shoe", "shoes"},
    "shuttles": {"cau", "ong", "qua", "shuttle", "shuttlecock", "shuttlecocks"},
}
# Nouns that start a listing of something else: the first noun of the title decides the kind.
OTHER_NOUNS = {
    "ao", "quan", "tui", "balo", "bao", "tat", "vo", "op", "mu", "non", "binh", "khan", "quan",
    "mieng", "dan", "sticker", "bang", "dai", "lot", "deo", "moc", "ke", "hop", "can", "cap", "bo",
}
# Words that, right after the model, name another model of the same line.
VARIANT_WORDS = {
    "pro", "play", "game", "tour", "ability", "lite", "light", "max", "plus", "power", "titanium",
    "ti", "speed", "feel", "force", "tec", "tech", "ii", "iii", "iv", "v", "x", "xx", "z", "zz",
    "s", "k", "f", "d", "e", "m", "lcw", "ltd", "sp", "nf", "ax", "arc", "duora", "nanoray",
    "ultimax", "boost", "aero", "sonic", "nano", "neo", "hyper", "super", "extra", "wide", "slim",
    "jr", "junior", "mini", "r", "c",  # seen on the first real run, 25/12/2026: "Axforce 80 JR"
}
# Grip / weight codes and sizes a title carries beside the model ("4U G5", "0.70mm", "200m").
_NOISE = re.compile(
    r"(?i)\b[2-7]\s*u\s*[/\-]?\s*g\s*[2-6]\b|\b[2-7]\s*u\b|\bg\s*[2-6]\b|\b\d+(?:[.,]\d+)?\s*(?:mm|m|ly|cm|g|gr|qua|trai|ong|pcs)\b"
)
# A shop name that says it is the brand's own (with the brand's name in it).
OFFICIAL_WORDS = {"official", "officialstore", "store", "mall", "flagship", "authorized", "vietnam", "vn", "chinh", "hang"}

PRICE_KEYS = {"rackets": "price_vnd", "shoes": "price_vnd", "strings": "price_vnd_per_set", "shuttles": "price_vnd_per_tube"}
# Branded: a fake is usually far cheaper; gear (generic) varies more.
BAND = {"branded": (0.6, 1.5), "gear": (0.4, 2.5)}
MIN_SOLD_GEAR = 20


def words(text: Any) -> List[str]:
    return fold_words(_NOISE.sub(" ", str(text or "")))


def _brand_keys(brand: str) -> Tuple[List[str], str]:
    w = [x for x in fold_words(re.sub(r"\([^)]*\)", " ", brand or "")) if x]
    return w, "".join(w)


def has_brand(brand: str, title_words: List[str]) -> bool:
    bw, joined = _brand_keys(brand)
    if not bw:
        return True
    if all(x in title_words for x in bw):
        return True
    return joined in "".join(title_words) or joined in title_words


def _find(seq: List[str], hay: List[str]) -> int:
    n = len(seq)
    for i in range(len(hay) - n + 1):
        if hay[i:i + n] == seq:
            return i
    return -1


def name_check(brand: str, model: str, title: str) -> Tuple[bool, str]:
    t = words(title)
    if not has_brand(brand, t):
        return False, f"Tên không có hãng {brand}"
    bw, _ = _brand_keys(brand)
    want = [w for w in model_words(_NOISE.sub(" ", model)) if w not in bw]
    if not want:
        return False, "Mẫu không có tên riêng để so"
    at = _find(want, t)
    if at < 0:
        return False, "Tên không có đủ tên mẫu " + model
    nxt = t[at + len(want)] if at + len(want) < len(t) else ""
    if nxt and (nxt.isdigit() or nxt in VARIANT_WORDS):
        return False, f"Sau tên mẫu là \"{nxt}\" — có thể là mẫu khác"
    return True, "Tên khớp mẫu " + model


def kind_check(kind: str, title: str) -> Tuple[bool, str]:
    t = words(title)
    own = KIND_WORDS[kind]
    nouns = set().union(*KIND_WORDS.values()) | OTHER_NOUNS
    # "cầu lông" (badminton) is not a shuttle: skip "cau" when "long" follows.
    for i, w in enumerate(t):
        if w == "cau" and i + 1 < len(t) and t[i + 1] == "long" and kind != "shuttles":
            continue
        if w in nouns:
            if w in own:
                return True, "Đúng loại hàng"
            return False, f"Tin bán \"{w}\", không phải {kind_label(kind)}"
    return False, "Không rõ là loại hàng gì"


def kind_label(kind: str) -> str:
    return {"rackets": "vợt", "strings": "cước", "shoes": "giày", "shuttles": "cầu", "gear": "đồ tập"}.get(kind, kind)


def gear_name_check(search: str, title: str) -> Tuple[bool, str]:
    t = set(words(title))
    need = [w for w in fold_words(search) if len(w) > 1][:4]
    missing = [w for w in need if w not in t]
    if missing:
        return False, "Tên thiếu: " + " ".join(missing)
    return True, "Tên khớp món đồ tập"


def price_ref(item: Dict[str, Any], kind: str) -> Optional[Tuple[int, int]]:
    raw = item.get("price") if kind == "gear" else item.get(PRICE_KEYS.get(kind, "price_vnd"))
    try:
        lo, hi = int(raw[0]), int(raw[1])
    except (TypeError, ValueError, IndexError):
        return None
    return (lo, hi) if hi > 0 else None


def price_check(ref: Optional[Tuple[int, int]], price_min: int, gear: bool) -> Tuple[Optional[bool], str]:
    if not ref:
        return None, "Chưa có giá tham khảo để so"
    if price_min <= 0:
        return None, "Tin không ghi giá"
    lo_f, hi_f = BAND["gear" if gear else "branded"]
    lo, hi = ref
    if price_min < lo * lo_f:
        return False, f"Giá {price_min:,}đ rẻ bất thường (tham khảo {lo:,}–{hi:,}đ) — dễ là hàng giả".replace(",", ".")
    if price_min > hi * hi_f:
        return False, f"Giá {price_min:,}đ cao hơn nhiều tham khảo — có thể là bộ / thùng khác".replace(",", ".")
    return True, f"Giá hợp lý (tham khảo {lo:,}–{hi:,}đ)".replace(",", ".")


def shop_check(brand: str, shop: str, trusted: Iterable[str]) -> Tuple[bool, str]:
    key = "".join(fold_words(shop))
    if key and key in {"".join(fold_words(s)) for s in trusted if s}:
        return True, f"Shop {shop} bạn đã tin"
    _, joined = _brand_keys(brand)
    w = set(fold_words(shop))
    if joined and joined in key and (w & OFFICIAL_WORDS):
        return True, f"Shop chính hãng ({shop})"
    return False, f"Shop {shop or '?'} chưa phải shop hãng / shop bạn tin"


def commission_percent(comm: Any, price: int) -> float:
    """The API writes the rate more than one way (324, "3.24", 0.0324); the money it promises on
    this price says which. Shown to the site owner and used as the last tie-breaker only."""
    comm = comm if isinstance(comm, dict) else {}

    def num(key: str) -> float:
        try:
            return max(0.0, float(str(comm.get(key) or 0).strip().rstrip("%")))
        except ValueError:
            return 0.0

    rate, paid = num("rate"), num("amount")
    real = paid / price * 100 if paid and price > 0 else 0.0
    if not rate:
        return round(real, 2) if real <= 80 else 0.0
    if real:
        return round(min((rate, rate / 100, rate * 100), key=lambda r: abs(r - real)), 2)
    return round(rate / 100 if rate >= 100 else rate if rate >= 1 else rate * 100, 2)


def commission_known(comm: Any) -> bool:
    """ACCESSTRADE wrote a rate or an amount, so 0 means "pays nothing" and not "could not read"."""
    return isinstance(comm, dict) and any(str(comm.get(k) if comm.get(k) is not None else "").strip() for k in ("rate", "amount"))


# ---------- what is not worth the site owner's time (26/12/2026) ----------
SKIP_LABEL = {
    "unsold": "Chưa bán cái nào",
    "no_commission": "Không có hoa hồng",
    "out_of_stock": "Hết hàng",
    "no_shop": "Không rõ tên shop",
}


def skip_reason(cand: Dict[str, Any]) -> str:
    """Why the app does not even ask about this listing ('' = ask)."""
    if not cand.get("shop"):
        return "no_shop"
    if not cand.get("in_stock"):
        return "out_of_stock"
    if cand.get("sold") == 0:
        return "unsold"
    if cand.get("comm_known") and not cand.get("commission"):
        return "no_commission"
    return ""


PRICE_NOTE_PERCENT = 10


def price_note(ref: Optional[Tuple[int, int]], price: int) -> Dict[str, str]:
    """The price beside the reference one, in words. The hard limits are price_check's."""
    if not ref or price <= 0:
        return {"tone": "", "text": "Chưa có giá tham khảo để so"}
    lo, hi = ref
    if price < lo:
        n = round((lo - price) / lo * 100)
        if n >= PRICE_NOTE_PERCENT:
            return {"tone": "warn", "text": f"Rẻ hơn giá tham khảo {n}%, coi chừng hàng giả"}
    if price > hi:
        n = round((price - hi) / hi * 100)
        if n >= PRICE_NOTE_PERCENT:
            return {"tone": "warn", "text": f"Đắt hơn giá tham khảo {n}%"}
    return {"tone": "ok", "text": "Đúng tầm giá"}


def normalize(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One product of ACCESSTRADE's TikTok Shop search, in our words. None when unusable."""
    if not isinstance(raw, dict):
        return None
    url = str(raw.get("detail_link") or "").strip()
    pid = str(raw.get("id") or "").strip()
    title = str(raw.get("title") or "").strip()
    if not (url.startswith("https://") and pid and title):
        return None

    def amount(block: Any, key: str) -> int:
        try:
            return int(float((block or {}).get(key) or 0))
        except (TypeError, ValueError, AttributeError):
            return 0

    sale = raw.get("sales_price") or {}
    sold = raw.get("units_sold")
    image = str(raw.get("main_image_url") or "")
    return {
        "id": pid[:60],
        "title": title[:300],
        "url": url[:600],
        "shop": str((raw.get("shop") or {}).get("name") or "")[:120],
        "price_min": amount(sale, "minimum_amount"),
        "price_max": amount(sale, "maximum_amount"),
        "commission": commission_percent(raw.get("commission"), amount(sale, "minimum_amount")),
        "comm_known": commission_known(raw.get("commission")),
        "in_stock": bool(raw.get("has_inventory")),
        "sold": int(sold) if isinstance(sold, (int, float)) else None,
        "image": image[:600] if image.startswith("https://") else "",
    }


def judge(item: Dict[str, Any], kind: str, product: Dict[str, Any], trusted: Iterable[str]) -> Dict[str, Any]:
    """The checks for one listing. ok: True / False / None (could not tell). auto: every check
    passed, so the app may put it up on its own."""
    gear = kind == "gear"
    checks = []
    if gear:
        ok, text = gear_name_check(item.get("search", ""), product["title"])
        checks.append({"key": "name", "ok": ok, "text": text})
    else:
        ok, text = name_check(item.get("brand", ""), item.get("model", ""), product["title"])
        checks.append({"key": "name", "ok": ok, "text": text})
        ok, text = kind_check(kind, product["title"])
        checks.append({"key": "kind", "ok": ok, "text": text})
    ok, text = price_check(price_ref(item, kind), product["price_min"], gear)
    checks.append({"key": "price", "ok": ok, "text": text})
    if gear:
        sold = product.get("sold")
        if sold is None:
            checks.append({"key": "sold", "ok": None, "text": "Không có số đã bán"})
        else:
            good = sold >= MIN_SOLD_GEAR
            checks.append({"key": "sold", "ok": good, "text": f"Đã bán {sold}" + ("" if good else f" (cần ≥ {MIN_SOLD_GEAR})")})
    else:
        ok, text = shop_check(item.get("brand", ""), product["shop"], trusted)
        checks.append({"key": "shop", "ok": ok, "text": text})
    checks.append({"key": "stock", "ok": product["in_stock"], "text": "Còn hàng" if product["in_stock"] else "Hết hàng"})
    hard_fail = any(c["ok"] is False and c["key"] in ("name", "kind", "price") for c in checks)
    return {
        "checks": checks,
        "auto": all(c["ok"] is True for c in checks),
        "reject": hard_fail,
        "score": sum(1 for c in checks if c["ok"] is True),
    }


def rank(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Best first: passed every check, then more checks passed, then sold more (a listing
    people buy is rarely a fake), then commission only as the last tie-breaker."""
    return sorted(
        cands,
        key=lambda c: (not c["auto"], -c["score"], -(c.get("sold") or 0), -(c.get("commission") or 0)),
    )
