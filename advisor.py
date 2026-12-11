"""Badminton gear advisor: rule-based racket/string picks from a player's answers.

Pure functions over a catalog (advisor_catalog.json). The API layer (api/routes_advisor.py)
only validates input, loads the catalog and turns product names into shop links.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, quote_plus

CATALOG_PATH = Path(__file__).resolve().parent / "advisor_catalog.json"

LEVELS = ("new", "casual", "intermediate", "advanced")
STYLES = ("attack", "defense", "allround", "control")
FORMATS = ("doubles", "singles", "both")
STRENGTHS = ("weak", "normal", "strong")
BRANDS = ("any", "yonex", "lining", "victor", "budget")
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
        ("brand", BRANDS),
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
    return BIG_BRANDS.get(str(brand or "").strip().lower(), "budget")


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
    elif _brand_key(racket.get("brand", "")) == brand_pref:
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
    """Pass a shop URL through the owner's affiliate deep-link template ('...{url}...') if set."""
    template = (link_template or "").strip()
    if template and "{url}" in template and template.startswith("https://"):
        return template.replace("{url}", quote(url, safe=""))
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
        ranked.append((hits - thin_penalty, -(price[0] if price else 0), item))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    picks = []
    for _, _, item in ranked[:2]:
        picks.append(
            {
                "id": item.get("id"),
                "brand": item.get("brand"),
                "model": item.get("model"),
                "gauge_mm": item.get("gauge_mm"),
                "price_vnd": item.get("price_vnd_per_set"),
                "note": item.get("note_vi", ""),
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
        brand = _brand_key(item.get("brand", "")) + ("" if _brand_key(item.get("brand", "")) != "budget" else item.get("brand", ""))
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
            "buy_url": wrap_link(shop_search_url("vợt", racket.get("brand", ""), racket.get("model", ""), "chính hãng"), link_template),
            **result,
        }
        (upgrades if fit == "upgrade" else fitting).append(entry)

    brand_pref = answers["brand"]

    def brand_first(r: Dict[str, Any]) -> int:
        # Only a decent fit jumps the queue: a poor fit of the right brand is not a good pick.
        if brand_pref == "any":
            return 1
        return 1 if _brand_key(r.get("brand", "")) == brand_pref and r["score"] >= BRAND_MIN_SCORE else 0

    # A chosen brand goes first; other brands only fill the list when that brand runs short.
    fitting.sort(key=lambda r: (brand_first(r), r["score"], -r["price_vnd"][0]), reverse=True)
    upgrades.sort(key=lambda r: (brand_first(r), r["score"]), reverse=True)
    picks = _diverse(fitting, limit, same_brand_cap=limit if answers["brand"] != "any" else 2)
    best_now = picks[0]["score"] if picks else 0
    if upgrades and (not picks or upgrades[0]["score"] >= best_now + 5):
        picks.append(upgrades[0])

    brand_note = ""
    if brand_pref != "any" and not any(_brand_key(r.get("brand", "")) == brand_pref for r in picks):
        brand_note = f"Chưa có mẫu {BRAND_NAMES[brand_pref]} nào hợp trong tầm giá này — đây là lựa chọn hợp nhất của hãng khác."
    elif brand_pref != "any" and any(_brand_key(r.get("brand", "")) != brand_pref for r in picks):
        brand_note = f"Ưu tiên {BRAND_NAMES[brand_pref]}; thêm vài mẫu hãng khác hợp với bạn để so sánh."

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
