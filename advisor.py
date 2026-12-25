"""Badminton gear advisor: rule-based racket/string picks from a player's answers.

Pure functions over a catalog (advisor_catalog.json). The API layer (api/routes_advisor.py)
only validates input, loads the catalog and turns product names into shop links.
"""

import json
from base64 import b64encode
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, quote_plus

import advisor_feed

CATALOG_PATH = Path(__file__).resolve().parent / "advisor_catalog.json"

LEVELS = ("new", "casual", "intermediate", "advanced")
STYLES = ("attack", "defense", "allround", "control")
FORMATS = ("doubles", "singles", "both")
STRENGTHS = ("weak", "normal", "strong")
BRANDS = ("any", "yonex", "lining", "victor", "budget")
# 19/12/2026: any brand the advisor knows can be picked (Mizuno, Kumpoo, Apacs…), by its key.
ALL_BRANDS = BRANDS + tuple(k for k in (advisor_feed.fold(n) for n in advisor_feed.BRANDS) if k not in BRANDS)
BIG_BRANDS = {"yonex": "yonex", "li-ning": "lining", "lining": "lining", "victor": "victor"}
BUDGETS: Dict[str, Tuple[int, Optional[int]]] = {
    "u700": (0, 700_000),
    "700_1500": (700_000, 1_500_000),
    "1500_3000": (1_500_000, 3_000_000),
    "3000p": (3_000_000, None),
}
DEFAULT_ANSWERS = {
    "level": "casual",
    "style": "allround",
    "format": "doubles",
    "budget": "700_1500",
    "strength": "normal",
    "pain": False,
    "brand": "any",
}

# Ordered scales: distance on these drives the score.
BALANCE_ORDER = ["head_light", "even", "slightly_head_heavy", "head_heavy"]
FLEX_ORDER = ["flexible", "medium", "stiff", "extra_stiff"]
WEIGHT_ORDER = ["6U", "5U", "4U", "3U"]  # light → heavy

BALANCE_LABEL = {
    "head_light": "Nhẹ đầu",
    "even": "Cân bằng",
    "slightly_head_heavy": "Hơi nặng đầu",
    "head_heavy": "Nặng đầu",
}
FLEX_LABEL = {
    "flexible": "Thân dẻo",
    "medium": "Thân trung bình",
    "stiff": "Thân cứng",
    "extra_stiff": "Thân rất cứng",
}
WEIGHT_LABEL = {
    "6U": "6U (~70–74g)",
    "5U": "5U (~75–79g)",
    "4U": "4U (~80–84g)",
    "3U": "3U (~85–89g)",
}
LEVEL_LABEL = {
    "new": "người mới chơi",
    "casual": "người chơi phong trào",
    "intermediate": "người chơi khá",
    "advanced": "người chơi thi đấu",
}
STYLE_LABEL = {
    "attack": "tấn công, thích đập",
    "defense": "phòng thủ, phản tạt nhanh",
    "allround": "đánh toàn diện",
    "control": "điều cầu, bỏ nhỏ, kỹ thuật",
}


# ---------- input ----------

def normalize_answers(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Coerce free-form answers to the known choices; anything unknown falls back to defaults."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULT_ANSWERS)
    for key, allowed in (
        ("level", LEVELS),
        ("style", STYLES),
        ("format", FORMATS),
        ("strength", STRENGTHS),
        ("brand", ALL_BRANDS),
        ("budget", tuple(BUDGETS)),
    ):
        value = str(raw.get(key) or "").strip().lower()
        if value in allowed:
            out[key] = value
    out["pain"] = bool(raw.get("pain"))
    return out


# ---------- the ideal racket for this player ----------

def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def player_profile(answers: Dict[str, Any]) -> Dict[str, Any]:
    """Target specs (as positions on the ordered scales) plus a plain-language explanation."""
    level, style, fmt = answers["level"], answers["style"], answers["format"]
    weak, strong, pain = answers["strength"] == "weak", answers["strength"] == "strong", answers["pain"]
    gentle = weak or pain or level == "new"

    balance = {"attack": 3.0, "defense": 0.0, "allround": 1.5, "control": 1.0}[style]
    if style == "attack" and gentle:
        balance = 2.0  # head-heavy frames punish a weak or sore arm; slightly head-heavy keeps the power
    if style == "allround" and fmt == "singles":
        balance = 2.0
    if style == "allround" and fmt == "doubles" and level in ("new", "casual"):
        balance = 1.0

    flex = {"new": 0.4, "casual": 1.0, "intermediate": 1.4, "advanced": 2.3}[level]
    flex += -0.7 if weak else (0.4 if strong else 0.0)
    flex -= 1.0 if pain else 0.0
    flex = _clamp(flex, 0.0, 3.0)

    weight = {"new": 1.3, "casual": 1.8, "intermediate": 2.0, "advanced": 2.4}[level]
    weight += -0.7 if weak else (0.4 if strong else 0.0)
    weight -= 0.8 if pain else 0.0
    if style == "attack" and fmt == "singles":
        weight += 0.2
    weight = _clamp(weight, 0.0, 3.0)

    low, high = {"new": (19, 22), "casual": (21, 24), "intermediate": (23, 26), "advanced": (25, 28)}[level]
    if weak:
        low, high = low - 1, high - 1
    if strong and level in ("intermediate", "advanced"):
        low, high = low + 1, high + 1
    if pain:
        low, high = max(18, min(low - 2, 21)), min(high - 2, 24)

    weight_label = WEIGHT_ORDER[int(round(weight))]
    balance_label = BALANCE_ORDER[int(round(balance))]
    flex_label = FLEX_ORDER[int(round(flex))]

    why = []
    if balance_label in ("head_heavy", "slightly_head_heavy"):
        why.append(f"{BALANCE_LABEL[balance_label]}: dồn lực vào đầu vợt, cú đập và phông cầu đi sâu, nặng hơn.")
    elif balance_label == "head_light":
        why.append("Nhẹ đầu: xoay vợt nhanh, phản tạt và chặn cầu trên lưới kịp hơn — hợp đánh đôi phía trước.")
    else:
        why.append("Cân bằng: dễ điều khiển, công thủ đều — ít mỏi tay khi đánh lâu.")
    if flex_label == "flexible":
        why.append("Thân dẻo: thân vợt trợ lực khi vung chưa nhanh, đỡ mỏi và đỡ đau tay.")
    elif flex_label == "medium":
        why.append("Thân trung bình: vừa có trợ lực vừa giữ được độ chính xác.")
    else:
        why.append(f"{FLEX_LABEL[flex_label]}: cầu đi nhanh và chính xác khi vung đủ lực — cần cổ tay tốt.")
    why.append(
        f"Trọng lượng {WEIGHT_LABEL[weight_label]}: "
        + ("nhẹ tay, vung nhanh." if weight_label in ("6U", "5U") else "đủ đầm để cú đánh có lực.")
    )
    why.append(f"Căng cước {low}–{high} lbs: căng thấp cầu nảy hơn và đỡ đau tay; căng cao kiểm soát tốt nhưng cần lực.")

    return {
        "weight": weight_label,
        "weight_text": WEIGHT_LABEL[weight_label],
        "balance": balance_label,
        "balance_text": BALANCE_LABEL[balance_label],
        "flex": flex_label,
        "flex_text": FLEX_LABEL[flex_label],
        "tension": [low, high],
        "grip": "G5 — cỡ cán phổ biến với tay người Việt; tay to hoặc thích cầm chắc thì chọn G4.",
        "why": why,
        "_targets": {"balance": balance, "flex": flex, "weight": weight},
    }


# ---------- scoring ----------

def _brand_key(brand: str) -> str:
    raw = str(brand or "").strip().lower()
    if raw in BIG_BRANDS:
        return BIG_BRANDS[raw]
    name = advisor_feed.brand_name(brand)
    return advisor_feed.fold(name or brand) or "other"


def _brand_matches(brand: str, pref: str) -> bool:
    """"budget" (hãng giá tốt) = every brand but Yonex, Li-Ning, Victor."""
    key = _brand_key(brand)
    if pref == "budget":
        return key not in ("yonex", "lining", "victor")
    return key == pref


def _brand_label(pref: str) -> str:
    if pref in BRAND_NAMES:
        return BRAND_NAMES[pref]
    return next((n for n in advisor_feed.BRANDS if advisor_feed.fold(n) == pref), pref)


def _brand_first(ranked: List[Dict[str, Any]], pref: str) -> List[Dict[str, Any]]:
    """25/12/2026: the brand a player picks always leads (`ranked` is best first). Its best model
    comes first whatever the score — the ring and the note say how well it fits — then its other
    models that fit decently, then the other brands, marked so the page can head them apart."""
    if pref == "any":
        return ranked
    own = [r for r in ranked if _brand_matches(r.get("brand", ""), pref)]
    others = [r for r in ranked if not _brand_matches(r.get("brand", ""), pref)]
    for r in others:
        r["other_brand"] = True
    return own[:1] + [r for r in own[1:] if r["score"] >= BRAND_MIN_SCORE] + others


def _vnd_text(amount: int) -> str:
    if amount >= 1_000_000:
        return f"{amount / 1_000_000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " triệu"
    return f"{round(amount / 1000)}k"


def _brand_note(picks: List[Dict[str, Any]], pref: str, items: List[Dict[str, Any]], price_key: str, kind_text: str) -> str:
    """One honest line when the chosen brand has nothing here, or when another brand fits better."""
    if pref == "any" or not picks:
        return ""
    label = _brand_label(pref)
    if picks[0].get("other_brand"):
        own = [i for i in items if _brand_matches(i.get("brand", ""), pref)]
        if not own:
            return f"Danh sách của app chưa có {kind_text} {label}. Đây là lựa chọn hợp nhất của hãng khác."
        prices = [p[0] for p in ((i.get(price_key) or [0])[:1] for i in own) if p and p[0]]
        low = min(prices) if prices else 0
        cheap = f" {label} rẻ nhất từ khoảng {_vnd_text(low)}." if low else ""
        return f"Chưa có {kind_text} {label} trong tầm giá này.{cheap} Đây là lựa chọn hợp nhất của hãng khác."
    better = max((p for p in picks if p.get("other_brand")), key=lambda p: p["score"], default=None)
    if better and better["score"] >= picks[0]["score"] + 15:
        return f"Trong tầm giá này {label} chưa có mẫu thật hợp với bạn. {better['brand']} {better['model']} hợp hơn, nằm ngay bên dưới."
    return ""


def _closeness(value: Optional[str], order: List[str], target: float, span: float) -> Optional[float]:
    if value not in order:
        return None
    return max(0.0, 1.0 - abs(order.index(value) - target) / span)


def score_racket(racket: Dict[str, Any], answers: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """0–100 match score with the reasons behind it."""
    targets = profile["_targets"]
    reasons: List[str] = []
    cautions: List[str] = []
    score = 0.0

    bal = _closeness(racket.get("balance"), BALANCE_ORDER, targets["balance"], 2.0)
    if bal is not None:
        score += 25 * bal
        if bal >= 0.75:
            reasons.append(f"{BALANCE_LABEL[racket['balance']]} — đúng lối {STYLE_LABEL[answers['style']]}")
        elif bal == 0:
            cautions.append(f"{BALANCE_LABEL[racket['balance']]}, khác lối đánh bạn chọn")

    flex = _closeness(racket.get("flex"), FLEX_ORDER, targets["flex"], 2.0)
    if flex is not None:
        score += 20 * flex
        if flex >= 0.75:
            reasons.append(f"{FLEX_LABEL[racket['flex']]} — hợp sức tay của bạn")
        if racket["flex"] in ("stiff", "extra_stiff") and (
            answers["level"] == "new" or answers["strength"] == "weak" or answers["pain"]
        ):
            cautions.append(f"{FLEX_LABEL[racket['flex']]}: cần cổ tay khỏe, dễ mỏi/đau tay")

    weights = [w for w in racket.get("weights") or [] if w in WEIGHT_ORDER]
    if weights:
        best = min(abs(WEIGHT_ORDER.index(w) - targets["weight"]) for w in weights)
        score += 10 * max(0.0, 1.0 - best / 1.5)
        if profile["weight"] in weights:
            reasons.append(f"Có bản {profile['weight']} đúng trọng lượng gợi ý")

    levels = racket.get("levels") or []
    if answers["level"] in levels:
        score += 20
        reasons.append(f"Thiết kế cho {LEVEL_LABEL[answers['level']]}")
    else:
        near = [lv for lv in levels if lv in LEVELS and abs(LEVELS.index(lv) - LEVELS.index(answers["level"])) == 1]
        if near:
            score += 10
        else:
            target = levels[0] if levels else ""
            if target in LEVEL_LABEL:
                cautions.append(f"Hợp hơn với {LEVEL_LABEL[target]}")

    styles = racket.get("styles") or []
    if answers["style"] in styles:
        score += 15
    elif "allround" in styles:
        score += 9
    else:
        score += 3

    formats = racket.get("formats") or []
    if answers["format"] == "both":
        score += 5 if len(formats) >= 2 else 3
    elif answers["format"] in formats:
        score += 5

    if answers["pain"] or answers["strength"] == "weak":
        if racket.get("arm_friendly"):
            reasons.append("Nhẹ nhàng với cổ tay và khuỷu tay")
        elif answers["pain"]:
            score -= 15
            cautions.append("Không phải loại êm tay — cân nhắc nếu đang đau tay")

    brand_pref = answers["brand"]
    if brand_pref == "any":
        score += 5
    elif _brand_matches(racket.get("brand", ""), brand_pref):
        score += 5
        reasons.insert(0, "Đúng hãng bạn thích")

    return {
        "score": int(round(_clamp(score, 0, 100))),
        "reasons": reasons[:3],
        "cautions": cautions[:2],
    }


def _price_fit(price: List[int], budget_key: str) -> str:
    """'in' (overlaps the budget), 'below', 'far_below', 'upgrade' (≤25% over) or 'over'."""
    low_budget, high_budget = BUDGETS[budget_key]
    if not price or not price[1]:
        return "in"  # price not known yet ("Xem giá"): never filtered out by the budget
    pmin, pmax = int(price[0]), int(price[1])
    if high_budget is not None and pmin > high_budget:
        return "upgrade" if pmin <= high_budget * 1.25 else "over"
    if low_budget and pmax < low_budget * 0.6:
        return "far_below"
    if low_budget and pmax < low_budget:
        return "below"
    return "in"


BRAND_MIN_SCORE = 55
BRAND_NAMES = {"yonex": "Yonex", "lining": "Li-Ning", "victor": "Victor", "budget": "hãng giá tốt"}
PRICE_PENALTY = {"in": 0, "below": 6, "far_below": 15, "upgrade": 0}


def shop_search_url(*words: str) -> str:
    keyword = " ".join(w for w in words if w).strip()
    return "https://shopee.vn/search?keyword=" + quote_plus(keyword)


def wrap_link(url: str, link_template: str = "") -> str:
    """Pass a shop URL through the owner's affiliate deep-link template, if one is set: {url} takes
    the address URL-encoded, {url_b64} takes it in base64."""
    template = (link_template or "").strip()
    if template.startswith("https://") and "{url}" in template:
        return template.replace("{url}", quote(url, safe=""))
    if template.startswith("https://") and "{url_b64}" in template:  # ACCESSTRADE's v6 links: url_enc=<base64>
        return template.replace("{url_b64}", quote(b64encode(url.encode("utf-8")).decode("ascii"), safe="="))
    return url


def _string_pick(strings: List[Dict[str, Any]], answers: Dict[str, Any], profile: Dict[str, Any]) -> List[Dict[str, Any]]:
    want = set()
    if answers["pain"] or answers["strength"] == "weak" or answers["level"] == "new":
        want |= {"durable", "hold"}
    if answers["style"] == "attack":
        want |= {"repulsion", "sound"}
    if answers["style"] in ("control", "defense"):
        want |= {"control", "hold"}
    if answers["level"] in ("intermediate", "advanced"):
        want.add("repulsion")
    if not want:
        want = {"durable", "control"}
    budget_cap = 250_000 if answers["budget"] in ("u700", "700_1500") else None
    ranked = []
    for item in strings:
        traits = set(item.get("traits") or [])
        hits = len(traits & want)
        if not hits:
            continue
        price = item.get("price_vnd_per_set") or [0, 0]
        if budget_cap and price and price[0] > budget_cap:
            continue
        gauge = item.get("gauge_mm") or 0
        thin_penalty = 1 if (answers["pain"] or answers["level"] == "new") and gauge and gauge < 0.66 else 0
        own = answers["brand"] != "any" and _brand_matches(item.get("brand", ""), answers["brand"])
        ranked.append((own, hits - thin_penalty, -(price[0] if price else 0), item))
    ranked.sort(key=lambda row: row[:3], reverse=True)  # the chosen brand's strings first, then the best fit
    picks = []
    for _, _, _, item in ranked[:2]:
        picks.append(
            {
                "id": item.get("id"),
                "brand": item.get("brand"),
                "model": item.get("model"),
                "gauge_mm": item.get("gauge_mm"),
                "price_vnd": item.get("price_vnd_per_set"),
                "note": item.get("note_vi", ""),
                "tags": [STRING_TRAIT_TEXT[t] for t in item.get("traits") or [] if t in STRING_TRAIT_TEXT],
                "tension": profile["tension"],
            }
        )
    return picks


def _diverse(ranked: List[Dict[str, Any]], limit: int, same_brand_cap: int) -> List[Dict[str, Any]]:
    """Best first, but at most `same_brand_cap` per brand while other good options remain."""
    picks: List[Dict[str, Any]] = []
    per_brand: Dict[str, int] = {}
    skipped: List[Dict[str, Any]] = []
    for item in ranked:
        if len(picks) >= limit:
            break
        brand = _brand_key(item.get("brand", ""))
        if per_brand.get(brand, 0) >= same_brand_cap and item["score"] < (picks[0]["score"] if picks else 0):
            skipped.append(item)
            continue
        per_brand[brand] = per_brand.get(brand, 0) + 1
        picks.append(item)
    for item in skipped:
        if len(picks) >= limit:
            break
        picks.append(item)
    return picks


def recommend(raw_answers: Optional[Dict[str, Any]], catalog: Dict[str, Any], link_template: str = "", limit: int = 4) -> Dict[str, Any]:
    answers = normalize_answers(raw_answers)
    profile = player_profile(answers)

    fitting, upgrades = [], []
    for racket in catalog.get("rackets") or []:
        price = racket.get("price_vnd") or [0, 0]
        fit = _price_fit(price, answers["budget"])
        if fit == "over":
            continue
        result = score_racket(racket, answers, profile)
        result["score"] = max(0, result["score"] - PRICE_PENALTY[fit])
        max_tension = racket.get("max_tension_lbs")
        if max_tension and max_tension < profile["tension"][1]:
            result["cautions"] = (result["cautions"] + [f"Khung chịu tối đa {max_tension} lbs — đan không quá mức này"])[:2]
        entry = {
            "id": racket.get("id"),
            "brand": racket.get("brand"),
            "model": racket.get("model"),
            "price_vnd": price,
            "weights": racket.get("weights") or [],
            "balance": racket.get("balance"),
            "balance_text": BALANCE_LABEL.get(racket.get("balance"), ""),
            "flex": racket.get("flex"),
            "flex_text": FLEX_LABEL.get(racket.get("flex"), ""),
            "max_tension_lbs": racket.get("max_tension_lbs"),
            "note": racket.get("note_vi", ""),
            "upgrade": fit == "upgrade",
            "cheaper": fit in ("below", "far_below"),
            "fresh": bool(racket.get("fresh")),
            "arm_friendly": bool(racket.get("arm_friendly")),
            "buy_url": wrap_link(shop_search_url("vợt", racket.get("brand", ""), racket.get("model", ""), "chính hãng"), link_template),
            **result,
        }
        (upgrades if fit == "upgrade" else fitting).append(entry)

    brand_pref = answers["brand"]

    # A chosen brand goes first; other brands only fill the list when that brand runs short.
    # On a tie the cheaper racket first; an unknown price (new product) goes after the known ones.
    fitting.sort(key=lambda r: (r["score"], -((r.get("price_vnd") or [0])[0] or 10**9)), reverse=True)
    upgrades.sort(key=lambda r: r["score"], reverse=True)
    fitting, upgrades = _brand_first(fitting, brand_pref), _brand_first(upgrades, brand_pref)
    if brand_pref != "any" and upgrades and not upgrades[0].get("other_brand") and (not fitting or fitting[0].get("other_brand")):
        # The brand starts just above the budget: show its nearest model, badged as dearer.
        fitting.insert(0, upgrades.pop(0))
    picks = _diverse(fitting, limit, same_brand_cap=limit if answers["brand"] != "any" else 2)
    best_now = picks[0]["score"] if picks else 0
    if upgrades and (not picks or upgrades[0]["score"] >= best_now + 5):
        picks.append(upgrades[0])
    picks.sort(key=lambda r: bool(r.get("other_brand")))  # stable: only an upgrade of the chosen brand moves up
    brand_note = _brand_note(picks, brand_pref, catalog.get("rackets") or [], "price_vnd", "vợt")

    strings = _string_pick(catalog.get("strings") or [], answers, profile)
    for item in strings:
        item["buy_url"] = wrap_link(shop_search_url("cước", item.get("brand", ""), item.get("model", ""), "chính hãng"), link_template)

    tips = [
        "Mua ở Shopee Mall, cửa hàng chính hãng hoặc đại lý có tem bảo hành — giá rẻ bất thường thường là hàng nhái.",
        "Khung vợt thường bán chưa kèm cước: tính thêm tiền cước + công đan (khoảng 150–300k).",
    ]
    if answers["pain"]:
        tips.insert(0, "Đang đau tay: ưu tiên vợt nhẹ, thân dẻo, căng thấp và khởi động kỹ; đau kéo dài nên đi khám.")
    if answers["budget"] == "u700" and answers["brand"] in ("yonex", "lining", "victor"):
        tips.insert(0, "Dưới 700k, vợt hãng lớn chính hãng rất ít mẫu — cẩn thận hàng nhái; vợt Kumpoo/Apacs chính hãng thường đáng tiền hơn.")

    public_profile = {k: v for k, v in profile.items() if not k.startswith("_")}
    return {
        "answers": answers,
        "profile": public_profile,
        "rackets": picks,
        "brand_note": brand_note,
        "strings": strings,
        "tips": tips[:3],
    }


# ---------- catalog ----------

_CACHE: Dict[str, Any] = {"mtime": None, "data": None}


def validate_catalog(data: Any) -> List[str]:
    """Return a list of problems (empty when the catalog is usable)."""
    problems = []
    if not isinstance(data, dict):
        return ["catalog is not an object"]
    seen = set()
    for i, r in enumerate(data.get("rackets") or []):
        where = f"rackets[{i}] {r.get('id')}"
        if not r.get("id") or r["id"] in seen:
            problems.append(f"{where}: missing or duplicate id")
        seen.add(r.get("id"))
        price = r.get("price_vnd")
        if not (isinstance(price, list) and len(price) == 2 and 0 < price[0] <= price[1]):
            problems.append(f"{where}: bad price_vnd")
        if r.get("balance") not in BALANCE_ORDER:
            problems.append(f"{where}: bad balance")
        if r.get("flex") not in FLEX_ORDER:
            problems.append(f"{where}: bad flex")
        if not set(r.get("levels") or []) <= set(LEVELS) or not r.get("levels"):
            problems.append(f"{where}: bad levels")
        if not set(r.get("styles") or []) <= set(STYLES) or not r.get("styles"):
            problems.append(f"{where}: bad styles")
        if not set(r.get("weights") or []) <= set(WEIGHT_ORDER):
            problems.append(f"{where}: bad weights")
    if not data.get("rackets"):
        problems.append("no rackets")
    return problems


def load_catalog(path: Path = CATALOG_PATH) -> Dict[str, Any]:
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {"rackets": [], "strings": []}
    if _CACHE["mtime"] != mtime:
        _CACHE["data"] = json.loads(path.read_text(encoding="utf-8"))
        _CACHE["mtime"] = mtime
    return _CACHE["data"]


# ---------- shoes, strings, shuttles ----------

GEAR_KINDS = ("shoes", "strings", "shuttles")
SHOE_BUDGETS: Dict[str, Tuple[int, Optional[int]]] = {
    "u1000": (0, 1_000_000),
    "1000_2000": (1_000_000, 2_000_000),
    "2000p": (2_000_000, None),
}
SHUTTLE_BUDGETS: Dict[str, Tuple[int, Optional[int]]] = {
    "u260": (0, 260_000),
    "260_320": (240_000, 320_000),
    "any": (0, None),
}
SHOE_TRAIT_TEXT = {
    "cushion": "Đệm êm",
    "stability": "Chống lật cổ chân",
    "light": "Nhẹ",
    "durable": "Đế bền",
    "wide_fit": "Form rộng cho chân bè",
}
STRING_TRAIT_TEXT = {
    "durable": "Bền",
    "repulsion": "Nảy",
    "sound": "Tiếng nổ to",
    "control": "Kiểm soát",
    "hold": "Bám cầu",
}
SHUTTLE_GRADE_TEXT = {"training": "Tập luyện", "club": "Phong trào", "tournament": "Thi đấu"}


def _choice(raw: Dict[str, Any], key: str, allowed, default: str) -> str:
    value = str(raw.get(key) or "").strip().lower()
    return value if value in allowed else default


def _fit_budget(price: List[int], bounds: Tuple[int, Optional[int]]) -> str:
    low, high = bounds
    if not price or not price[1]:
        return "in"  # "Xem giá"
    pmin, pmax = int(price[0]), int(price[1])
    if high is not None and pmin > high:
        return "upgrade" if pmin <= high * 1.25 else "over"
    if low and pmax < low:
        return "below"
    return "in"


def _good_first(picks: List[Dict[str, Any]], brand: str = "any", limit: int = 4, floor: int = 45) -> List[Dict[str, Any]]:
    """Drop weak matches, but never leave the list nearly empty nor lose the chosen brand."""
    picks = _brand_first(picks, brand)
    good = [p for i, p in enumerate(picks) if p["score"] >= floor or (i == 0 and brand != "any" and not p.get("other_brand"))]
    return (good if len(good) >= 2 else picks[: max(2, len(good))])[:limit]


def _gear_entry(item: Dict[str, Any], price_key: str, words: List[str], link_template: str, **extra) -> Dict[str, Any]:
    return {
        "id": item.get("id"),
        "brand": item.get("brand"),
        "model": item.get("model"),
        "price_vnd": item.get(price_key) or [0, 0],
        "note": item.get("note_vi", ""),
        "fresh": bool(item.get("fresh")),
        "buy_url": wrap_link(shop_search_url(*words, item.get("brand", ""), item.get("model", "")), link_template),
        **extra,
    }


def _gear_brand(raw: Dict[str, Any]) -> str:
    value = str(raw.get("brand") or "").strip().lower()
    return value if value in ALL_BRANDS else "any"


def _apply_brand(picks: List[Dict[str, Any]], brand: str) -> None:
    """Say why the chosen brand is here. Its place comes from _brand_first; the score stays the fit alone."""
    if brand == "any":
        return
    for pick in picks:
        if _brand_matches(pick.get("brand", ""), brand):
            pick["reasons"] = (["Đúng hãng bạn thích"] + list(pick.get("reasons") or []))[:2]


def _recommend_shoes(raw: Dict[str, Any], catalog: Dict[str, Any], link_template: str) -> Dict[str, Any]:
    foot = _choice(raw, "foot", ("normal", "wide"), "normal")
    priority = _choice(raw, "priority", ("cushion", "stability", "light", "durable"), "cushion")
    budget = _choice(raw, "budget", tuple(SHOE_BUDGETS), "1000_2000")
    picks = []
    for shoe in catalog.get("shoes") or []:
        price = shoe.get("price_vnd") or [0, 0]
        fit = _fit_budget(price, SHOE_BUDGETS[budget])
        if fit == "over":
            continue
        traits = set(shoe.get("traits") or [])
        score = 40
        reasons = []
        if priority in traits:
            score += 30
            reasons.append(f"{SHOE_TRAIT_TEXT[priority]} — đúng điều bạn cần")
        if foot == "wide":
            if "wide_fit" in traits:
                score += 25
                reasons.append("Form rộng cho bàn chân bè")
            elif "wide" in str(shoe.get("note_vi", "")).lower():
                score += 15
                reasons.append("Có bản Wide cho chân bè — hỏi shop đúng bản")
            else:
                score -= 10
        if "stability" in traits and priority != "stability":
            score += 5
        score -= {"in": 0, "below": 6, "upgrade": 4}[fit]
        picks.append(
            _gear_entry(
                shoe,
                "price_vnd",
                ["giày cầu lông"],
                link_template,
                score=int(_clamp(score, 0, 100)),
                tags=[SHOE_TRAIT_TEXT[t] for t in shoe.get("traits") or [] if t in SHOE_TRAIT_TEXT],
                reasons=reasons[:2],
                upgrade=fit == "upgrade",
                cheaper=fit == "below",
            )
        )
    brand = _gear_brand(raw)
    _apply_brand(picks, brand)
    picks.sort(key=lambda r: (not r["upgrade"], r["score"]), reverse=True)
    tips = [
        "Dùng giày cầu lông (đế cao su bám sân trong nhà), đừng dùng giày chạy bộ — đế cao và mềm dễ lật cổ chân khi đổi hướng.",
        "Thử giày vào buổi chiều (chân hơi nở) và mang tất thể thao; mũi giày nên dư khoảng một đầu ngón tay.",
        "Đế mòn trơn hoặc đệm xẹp thì nên thay — giày cũ là nguyên nhân hay gặp của trượt ngã, đau gối.",
    ]
    return {"kind": "shoes", "answers": {"foot": foot, "priority": priority, "budget": budget, "brand": brand}, "picks": _good_first(picks, brand), "tips": tips}


def _recommend_strings(raw: Dict[str, Any], catalog: Dict[str, Any], link_template: str) -> Dict[str, Any]:
    feel = _choice(raw, "feel", ("durable", "repulsion", "control"), "durable")
    level = _choice(raw, "level", LEVELS, "casual")
    breaks = bool(raw.get("breaks"))
    pain = bool(raw.get("pain"))
    profile = player_profile(normalize_answers({"level": level, "pain": pain}))
    want = {feel}
    if feel == "repulsion":
        want.add("sound")
    if feel == "control":
        want.add("hold")
    picks = []
    for item in catalog.get("strings") or []:
        traits = set(item.get("traits") or [])
        gauge = float(item.get("gauge_mm") or 0)
        score = 40 + 25 * len(traits & want)
        reasons = []
        if feel in traits:
            reasons.append(f"{STRING_TRAIT_TEXT[feel]} — đúng cảm giác bạn thích")
        if breaks:
            if "durable" in traits or gauge >= 0.68:
                score += 20
                reasons.append("Sợi dày, ít đứt")
            elif gauge and gauge <= 0.65:
                score -= 20
        if pain and gauge and gauge <= 0.65:
            score -= 5
        price = item.get("price_vnd_per_set") or [0, 0]
        picks.append(
            _gear_entry(
                item,
                "price_vnd_per_set",
                ["cước"],
                link_template,
                score=int(_clamp(score, 0, 100)),
                tags=([f"{str(gauge).replace('.', ',')} mm"] if gauge else [])
                + [STRING_TRAIT_TEXT[t] for t in item.get("traits") or [] if t in STRING_TRAIT_TEXT],
                reasons=reasons[:2],
                upgrade=False,
                cheaper=False,
                _price=price[0],
            )
        )
    brand = _gear_brand(raw)
    _apply_brand(picks, brand)
    picks.sort(key=lambda r: (r["score"], -r["_price"]), reverse=True)
    for p in picks:
        p.pop("_price", None)
    low, high = profile["tension"]
    tips = [
        f"Độ căng gợi ý cho bạn: {low}–{high} lbs. Căng thấp cầu nảy hơn, đỡ đau tay; căng cao kiểm soát tốt nhưng cần lực và kỹ thuật.",
        "Không đan vượt mức căng tối đa ghi trên thân vợt. Công đan thường thêm khoảng 50k mỗi lần.",
        "Cước mảnh (≤0,65 mm) nảy và kêu hơn nhưng nhanh đứt; hay đứt cước thì chọn sợi 0,68–0,70 mm.",
    ]
    return {
        "kind": "strings",
        "answers": {"feel": feel, "level": level, "breaks": breaks, "pain": pain, "brand": brand},
        "tension": [low, high],
        "picks": _good_first(picks, brand),
        "tips": tips,
    }


def _recommend_shuttles(raw: Dict[str, Any], catalog: Dict[str, Any], link_template: str) -> Dict[str, Any]:
    use = _choice(raw, "use", ("training", "club", "tournament"), "club")
    budget = _choice(raw, "budget", tuple(SHUTTLE_BUDGETS), "260_320")
    picks = []
    for item in catalog.get("shuttles") or []:
        price = item.get("price_vnd_per_tube") or [0, 0]
        fit = _fit_budget(price, SHUTTLE_BUDGETS[budget])
        if fit == "over":
            continue
        grade = item.get("grade", "")
        score = 50 + (35 if grade == use else (10 if {grade, use} == {"training", "club"} else -30))
        score -= {"in": 0, "below": 4, "upgrade": 6}[fit]
        picks.append(
            _gear_entry(
                item,
                "price_vnd_per_tube",
                ["ống cầu lông"],
                link_template,
                score=int(_clamp(score, 0, 100)),
                tags=[SHUTTLE_GRADE_TEXT.get(grade, "")] if grade in SHUTTLE_GRADE_TEXT else [],
                reasons=[f"Đúng nhu cầu {SHUTTLE_GRADE_TEXT[use].lower()}"] if grade == use else [],
                upgrade=fit == "upgrade",
                cheaper=fit == "below",
            )
        )
    brand = _gear_brand(raw)
    _apply_brand(picks, brand)
    picks.sort(key=lambda r: (r["score"], -r["price_vnd"][0]), reverse=True)
    tips = [
        "Chọn tốc độ cầu theo thời tiết: trời nóng, sân kín cầu bay nhanh hơn → chọn số tốc thấp hơn; trời lạnh chọn số tốc cao hơn.",
        "Thử tốc: đứng ở vạch cuối sân đánh một cú thấp tay hết lực, cầu rơi cách vạch cuối bên kia khoảng nửa mét đến một mét là vừa.",
        "Cất ống cầu nơi thoáng mát, tránh nắng; trời hanh khô lông cầu giòn và dễ gãy hơn.",
    ]
    return {"kind": "shuttles", "answers": {"use": use, "budget": budget, "brand": brand}, "picks": _good_first(picks, brand), "tips": tips}


def recommend_gear(kind: str, raw: Optional[Dict[str, Any]], catalog: Dict[str, Any], link_template: str = "") -> Dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    if kind == "shoes":
        return _with_brand_note(_recommend_shoes(raw, catalog, link_template), catalog.get("shoes"), "price_vnd", "giày")
    if kind == "strings":
        return _with_brand_note(_recommend_strings(raw, catalog, link_template), catalog.get("strings"), "price_vnd_per_set", "cước")
    if kind == "shuttles":
        return _with_brand_note(_recommend_shuttles(raw, catalog, link_template), catalog.get("shuttles"), "price_vnd_per_tube", "cầu")
    raise ValueError("unknown gear kind")


def _with_brand_note(out: Dict[str, Any], items: Optional[List[Dict[str, Any]]], price_key: str, kind_text: str) -> Dict[str, Any]:
    return {**out, "brand_note": _brand_note(out["picks"], out["answers"]["brand"], items or [], price_key, kind_text)}
