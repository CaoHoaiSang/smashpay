"""TikTok Shop links in Tư vấn (19/12/2026, owner: "người chơi muốn mua trên sàn nào thì mua").

Next to "Xem giá trên Shopee" a product can have a second button, "Xem trên TikTok Shop". The
two shops link differently:
- Shopee: one search link per product, built by the app (advisor.shop_search_url), never expires.
- TikTok Shop (ACCESSTRADE campaign "TIKTOK SHOP CPS"): only a link to one product, made by
  hand in ACCESSTRADE → Công cụ → Product Feeds → "Tạo link tuỳ chỉnh". Links made from the
  campaign's own "Product Link" tab are not credited, and every link **stops working 100 days
  after it was made**.

So the site owner pastes one link per product in /quan-tri (Cài đặt → Tư vấn → Link TikTok
Shop). A link is shown for LINK_DAYS - MARGIN_DAYS days after the day it was made, and the
admin page warns WARN_DAYS before. Nothing here reads TikTok or ACCESSTRADE: the owner picks
the product (TikTok Shop's rules ban scraping and unapproved API use).

The whole thing sits behind the switch `features.tiktok_shop` (off): the campaign has to be
approved and the placement declared to ACCESSTRADE first (AGENTS.md 4.6). While it is off the
links can still be pasted; no player sees them.

Product keys: catalog products use advisor_feed.product_key(brand, model) (same key as the
photos), Đồ tập items use "gear:<id>". Not tied to any group: never in a group backup.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import advisor_feed as feed
import practice_gear
from monetization import VN_TZ, feature_on

LINK_DAYS = 100  # ACCESSTRADE: a TikTok Shop link stops working 100 days after it was made
MARGIN_DAYS = 3  # hide it a little early rather than send someone to a dead link
WARN_DAYS = 10  # admin page: "sắp hết hạn"
SWITCH = "tiktok_shop"
KIND_LABEL = {"rackets": "Vợt", "strings": "Cước", "shoes": "Giày", "shuttles": "Cầu", "gear": "Đồ tập"}
# Hosts of a link that pays a commission: ACCESSTRADE's tracking / short links. A plain TikTok
# link pasted by mistake still works as a link but pays nothing, so the admin page says so.
TRACKING_HOSTS = ("accesstrade.vn", "isclix.com", "shorten.asia", "accesstrade.me")


class LinkError(ValueError):
    pass


# Columns added after the first version (19/12/2026, links that renew themselves —
# api/tiktok_feed.py): where the link came from, the product page it was made from.
EXTRA_COLUMNS = {
    "source": "TEXT NOT NULL DEFAULT 'manual'",  # manual (pasted) / auto (the app) / approved (queue)
    "product_url": "TEXT NOT NULL DEFAULT ''",
    "product_id": "TEXT NOT NULL DEFAULT ''",
    "title": "TEXT NOT NULL DEFAULT ''",
    "shop": "TEXT NOT NULL DEFAULT ''",
    "checked_at": "TEXT",
    "misses": "INTEGER NOT NULL DEFAULT 0",
}


def ensure_table(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS advisor_tiktok_links (
            pkey TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            made_on TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cur.execute("PRAGMA table_info(advisor_tiktok_links)")
    have = {r["name"] for r in cur.fetchall()}
    for name, spec in EXTRA_COLUMNS.items():
        if name not in have:
            cur.execute(f"ALTER TABLE advisor_tiktok_links ADD COLUMN {name} {spec}")


def today_vn() -> date:
    return datetime.now(VN_TZ).date()


def gear_key(item_id: str) -> str:
    return "gear:" + str(item_id or "")


def catalog_key(item: Dict[str, Any]) -> str:
    return feed.product_key(item.get("brand"), item.get("model"))


def age_days(made_on: str, today: Optional[date] = None) -> int:
    try:
        made = date.fromisoformat(str(made_on)[:10])
    except (TypeError, ValueError):
        return 10_000
    return ((today or today_vn()) - made).days


def click_id(kind: str, item: Dict[str, Any]) -> str:
    """The target id the app logs for a Shopee click on this product (advisor_click)."""
    return ("gear_" + str(item.get("id") or ""))[:40] if kind == "gear" else str(item.get("id") or "")


def days_left(made_on: str, today: Optional[date] = None) -> int:
    """Days the link is still shown (0 or less: hidden)."""
    try:
        made = date.fromisoformat(made_on)
    except (TypeError, ValueError):
        return 0
    return (made + timedelta(days=LINK_DAYS - MARGIN_DAYS) - (today or today_vn())).days


def state_of(made_on: str, today: Optional[date] = None) -> str:
    left = days_left(made_on, today)
    if left <= 0:
        return "expired"
    return "soon" if left <= WARN_DAYS else "ok"


def clean_url(raw: Any) -> str:
    url = str(raw or "").strip()
    if not url:
        return ""
    if len(url) > 600:
        raise LinkError("Link quá dài.")
    try:
        parts = urlsplit(url)
    except ValueError as exc:
        raise LinkError("Link không hợp lệ.") from exc
    if parts.scheme != "https" or not parts.hostname:
        raise LinkError("Link phải bắt đầu bằng https://")
    # Rà 20/12/2026 (E15): players only ever open an ACCESSTRADE link or a TikTok page — never
    # a site pasted by mistake (or by someone holding the admin key).
    host = parts.hostname.lower()
    allowed = TRACKING_HOSTS + ("tiktok.com",)
    if not any(host == h or host.endswith("." + h) for h in allowed):
        raise LinkError("Chỉ nhận link của ACCESSTRADE (hoặc trang sản phẩm TikTok để app tự tạo link).")
    return url


def is_product_page(url: str) -> bool:
    """A TikTok product page or share link (not an affiliate link): with an ACCESSTRADE key the
    app turns it into an affiliate link itself and renews it (api/tiktok_feed.py)."""
    host = (urlsplit(url).hostname or "").lower()
    return host == "tiktok.com" or host.endswith(".tiktok.com")


def link_note(url: str) -> str:
    """What the admin page says under a link that will not pay."""
    host = (urlsplit(url).hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in TRACKING_HOSTS):
        return ""
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return "Link TikTok thường không có hoa hồng — tạo link ở ACCESSTRADE → Công cụ → Product Feeds → Tạo link tuỳ chỉnh."
    return "Không phải link của ACCESSTRADE — kiểm tra lại trước khi bật."


def clean_made_on(raw: Any, today: Optional[date] = None) -> str:
    today = today or today_vn()
    if not raw:
        return today.isoformat()
    try:
        made = date.fromisoformat(str(raw))
    except ValueError as exc:
        raise LinkError("Ngày tạo link không hợp lệ.") from exc
    if made > today:
        raise LinkError("Ngày tạo link không thể ở tương lai.")
    if (today - made).days >= LINK_DAYS - MARGIN_DAYS:
        raise LinkError("Link tạo từ ngày đó đã hết hạn 100 ngày — tạo link mới ở ACCESSTRADE.")
    return made.isoformat()


def products(catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Every product a TikTok link can go on: the advisor catalog (with approved new products)
    and the Đồ tập items. `click` = the target id the app logs on a Shopee click."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for kind in ("rackets", "strings", "shoes", "shuttles"):
        for item in catalog.get(kind) or []:
            if not isinstance(item, dict) or not item.get("model"):
                continue
            key = catalog_key(item)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "pkey": key,
                    "kind": kind,
                    "kind_label": KIND_LABEL[kind],
                    "brand": str(item.get("brand") or ""),
                    "name": str(item.get("model") or ""),
                    "click": str(item.get("id") or ""),
                }
            )
    for item in practice_gear.GEAR:
        out.append(
            {
                "pkey": gear_key(item["id"]),
                "kind": "gear",
                "kind_label": KIND_LABEL["gear"],
                "brand": "",
                "name": item["name"],
                "click": ("gear_" + item["id"])[:40],
            }
        )
    return out


def _rows(cur) -> Dict[str, Dict[str, str]]:
    ensure_table(cur)
    cur.execute("SELECT * FROM advisor_tiktok_links")
    return {r["pkey"]: dict(r) for r in cur.fetchall()}


def all_rows(cur) -> Dict[str, Dict[str, Any]]:
    return _rows(cur)


def store(cur, pkey: str, url: str, made_on: str, source: str = "manual", product_url: str = "",
          product_id: str = "", title: str = "", shop: str = "") -> None:
    ensure_table(cur)
    now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        INSERT INTO advisor_tiktok_links (pkey, url, made_on, updated_at, source, product_url, product_id, title, shop, checked_at, misses)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        ON CONFLICT(pkey) DO UPDATE SET url = excluded.url, made_on = excluded.made_on, updated_at = excluded.updated_at,
            source = excluded.source, product_url = excluded.product_url, product_id = excluded.product_id,
            title = excluded.title, shop = excluded.shop, checked_at = excluded.checked_at, misses = 0
        """,
        (pkey, url, made_on, now, source, product_url[:600], product_id[:60], title[:300], shop[:120], now),
    )


def remove(cur, pkey: str) -> None:
    ensure_table(cur)
    cur.execute("DELETE FROM advisor_tiktok_links WHERE pkey = ?", (pkey,))


def mark_checked(cur, pkey: str, ok: bool) -> int:
    """After the weekly look-up; returns how many look-ups in a row did not find it."""
    now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    if ok:
        cur.execute("UPDATE advisor_tiktok_links SET checked_at = ?, misses = 0 WHERE pkey = ?", (now, pkey))
        return 0
    cur.execute("UPDATE advisor_tiktok_links SET checked_at = ?, misses = misses + 1 WHERE pkey = ?", (now, pkey))
    cur.execute("SELECT misses FROM advisor_tiktok_links WHERE pkey = ?", (pkey,))
    row = cur.fetchone()
    return int(row["misses"]) if row else 0


def live_links(cur, today: Optional[date] = None) -> Dict[str, str]:
    """pkey → url, only links still inside their 100 days."""
    return {k: v["url"] for k, v in _rows(cur).items() if days_left(v["made_on"], today) > 0}


def counts(cur, today: Optional[date] = None) -> Dict[str, int]:
    """manual_due: links about to stop that the app cannot renew on its own (no product page
    kept, or no ACCESSTRADE key) — the only ones the site owner has to redo by hand."""
    from api.tiktok_feed import api_key

    out = {"ok": 0, "soon": 0, "expired": 0, "manual_due": 0, "auto": 0}
    renew = bool(api_key())
    for row in _rows(cur).values():
        st = state_of(row["made_on"], today)
        out[st] += 1
        if row.get("source") in ("auto", "approved"):
            out["auto"] += 1
        if st != "ok" and not (renew and row.get("product_url")):
            out["manual_due"] += 1
    return out


def clicks(cur, days: int = 90) -> Dict[str, int]:
    return _clicks(cur, days)


def _clicks(cur, days: int = 90) -> Dict[str, int]:
    since = (datetime.now(VN_TZ) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        cur.execute(
            """
            SELECT target_id, COUNT(*) AS n FROM monetization_events
            WHERE event_type = 'advisor_click' AND created_at >= ?
            GROUP BY target_id
            """,
            (since,),
        )
    except Exception:
        return {}
    return {str(r["target_id"]): int(r["n"] or 0) for r in cur.fetchall()}


def overview(cur, catalog: Dict[str, Any], today: Optional[date] = None) -> Dict[str, Any]:
    """/quan-tri: every product, most clicked first (start with those), its link and days left."""
    today = today or today_vn()
    rows = _rows(cur)
    clicks = _clicks(cur)
    items = []
    for p in products(catalog):
        row = rows.get(p["pkey"])
        item = {**p, "clicks": clicks.get(p["click"], 0), "url": "", "made_on": "", "days_left": 0, "state": "none", "note": "",
                "source": "", "renews": False, "tt_title": "", "tt_shop": ""}
        if row:
            item.update(
                url=row["url"],
                made_on=row["made_on"],
                days_left=max(0, days_left(row["made_on"], today)),
                state=state_of(row["made_on"], today),
                note=link_note(row["url"]),
                source=row.get("source") or "manual",
                renews=bool(row.get("product_url")),
                tt_title=row.get("title") or "",
                tt_shop=row.get("shop") or "",
            )
        items.append(item)
    order = {"expired": 0, "soon": 1}
    items.sort(key=lambda i: (order.get(i["state"], 2), -i["clicks"], i["kind"], i["brand"], i["name"]))
    return {
        "enabled": feature_on(SWITCH),
        "link_days": LINK_DAYS,
        "warn_days": WARN_DAYS,
        "counts": counts(cur, today),
        "items": items,
    }


def save(cur, catalog: Dict[str, Any], pkey: str, url: Any, made_on: Any = None) -> None:
    if not any(p["pkey"] == pkey for p in products(catalog)):
        raise LinkError("Không tìm thấy sản phẩm này trong Tư vấn.")
    ensure_table(cur)
    clean = clean_url(url)
    if not clean:
        cur.execute("DELETE FROM advisor_tiktok_links WHERE pkey = ?", (pkey,))
        return
    made = clean_made_on(made_on)
    store(cur, pkey, clean, made, source="manual")


def attach(cur, result: Dict[str, Any]) -> Dict[str, Any]:
    """Put `tiktok_url` on every product of an advisor answer that has a live link — only
    while the switch is on."""
    if not feature_on(SWITCH):
        return result
    links = live_links(cur)
    if not links:
        return result
    for key in ("rackets", "strings", "picks"):
        for item in result.get(key) or []:
            if isinstance(item, dict):
                url = links.get(catalog_key(item))
                if url:
                    item["tiktok_url"] = url
    return result


def attach_gear(cur, data: Dict[str, Any]) -> Dict[str, Any]:
    """Same for Đồ tập (practice_gear.catalog → items keyed by id)."""
    if not feature_on(SWITCH):
        return data
    links = live_links(cur)
    for gid, item in (data.get("items") or {}).items():
        url = links.get(gear_key(gid))
        if url:
            item["tiktok_url"] = url
    return data
