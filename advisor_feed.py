"""Tư vấn tự cập nhật sản phẩm mới (19/12/2026): pure rules, no network.

A product found by Gemini (or by the research file) is only a *candidate*. It enters the
recommendations after checks the server runs itself:

1. Hard fails (rejected, remembered so it is not proposed again): bad shape, a brand we do
   not know, already in the catalog, a marketplace source (affiliate rules: never take data
   from Shopee / Lazada / Tiki / Sendo / TikTok Shop), no official page.
2. Evidence: the server fetches the official page itself and looks for the model name and the
   specs in the page text. A second opinion from the same model is not independent; the
   page is.
3. Score (0–1) sorts the owner's review queue. A candidate is approved on its own only when
   the official page was read, the name is on it, no spec contradicts the page, enough specs
   are confirmed, and the owner left "Tự duyệt khi đủ bằng chứng" on. Everything else waits
   for the owner in /quan-tri.

Prices are reference ranges typed by people or read from non-marketplace pages; unknown is
fine (the app shows "Xem giá").
"""

import html as html_lib
import json
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

KINDS = {"racket": "rackets", "string": "strings", "shoe": "shoes", "shuttle": "shuttles"}

LEVELS = ("new", "casual", "intermediate", "advanced")
STYLES = ("attack", "defense", "allround", "control")
FORMATS = ("doubles", "singles")
BALANCES = ("head_light", "even", "slightly_head_heavy", "head_heavy")
FLEXES = ("flexible", "medium", "stiff", "extra_stiff")
WEIGHTS = ("6U", "5U", "4U", "3U", "2U")
STRING_TRAITS = ("durable", "repulsion", "sound", "control", "hold")
SHOE_TRAITS = ("cushion", "stability", "light", "durable", "wide_fit")
GRADES = ("training", "club", "tournament")

# Brands the advisor knows (display name → keys found in names and official domains).
BRANDS: Dict[str, Tuple[str, ...]] = {
    "Yonex": ("yonex",),
    "Li-Ning": ("lining", "li-ning", "lining"),
    "Victor": ("victor", "victorsport"),
    "Mizuno": ("mizuno",),
    "Asics": ("asics",),
    "Kumpoo": ("kumpoo",),
    "Apacs": ("apacs",),
    "Kawasaki": ("kawasaki",),
    "Venson (VS)": ("venson", "vs"),
    "Felet": ("felet", "fleet"),
    "FZ Forza": ("forza", "fzforza"),
    "Babolat": ("babolat",),
    "Gosen": ("gosen",),
    "Kizuna": ("kizuna",),
    "RSL": ("rsl", "rslbadminton"),
    "Thành Công": ("thanhcong",),
    "Hải Yến": ("haiyen",),
    "Ba Sao": ("basao",),
    "Lê Quang": ("lequang",),
    "Vina Star": ("vinastar",),
    "VBCS": ("vbcs",),
    # 19/12/2026: every brand Vietnamese badminton shops sell (advisor_sources.json).
    "Ashaway": ("ashaway", "ashawayusa"),
    "Proace": ("proace",),
    "Kason": ("kason",),
    "Pro Kennex": ("prokennex",),
    "Adidas": ("adidas",),
    "Hundred": ("hundred",),
    "Flypower": ("flypower",),
    "Sunbatta": ("sunbatta", "sunbata"),
    "Taro": ("taro",),
    "Kamito": ("kamito",),
    "Tenway": ("tenway",),
    "Protech": ("protech",),
    "Vicleo": ("vicleo",),
    "Adonex": ("adonex",),
    "The 3rd Game": ("the3rdgame", "3rdgame"),
    "Maxta": ("maxta",),
    "Fukymi": ("fukymi",),
    "Lotus": ("lotus",),
    "Redson": ("redson",),
    "Kaiwin": ("kaiwin",),
    "Gamicy": ("gamicy",),
    "Victec": ("victec",),
    "Jogarbola": ("jogarbola",),
    "IXE": ("ixe",),
    "Paramount": ("paramount",),
    "PJB": ("pjb",),
    "Lefus": ("lefus",),
    "Promax": ("promax",),
    "VNB": ("vnb",),
    "Cầu 88": ("cau88",),
    "Lạc Việt": ("lacviet",),
    "Tiến Bộ": ("tienbo",),
    "Tiền Phong": ("tienphong",),
    "Sao Mai": ("saomai",),
    "Vinawin": ("vinawin",),
    "Hải Anh": ("haianh",),
    "Hùng Phát": ("hungphat",),
    "Phương Hương": ("phuonghuong",),
    "C30": ("c30",),
    "Virex": ("virex",),
    "Yasu": ("yasu",),
    "Xsmash": ("xsmash",),
    "Bubadu": ("bubadu",),
    "Baboli": ("baboli",),
    "Newstar": ("newstar",),
}

MARKETPLACES = ("shopee", "lazada", "tiki.vn", "sendo", "tiktok", "shp.ee", "s.lazada")

PRICE_RANGES = {
    "racket": ("price_vnd", 200_000, 8_000_000),
    "string": ("price_vnd_per_set", 40_000, 600_000),
    "shoe": ("price_vnd", 300_000, 6_000_000),
    "shuttle": ("price_vnd_per_tube", 60_000, 2_500_000),
}

AUTO_SCORE = 0.8
REJECT_SCORE = 0.25


def fold(text: Any) -> str:
    """Lower case, no Vietnamese marks, letters and digits only."""
    raw = unicodedata.normalize("NFD", str(text or "")).replace("đ", "d").replace("Đ", "D")
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", raw.lower())


def brand_name(raw: Any) -> str:
    """The display name of a known brand, or ''."""
    key = fold(raw)
    if not key:
        return ""
    for name, keys in BRANDS.items():
        if key == fold(name) or key in keys:
            return name
    return ""


def product_key(brand: Any, model: Any) -> str:
    """Same product, whatever the spelling: brand + model folded, years and colours dropped."""
    model_text = re.sub(r"\((?:19|20)\d\d\)|\b(?:19|20)\d\d\b", " ", str(model or ""))
    model_text = re.sub(r"\b(new|moi|ban moi)\b", " ", model_text, flags=re.I)
    return fold(brand_name(brand) or brand) + ":" + fold(model_text)


def domain(url: Any) -> str:
    try:
        host = urlparse(str(url or "")).hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


def is_marketplace(url: Any) -> bool:
    host = domain(url)
    return any(m in host for m in MARKETPLACES)


_NOTE_ODD = re.compile(r"https?:|www\.|\.(?:com|vn|net)\b|%|\d{6,}|shop+e+|lazada|tiki|tiktok|sendo|zalo", re.I)


def _plain_note(raw: Any) -> str:
    """A short note shown in the public advisor: no links, phone numbers, discounts or
    marketplace names (those come from model output, not from us)."""
    note = _short(raw, 140)
    return "" if _NOTE_ODD.search(note) else note


# The site name may be the brand alone or the brand + "sport(s)" (victorsport.com);
# anything else (yonex-sale…, victorinox…) is not the brand's own site (19/12/2026 review).
OFFICIAL_SUFFIXES = ("", "sport", "sports")


def _site_label(host: str) -> str:
    """The name part of a host: badminton.yonex.co.jp → yonex, victorsport.com → victorsport."""
    parts = [p for p in host.split(".") if p]
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "net", "org"):
        return parts[-3]
    return parts[-2] if len(parts) >= 2 else ""


def is_official(url: Any, brand: str, extra: Iterable[str] = ()) -> bool:
    """The brand's own site (its name is the site name) or a domain the owner trusts."""
    host = domain(url)
    if not host or is_marketplace(url) or not str(url).startswith("https://"):
        return False
    if any(host == d or host.endswith("." + d) for d in extra):
        return True
    label = fold(_site_label(host))
    keys = {k for k in (fold(x) for x in BRANDS.get(brand, ()) + (brand,)) if len(k) >= 4}
    return any(label == k + s for k in keys for s in OFFICIAL_SUFFIXES)


def _choices(raw: Any, allowed: Tuple[str, ...]) -> List[str]:
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        value = str(item or "").strip()
        value = value.upper() if value.upper() in allowed else value.lower()
        if value in allowed and value not in out:
            out.append(value)
    return out


def _range(raw: Any) -> Optional[List[int]]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        raw = [raw, raw]
    if not isinstance(raw, list) or len(raw) != 2:
        return None
    try:
        low, high = int(round(float(raw[0]) / 10_000) * 10_000), int(round(float(raw[1]) / 10_000) * 10_000)
    except (TypeError, ValueError):
        return None
    if low <= 0 or high < low:
        return None
    return [low, high]


def _short(text: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def clean_candidate(raw: Any) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """(item in the catalog's shape + kind / official_url / released, problems). Unknown
    values are dropped, never guessed."""
    if not isinstance(raw, dict):
        return None, ["không phải một sản phẩm"]
    problems: List[str] = []
    kind = str(raw.get("kind") or "").strip().lower()
    if kind not in KINDS:
        return None, ["loại sản phẩm lạ"]
    brand = brand_name(raw.get("brand"))
    model = _short(raw.get("model"), 60)
    if not brand:
        problems.append(f"hãng lạ: {_short(raw.get('brand'), 30) or '—'}")
    if len(model) < 2:
        problems.append("thiếu tên mẫu")
    item: Dict[str, Any] = {
        "kind": kind,
        "brand": brand or _short(raw.get("brand"), 30),
        "model": model,
        "note_vi": _plain_note(raw.get("note_vi")),
        "official_url": str(raw.get("official_url") or "").strip()[:300],
        "sources": [],
        "released": _short(raw.get("released"), 7) if re.fullmatch(r"\d{4}(-\d{2})?", str(raw.get("released") or "").strip()) else "",
        "uncertain": [str(u)[:30] for u in (raw.get("uncertain") or []) if isinstance(u, str)][:12],
    }
    # Bookkeeping of the daily job (which brand list it came from, when it was last listed,
    # how many full reads of that list missed it, what the server derived) survives a re-clean.
    for key in ("list", "listed_at"):
        if isinstance(raw.get(key), str) and raw[key].strip():
            item[key] = raw[key].strip()[:300]
    if isinstance(raw.get("missing"), int) and raw["missing"] > 0:
        item["missing"] = min(raw["missing"], 99)
    derived = [d for d in raw.get("derived") or [] if d in ("levels", "styles")]
    if derived:
        item["derived"] = derived
    for url in raw.get("sources") or []:
        url = str(url or "").strip()[:300]
        if url.startswith("https://") and url not in item["sources"]:
            item["sources"].append(url)
    item["sources"] = item["sources"][:4]
    if item["official_url"] and not item["official_url"].startswith("https://"):
        item["official_url"] = ""
    field, low, high = PRICE_RANGES[kind]
    price = _range(raw.get(field))
    if raw.get(field) not in (None, "", []) and not price:
        problems.append("giá ngoài khoảng hợp lý")
    elif price and not (low <= price[0] and price[1] <= high):
        problems.append("giá ngoài khoảng hợp lý")
        price = None
    item[field] = price
    if kind == "racket":
        item["weights"] = _choices(raw.get("weights"), WEIGHTS)
        item["balance"] = str(raw.get("balance") or "").strip().lower() if raw.get("balance") in BALANCES else ""
        item["flex"] = str(raw.get("flex") or "").strip().lower() if raw.get("flex") in FLEXES else ""
        item["levels"] = _choices(raw.get("levels"), LEVELS)
        item["styles"] = _choices(raw.get("styles"), STYLES)
        item["formats"] = _choices(raw.get("formats"), FORMATS) or ["doubles", "singles"]
        tension = raw.get("max_tension_lbs")
        try:
            tension = int(tension) if tension not in (None, "") else None
        except (TypeError, ValueError):
            tension = None
        if tension is not None and not 18 <= tension <= 38:
            problems.append("độ căng tối đa lạ")
            tension = None
        item["max_tension_lbs"] = tension
        item["arm_friendly"] = bool(raw.get("arm_friendly"))
        for key, label in (("balance", "điểm cân bằng"), ("flex", "độ cứng")):
            if not item[key]:
                problems.append(f"thiếu {label}")
        if not item["levels"] or not item["styles"]:
            problems.append("thiếu trình độ / lối đánh")
    elif kind == "string":
        try:
            gauge = round(float(raw.get("gauge_mm")), 2)
        except (TypeError, ValueError):
            gauge = None
        if gauge is not None and not 0.55 <= gauge <= 0.8:
            problems.append("cỡ cước lạ")
            gauge = None
        item["gauge_mm"] = gauge
        item["traits"] = _choices(raw.get("traits"), STRING_TRAITS)
        if gauge is None:
            problems.append("thiếu cỡ cước")
    elif kind == "shoe":
        item["traits"] = _choices(raw.get("traits"), SHOE_TRAITS)
        if not item["traits"]:
            problems.append("thiếu đặc điểm giày")
    else:
        grade = str(raw.get("grade") or "").strip().lower()
        item["grade"] = grade if grade in GRADES else ""
        if not item["grade"]:
            problems.append("thiếu loại cầu")
    item["id"] = re.sub(r"[^a-z0-9]+", "-", (fold(item["brand"]) + "-" + "-".join(re.findall(r"[a-z0-9]+", fold_spaced(model))))).strip("-")[:70]
    return item, problems


def fold_spaced(text: Any) -> str:
    raw = unicodedata.normalize("NFD", str(text or "")).replace("đ", "d").replace("Đ", "D")
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", raw.lower()).strip()


def hard_fail(item: Dict[str, Any], problems: List[str], known: Iterable[str]) -> str:
    """Why a candidate never enters the recommendations, or ''."""
    if not brand_name(item.get("brand")):
        return "Hãng chưa có trong danh sách hãng của Tư vấn."
    if product_key(item.get("brand"), item.get("model")) in set(known):
        return "Đã có trong danh sách sản phẩm."
    if any(is_marketplace(u) for u in [item.get("official_url")] + list(item.get("sources") or [])):
        return "Nguồn là sàn thương mại điện tử (không được lấy dữ liệu từ sàn)."
    if "thiếu tên mẫu" in problems:
        return "Thiếu tên mẫu."
    return ""


# ---------- what the official page says ----------

# English phrases (brand pages). Bare Vietnamese words like "cứng", "cân bằng" are not used
# on their own: they are also the labels ("Độ cứng: …", "Điểm cân bằng: …").
BALANCE_WORDS = {
    "head_heavy": ("head heavy",),
    "slightly_head_heavy": ("slightly head heavy",),
    "even": ("even balance",),
    "head_light": ("head light",),
}
FLEX_WORDS = {
    "extra_stiff": ("extra stiff",),
    "stiff": ("stiff",),
    "medium": ("medium flex",),
    "flexible": ("flexible", "hi flex"),
}
# Vietnamese spec lines: "Độ cứng: Trung bình", "Điểm cân bằng: Hơi nặng đầu".
FLEX_VI = re.compile(r" do cung(?: than vot| than)? (sieu cung|rat cung|hoi cung|cung|trung binh|hoi deo|deo|mem|extra stiff|stiff|medium|flexible)")
FLEX_VI_MAP = {
    "sieu cung": ("extra_stiff",), "rat cung": ("extra_stiff",), "extra stiff": ("extra_stiff",),
    "hoi cung": ("stiff", "medium"), "cung": ("stiff",), "stiff": ("stiff",),
    "trung binh": ("medium",), "medium": ("medium",),
    "hoi deo": ("flexible", "medium"), "deo": ("flexible",), "mem": ("flexible",), "flexible": ("flexible",),
}
BALANCE_VI = re.compile(r" (?:diem can bang|do can bang|balance)(?: point)? (hoi nang dau|nang dau|nhe dau|hoi nhe dau|can bang|trung binh|head heavy|head light|even)")
BALANCE_VI_MAP = {
    "hoi nang dau": ("slightly_head_heavy",), "nang dau": ("head_heavy", "slightly_head_heavy"), "head heavy": ("head_heavy", "slightly_head_heavy"),
    "nhe dau": ("head_light",), "hoi nhe dau": ("head_light", "even"), "head light": ("head_light",),
    "can bang": ("even",), "trung binh": ("even",), "even": ("even",),
}


def page_text(html: str) -> str:
    """Visible text of a page, folded to plain lower case words."""
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html or "")
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    html = re.sub(r"&nbsp;|&#160;", " ", html)
    return " " + fold_spaced(html) + " "


def _has(text: str, phrase: str) -> bool:
    return f" {fold_spaced(phrase)} " in text


def page_evidence(item: Dict[str, Any], text: str) -> Dict[str, Any]:
    """What the page confirms: {"name": bool, "fields": {field: True/False/None}}.
    None = the page does not say; False = the page says something else."""
    tokens = [t for t in fold_spaced(re.sub(r"\(.*?\)", " ", item.get("model") or "")).split() if t not in ("new", "the")]
    name = bool(tokens) and all(f" {t} " in text or (len(t) > 3 and t in text) for t in tokens)
    fields: Dict[str, Optional[bool]] = {}
    kind = item.get("kind")
    if kind == "racket":
        said = [v for m in BALANCE_VI.findall(text) for v in BALANCE_VI_MAP[m]]
        if not said:
            said = [b for b, words in BALANCE_WORDS.items() if any(_has(text, w) for w in words)]
            if "slightly_head_heavy" in said and "head_heavy" in said:
                said.append("head_heavy")
        if said and item.get("balance"):
            fields["balance"] = item["balance"] in said
        said = [v for m in FLEX_VI.findall(text) for v in FLEX_VI_MAP[m]]
        if not said:
            said = [f for f, words in FLEX_WORDS.items() if any(_has(text, w) for w in words)]
            if "extra_stiff" in said and "stiff" in said:
                said.remove("stiff")
        if said and item.get("flex"):
            fields["flex"] = item["flex"] in said
        weights = [w for w in WEIGHTS if _has(text, w)]
        if weights and item.get("weights"):
            fields["weights"] = all(w in weights for w in item["weights"])
        found = [int(n) for n in re.findall(r" (\d\d) ?lbs ", text) if 18 <= int(n) <= 38]
        if found and item.get("max_tension_lbs"):
            fields["max_tension_lbs"] = item["max_tension_lbs"] in found
    elif kind == "string":
        if item.get("gauge_mm"):
            gauges = re.findall(r" 0 (\d{2}) ?mm ", text)
            if gauges:
                fields["gauge_mm"] = f"{item['gauge_mm']:.2f}"[2:] in gauges
    elif kind == "shoe":
        if "wide_fit" in (item.get("traits") or []):
            fields["wide_fit"] = _has(text, "wide") or _has(text, "3e") or _has(text, "4e") or None
        if "cushion" in (item.get("traits") or []):
            fields["cushion"] = _has(text, "cushion") or _has(text, "dem") or None
    return {"name": name, "fields": fields}


def score(item: Dict[str, Any], problems: List[str], official_ok: bool, evidence: Optional[Dict[str, Any]], extra: Iterable[str] = ()) -> Tuple[float, List[Dict[str, Any]]]:
    """(0–1, the checks shown to the owner). Weights after the discussion with Grok:
    official page read 0.35, another non-marketplace source 0.10, specs complete 0.20,
    page agrees 0.25, values in sane ranges 0.10."""
    checks: List[Dict[str, Any]] = []
    total = 0.0
    page_ok = bool(official_ok and evidence and evidence.get("name"))
    where = (evidence or {}).get("where") or ""
    label = f"Trang {where}" if where else "Trang chính hãng"
    checks.append({"ok": page_ok, "text": f"{label} có tên mẫu này" if page_ok else "Chưa đọc được trang chính hãng / trang tin cậy có tên mẫu này"})
    total += 0.35 if page_ok else 0.0
    # Other sources are listed for the owner but not read by the server, so they add nothing
    # to the score (19/12/2026 review: a source nobody read is no proof).
    others = {domain(u) for u in item.get("sources") or [] if u and not is_marketplace(u) and not is_official(u, item.get("brand", ""), extra)}
    checks.append({"ok": None, "text": f"Nguồn khác (chưa đối chiếu): {', '.join(sorted(others))}" if others else "Chưa có nguồn thứ hai"})
    missing = [p for p in problems if p.startswith("thiếu")]
    checks.append({"ok": not missing, "text": "Đủ thông số" if not missing else "Còn " + ", ".join(missing)})
    total += 0.20 * (1.0 if not missing else max(0.0, 1 - 0.34 * len(missing)))
    fields = (evidence or {}).get("fields") or {}
    stated = {k: v for k, v in fields.items() if v is not None}
    if stated:
        agree = sum(1 for v in stated.values() if v) / len(stated)
        wrong = [k for k, v in stated.items() if not v]
        names = {"balance": "điểm cân bằng", "flex": "độ cứng", "weights": "trọng lượng", "max_tension_lbs": "độ căng tối đa", "gauge_mm": "cỡ cước", "wide_fit": "form rộng", "cushion": "đệm"}
        checks.append({"ok": not wrong, "text": f"{label} xác nhận {len(stated) - len(wrong)}/{len(stated)} thông số" + (f" · khác: {', '.join(names.get(k, k) for k in wrong)}" if wrong else "")})
        total += 0.25 * agree
    else:
        checks.append({"ok": None, "text": f"{label} không ghi thông số để đối chiếu"})
        total += 0.10 if page_ok else 0.0
    odd = [p for p in problems if not p.startswith("thiếu")]
    checks.append({"ok": not odd, "text": "Số liệu trong khoảng hợp lý" if not odd else "; ".join(odd)})
    total += 0.10 if not odd else 0.0
    return round(min(1.0, total), 2), checks


def decide(item: Dict[str, Any], value: float, evidence: Optional[Dict[str, Any]], auto: bool) -> str:
    """approved / candidate / rejected after the checks (hard fails are decided before)."""
    fields = (evidence or {}).get("fields") or {}
    wrong = any(v is False for v in fields.values())
    confirmed = sum(1 for v in fields.values() if v)
    need = 2 if item.get("kind") == "racket" else 1 if item.get("kind") in ("string",) else 0
    if auto and value >= AUTO_SCORE and evidence and evidence.get("name") and not evidence.get("listing") and not wrong and confirmed >= need:
        return "approved"
    if value < REJECT_SCORE and not (evidence and evidence.get("name")):
        return "rejected"
    return "candidate"


def usable(item: Dict[str, Any]) -> bool:
    """Enough fields for the recommend code to score it without guessing."""
    kind = item.get("kind")
    if kind == "racket":
        return bool(item.get("balance") and item.get("flex") and item.get("levels") and item.get("styles"))
    if kind == "string":
        return item.get("gauge_mm") is not None
    if kind == "shoe":
        return bool(item.get("traits"))
    return bool(item.get("grade"))


def merge(static: Dict[str, Any], approved: List[Dict[str, Any]], today: str) -> Dict[str, Any]:
    """The static catalog plus the approved products (marked fresh when released in the last
    18 months). The static catalog wins on a duplicate."""
    out = {k: list(v) if isinstance(v, list) else v for k, v in (static or {}).items()}
    known = {product_key(x.get("brand"), x.get("model")) for kind in KINDS.values() for x in out.get(kind) or []}
    year, month = int(today[:4]), int(today[5:7])
    for raw in approved:
        item = dict(raw)
        kind = KINDS.get(item.get("kind"))
        if not kind or not usable(item):
            continue
        key = product_key(item.get("brand"), item.get("model"))
        if key in known:
            continue
        known.add(key)
        released = item.get("released") or ""
        if released[:4].isdigit():
            r_year, r_month = int(released[:4]), int(released[5:7] or 6) if len(released) >= 7 else 6
            item["fresh"] = (year - r_year) * 12 + (month - r_month) <= 18
        field = PRICE_RANGES[item["kind"]][0]
        if item.get(field) is None:
            item["price_unknown"] = True
        out.setdefault(kind, []).append(item)
    return out


# ---------- product lists of a whole brand (19/12/2026, chủ web: "đủ các hãng, đủ sản phẩm") ----------

_ANCHOR = re.compile(r"(?is)<a\b([^>]*)>(.*?)</a>")
_ATTR = r"""\b{name}\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))"""
_REL_NEXT = re.compile(r"""(?is)<(?:link|a)\b[^>]*\brel\s*=\s*["']?next\b[^>]*>""")
_NEXT_WORDS = {"next", "sau", "trang sau", "tiep", "tiep theo", "next page"}
_NEXT_SIGNS = {"›", "»", ">", "→", "»»", ">>"}


def _attr(attrs: str, name: str) -> str:
    m = re.search(_ATTR.format(name=name), attrs or "", re.I)
    return html_lib.unescape((m.group(1) or m.group(2) or m.group(3) or "").strip()) if m else ""


def _same_site(a: str, b: str) -> bool:
    return bool(a and b) and (a == b or a.endswith("." + b) or b.endswith("." + a))


def page_links(html: str, base: str, limit: int = 2000) -> List[Tuple[str, str]]:
    """(text, absolute https url) of the links on a list page that stay on the same site —
    the model picks each product's own page from these, and only from these."""
    host = domain(base)
    out: List[Tuple[str, str]] = []
    seen = {base.split("#")[0].rstrip("/")}
    for attrs, inner in _ANCHOR.findall(html or ""):
        href = _attr(attrs, "href")
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        url = urljoin(base, href).split("#")[0]
        if not url.startswith("https://") or not _same_site(domain(url), host) or is_marketplace(url):
            continue
        text = _short(html_lib.unescape(re.sub(r"(?s)<[^>]+>", " ", inner)), 90)
        if len(text) < 3:
            alt = re.search(r"""(?is)<img\b[^>]*\balt\s*=\s*["']([^"']+)""", inner)
            options = [_attr(attrs, "title"), html_lib.unescape(alt.group(1)) if alt else ""]
            text = next((_short(o, 90) for o in options if len(_short(o, 90)) >= 3), "")
        key = url.rstrip("/")
        if len(text) < 3 or key in seen:
            continue
        seen.add(key)
        out.append((text, url))
        if len(out) >= limit:
            break
    return out


def next_page_url(html: str, url: str) -> str:
    """The next page of a product list (rel="next", or a "Sau" / "›" link), or ''."""
    host = domain(url)
    candidates = []
    m = _REL_NEXT.search(html or "")
    if m:
        candidates.append(_attr(m.group(0), "href"))
    for attrs, inner in _ANCHOR.findall(html or ""):
        text = html_lib.unescape(re.sub(r"(?s)<[^>]+>", " ", inner)).strip()
        label = _attr(attrs, "aria-label") or _attr(attrs, "title")
        if text in _NEXT_SIGNS or fold_spaced(text) in _NEXT_WORDS or fold_spaced(label) in _NEXT_WORDS:
            candidates.append(_attr(attrs, "href"))
    for href in candidates:
        if not href:
            continue
        nxt = urljoin(url, href).split("#")[0]
        if nxt.startswith("https://") and _same_site(domain(nxt), host) and nxt.rstrip("/") != url.rstrip("/"):
            return nxt
    return ""


_PRICE = re.compile(r"(\d{1,3}(?:[.,]\d{3}){1,3})\s*(?:đ|₫|vnđ|vnd|dong|đồng)", re.I)


def page_prices(html: str) -> List[int]:
    """Prices written on a page ("2.150.000đ", "350,000 ₫")."""
    text = html_lib.unescape(re.sub(r"(?s)<[^>]+>", " ", html or ""))
    out = []
    for raw in _PRICE.findall(text):
        value = int(re.sub(r"[.,]", "", raw))
        if 10_000 <= value <= 50_000_000:
            out.append(value)
    return out


def price_confirmed(price: Any, prices: Iterable[int]) -> bool:
    """A price from the model counts only when the page itself shows it (rounded to 10.000đ)."""
    found = list(prices)
    rng = _range(price)
    return bool(rng and found) and any(abs(p - v) <= 10_000 for v in rng for p in found)


def assign_days(pages_per_brand: Dict[str, int]) -> Dict[str, int]:
    """Brand → weekday (0 = Monday … 6 = Sunday), so every brand is read once a week and the
    days carry about the same number of pages (largest first, onto the lightest day)."""
    load = [0] * 7
    out: Dict[str, int] = {}
    for brand, n in sorted(pages_per_brand.items(), key=lambda kv: (-kv[1], kv[0])):
        day = min(range(7), key=lambda d: (load[d], d))
        out[brand] = day
        load[day] += max(1, n)
    return out


def page_specs(kind: str, text: str) -> Dict[str, Any]:
    """Specs a product page states plainly (one value only) — read by the server itself, so no
    model call is needed for them."""
    out: Dict[str, Any] = {}
    if kind == "racket":
        said = {BALANCE_VI_MAP[m] for m in BALANCE_VI.findall(text)}
        if len(said) == 1 and len(next(iter(said))) == 1:
            out["balance"] = next(iter(said))[0]
        said = {FLEX_VI_MAP[m] for m in FLEX_VI.findall(text)}
        if len(said) == 1 and len(next(iter(said))) == 1:
            out["flex"] = next(iter(said))[0]
        weights = [w for w in WEIGHTS if _has(text, w)]
        if weights:
            out["weights"] = weights
        tension = {int(n) for n in re.findall(r" (\d\d) ?lbs ", text) if 18 <= int(n) <= 38}
        if len(tension) == 1:
            out["max_tension_lbs"] = tension.pop()
    elif kind == "string":
        gauges = set(re.findall(r" 0 (\d{2}) ?mm ", text))
        if len(gauges) == 1:
            out["gauge_mm"] = float("0." + gauges.pop())
    return out


def visible_text(html: str) -> str:
    """The page as a reader sees it (case and marks kept) — for the model."""
    html = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html or "")
    html = re.sub(r"(?i)<(br|/p|/div|/li|/h\d|/tr)[^>]*>", "\n", html)
    text = html_lib.unescape(re.sub(r"(?s)<[^>]+>", " ", html))
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()



def with_param(url: str, name: str, value: int) -> str:
    """url with ?name=value set (shopvnb renders ?page=N itself; its pager is JavaScript)."""
    parts = urlparse(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != name] + [(name, str(value))]
    return urlunparse(parts._replace(query=urlencode(query)))


# Who a racket suits, from its stated balance and stiffness, when the page gives no more (the
# same reading a shop assistant gives: head heavy = attack, stiff = a fast, trained swing).
STYLE_BY_BALANCE = {
    "head_heavy": ["attack"],
    "slightly_head_heavy": ["attack", "allround"],
    "even": ["allround", "control"],
    "head_light": ["defense", "control"],
}
LEVEL_BY_FLEX = {
    "extra_stiff": ["advanced"],
    "stiff": ["intermediate", "advanced"],
    "medium": ["casual", "intermediate"],
    "flexible": ["new", "casual"],
}


def derive_fit(item: Dict[str, Any]) -> Dict[str, Any]:
    """Fill a racket's levels / styles from its balance / flex when nobody stated them; marked
    as derived so the owner sees it. No model call needed for thousands of rackets."""
    if item.get("kind") != "racket":
        return item
    derived = list(item.get("derived") or [])
    if not item.get("styles") and item.get("balance") in STYLE_BY_BALANCE:
        item["styles"] = list(STYLE_BY_BALANCE[item["balance"]])
        derived.append("styles")
    if not item.get("levels") and item.get("flex") in LEVEL_BY_FLEX:
        item["levels"] = list(LEVEL_BY_FLEX[item["flex"]])
        derived.append("levels")
    if derived:
        item["derived"] = sorted(set(derived))
    return item


def product_links(links: List[Tuple[str, str]], brand: str, limit: int = 400) -> List[Tuple[str, str]]:
    """The links worth showing the model: a shop's page has hundreds of menu links, so keep the
    ones that name the brand (in the text or the path). Few or none name it (a brand's own site,
    names in Japanese): all links."""
    key = fold(brand_name(brand) or brand)
    keys = {key} | set(BRANDS.get(brand_name(brand) or "", ())) if key else set()
    named = []
    for text, url in links:
        parts = urlparse(url)
        where = fold(text) + " " + fold(parts.path + " " + parts.query)
        if any(k and k in where for k in keys):
            named.append((text, url))
    return (named if len(named) >= 3 else links)[:limit]


def shopify_page(raw_json: str, base: str, vnd: bool = False) -> str:
    """A Shopify shop's /products.json (its own product feed; the shop page itself draws the
    products with JavaScript) as a simple list page: one link per product, its price in VND
    when the shop sells in VND."""
    try:
        products = json.loads(raw_json).get("products") or []
    except (ValueError, AttributeError):
        return ""
    root = "https://" + urlparse(base).netloc
    rows = []
    for p in products if isinstance(products, list) else []:
        if not isinstance(p, dict) or not p.get("handle") or not p.get("title"):
            continue
        line = f'<li><a href="{root}/products/{html_lib.escape(str(p["handle"]))}">{html_lib.escape(str(p["title"]))}</a>'
        price = ""
        for v in p.get("variants") or []:
            try:
                value = int(float(v.get("price")))
            except (TypeError, ValueError, AttributeError):
                continue
            price = f"{value:,}".replace(",", ".") + "đ"
            break
        if vnd and price:
            line += f" <span>{price}</span>"
        kind = str(p.get("product_type") or "")
        if kind:
            line += f" <small>{html_lib.escape(kind)}</small>"
        rows.append(line + "</li>")
    return "<html><ul>" + "\n".join(rows) + "</ul></html>" if rows else ""
