"""Monetization config loader, click/usage tracker, and admin stats aggregation."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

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
        if val > 0 and val not in parsed:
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


def _env_str(name: str, fallback: Any = "") -> str:
    val = os.environ.get(name)
    if val is not None and val.strip():
        return val.strip()
    return str(fallback or "").strip()


def load_monetization_config() -> Dict[str, Any]:
    """Return public monetization settings; unconfigured slots are omitted."""
    load_dotenv()
    raw = _read_raw_file()

    tip_raw = raw.get("tip") if isinstance(raw.get("tip"), dict) else {}
    bank_id = _env_str("SMASHPAY_TIP_BANK_ID", tip_raw.get("bank_id")).upper()
    account_no = _env_str("SMASHPAY_TIP_ACCOUNT_NO", tip_raw.get("account_no"))
    account_name = _env_str("SMASHPAY_TIP_ACCOUNT_NAME", tip_raw.get("account_name")).upper()
    amounts_raw = os.environ.get("SMASHPAY_TIP_AMOUNTS") or tip_raw.get("amounts")
    tip_enabled = bool(tip_raw.get("enabled", True)) and bool(bank_id and account_no)
    tip_config = (
        {
            "bank_id": bank_id,
            "account_no": account_no,
            "account_name": account_name,
            "title": _env_str("SMASHPAY_TIP_TITLE", tip_raw.get("title") or "Mời tác giả ly cà phê"),
            "subtitle": _env_str(
                "SMASHPAY_TIP_SUBTITLE",
                tip_raw.get("subtitle")
                or "SmashPay miễn phí cho mọi nhóm cầu lông. Mời mình ly cà phê để duy trì server nhé!",
            ),
            "amounts": _parse_amounts(amounts_raw),
            "note_prefix": _env_str("SMASHPAY_TIP_NOTE_PREFIX", tip_raw.get("note_prefix") or "Ung ho SmashPay"),
        }
        if tip_enabled
        else None
    )

    sponsor_raw = raw.get("sponsor") if isinstance(raw.get("sponsor"), dict) else {}
    sponsor_title = _env_str("SMASHPAY_SPONSOR_TITLE", sponsor_raw.get("title"))
    sponsor_url = _safe_http_url(_env_str("SMASHPAY_SPONSOR_URL", sponsor_raw.get("url")))
    sponsor_enabled = bool(sponsor_raw.get("enabled", True)) and bool(sponsor_title and sponsor_url)
    sponsor_config = (
        {
            "badge": _env_str("SMASHPAY_SPONSOR_BADGE", sponsor_raw.get("badge") or "Tài trợ"),
            "title": sponsor_title,
            "description": _env_str("SMASHPAY_SPONSOR_DESC", sponsor_raw.get("description")),
            "cta_text": _env_str("SMASHPAY_SPONSOR_CTA", sponsor_raw.get("cta_text") or "Xem ưu đãi"),
            "url": sponsor_url,
            "promo_code": _env_str("SMASHPAY_SPONSOR_CODE", sponsor_raw.get("promo_code")),
        }
        if sponsor_enabled
        else None
    )

    aff_raw = raw.get("affiliates")
    env_aff = os.environ.get("SMASHPAY_AFFILIATES_JSON", "").strip()
    if env_aff:
        try:
            parsed_aff = json.loads(env_aff)
            if isinstance(parsed_aff, list):
                aff_raw = parsed_aff
        except json.JSONDecodeError:
            pass

    affiliates: List[Dict[str, str]] = []
    if isinstance(aff_raw, list):
        for idx, item in enumerate(aff_raw):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = _safe_http_url(item.get("url"))
            if not title or not url:
                continue
            affiliates.append(
                {
                    "id": str(item.get("id") or f"item-{idx + 1}").strip()[:40],
                    "category_tag": str(item.get("category_tag") or "Đề xuất").strip()[:40],
                    "title": title[:80],
                    "subtitle": str(item.get("subtitle") or "").strip()[:120],
                    "badge": str(item.get("badge") or "").strip()[:24],
                    "price_hint": str(item.get("price_hint") or "").strip()[:30],
                    "cta_text": str(item.get("cta_text") or "Xem ngay").strip()[:30],
                    "url": url,
                }
            )

    return {
        "tip": tip_config,
        "sponsor": sponsor_config,
        "affiliates": affiliates,
    }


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

    cfg = load_monetization_config()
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
        },
    }
