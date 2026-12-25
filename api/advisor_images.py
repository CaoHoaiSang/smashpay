"""Ảnh thật của sản phẩm trong Tư vấn (19/12/2026, chủ web chọn phương án B): fetch, keep, serve.

Why B: ACCESSTRADE (phương án C) has no way to look a product up by name — its datafeed only
filters by shop / price / discount, and nothing says the Shopee campaign has one — and the photos
there would be sellers' listing photos. So the photo is the brand's own, from its own site
(product_images.IMAGE_SITES), with "Ảnh: <hãng>" and a link back.

- run_once(): part of the daily advisor job. For each product of the advisor (hand-checked
  catalog + approved products) of a brand that has a readable site: find the product in the
  brand's sitemap (kept a week; read again the same day when a product is not in it — a model
  the feed approved today), take its photo — a 480 px copy where the brand's image server
  makes one — check what the bytes really are (JPEG / PNG / WebP only), drop EXIF and text
  chunks, keep it in DATA_DIR/advisor_images. robots.txt and the 3 s gap per site of the feed
  apply here too. A photo is looked at again after 30 days; a product without one after 7.
- Players' phones only ever load /api/advisor/images/<file> from this server.
- The owner can take one photo down, or every photo of a brand (a brand asks): /quan-tri → Tư vấn.
"""

import hashlib
import json
import re
import time
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import advisor_feed as feed
import product_images as pi
from monetization import feature_on

SWITCH = "advisor_images"
# Rà 20/12/2026 (E7–E8): the job reads only the brand's own site. A sitemap that points to
# another site, or a photo on another site, is not followed — except image servers brands use.
IMAGE_CDNS = ("cdn.shopify.com",)


def _host(url: str) -> str:
    from urllib.parse import urlparse

    try:
        return (urlparse(str(url or "")).hostname or "").lower()
    except ValueError:
        return ""


def _site_of(url: str) -> str:
    host = _host(url)
    return host[4:] if host.startswith("www.") else host


def _on_site(url: str, roots) -> bool:
    host = _host(url)
    if not host:
        return False
    for root in roots:
        base = _site_of(root)
        if base and (host == base or host.endswith("." + base)):
            return True
    return False


def _advisor_on() -> bool:
    """E2/E6: the owner turning Tư vấn off also stops the photos (job and files)."""
    from monetization import advisor_settings

    return bool(advisor_settings().get("enabled"))


def photo_host_ok(src: str, brand: str) -> bool:
    if not str(src or "").lower().startswith("https://") or brand in pi.PHOTO_FORBIDDEN:
        return False
    return (
        _host(src) in IMAGE_CDNS + pi.PHOTO_HOSTS.get(brand, ())
        or src.startswith(pi.PHOTO_FOLDERS.get(brand, ("\n",)))
        or _on_site(src, pi.photo_roots(brand))
        or feed.is_official(src, brand)
    )
from api import advisor_products as products
from api.routes_stories import clean_jpeg
from database import DATA_DIR, db_cursor

IMAGES_DIR = DATA_DIR / "advisor_images"
SITEMAP_DIR = IMAGES_DIR / "sitemaps"
SETTINGS_KEY = "advisor_images"
MAX_IMAGE_BYTES = 900_000
MAX_SITEMAP_BYTES = 12_000_000
MAX_SUB_SITEMAPS = 6
SITEMAP_DAYS = 7
FRESH_SECONDS = 86400  # a product missing from the saved list: read the list again if older than this
OK_RECHECK_DAYS = 30
NONE_RECHECK_DAYS = 7
PER_RUN = 150
# How photos are looked for. Raised when that changes, so every product is looked at again on the
# next run instead of a week or a month later. 2 (25/12/2026): Victor's image server, Li-Ning,
# Kumpoo, the names a brand writes two ways, and the bigger copy to zoom into. 3 (the same day):
# Kizuna, "P9200 (cHP / NTD)", "MENS", and no brand whose terms forbid it.
RULES = 3
FILE_NAME = re.compile(r"^[a-f0-9]{20}(?:-b)?\.(?:jpg|png|webp)$")
MIME = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
EXT = {"jpeg": "jpg", "png": "png", "webp": "webp"}

_cache: Dict[str, Any] = {"n": -1, "at": 0.0, "map": {}}


# ---------- settings: brands the owner turned off ----------

def settings(cur) -> Dict[str, Any]:
    raw = products._read(cur, SETTINGS_KEY)
    off = [b for b in (raw.get("off_brands") or []) if isinstance(b, str)]
    return {"off_brands": sorted(set(off))}


def set_brand(cur, brand: str, off: bool) -> Dict[str, Any]:
    """A brand asks us to stop: every photo of it goes (files deleted) and none is fetched again
    until the owner turns it back on."""
    name = feed.brand_name(brand) or str(brand or "").strip()[:40]
    if not name:
        raise products.FeedError("hãng lạ")
    conf = settings(cur)
    names = set(conf["off_brands"])
    if off:
        names.add(name)
        cur.execute("SELECT pkey, file, big FROM advisor_images WHERE brand = ? AND file != ''", (name,))
        for row in cur.fetchall():
            _delete_file(row["file"])
            _delete_file(row["big"])
        cur.execute("UPDATE advisor_images SET status = 'none', file = '', big = '', note = 'hãng đã tắt' WHERE brand = ? AND status = 'ok'", (name,))
    else:
        names.discard(name)
        cur.execute("UPDATE advisor_images SET checked_at = NULL WHERE brand = ? AND status = 'none'", (name,))
    products._write(cur, SETTINGS_KEY, {"off_brands": sorted(names)})
    products._bump()
    return settings(cur)


def remove(cur, pkey: str, back: bool = False) -> None:
    """Take one photo down (kept down: the daily job never fetches it again), or put it back
    (the next run fetches it again)."""
    cur.execute("SELECT * FROM advisor_images WHERE pkey = ?", (pkey,))
    row = cur.fetchone()
    if not row:
        raise products.FeedError("không tìm thấy ảnh")
    if back:
        cur.execute("UPDATE advisor_images SET status = 'none', removed_at = NULL, checked_at = NULL, note = '' WHERE pkey = ?", (pkey,))
    else:
        _delete_file(row["file"])
        _delete_file(row["big"])
        cur.execute(
            "UPDATE advisor_images SET status = 'removed', file = '', big = '', removed_at = ?, note = 'chủ web đã gỡ' WHERE pkey = ?",
            (products.now_text(), pkey),
        )
    products._bump()


def _delete_file(name: str) -> None:
    if name and FILE_NAME.match(name):
        try:
            (IMAGES_DIR / name).unlink()
        except OSError:
            pass


# ---------- what the advisor shows ----------

def image_map() -> Dict[str, Dict[str, str]]:
    """pkey -> {src, credit, page} for every photo ready to show (cached until a change)."""
    if _cache["n"] == products._version["n"] and time.time() - _cache["at"] < 300:
        return _cache["map"]
    out: Dict[str, Dict[str, str]] = {}
    try:
        with db_cursor() as cur:
            off = set(settings(cur)["off_brands"])
            cur.execute("SELECT pkey, brand, page, file, big, checked_at FROM advisor_images WHERE status = 'ok' AND file != ''")
            for row in cur.fetchall():
                if row["brand"] in off or row["brand"] in pi.PHOTO_FORBIDDEN or not (IMAGES_DIR / row["file"]).is_file():
                    continue
                stamp = hashlib.sha1(str(row["checked_at"] or "").encode()).hexdigest()[:8]
                out[row["pkey"]] = {
                    "src": f"/api/advisor/images/{row['file']}?v={stamp}",
                    "credit": pi.credit(row["brand"]),
                    "page": row["page"],
                }
                if row["big"] and (IMAGES_DIR / row["big"]).is_file():
                    out[row["pkey"]]["big"] = f"/api/advisor/images/{row['big']}?v={stamp}"
    except Exception:
        out = {}
    _cache.update({"n": products._version["n"], "at": time.time(), "map": out})
    return out


def attach(result: Dict[str, Any]) -> Dict[str, Any]:
    """Put `image` on every product of an advisor answer that has a photo."""
    if not feature_on(SWITCH) or not _advisor_on():
        return result
    photos = image_map()
    if not photos:
        return result
    for key in ("rackets", "strings", "picks"):
        for item in result.get(key) or []:
            if isinstance(item, dict):
                photo = photos.get(feed.product_key(item.get("brand"), item.get("model")))
                if photo:
                    item["image"] = dict(photo)
    return result


def file_path(name: str) -> Optional[Path]:
    if not feature_on(SWITCH) or not _advisor_on() or not FILE_NAME.match(name or ""):
        return None
    path = IMAGES_DIR / name
    return path if path.is_file() else None


# ---------- the daily job ----------

def _fetch(url: str, accept: str, limit: int) -> Tuple[int, bytes, str]:
    """Same manners as every read of the feed: robots.txt, 3 s per site, a site that says
    "busy" is left alone for 6 hours."""
    products._check_url(url)
    host = feed.domain(url)
    if products._busy.get(host, 0.0) > time.monotonic():
        raise products.SiteBusy("trang đang bận")
    products._polite(url)
    status, body, charset = products.get_bytes(url, accept, limit)
    if status in (429, 503):
        products._busy[host] = time.monotonic() + products.BUSY_PAUSE_SECONDS
        raise products.SiteBusy("trang đang bận")
    return status, body, charset


def _site_entries(brand: str, max_age: float = SITEMAP_DAYS * 86400) -> List[Dict[str, str]]:
    """The products of a brand's own sitemap(s), kept a week in DATA_DIR (a shorter max_age
    reads it again sooner: a model the feed just added may be newer than the saved list)."""
    roots, lists = pi.IMAGE_SITES.get(brand) or (), pi.IMAGE_LISTS.get(brand) or ()
    if not roots and not lists:
        return []
    SITEMAP_DIR.mkdir(parents=True, exist_ok=True)
    cache = SITEMAP_DIR / (hashlib.sha1(brand.encode()).hexdigest()[:16] + ".json")
    try:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if time.time() - float(saved.get("at") or 0) < max_age:
            return saved.get("entries") or []
    except (OSError, ValueError):
        saved = {}
    entries: List[Dict[str, str]] = []
    for root in roots:
        status, body, _ = _fetch(root, "application/xml,text/xml", MAX_SITEMAP_BYTES)
        if status != 200:
            continue
        subs, found = pi.parse_sitemap(body.decode("utf-8", "replace"))
        entries.extend(found)
        for sub in [u for u in pi.product_sitemaps(subs) if _on_site(u, (root,))][:MAX_SUB_SITEMAPS]:
            status, body, _ = _fetch(sub, "application/xml,text/xml", MAX_SITEMAP_BYTES)
            if status == 200:
                entries.extend(pi.parse_sitemap(body.decode("utf-8", "replace"))[1])
    for page in lists:
        status, body, charset = _fetch(page, "text/html", products.MAX_PAGE_BYTES)
        if status == 200:
            entries.extend(pi.parse_list(body.decode(charset or "utf-8", "replace"), page))
    # Only pages on the brand's own site, never anything a sitemap points elsewhere to.
    entries = [e for e in entries if feed.is_official(e["page"], brand) or _on_site(e["page"], roots + lists)]
    entries = [e for e in entries if pi.PRODUCT_PAGES.get(brand, "") in e["page"]]
    if entries or not saved:
        cache.write_text(json.dumps({"at": time.time(), "entries": entries}, ensure_ascii=False), encoding="utf-8")
    return entries or (saved.get("entries") or [])


def _products() -> List[Dict[str, Any]]:
    data = products.catalog()
    out = []
    for kind, list_key in feed.KINDS.items():
        for item in data.get(list_key) or []:
            brand = feed.brand_name(item.get("brand")) or str(item.get("brand") or "")
            if brand and item.get("model"):
                out.append({**item, "kind": kind, "brand_name": brand})
    return out


def _official_page(item: Dict[str, Any]) -> str:
    for url in [item.get("official_url")] + list(item.get("sources") or []):
        if url and feed.is_official(url, item["brand_name"]):
            return str(url)
    return ""


def _download(src: str) -> Tuple[bytes, str, int, int]:
    """The photo's bytes, cleaned: (bytes, 'jpg'/'png'/'webp', width, height)."""
    status, raw, _ = _fetch(src, "image/webp,image/png,image/jpeg", MAX_IMAGE_BYTES)
    if status != 200 or not raw:
        raise products.FeedError(f"ảnh trả {status}")
    kind = pi.image_kind(raw)
    try:
        if kind == "jpeg":
            data, w, h = clean_jpeg(raw)
        elif kind == "png":
            data, w, h = pi.clean_png(raw)
        elif kind == "webp":
            data, w, h = pi.clean_webp(raw)
        else:
            raise ValueError("kind")
    except ValueError as exc:
        raise products.FeedError("không phải ảnh JPEG / PNG / WebP") from exc
    if w < 120 or h < 120:
        raise products.FeedError("ảnh quá nhỏ")
    return data, EXT[kind], w, h


def _find(item: Dict[str, Any], refreshed: Optional[set] = None) -> Tuple[str, str, str, str]:
    """(page, photo address, address of the copy to zoom into or '', title) of this product on its brand's own site, or four ''.
    A product not in the saved list makes the job read the brand's list again (once a run, and
    not if it was read in the last day), so a model the feed approved today gets its photo today."""
    brand = item["brand_name"]
    aliases = feed.BRANDS.get(brand, ())
    entries = _site_entries(brand)
    hit = pi.match(brand, item["model"], item["kind"], entries, aliases) if entries else None
    if hit is None and brand in pi.photo_brands() and refreshed is not None and brand not in refreshed:
        refreshed.add(brand)
        entries = _site_entries(brand, max_age=FRESH_SECONDS)
        hit = pi.match(brand, item["model"], item["kind"], entries, aliases) if entries else None
    page = hit["page"] if hit else _official_page(item)
    src = (hit or {}).get("image") or ""
    title = (hit or {}).get("title") or ""
    if page and not src:
        status, body, charset = _fetch(page, "text/html", products.MAX_PAGE_BYTES)
        if status == 200:
            html = body.decode(charset or "utf-8", "replace")
            src = pi.page_image(html, page)
            title = title or pi.page_title(html)
    if src and not feed.is_marketplace(src) and photo_host_ok(src, brand):
        big = pi.big_url(src)
        return page, pi.small_url(src), big if photo_host_ok(big, brand) else "", title
    return "", "", "", ""


def _save_big(stem: str, src: str, w: int, h: int) -> str:
    """The copy to zoom into: kept only when it shows more than the one in the lists. Never a
    reason to go without the photo: when it cannot be read, the smaller one is zoomed."""
    for ext in EXT.values():
        _delete_file(f"{stem}-b.{ext}")
    if not src:
        return ""
    try:
        data, ext, bw, bh = _download(src)
    except products.FeedError:  # too big, not a picture, the site is busy (SiteBusy)
        return ""
    if max(bw, bh) < max(w, h) * 1.3:
        return ""
    name = f"{stem}-b.{ext}"
    (IMAGES_DIR / name).write_bytes(data)
    return name


def _due(row, today) -> bool:
    if row is None:
        return True
    if row["status"] == "removed":
        return False
    if int(row["rules"] or 0) < RULES:
        return True
    last = str(row["checked_at"] or "")
    days = OK_RECHECK_DAYS if row["status"] == "ok" else NONE_RECHECK_DAYS
    return not last or last[:10] <= (today - timedelta(days=days)).strftime("%Y-%m-%d")


def run_once(limit: int = PER_RUN) -> Dict[str, Any]:
    """Look for photos of the products that need one. Called by the advisor's daily job."""
    if not feature_on(SWITCH) or not _advisor_on():
        return {"off": True}
    summary = {"found": 0, "none": 0, "errors": 0}
    today = products.now_vn()
    with db_cursor() as cur:
        off = set(settings(cur)["off_brands"])
        for brand in sorted(pi.PHOTO_FORBIDDEN):  # kept from before its terms were read: gone for good
            cur.execute("SELECT file, big FROM advisor_images WHERE brand = ? AND file != ''", (brand,))
            for row in cur.fetchall():
                _delete_file(row["file"])
                _delete_file(row["big"])
            cur.execute("DELETE FROM advisor_images WHERE brand = ? AND status != 'removed'", (brand,))
        cur.execute("SELECT * FROM advisor_images")
        rows = {r["pkey"]: r for r in cur.fetchall()}
    todo = []
    for item in _products():
        if item["brand_name"] in off or item["brand_name"] in pi.PHOTO_FORBIDDEN:
            continue
        if item["brand_name"] not in pi.photo_brands() and not _official_page(item):
            continue
        key = feed.product_key(item["brand"], item["model"])
        if _due(rows.get(key), today):
            todo.append((key, item))
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    refreshed: set = set()
    for key, item in todo[:limit]:
        page, src, big_src, title, note = "", "", "", "", ""
        data, ext, w, h, big = b"", "", 0, 0, ""
        try:
            page, src, big_src, title = _find(item, refreshed)
            if src:
                data, ext, w, h = _download(src)
            else:
                note = "không thấy mẫu này trên trang hãng"
        except products.SiteBusy:
            continue
        except products.FeedError as exc:
            note = str(exc)[:120]
        name = ""
        if data:
            stem = hashlib.sha1(key.encode()).hexdigest()[:20]
            name = f"{stem}.{ext}"
            for other in EXT.values():
                if other != ext:
                    _delete_file(f"{stem}.{other}")
            (IMAGES_DIR / name).write_bytes(data)
            big = _save_big(stem, big_src, w, h)
            summary["found"] += 1
        else:
            summary["none"] += 1
            summary["errors"] += 1 if note and not note.startswith("không thấy") else 0
        with db_cursor() as cur:
            old = rows.get(key)
            if not data and old is not None and old["status"] == "ok" and old["file"] and (IMAGES_DIR / old["file"]).is_file():
                # The site did not answer this time: keep the photo we have, look again next week.
                cur.execute(
                    "UPDATE advisor_images SET note = ?, checked_at = ?, rules = ? WHERE pkey = ?", (note, products.now_text(), RULES, key)
                )
                continue
            cur.execute(
                """INSERT INTO advisor_images (pkey, brand, model, kind, status, page, src, title, file, bytes, width, height, note, checked_at, big, rules)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(pkey) DO UPDATE SET brand = excluded.brand, model = excluded.model, kind = excluded.kind,
                     status = excluded.status, page = excluded.page, src = excluded.src, title = excluded.title,
                     file = excluded.file, bytes = excluded.bytes, width = excluded.width, height = excluded.height,
                     note = excluded.note, checked_at = excluded.checked_at, big = excluded.big, rules = excluded.rules""",
                (key, item["brand_name"], str(item["model"])[:120], item["kind"], "ok" if data else "none", page[:400], src[:600],
                 title[:160], name, len(data), w, h, note, products.now_text(), big, RULES),
            )
    products._bump()
    return summary


def overview(cur) -> Dict[str, Any]:
    cur.execute("SELECT status, COUNT(*) AS n FROM advisor_images GROUP BY status")
    counts = {r["status"]: r["n"] for r in cur.fetchall()}
    cur.execute("SELECT * FROM advisor_images ORDER BY brand, kind, model")
    rows = [
        {
            "pkey": r["pkey"],
            "brand": r["brand"],
            "model": r["model"],
            "kind": r["kind"],
            "status": r["status"],
            "page": r["page"],
            "src": f"/api/advisor/images/{r['file']}" if r["file"] else "",
            "width": r["width"],
            "height": r["height"],
            "bytes": r["bytes"],
            "note": r["note"],
            "checked_at": r["checked_at"],
        }
        for r in cur.fetchall()
    ]
    return {"counts": counts, "items": rows, "sites": sorted(pi.photo_brands()), **settings(cur)}
