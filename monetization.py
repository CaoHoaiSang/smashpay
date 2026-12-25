"""Monetization config loader, click/usage tracker, and admin stats aggregation."""

import json
import os
import re
import sqlite3
import unicodedata
from base64 import b64decode
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from database import db_cursor
from referrals import collect_referral_stats

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "monetization.json"
# Events the browser may report. "ads_request", "pro_request", "pro_export", "pro_trial",
# "pro_referral_reward", "match_save", "match_undo", "pairing_plan", "signup_create",
# "fund_entry", "fund_session", "tournament_create", "shuttle_batch" and "shuttle_use" are
# recorded by the server itself.
ALLOWED_EVENT_TYPES = frozenset(
    {
        "tip_open",
        "court_photo",
        "tip_amount",
        "tip_copy_stk",
        "tip_nudge_show",
        "tip_nudge_open",
        "affiliate_click",
        "sponsor_click",
        "ads_open",
        "ads_package",
        "ads_contact",
        "social_click",
        "scoreboard_start",
        "bank_offer_click",
        "referral_share",
        "share_image",
        "owner_code",
        "quick_split",
        "pro_open",
        "pro_plan",
        "advisor_open",
        "voice",
        "gear",
        "body",
        "passport",  # Đợt 2: open (the server records share_on / share_off / signup itself)
        "challenge",  # Đợt 2: open / copy_code (join / leave / give are recorded by the server)
        "group_buy",  # Đợt 2: open (orders are recorded by the server)
        "advisor_click",
        "pairing_open",
        "signup_share",
        "signup_view",
        "fund_open",
        "fund_remind",
        "tournament_open",
        "tournament_share",
        "player_profile_open",
        "training_open",
        "training_video",
        "bong",  # Bông dạo chơi: on / off, sound_on / sound_off (the switches of this phone)
        "support_view",  # Hỏi Bông: open / toast / ans_ok / ans_no — never what was typed
        "practice_gear",  # Tư vấn → Đồ tập: open / focus / problem / item / drills / buy, and the row in Góc tập luyện
        "recycle",  # Khám phá → Tái chế: open / material / idea / video
        "reload",  # the phone threw the page away: away_ios (after leaving it) / using_ios (while in use), _android, _pc
        "court_find",  # Đợt 3 (SS3, 20/12/2026): Khám phá → Sân trống / Tìm sân trống — open, filters, a court picked
        "court_sched",  # Đợt 3 (ST7): the court owner linked a Google Sheets schedule / uploaded a file
        "court_view",  # Đợt 3: the host opened a partner court's hold sheet (server records the holds as court_hold)
        "sport_pick",  # Đợt 3: Cầu lông / Pickleball picked on Trên sân or in the ranking
        "shop_view",  # Đợt 3: "Giữ cầu ở shop" opened (the server records the holds as shop_hold)
        "autopay_open",
        "autopay_copy",
        "recap_open",
        "league_open",  # Đợt 9: Khám phá → Thi đua opened
        "push",  # Đợt 8.5 Web Push: on / off / test; 15/12/2026 stock_on / stock_off
        "taste",  # on-device play-style profile: the action only (ask_show / yes / no / save…), never the answers
        "streak",  # weekly streak flame: celebrate (shown big once) / detail (badge tapped)
        "stats_ring",  # Thành tích ring opened (17/12/2026): month / year / sp / kx / tour
        "money_tile",  # Nhóm → Quỹ · Cầu tile opened (17/12/2026): fund / stock / host-pnl / passes / autopay
        "shuttle_alert",  # 15/12/2026 low-stock pop-up: show_session / show_push / bought / push_open …
        "name_claim_view",  # 16/12/2026 the "tên của bạn" sheet: open_login / open / later (request, approve… are server-only "name_claim")
        "profile_view",  # 17/12/2026 ảnh đại diện: avatar_open / avatar_char / avatar_photo (profile saves are server-only "profile")
        "recap_share",
        "signup_notify",
        "signup_calendar",
        "signup_cancel",
        "signup_confirm",
        "khai_xuan",
        "pwa",
        "cohost",
        "login",
        "guest_book",
        "session_pass",
        "keo",
        "signup_remind",
        "reliability",
        "fund_link_view",
        "fund_link_copy",
        "signup_deposit",
        "open_tour_open",
        "open_tour_view",
        "open_tour_share",
        "open_tour_ref",
        "notice_show",
        "match_moment",
        "partner_click",
        "notice_close",
        "notice_cta",
        "recap_story",
        "ref_open",
        "pay_open",
        "pay_copy",
        "zalo_short",
        "notice_switch",
        "discover_open",
        "host_tool",
        "theme",  # Giao diện: auto / light / dark picked in Nhóm → Cài đặt
        "price_book",  # Bảng giá của nhóm (18/12/2026): open / save / save_from_session
        "treats",  # Bánh, Nước: "same" (giống buổi trước), "rows" / "pick" (đổi kiểu), "payer" (món người khác trả)
        "gather",  # Cả nhóm chuyển hết cho một người (GM1–GM5): open (app) / on / next / off (server)
        "cost_card",  # Chi phí buổi này: which rows were recorded with one tap (court+stock+parking…)
        "session_chot",  # Buổi chơi 3 bước (18/12/2026): "Chốt & gửi" — copied / tap_send (copy refused, second tap)
        "bank_ask",  # SK1–SK5: show_chot / show_later / save_chot / save_later / skip / friend_copy
        "session_remind",  # the bottom button "Nhắc … chưa trả" after Chốt
        # Sent by app.js but refused (400) until 21/12/2026:
        "leader",
        "fund_confirm",
        "scan",
        "story",
    }
)
DEFAULT_TIP_AMOUNTS = [15000, 30000, 50000]
VN_TZ = timezone(timedelta(hours=7))
AD_REQUEST_STATUSES = ("new", "contacted", "done", "rejected")
MAX_AD_PACKAGES = 4
SOCIAL_FIELDS = ("tiktok_url", "facebook_url", "youtube_url")
# PRO plan per group: fixed lengths so "+30 / +365 days" in the admin tab matches what was sold.
PRO_PLAN_DAYS = {"month": 30, "year": 365}
PRO_PLAN_NAMES = {"month": "Gói 1 tháng", "year": "Gói 1 năm"}


def load_dotenv(env_path: Optional[Path] = None) -> None:
    """Populate os.environ from a local .env file without overriding set variables."""
    path = env_path or (Path(__file__).resolve().parent / ".env")
    if not path.exists():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def get_admin_key() -> str:
    load_dotenv()
    return os.environ.get("SMASHPAY_ADMIN_KEY", "").strip()


def _config_path() -> Path:
    custom = os.environ.get("SMASHPAY_MONETIZATION_FILE", "").strip()
    return Path(custom) if custom else DEFAULT_CONFIG_PATH


def _safe_http_url(raw: Any) -> str:
    url = str(raw or "").strip()
    lower = url.lower()
    if lower.startswith("https://") or lower.startswith("http://"):
        return url
    return ""


_LOCAL_IMAGE = re.compile(r"^/static/img/[a-z0-9_\-/]+\.(svg|png|jpe?g|webp)$")


# Pictures on a marketplace belong to the seller or the marketplace: Shopee's affiliate rules forbid
# them (AGENTS.md 4.6 điều 6, 10 triệu a time), and the app draws its own picture instead.
MARKET_IMAGE_HOSTS = ("susercontent.com", "shopee.vn", "shopee.com", "shopeemobile.com", "tiktokcdn.com", "tiktokcdn-us.com",
                      "ibyteimg.com", "slatic.net", "lazcdn.com", "lazada.vn", "tikicdn.com", "tiki.vn")


def market_image(raw: Any) -> bool:
    host = (urlsplit(str(raw or "").strip()).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in MARKET_IMAGE_HOSTS)


def _safe_image_url(raw: Any) -> str:
    """Product picture: an http(s) image link, or one of the app's own /static/img/ files."""
    url = str(raw or "").strip()
    if _LOCAL_IMAGE.match(url) and ".." not in url:
        return url
    return "" if market_image(url) else _safe_http_url(url)


def today_vn() -> date:
    """Calendar date in Vietnam: paid ad periods end at local midnight, not server (UTC) midnight."""
    return datetime.now(VN_TZ).date()


def affiliate_platform(url: str) -> str:
    """Which marketplace a product link opens, shown as a small badge on the card."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return "other"

    def on(domain: str) -> bool:
        return host == domain or host.endswith("." + domain)

    if on("isclix.com"):  # an ACCESSTRADE link: the shop is the address inside it
        inside = parse_qs(parts.query)
        target = (inside.get("url") or [""])[0]
        if not target and inside.get("url_enc"):
            try:
                target = b64decode(inside["url_enc"][0] + "==").decode("utf-8")
            except ValueError:
                target = ""
        return affiliate_platform(target) if target and "isclix.com" not in target else "other"
    if on("shopee.vn") or host == "shope.ee":
        return "shopee"
    if on("tiktok.com"):
        return "tiktok"
    if on("lazada.vn"):
        return "lazada"
    if on("tiki.vn"):
        return "tiki"
    return "other"


def ascii_note(text: str, limit: int = 50) -> str:
    """Bank-transfer content must be plain ASCII (VietQR strips/garbles Vietnamese marks)."""
    text = str(text or "").replace("đ", "d").replace("Đ", "D")
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(plain.split())[:limit]


def _parse_amounts(raw: Any) -> List[int]:
    if isinstance(raw, str):
        parts = [chunk.strip() for chunk in raw.split(",") if chunk.strip()]
    elif isinstance(raw, list):
        parts = raw
    else:
        return list(DEFAULT_TIP_AMOUNTS)
    parsed: List[int] = []
    for item in parts:
        try:
            val = int(item)
        except (TypeError, ValueError):
            continue
        if 0 < val <= 100_000_000 and val not in parsed:
            parsed.append(val)
    return parsed[:6] if parsed else list(DEFAULT_TIP_AMOUNTS)


def _read_raw_file() -> Dict[str, Any]:
    path = _config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _env_value(name: str) -> Optional[str]:
    val = os.environ.get(name)
    if val is not None and val.strip():
        return val.strip()
    return None


def _text(raw: Any, limit: int) -> str:
    return str(raw if raw is not None else "").strip()[:limit]


def _as_bool(raw: Any, default: bool = True) -> bool:
    if raw is None:
        return default
    if isinstance(raw, str):
        return raw.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(raw)


# Environment variable → (section, field). Only used when no admin-saved config exists.
_ENV_OVERRIDES = {
    "SMASHPAY_TIP_BANK_ID": ("tip", "bank_id"),
    "SMASHPAY_TIP_ACCOUNT_NO": ("tip", "account_no"),
    "SMASHPAY_TIP_ACCOUNT_NAME": ("tip", "account_name"),
    "SMASHPAY_TIP_TITLE": ("tip", "title"),
    "SMASHPAY_TIP_SUBTITLE": ("tip", "subtitle"),
    "SMASHPAY_TIP_AMOUNTS": ("tip", "amounts"),
    "SMASHPAY_TIP_NOTE_PREFIX": ("tip", "note_prefix"),
    "SMASHPAY_SPONSOR_BADGE": ("sponsor", "badge"),
    "SMASHPAY_SPONSOR_TITLE": ("sponsor", "title"),
    "SMASHPAY_SPONSOR_DESC": ("sponsor", "description"),
    "SMASHPAY_SPONSOR_CTA": ("sponsor", "cta_text"),
    "SMASHPAY_SPONSOR_URL": ("sponsor", "url"),
    "SMASHPAY_SPONSOR_CODE": ("sponsor", "promo_code"),
}

SETTINGS_KEY = "monetization_config"
MAX_AFFILIATES = 12
DEFAULT_TIP_TITLE = "Mời tác giả ly cà phê"
DEFAULT_TIP_SUBTITLE = "SmashPay miễn phí cho mọi nhóm cầu lông. Mời mình ly cà phê để duy trì server nhé!"
DEFAULT_TIP_NOTE = "Ung ho SmashPay"
DEFAULT_AD_TITLE = "Quảng cáo sân / shop của bạn tại đây"
DEFAULT_AD_DESCRIPTION = (
    "Banner hiện cho các nhóm cầu lông đang dùng SmashPay để chia tiền sau mỗi buổi. "
    "Hợp với sân cầu, tiệm đan vợt, shop đồ cầu lông."
)
DEFAULT_AD_NOTE = "QC SmashPay"
DEFAULT_PRO_TITLE = "SmashPay PRO cho nhóm"
DEFAULT_PRO_DESCRIPTION = (
    "Dành cho trưởng nhóm / CLB: cả nhóm dùng SmashPay không còn khu vực quảng cáo, "
    "và bạn xuất được báo cáo chi tiêu từng tháng để gửi nhóm."
)
DEFAULT_PRO_NOTE = "PRO"
DEFAULT_PRO_PRICE_MONTH = 29000
DEFAULT_PRO_PRICE_YEAR = 249000
# Free PRO days a group may start once, and days given to a group whose referral
# (?ref= link) later pays for PRO. 0 turns either off.
DEFAULT_PRO_TRIAL_DAYS = 14
DEFAULT_PRO_REFERRAL_DAYS = 30
MAX_PRO_TRIAL_DAYS = 60
MAX_PRO_REFERRAL_DAYS = 365
# Giải mở có lệ phí: registrations a tournament takes for free, and the one-off price
# that unlocks it (paid to the tip account, activated in /#admin-stats). 0 = no limit.
DEFAULT_TOUR_FREE_ENTRIES = 24
DEFAULT_TOUR_PRICE = 199000
MAX_TOUR_FREE_ENTRIES = 512
DEFAULT_AD_PACKAGES = [
    {"id": "week", "name": "Gói 1 tuần", "price": 50000, "days": 7, "description": "Chạy thử xem hiệu quả"},
    {"id": "month", "name": "Gói 1 tháng", "price": 150000, "days": 30, "description": "Phổ biến nhất"},
    {"id": "quarter", "name": "Gói 3 tháng", "price": 400000, "days": 90, "description": "Rẻ hơn ~10%"},
]
DEFAULT_BANK_OFFER_TITLE = "Chưa có tài khoản nhận tiền?"
DEFAULT_BANK_OFFER_DESCRIPTION = (
    "Mở tài khoản ngân hàng số online trong vài phút, miễn phí chuyển khoản, "
    "có ngay STK để bạn bè quét VietQR trả tiền sân."
)


def _apply_env_overlay(raw: Dict[str, Any]) -> Dict[str, Any]:
    tip = dict(raw.get("tip")) if isinstance(raw.get("tip"), dict) else {}
    sponsor = dict(raw.get("sponsor")) if isinstance(raw.get("sponsor"), dict) else {}
    sections = {"tip": tip, "sponsor": sponsor}
    for env_name, (section, field) in _ENV_OVERRIDES.items():
        val = _env_value(env_name)
        if val is not None:
            sections[section][field] = val
    affiliates = raw.get("affiliates")
    env_aff = _env_value("SMASHPAY_AFFILIATES_JSON")
    if env_aff:
        try:
            parsed = json.loads(env_aff)
            if isinstance(parsed, list):
                affiliates = parsed
        except json.JSONDecodeError:
            pass
    overlaid = {"tip": tip, "sponsor": sponsor, "affiliates": affiliates if isinstance(affiliates, list) else []}
    for section in ("advertise", "social", "bank_offer", "pro", "advisor", "training", "site", "features"):
        if isinstance(raw.get(section), dict):
            overlaid[section] = raw[section]
    return overlaid


def _slug(raw: Any) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in str(raw or "").strip().lower())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:40]


def normalize_editable_config(raw: Dict[str, Any], strict: bool = False) -> Dict[str, Any]:
    """Full, editable shape (keeps disabled items and empty URLs so the admin can fill them).

    With strict=True a non-empty URL that is not http(s) raises ValueError instead of being
    silently cleared, so the admin form can tell the owner which link is wrong.
    """
    raw = raw if isinstance(raw, dict) else {}

    def url_of(value: Any, label: str) -> str:
        text = _text(value, 500)
        if not text:
            return ""
        safe = _safe_http_url(text)
        if not safe:
            if strict:
                raise ValueError(f"{label}: link phải bắt đầu bằng https:// hoặc http://")
            return ""
        return safe

    def image_of(value: Any, label: str) -> str:
        text = _text(value, 500)
        if not text:
            return ""  # the app then picks a built-in illustration from the product name
        safe = _safe_image_url(text)
        if not safe and strict and market_image(text):
            raise ValueError(f"{label}: ảnh trên sàn là của người bán, không dùng được. Để trống thì app tự chọn hình vẽ.")
        if not safe and strict:
            raise ValueError(f"{label}: link ảnh phải bắt đầu bằng https://")
        return safe

    tip_raw = raw.get("tip") if isinstance(raw.get("tip"), dict) else {}
    bank_id = "".join(ch for ch in _text(tip_raw.get("bank_id"), 20).upper() if ch.isalnum())
    account_no = "".join(ch for ch in _text(tip_raw.get("account_no"), 30) if ch.isalnum())
    tip = {
        "enabled": _as_bool(tip_raw.get("enabled"), True),
        "bank_id": bank_id,
        "account_no": account_no,
        "account_name": _text(tip_raw.get("account_name"), 80).upper(),
        "title": _text(tip_raw.get("title"), 80) or DEFAULT_TIP_TITLE,
        "subtitle": _text(tip_raw.get("subtitle"), 300) or DEFAULT_TIP_SUBTITLE,
        "amounts": _parse_amounts(tip_raw.get("amounts")),
        "note_prefix": _text(tip_raw.get("note_prefix"), 50) or DEFAULT_TIP_NOTE,
    }

    def date_of(value: Any, label: str) -> str:
        text = _text(value, 10)
        if not text:
            return ""
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            if strict:
                raise ValueError(f"{label}: ngày không hợp lệ (định dạng YYYY-MM-DD)") from None
            return ""

    sponsor_raw = raw.get("sponsor") if isinstance(raw.get("sponsor"), dict) else {}
    sponsor = {
        "enabled": _as_bool(sponsor_raw.get("enabled"), True),
        "badge": _text(sponsor_raw.get("badge"), 24) or "Tài trợ",
        "title": _text(sponsor_raw.get("title"), 80),
        "description": _text(sponsor_raw.get("description"), 200),
        "cta_text": _text(sponsor_raw.get("cta_text"), 30) or "Xem ưu đãi",
        "url": url_of(sponsor_raw.get("url"), "Banner tài trợ"),
        "promo_code": _text(sponsor_raw.get("promo_code"), 30),
        # Last day (inclusive, Vietnam time) of the paid period; empty = no end date.
        "active_until": date_of(sponsor_raw.get("active_until"), "Banner tài trợ - hạn hiển thị"),
    }

    ad_raw = raw.get("advertise") if isinstance(raw.get("advertise"), dict) else {}
    pkg_source = ad_raw.get("packages") if "packages" in ad_raw else DEFAULT_AD_PACKAGES
    packages: List[Dict[str, Any]] = []
    seen_pkg = set()
    for idx, pkg in enumerate(pkg_source if isinstance(pkg_source, list) else []):
        if not isinstance(pkg, dict):
            continue
        name = _text(pkg.get("name"), 40)
        try:
            price = int(pkg.get("price") or 0)
            days = int(pkg.get("days") or 0)
        except (TypeError, ValueError):
            price, days = 0, 0
        if not name and price <= 0:
            continue  # blank row from the form
        if not name or not 0 < price <= 100_000_000:
            if strict:
                raise ValueError(f"Gói quảng cáo “{name or idx + 1}”: cần có tên và giá lớn hơn 0")
            continue
        base_pkg_id = _slug(pkg.get("id")) or f"goi-{idx + 1}"
        pkg_id = base_pkg_id
        suffix = 2
        while pkg_id in seen_pkg:
            pkg_id = f"{base_pkg_id[:36]}-{suffix}"
            suffix += 1
        seen_pkg.add(pkg_id)
        packages.append(
            {
                "id": pkg_id,
                "name": name,
                "price": price,
                "days": min(max(days, 1), 366),
                "description": _text(pkg.get("description"), 100),
            }
        )
        if len(packages) >= MAX_AD_PACKAGES:
            break
    advertise = {
        "enabled": _as_bool(ad_raw.get("enabled"), True),
        "title": _text(ad_raw.get("title"), 80) or DEFAULT_AD_TITLE,
        "description": _text(ad_raw.get("description"), 300) or DEFAULT_AD_DESCRIPTION,
        "contact_url": url_of(ad_raw.get("contact_url"), "Đặt quảng cáo - link liên hệ"),
        "contact_label": _text(ad_raw.get("contact_label"), 30) or "Nhắn Zalo",
        "note_prefix": ascii_note(_text(ad_raw.get("note_prefix"), 30), 30) or DEFAULT_AD_NOTE,
        "packages": packages,
    }

    pro_raw = raw.get("pro") if isinstance(raw.get("pro"), dict) else {}

    def price_of(key: str, default: int, label: str) -> int:
        value = pro_raw.get(key, default)
        try:
            price = int(value if value not in (None, "") else 0)
        except (TypeError, ValueError):
            price = -1
        if not 0 <= price <= 100_000_000:
            if strict:
                raise ValueError(f"Gói PRO - {label}: giá phải từ 0 (ẩn gói) tới 100.000.000đ")
            return default
        return price

    def count_of(key: str, default: int, cap: int, label: str) -> int:
        value = pro_raw.get(key, default)
        try:
            count = int(value if value not in (None, "") else 0)
        except (TypeError, ValueError):
            count = -1
        if not 0 <= count <= cap:
            if strict:
                raise ValueError(f"Gói PRO - {label}: từ 0 (không giới hạn) tới {cap}")
            return default
        return count

    def days_of(key: str, default: int, cap: int, label: str) -> int:
        value = pro_raw.get(key, default)
        try:
            days = int(value if value not in (None, "") else 0)
        except (TypeError, ValueError):
            days = -1
        if not 0 <= days <= cap:
            if strict:
                raise ValueError(f"Gói PRO - {label}: từ 0 (tắt) tới {cap} ngày")
            return default
        return days

    pro = {
        "enabled": _as_bool(pro_raw.get("enabled"), True),
        "title": _text(pro_raw.get("title"), 80) or DEFAULT_PRO_TITLE,
        "description": _text(pro_raw.get("description"), 300) or DEFAULT_PRO_DESCRIPTION,
        # 0 hides that option; the month/year lengths are fixed (PRO_PLAN_DAYS).
        "price_month": price_of("price_month", DEFAULT_PRO_PRICE_MONTH, "giá 1 tháng"),
        "price_year": price_of("price_year", DEFAULT_PRO_PRICE_YEAR, "giá 1 năm"),
        "note_prefix": ascii_note(_text(pro_raw.get("note_prefix"), 20), 20) or DEFAULT_PRO_NOTE,
        "trial_days": days_of("trial_days", DEFAULT_PRO_TRIAL_DAYS, MAX_PRO_TRIAL_DAYS, "số ngày dùng thử"),
        "referral_days": days_of("referral_days", DEFAULT_PRO_REFERRAL_DAYS, MAX_PRO_REFERRAL_DAYS, "số ngày tặng khi giới thiệu"),
        "referral_gift_sessions": count_of("referral_gift_sessions", 3, 20, "số buổi nhóm được mời cần chơi để 2 nhóm nhận quà"),
        # When on, only PRO groups can add to the group fund (everyone can still read it).
        "fund_pro_only": _as_bool(pro_raw.get("fund_pro_only"), False),
        # Cọc giữ chỗ on sign-up sheets: a PRO tool for organisers unless switched off.
        "deposit_pro_only": _as_bool(pro_raw.get("deposit_pro_only"), True),
        # Tự đánh dấu khi tiền về (SePay webhook): free unless switched on.
        "autopay_pro_only": _as_bool(pro_raw.get("autopay_pro_only"), False),
        # Giải mở có lệ phí: free registrations per tournament, then a one-off unlock.
        "tour_free_entries": count_of("tour_free_entries", DEFAULT_TOUR_FREE_ENTRIES, MAX_TOUR_FREE_ENTRIES, "số đăng ký miễn phí mỗi giải"),
        "tour_price": price_of("tour_price", DEFAULT_TOUR_PRICE, "giá mở khóa giải lớn"),
        # Đợt 5.8: discounts with a first and last day (the site owner sets the %), and the
        # owner-only PRO suggestions (25 evenings, 3 sheets in a row with a no-show).
        "promos": _normalize_promos(pro_raw.get("promos"), strict),
        "nudges": _as_bool(pro_raw.get("nudges"), True),
    }

    social_raw = raw.get("social") if isinstance(raw.get("social"), dict) else {}
    social_labels = {"tiktok_url": "Kênh TikTok", "facebook_url": "Trang Facebook", "youtube_url": "Kênh YouTube"}
    social = {field: url_of(social_raw.get(field), social_labels[field]) for field in SOCIAL_FIELDS}

    affiliates: List[Dict[str, Any]] = []
    seen_ids = set()
    aff_raw = raw.get("affiliates") if isinstance(raw.get("affiliates"), list) else []
    for idx, item in enumerate(aff_raw):
        if not isinstance(item, dict):
            continue
        title = _text(item.get("title"), 80)
        url_text = _text(item.get("url"), 500)
        if not title and not url_text:
            continue  # blank row from the form
        base_id = _slug(item.get("id")) or f"item-{idx + 1}"
        item_id = base_id
        suffix = 2
        while item_id in seen_ids:
            item_id = f"{base_id[:36]}-{suffix}"
            suffix += 1
        seen_ids.add(item_id)
        affiliates.append(
            {
                "id": item_id,
                "enabled": _as_bool(item.get("enabled"), True),
                "category_tag": _text(item.get("category_tag"), 40) or "Đề xuất",
                "title": title,
                "subtitle": _text(item.get("subtitle"), 120),
                "badge": _text(item.get("badge"), 24),
                "price_hint": _text(item.get("price_hint"), 30),
                "cta_text": _text(item.get("cta_text"), 30) or "Xem ngay",
                "url": url_of(url_text, f"Sản phẩm “{title or item_id}”"),
                "image_url": image_of(item.get("image_url"), f"Sản phẩm “{title or item_id}” - hình"),
            }
        )
        if len(affiliates) >= MAX_AFFILIATES:
            break

    return {
        "tip": tip,
        "sponsor": sponsor,
        "affiliates": affiliates,
        "advertise": advertise,
        "social": social,
        "bank_offer": _normalize_bank_offer(raw.get("bank_offer"), url_of),
        "pro": pro,
        "advisor": _normalize_advisor(raw.get("advisor"), strict),
        "training": _normalize_training(raw.get("training"), url_of),
        "site": _normalize_site(raw.get("site"), strict),
        "features": _normalize_features(raw.get("features"), strict),
        "partners": _normalize_partners(raw.get("partners"), url_of, strict),
    }


MAX_PRO_PROMOS = 6
MAX_PROMO_DAYS = 92
MAX_PARTNERS = 6


def _iso_day(raw: Any) -> str:
    try:
        return date.fromisoformat(str(raw or "").strip()[:10]).isoformat()
    except ValueError:
        return ""


def _normalize_promos(raw: Any, strict: bool = False) -> List[Dict[str, Any]]:
    """PRO discounts for an occasion (Tết, back to school…): title, % off, first and last day."""
    out: List[Dict[str, Any]] = []
    for item in (raw if isinstance(raw, list) else [])[:MAX_PRO_PROMOS]:
        if not isinstance(item, dict):
            continue
        title = _text(item.get("title"), 60)
        start, end = _iso_day(item.get("starts_on")), _iso_day(item.get("ends_on"))
        try:
            percent = int(item.get("percent") or 0)
        except (TypeError, ValueError):
            percent = 0
        if not (title or percent or start or end):
            continue  # blank row from the form
        problem = ""
        if not 5 <= percent <= 90:
            problem = "mức giảm từ 5% tới 90%"
        elif not start or not end:
            problem = "cần ngày bắt đầu và ngày kết thúc"
        elif end < start:
            problem = "ngày kết thúc phải từ ngày bắt đầu trở đi"
        elif (date.fromisoformat(end) - date.fromisoformat(start)).days > MAX_PROMO_DAYS:
            problem = "mỗi đợt dài tối đa 3 tháng"
        if problem:
            if strict:
                raise ValueError(f'Ưu đãi PRO "{title or "?"}": {problem}')
            continue
        out.append({"title": title or "Ưu đãi PRO", "percent": percent, "starts_on": start, "ends_on": end})
    return out


def _normalize_partners(raw: Any, url_of, strict: bool = False) -> List[Dict[str, Any]]:
    """Partner offers shown to owners of free groups as a notice labelled "Đối tác"."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for idx, item in enumerate((raw if isinstance(raw, list) else [])[:MAX_PARTNERS]):
        if not isinstance(item, dict):
            continue
        name = _text(item.get("name"), 40)
        title = _text(item.get("title"), 80)
        url = url_of(item.get("url"), f"Ưu đãi đối tác {name or idx + 1}")
        if not (name or title or url):
            continue
        start, end = _iso_day(item.get("starts_on")), _iso_day(item.get("ends_on"))
        if strict and not (name and title and url):
            raise ValueError(f"Ưu đãi đối tác {idx + 1}: cần tên đối tác, nội dung ưu đãi và link https://")
        if strict and start and end and end < start:
            raise ValueError(f"Ưu đãi đối tác {name}: ngày kết thúc phải từ ngày bắt đầu trở đi")
        base = _slug(item.get("id")) or f"doi-tac-{idx + 1}"
        pid, n = base, 2
        while pid in seen:
            pid, n = f"{base[:36]}-{n}", n + 1
        seen.add(pid)
        out.append(
            {
                "id": pid,
                "enabled": _as_bool(item.get("enabled"), True),
                "name": name,
                "title": title,
                "body": _text(item.get("body"), 160),
                "url": url,
                "code": _text(item.get("code"), 30),
                "starts_on": start,
                "ends_on": end,
            }
        )
    return out


def active_promo(pro: Dict[str, Any], today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    day = (today or today_vn()).isoformat()
    for promo in pro.get("promos") or []:
        if promo["starts_on"] <= day <= promo["ends_on"]:
            return promo
    return None


def live_partner_offers(today: Optional[date] = None) -> List[Dict[str, Any]]:
    cfg, _, _ = _effective_editable()
    day = (today or today_vn()).isoformat()
    return [
        p
        for p in cfg.get("partners") or []
        if p["enabled"] and p["name"] and p["title"] and p["url"]
        and (not p["starts_on"] or p["starts_on"] <= day)
        and (not p["ends_on"] or day <= p["ends_on"])
    ]


# Features that are built but stay off until the owner has checked them (handoff doc,
# "Rủi ro cần xử lý trước khi bật"). Each switch defaults to off.
FEATURE_SWITCHES = (
    "bank_deeplink",  # "Mở app ngân hàng": link format only known from a third-party library
    "prize_draw",  # draws that hand out prizes of value (shuttles, partner coupons)
    "shuttle_redeem_orders",  # sending a real shuttle order to a shop for the group's points
    "open_discovery",  # Tìm kèo open to people outside the group
    "host_login",  # Đợt 7: a host who logged in once must be logged in for owner actions
    "autopay",  # Đợt 8.10: new SePay connections (groups already connected keep working)
    "tiktok_shop",  # 19/12/2026: "Xem trên TikTok Shop" buttons (api/tiktok_links.py); off until ACCESSTRADE approves the campaign
    "group_buy",  # đợt 2: Mua chung cầu theo thùng (api/routes_group_buy.py); off until a lawyer says gathering orders is fine
    # Soát tiền 20/12/2026 (D17): open tournaments that take entry fees through the app — strangers
    # pay an organiser they do not know, which may make SmashPay an intermediary platform (Luật
    # TMĐT 122/2025). Off until a lawyer answers; free tournaments and tours already taking fees go on.
    "open_tour_fees",
    # Rà phần chưa deploy 20/12/2026: things that have never run for real stay off until the
    # owner has watched them once. Off = no daily job, no admin "run now", nothing shown.
    "advisor_feed",  # Tư vấn tự cập nhật: reads shop / brand pages every day and asks Gemini
    "advisor_images",  # brand photos copied from the brands' sites (their copyright)
    "market_report",  # Báo cáo thị trường ẩn danh: the report the owner may sell to brands
    "passport",  # Hộ chiếu trình độ: a player's level travels to other groups
    "challenge",  # Thử thách tháng: a prize promotion with a sponsor (papers checked every time)
    "referral_gift",  # Mời nhóm khác, cả hai được PRO: four fresh browsers can still earn it
    "shuttle_points",  # Tích cầu: the points card (redeeming has its own switch)
    "khai_xuan_pro",  # the free PRO month of the Khai xuân season
    # Đợt 3 (20/12/2026): partner courts post empty court-hours, groups ask to hold one. Players
    # booking a seller's service through SmashPay likely makes it an e-commerce intermediary
    # (Luật 122/2025): off until SmashPay is a company registered with Bộ Công Thương.
    "court_partners",
    # Đợt 3: pickleball as a second sport (PB1–PB5) — no new law, off only until tried for real.
    "multi_sport",
    # Đợt 3: shops near the courts, stock read from KiotViet, "Giữ hàng" (SH1–SH4) — same
    # intermediary-platform question as courts, plus KiotViet's API terms.
    "shop_partners",
    # Đợt 3: login pages for a distributor (Mua chung cầu) and a sponsor (Thử thách tháng) (NP1, TT1).
    "partner_pages",
    # Đợt 3: company plan — a company pays for its employees' club (DN1–DN5); off until
    # SmashPay can issue invoices (household business or company).
    "company_plan",
    # 22/12/2026: Hỏi Bông, the support chat (api/routes_support.py). Off until the owner is ready
    # to answer: the chat promises a person replies within support.REPLY_DAYS.
    "support_chat",
    # 22/12/2026: Bông dạo chơi, the mascot playing on the Buổi chơi home (static/bong.js). Off until
    # the owner has seen him on a real phone (battery, small screens).
    "bong_pet",
    # 22/12/2026: score by voice on phones whose browser cannot listen (the app installed on an
    # iPhone): the recording goes through our server to a Google address SmashPay has no agreement
    # with, and it leaves Vietnam. Off until that is settled; Chrome and Safari listen by themselves.
    "voice_server",
)
DEFAULT_DEEPLINK_TEMPLATE = "https://dl.vietqr.io/pay?app={app}&ba={account}@{bank}&am={amount}&tn={note}"
# Bank apps the "Mở app ngân hàng" picker offers, most used first. Taken from VietQR's own
# public lists (api.vietqr.io/v2/android-app-deeplinks and /ios-app-deeplinks, read
# 16/12/2026; apps on both phones only). `autofill`: the app opens on a transfer with the
# account, amount and note filled in (VietQR's flag); the others only open, so the page copies
# the transfer details first for the person to paste. Logos: cdn.vietqr.io/bank-app-icon/<id>.
# MoMo and ZaloPay are not in VietQR's lists, so they are not offered.
# How autofill works (VietQR docs, re-checked 16/12/2026): dl.vietqr.io records the transfer and
# sends the phone to the bare app scheme; an autofill app then claims the transfer from VietQR's
# server by the phone's IP (5 claims / minute / IP). So the redirect carries no data on purpose.
# MB opens empty when the note is long (>~25 chars), so app.js sends a short ASCII note
# (bankDeeplinkUrl / deeplinkNote). Safari with iCloud Private Relay changes the IP: no autofill.
DEEPLINK_APPS = (
    {"id": "mb", "name": "MB Bank", "short": "MB", "autofill": True},
    {"id": "vcb", "name": "VCB Digibank", "short": "VCB", "autofill": False},
    {"id": "vba", "name": "Agribank Plus", "short": "Agribank", "autofill": False},
    {"id": "icb", "name": "VietinBank iPay", "short": "VietinBank", "autofill": True},
    {"id": "bidv", "name": "BIDV SmartBanking", "short": "BIDV", "autofill": True},
    {"id": "tcb", "name": "Techcombank Mobile", "short": "Techcom", "autofill": False},
    {"id": "vpb", "name": "VPBank NEO", "short": "VPBank", "autofill": False},
    {"id": "cake", "name": "Cake", "short": "Cake", "autofill": False},
    {"id": "ocb", "name": "OCB OMNI", "short": "OCB", "autofill": True},
    {"id": "tpb", "name": "TPBank Mobile", "short": "TPBank", "autofill": False},
    {"id": "acb", "name": "ACB ONE", "short": "ACB", "autofill": True},
    {"id": "lpb", "name": "LPBank", "short": "LPBank", "autofill": False},
    {"id": "timo", "name": "Timo", "short": "Timo", "autofill": False},
    {"id": "vib-2", "name": "MyVIB", "short": "VIB", "autofill": False},
    {"id": "hdb", "name": "HDBank", "short": "HDBank", "autofill": False},
    {"id": "shb", "name": "SHB SAHA", "short": "SHB", "autofill": False},
    {"id": "seab", "name": "SeAMobile", "short": "SeABank", "autofill": False},
    {"id": "shbvn", "name": "Shinhan SOL", "short": "Shinhan", "autofill": False},
    {"id": "scb", "name": "SCB Mobile Banking", "short": "SCB", "autofill": False},
    {"id": "abb", "name": "ABBank", "short": "ABBank", "autofill": False},
    {"id": "eib", "name": "Eximbank EDigi", "short": "Eximbank", "autofill": False},
    {"id": "coopbank", "name": "Co-opBank Mobile", "short": "Co-opBank", "autofill": False},
    {"id": "pvcb", "name": "PVConnect", "short": "PVcomBank", "autofill": False},
    {"id": "wvn", "name": "Woori WON", "short": "Woori", "autofill": False},
    {"id": "klb", "name": "KienlongBank Plus", "short": "Kienlong", "autofill": False},
    {"id": "bvb", "name": "BAOVIET Smart", "short": "BaoViet", "autofill": False},
    {"id": "vab", "name": "Vietbank Digital", "short": "Vietbank", "autofill": False},
    {"id": "ncb", "name": "NCB iziMobile", "short": "NCB", "autofill": False},
    {"id": "acb-biz", "name": "ACB ONE Biz", "short": "ACB Biz", "autofill": False},
    {"id": "mbv", "name": "MBV Bank", "short": "MBV", "autofill": False},
    {"id": "pbvn", "name": "PB engage VN", "short": "Public Bank", "autofill": False},
    {"id": "sgicb", "name": "SAIGONBANK Smart", "short": "Saigonbank", "autofill": False},
    {"id": "cimb", "name": "Octo by CIMB", "short": "CIMB", "autofill": False},
)


def _normalize_features(raw: Any, strict: bool = False) -> Dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    out: Dict[str, Any] = {key: _as_bool(raw.get(key), False) for key in FEATURE_SWITCHES}
    template = _text(raw.get("deeplink_template"), 300) or DEFAULT_DEEPLINK_TEMPLATE
    if not (template.startswith("https://") and _safe_http_url(template.replace("{", "").replace("}", ""))):
        if strict:
            raise ValueError("Mẫu link mở app ngân hàng phải bắt đầu bằng https://")
        template = DEFAULT_DEEPLINK_TEMPLATE
    out["deeplink_template"] = template
    return out


def _normalize_training(raw: Any, url_of) -> Dict[str, Any]:
    """Góc tập luyện: videos the owner picked for each drill (training.DRILL_IDS).
    Empty = the app links a TikTok / YouTube search for that technique instead."""
    from training import DRILL_IDS

    raw = raw if isinstance(raw, dict) else {}
    videos_raw = raw.get("videos") if isinstance(raw.get("videos"), dict) else {}
    videos: Dict[str, Dict[str, str]] = {}
    for drill_id in DRILL_IDS:
        item = videos_raw.get(drill_id)
        if not isinstance(item, dict):
            continue
        picked = {
            "tiktok": url_of(item.get("tiktok"), f"Bài tập {drill_id} - link TikTok"),
            "youtube": url_of(item.get("youtube"), f"Bài tập {drill_id} - link YouTube"),
        }
        if picked["tiktok"] or picked["youtube"]:
            videos[drill_id] = picked
    return {"enabled": _as_bool(raw.get("enabled"), True), "videos": videos}


_GOOGLE_TOKEN = re.compile(r"^[A-Za-z0-9_\-]{20,100}$")
_META_CONTENT = re.compile(r"content\s*=\s*[\"']([^\"']+)[\"']", re.I)


def google_verification_token(raw: Any, strict: bool = False) -> str:
    """The token from Search Console's "HTML tag" method. The owner may paste the whole
    <meta name="google-site-verification" content="…"> tag or just its content."""
    text = _text(raw, 400)
    if not text:
        return ""
    if "<" in text and "google-site-verification" not in text.lower():
        token = ""
    else:
        match = _META_CONTENT.search(text)
        token = (match.group(1) if match else text).strip()
    if _GOOGLE_TOKEN.match(token):
        return token
    if strict:
        raise ValueError(
            "Mã xác minh Google không hợp lệ: dán nguyên thẻ <meta name=\"google-site-verification\" content=\"...\"> "
            "lấy từ Search Console (cách xác minh \"Thẻ HTML\"), hoặc chỉ phần trong content."
        )
    return ""


def _normalize_site(raw: Any, strict: bool = False) -> Dict[str, Any]:
    """Site-wide settings: the Google Search Console verification token (meta tag on /)."""
    raw = raw if isinstance(raw, dict) else {}
    return {"google_verification": google_verification_token(raw.get("google_verification"), strict)}


def _normalize_advisor(raw: Any, strict: bool = False) -> Dict[str, Any]:
    """Badminton advisor (/#tu-van): on/off and the owner's affiliate deep-link template.

    link_template wraps every shop link the advisor shows, e.g. an ACCESSTRADE deep link
    "https://go.isclix.com/deep_link/<id>?url={url}" ({url} = the URL-encoded Shopee link) or the
    v6 links its site makes now: ".../v6/<id>/<campaign>?url_enc={url_b64}" (the link in base64).
    """
    raw = raw if isinstance(raw, dict) else {}
    template = _text(raw.get("link_template"), 400)
    slots = template.count("{url}") + template.count("{url_b64}")
    if template and not (template.startswith("https://") and slots == 1 and _safe_http_url(re.sub(r"\{url(_b64)?\}", "x", template))):
        if strict:
            raise ValueError("Tư vấn - mẫu link affiliate phải bắt đầu bằng https:// và chứa {url} hoặc {url_b64}")
        template = ""
    return {"enabled": _as_bool(raw.get("enabled"), True), "link_template": template}


def _normalize_bank_offer(raw: Any, url_of) -> Dict[str, Any]:
    """Referral link for opening a bank account (banks/CPA networks pay per new account).

    Shown where members type a bank account for VietQR, so it only appears to people
    who actually need an account to receive money.
    """
    raw = raw if isinstance(raw, dict) else {}
    return {
        "enabled": _as_bool(raw.get("enabled"), True),
        "bank_name": _text(raw.get("bank_name"), 40),
        "title": _text(raw.get("title"), 80) or DEFAULT_BANK_OFFER_TITLE,
        "description": _text(raw.get("description"), 200) or DEFAULT_BANK_OFFER_DESCRIPTION,
        "bonus_text": _text(raw.get("bonus_text"), 60),
        # Referral code the new customer types into the bank app ("mã giới thiệu / tham chiếu").
        "ref_code": "".join(ch for ch in _text(raw.get("ref_code"), 30) if ch.isalnum()),
        "cta_text": _text(raw.get("cta_text"), 30) or "Mở tài khoản",
        "url": url_of(raw.get("url"), "Ưu đãi mở tài khoản - link"),
    }


def read_saved_config() -> Tuple[Optional[Dict[str, Any]], str]:
    """Return (config, updated_at) saved from /#admin-stats, or (None, '') when not saved yet."""
    try:
        with db_cursor() as cur:
            cur.execute("SELECT value, updated_at FROM app_settings WHERE key = ?", (SETTINGS_KEY,))
            row = cur.fetchone()
    except sqlite3.OperationalError:
        return None, ""
    if not row:
        return None, ""
    try:
        data = json.loads(row["value"])
    except (TypeError, json.JSONDecodeError):
        return None, ""
    return (data if isinstance(data, dict) else None), str(row["updated_at"] or "")


def save_monetization_config(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Validate (strict URLs) and persist the admin config; returns the stored editable shape."""
    cfg = normalize_editable_config(raw, strict=True)
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now', 'localtime'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (SETTINGS_KEY, json.dumps(cfg, ensure_ascii=False)),
        )
    return cfg


def reset_monetization_config() -> None:
    with db_cursor() as cur:
        cur.execute("DELETE FROM app_settings WHERE key = ?", (SETTINGS_KEY,))


def _effective_editable() -> Tuple[Dict[str, Any], str, str]:
    """Saved admin config wins; otherwise monetization.json with SMASHPAY_* env overrides."""
    load_dotenv()
    saved, updated_at = read_saved_config()
    defaults = _apply_env_overlay(_read_raw_file())
    if saved is not None:
        # A config saved before a section existed (e.g. bank_offer) takes that section from
        # monetization.json, so new features show up without the owner re-saving the form.
        merged = {**{key: val for key, val in defaults.items() if key not in saved}, **saved}
        return normalize_editable_config(merged), "saved", updated_at
    return normalize_editable_config(defaults), "default", ""


def admin_monetization_view() -> Dict[str, Any]:
    cfg, source, updated_at = _effective_editable()
    return {"source": source, "updated_at": updated_at, "today": today_vn().isoformat(), "config": cfg}


def sponsor_is_live(sponsor: Dict[str, Any], today: Optional[date] = None) -> bool:
    if not (sponsor["enabled"] and sponsor["title"] and sponsor["url"]):
        return False
    until = sponsor.get("active_until") or ""
    return not until or (today or today_vn()).isoformat() <= until


def sponsor_state(sponsor: Dict[str, Any], today: Optional[date] = None) -> str:
    """Why the banner shows or not, for the admin page: running / off / empty / expired."""
    if sponsor_is_live(sponsor, today):
        return "running"
    if not sponsor.get("enabled"):
        return "off"
    if not (sponsor.get("title") and sponsor.get("url")):
        return "empty"
    return "expired"


def _public_from_editable(cfg: Dict[str, Any]) -> Dict[str, Any]:
    tip = cfg["tip"]
    tip_config = None
    if tip["enabled"] and tip["bank_id"] and tip["account_no"]:
        tip_config = {key: tip[key] for key in tip if key != "enabled"}

    sponsor = cfg["sponsor"]
    sponsor_config = None
    if sponsor_is_live(sponsor):
        sponsor_config = {key: sponsor[key] for key in sponsor if key not in ("enabled", "active_until")}

    # A TikTok Shop card waits for the same switch as the advisor's TikTok buttons.
    tiktok_on = bool((cfg.get("features") or {}).get("tiktok_shop"))
    affiliates = [
        {**{key: item[key] for key in item if key != "enabled"}, "platform": affiliate_platform(item["url"])}
        for item in cfg["affiliates"]
        if item["enabled"] and item["title"] and item["url"]
        and (tiktok_on or affiliate_platform(item["url"]) != "tiktok")
    ]

    ad = cfg["advertise"]
    advertise_config = None
    if ad["enabled"] and (ad["packages"] or ad["contact_url"]):
        advertise_config = {key: ad[key] for key in ad if key != "enabled"}
        # Ad slots are paid to the same account as coffee tips, even if the tip button is off.
        advertise_config["payment"] = (
            {key: tip[key] for key in ("bank_id", "account_no", "account_name")}
            if tip["bank_id"] and tip["account_no"]
            else None
        )

    social = {field: url for field, url in cfg["social"].items() if url} or None
    offer = cfg["bank_offer"]
    bank_offer = (
        {key: offer[key] for key in offer if key != "enabled"} if offer["enabled"] and offer["url"] else None
    )
    return {
        "tip": tip_config,
        "sponsor": sponsor_config,
        "affiliates": affiliates,
        "advertise": advertise_config,
        "social": social,
        "bank_offer": bank_offer,
        "pro": _public_pro(cfg["pro"], tip),
        # The template stays server-side: the advisor API returns ready-made links.
        "advisor": {"enabled": cfg["advisor"]["enabled"]},
        "features": _public_features(cfg["features"]),
    }


def _public_features(features: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {key: bool(features.get(key)) for key in FEATURE_SWITCHES}
    if out["bank_deeplink"]:
        out["deeplink_template"] = features["deeplink_template"]
        out["deeplink_apps"] = list(DEEPLINK_APPS)
    return out


def feature_on(name: str) -> bool:
    cfg, _, _ = _effective_editable()
    return bool(cfg.get("features", {}).get(name))


def advisor_settings() -> Dict[str, Any]:
    cfg, _, _ = _effective_editable()
    return cfg["advisor"]


def site_settings() -> Dict[str, Any]:
    cfg, _, _ = _effective_editable()
    return cfg["site"]


def training_settings() -> Dict[str, Any]:
    cfg, _, _ = _effective_editable()
    return {**cfg["training"], "social": cfg["social"]}


def pro_settings() -> Dict[str, Any]:
    """The PRO section as saved (enabled flag, prices, trial and referral days)."""
    cfg, _, _ = _effective_editable()
    return cfg["pro"]


def pro_plans(pro: Dict[str, Any], today: Optional[date] = None) -> List[Dict[str, Any]]:
    """The month/year options the owner can buy (a price of 0 hides that option). During a
    promo (Đợt 5.8) the price is the discounted one, rounded to 1.000đ, and full_price the
    usual one, so the request and its VietQR ask for what the card shows."""
    promo = active_promo(pro, today)
    plans = []
    for plan_id in ("month", "year"):
        price = int(pro.get(f"price_{plan_id}") or 0)
        if price > 0:
            plan = {"id": plan_id, "name": PRO_PLAN_NAMES[plan_id], "price": price, "days": PRO_PLAN_DAYS[plan_id]}
            if promo:
                sale = max(1000, int(round(price * (100 - promo["percent"]) / 100 / 1000)) * 1000)
                if sale < price:
                    plan.update(price=sale, full_price=price, promo=promo["title"])
            plans.append(plan)
    return plans


def _public_pro(pro: Dict[str, Any], tip: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    plans = pro_plans(pro)
    if not (pro["enabled"] and plans):
        return None
    return {
        "title": pro["title"],
        "description": pro["description"],
        "note_prefix": pro["note_prefix"],
        "plans": plans,
        "promo": (
            {key: promo[key] for key in ("title", "percent", "ends_on")} if (promo := active_promo(pro)) else None
        ),
        "trial_days": pro["trial_days"],
        "referral_days": pro["referral_days"],
        "referral_gift_sessions": pro["referral_gift_sessions"],
        "fund_pro_only": pro["fund_pro_only"],
        "deposit_pro_only": pro["deposit_pro_only"],
        "autopay_pro_only": pro["autopay_pro_only"],
        # Paid to the same account as coffee tips, even if the tip button is off.
        "payment": (
            {key: tip[key] for key in ("bank_id", "account_no", "account_name")}
            if tip["bank_id"] and tip["account_no"]
            else None
        ),
    }


def pro_is_active(plan: Any, pro_until: Any, today: Optional[date] = None) -> bool:
    """A group is PRO while plan == 'pro' and today (Vietnam) is on or before pro_until."""
    until = str(pro_until or "").strip()
    if str(plan or "") != "pro" or not until:
        return False
    return (today or today_vn()).isoformat() <= until


def group_pro_status(plan: Any, pro_until: Any) -> Dict[str, Any]:
    active = pro_is_active(plan, pro_until)
    return {"is_pro": active, "pro_until": str(pro_until or "") if active else ""}


def extend_pro_until(current_until: Any, days: int, today: Optional[date] = None) -> str:
    """New last paid day after adding `days`: from the current end if it is still running,
    otherwise counting today as day 1 (same rule as the sponsor banner's +N days)."""
    today = today or today_vn()
    start = today - timedelta(days=1)
    try:
        current = date.fromisoformat(str(current_until or "").strip())
    except ValueError:
        current = None
    if current and current >= today:
        start = current
    return (start + timedelta(days=int(days))).isoformat()


def load_monetization_config() -> Dict[str, Any]:
    """Return public monetization settings; unconfigured or disabled slots are omitted."""
    cfg, _, _ = _effective_editable()
    return _public_from_editable(cfg)


# 20/12/2026 (Luật 91/2025; NĐ 356/2025 Đ4 điểm l counts behaviour-tracking data as sensitive):
# usage events are plain counts — no group, no person, no device. Only these business records keep
# the group they belong to, because the site owner's group detail lists them (PRO given by hand, a
# trial, a referral reward).
GROUP_LINKED_EVENTS = frozenset({"pro_admin", "pro_trial", "pro_referral_reward"})


def record_monetization_event(
    cur,
    event_type: str,
    target_id: str = "",
    group_id: Optional[int] = None,
) -> None:
    cur.execute(
        """
        INSERT INTO monetization_events (event_type, target_id, group_id)
        VALUES (?, ?, ?)
        """,
        (event_type, (target_id or "").strip()[:80], group_id if event_type in GROUP_LINKED_EVENTS else None),
    )


def _ad_request_dict(row) -> Dict[str, Any]:
    out = {key: row[key] for key in row.keys()}
    until = str(out.get("sponsor_until") or "")
    # "Đang chạy": paid, and the banner switched on from this order has not ended yet.
    out["running"] = out.get("status") == "done" and bool(until) and until >= today_vn().isoformat()
    return out


def create_ad_request(
    cur,
    shop_name: str,
    contact: str,
    package_id: str,
    message: str,
    advertise: Dict[str, Any],
) -> Dict[str, Any]:
    """Store a court/shop's ad-slot request; the package name/price are snapshotted."""
    package = next((p for p in advertise.get("packages") or [] if p["id"] == package_id), None)
    cur.execute(
        """
        INSERT INTO ad_requests (shop_name, contact, package_id, package_label, price, message)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            shop_name.strip()[:80],
            contact.strip()[:80],
            package["id"] if package else "",
            f"{package['name']} ({package['days']} ngày)" if package else "",
            int(package["price"]) if package else 0,
            message.strip()[:300],
        ),
    )
    request_id = int(cur.lastrowid)
    note_prefix = advertise.get("note_prefix") or DEFAULT_AD_NOTE
    return {
        "id": request_id,
        "package": package,
        "transfer_note": ascii_note(f"{note_prefix} {request_id}", 50),
    }


def list_ad_requests(cur, limit: int = 100) -> Dict[str, Any]:
    cur.execute("SELECT * FROM ad_requests ORDER BY id DESC LIMIT ?", (int(limit),))
    items = [_ad_request_dict(row) for row in cur.fetchall()]
    cur.execute("SELECT status, COUNT(*) AS n FROM ad_requests GROUP BY status")
    counts = {status: 0 for status in AD_REQUEST_STATUSES}
    for row in cur.fetchall():
        counts[row["status"]] = int(row["n"] or 0)
    return {"items": items, "counts": counts}


def update_ad_request_status(
    cur, request_id: int, status: str, sponsor_until: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    if sponsor_until is None:
        cur.execute(
            "UPDATE ad_requests SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (status, int(request_id)),
        )
    else:
        cur.execute(
            "UPDATE ad_requests SET status = ?, sponsor_until = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (status, sponsor_until, int(request_id)),
        )
    if cur.rowcount == 0:
        return None
    cur.execute("SELECT * FROM ad_requests WHERE id = ?", (int(request_id),))
    row = cur.fetchone()
    return _ad_request_dict(row) if row else None


def _count_pro_groups(cur) -> int:
    cur.execute(
        "SELECT COUNT(*) FROM groups WHERE plan = 'pro' AND pro_until >= ?",
        (today_vn().isoformat(),),
    )
    row = cur.fetchone()
    return int(row[0] or 0) if row else 0


def collect_admin_stats(cur) -> Dict[str, Any]:
    """Aggregate usage and monetization click counts without exposing group identities."""
    def scalar(query: str) -> int:
        cur.execute(query)
        row = cur.fetchone()
        return int(row[0] or 0) if row else 0

    usage = {
        "groups_total": scalar("SELECT COUNT(*) FROM groups"),
        "groups_active_7d": scalar(
            """
            SELECT COUNT(DISTINCT group_id) FROM sessions
            WHERE group_id IS NOT NULL
              AND (
                created_at >= datetime('now', 'localtime', '-7 days')
                OR updated_at >= datetime('now', 'localtime', '-7 days')
              )
            """
        ),
        "groups_active_30d": scalar(
            """
            SELECT COUNT(DISTINCT group_id) FROM sessions
            WHERE group_id IS NOT NULL
              AND (
                created_at >= datetime('now', 'localtime', '-30 days')
                OR updated_at >= datetime('now', 'localtime', '-30 days')
              )
            """
        ),
        "devices_active": scalar("SELECT COUNT(*) FROM access_tokens WHERE status = 'active'"),
        "members_active": scalar("SELECT COUNT(*) FROM members WHERE is_active = 1"),
        "sessions_total": scalar("SELECT COUNT(*) FROM sessions"),
        "sessions_7d": scalar(
            "SELECT COUNT(*) FROM sessions WHERE created_at >= datetime('now', 'localtime', '-7 days')"
        ),
        "sessions_settled": scalar("SELECT COUNT(*) FROM sessions WHERE status = 'settled'"),
        "paid_settlements_count": scalar("SELECT COUNT(*) FROM settlements WHERE is_paid = 1"),
        "paid_settlements_amount": scalar(
            "SELECT COALESCE(SUM(amount), 0) FROM settlements WHERE is_paid = 1"
        ),
    }

    cur.execute(
        """
        SELECT
            event_type,
            COUNT(*) AS total,
            SUM(CASE WHEN created_at >= datetime('now', 'localtime', '-7 days') THEN 1 ELSE 0 END) AS last_7d
        FROM monetization_events
        GROUP BY event_type
        ORDER BY total DESC
        """
    )
    by_type = {
        row["event_type"]: {"total": int(row["total"] or 0), "last_7d": int(row["last_7d"] or 0)}
        for row in cur.fetchall()
    }

    cur.execute(
        """
        SELECT
            event_type,
            target_id,
            COUNT(*) AS total,
            SUM(CASE WHEN created_at >= datetime('now', 'localtime', '-7 days') THEN 1 ELSE 0 END) AS last_7d
        FROM monetization_events
        WHERE target_id != ''
        GROUP BY event_type, target_id
        ORDER BY total DESC, event_type ASC
        LIMIT 30
        """
    )
    top_targets = [
        {
            "event_type": row["event_type"],
            "target_id": row["target_id"],
            "total": int(row["total"] or 0),
            "last_7d": int(row["last_7d"] or 0),
        }
        for row in cur.fetchall()
    ]

    editable, source, updated_at = _effective_editable()
    cfg = _public_from_editable(editable)
    # Every card the owner set up, TikTok ones included while their switch is still off.
    platforms: Dict[str, int] = {}
    for item in editable["affiliates"]:
        if item["enabled"] and item["title"] and item["url"]:
            name = affiliate_platform(item["url"])
            platforms[name] = platforms.get(name, 0) + 1
    return {
        "usage": usage,
        "monetization": {
            "by_type": by_type,
            "top_targets": top_targets,
            "ad_requests_new": scalar("SELECT COUNT(*) FROM ad_requests WHERE status = 'new'"),
            "ad_requests_total": scalar("SELECT COUNT(*) FROM ad_requests"),
            "pro_requests_new": scalar("SELECT COUNT(*) FROM pro_requests WHERE status = 'new'"),
            "pro_groups_active": _count_pro_groups(cur),
        },
        "referrals": collect_referral_stats(cur),
        "config_status": {
            "tip_active": cfg["tip"] is not None,
            "sponsor_active": cfg["sponsor"] is not None,
            "sponsor_until": editable["sponsor"]["active_until"],
            "sponsor_state": sponsor_state(editable["sponsor"]),
            "advertise_active": cfg["advertise"] is not None,
            "bank_offer_active": cfg["bank_offer"] is not None,
            "pro_active": cfg["pro"] is not None,
            "social_count": len(cfg["social"] or {}),
            "affiliates_count": len(cfg["affiliates"]),
            "affiliate_platforms": platforms,
            "source": source,
            "updated_at": updated_at,
        },
    }
