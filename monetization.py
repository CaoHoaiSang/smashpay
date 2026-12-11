"""Monetization config loader, click/usage tracker, and admin stats aggregation."""

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from database import db_cursor

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "monetization.json"
ALLOWED_EVENT_TYPES = frozenset(
    {
        "tip_open",
        "tip_amount",
        "tip_copy_stk",
        "affiliate_click",
        "sponsor_click",
        "scoreboard_start",
    }
)
DEFAULT_TIP_AMOUNTS = [15000, 30000, 50000]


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
    return {"tip": tip, "sponsor": sponsor, "affiliates": affiliates if isinstance(affiliates, list) else []}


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

    sponsor_raw = raw.get("sponsor") if isinstance(raw.get("sponsor"), dict) else {}
    sponsor = {
        "enabled": _as_bool(sponsor_raw.get("enabled"), True),
        "badge": _text(sponsor_raw.get("badge"), 24) or "Tài trợ",
        "title": _text(sponsor_raw.get("title"), 80),
        "description": _text(sponsor_raw.get("description"), 200),
        "cta_text": _text(sponsor_raw.get("cta_text"), 30) or "Xem ưu đãi",
        "url": url_of(sponsor_raw.get("url"), "Banner tài trợ"),
        "promo_code": _text(sponsor_raw.get("promo_code"), 30),
    }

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
            }
        )
        if len(affiliates) >= MAX_AFFILIATES:
            break

    return {"tip": tip, "sponsor": sponsor, "affiliates": affiliates}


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
    if saved is not None:
        return normalize_editable_config(saved), "saved", updated_at
    return normalize_editable_config(_apply_env_overlay(_read_raw_file())), "default", ""


def admin_monetization_view() -> Dict[str, Any]:
    cfg, source, updated_at = _effective_editable()
    return {"source": source, "updated_at": updated_at, "config": cfg}


def _public_from_editable(cfg: Dict[str, Any]) -> Dict[str, Any]:
    tip = cfg["tip"]
    tip_config = None
    if tip["enabled"] and tip["bank_id"] and tip["account_no"]:
        tip_config = {key: tip[key] for key in tip if key != "enabled"}

    sponsor = cfg["sponsor"]
    sponsor_config = None
    if sponsor["enabled"] and sponsor["title"] and sponsor["url"]:
        sponsor_config = {key: sponsor[key] for key in sponsor if key != "enabled"}

    affiliates = [
        {key: item[key] for key in item if key != "enabled"}
        for item in cfg["affiliates"]
        if item["enabled"] and item["title"] and item["url"]
    ]
    return {"tip": tip_config, "sponsor": sponsor_config, "affiliates": affiliates}


def load_monetization_config() -> Dict[str, Any]:
    """Return public monetization settings; unconfigured or disabled slots are omitted."""
    cfg, _, _ = _effective_editable()
    return _public_from_editable(cfg)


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
        (event_type, (target_id or "").strip()[:80], group_id),
    )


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
    return {
        "usage": usage,
        "monetization": {
            "by_type": by_type,
            "top_targets": top_targets,
        },
        "config_status": {
            "tip_active": cfg["tip"] is not None,
            "sponsor_active": cfg["sponsor"] is not None,
            "affiliates_count": len(cfg["affiliates"]),
            "source": source,
            "updated_at": updated_at,
        },
    }
