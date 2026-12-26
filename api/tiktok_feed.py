"""TikTok Shop links that find and renew themselves (19/12/2026, AGENTS.md §0: the site owner
should do as little by hand as possible, and the result must beat doing it by hand).

Only ACCESSTRADE's own publisher API for the "TIKTOK SHOP CPS" campaign is called — never TikTok
itself (the campaign bans scraping TikTok Shop):
- search: GET  https://api.accesstrade.vn/v2/tiktokshop_product_feeds (title_keywords, sort_field, limit)
- link:   POST https://api.accesstrade.vn/v2/tiktokshop_product_feeds/create_link {product_url, product_id}
Key: environment variable SMASHPAY_ACCESSTRADE_API_KEY on the server ("Authorization: Token …").
It is never written to the database, a log, an error text or a page. No key = nothing runs; the
links pasted by hand still work as before.

The day's job (run_once, at the end of the advisor's daily job, or "Chạy ngay" in /quan-tri):
1. renew: a link made RENEW_DAYS or more days ago whose product page we know is made again;
   ACCESSTRADE answering "not part of the campaign" takes the link down and looks again;
2. find: products without a live link, most clicked first, searched at most once a week; every
   listing is judged by tiktok_match.judge; the best one that passes every check goes up on its own,
   the others wait in the site owner's queue with the reasons (switch "Tự tìm mỗi đêm", on by default;
   off = no new products, the links that run are still renewed and checked);
3. check: a link put up by the app is looked up again every week; gone twice or out of stock or
   its price left the band → taken down, the product is searched again;
4. a listing waiting in the queue whose shop the site owner trusts by now goes up by itself.
The queue asks one question per shop (26/12/2026, mẫu HT1–HT5): "Tin shop này" puts up what waits
from it (what the day's calls cannot do goes up the next night), "Không" makes the app stop
proposing that shop. Listings nobody bought, out of stock or paying nothing are not asked about.
At most DAILY_CALLS calls a day (counted in the database, a restart does not reset it), CALL_GAP seconds apart; 429 → stop for the day; 401 / 403 →
stop and tell the site owner the key is wrong.

What the API sends besides the link (title, price, shop, sales, commission, image) is used to
judge the listing and shown to the site owner in the queue — never to players: the image is the
seller's (TikTok's rules ban using others' content), and a TikTok price next to the Shopee button
would compare marketplaces (Shopee's rules ban that) and go stale within hours.
"""

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import practice_gear
import tiktok_match as tm
from api import tiktok_links as links
from database import db_cursor
from monetization import VN_TZ, feature_on

API = "https://api.accesstrade.vn"
SEARCH_PATH = "/v2/tiktokshop_product_feeds"
LINK_PATH = "/v2/tiktokshop_product_feeds/create_link"
STATE_KEY = "tiktok_feed"
RENEW_DAYS = 90  # links stop working after 100 days (tiktok_links.LINK_DAYS)
SEARCH_EVERY_DAYS = 7
RECHECK_DAYS = 7
DAILY_CALLS = 80
CALL_GAP = 2.0
SEARCH_LIMIT = 20
MAX_QUEUE_PER_PRODUCT = 3  # each from another shop
MAX_LINKS_PER_ANSWER = 6  # made while the site owner waits; the rest the next night
# Rows written by an older reader are looked up again on the next run instead of a week later: the
# first run (25/12/2026) could not read the commission and wrote 0 for every listing.
READ_VERSION = 2
_lock = threading.Lock()
_last_call = {"at": 0.0}
# Calls made today, in memory (one process): never touches the database, so a call can be made
# while a caller holds no write lock and none is opened behind its back.
_calls = {"day": "", "n": 0}
CALLS_KEY = "advisor_tiktok_calls"  # today's count, so a restart does not start it over


class FeedError(Exception):
    pass


class StopToday(FeedError):
    """429, a wrong key, or the day's calls used up: try again tomorrow."""


def api_key() -> str:
    return (os.environ.get("SMASHPAY_ACCESSTRADE_API_KEY") or "").strip()


def daily_calls() -> int:
    try:
        n = int((os.environ.get("SMASHPAY_ACCESSTRADE_DAILY_CALLS") or "").strip() or DAILY_CALLS)
    except ValueError:
        n = DAILY_CALLS
    return max(1, min(n, 500))


def now_text() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def today() -> date:
    return datetime.now(VN_TZ).date()


# ---------- tables and state ----------

def ensure_tables(cur) -> None:
    links.ensure_table(cur)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS advisor_tiktok_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pkey TEXT NOT NULL,
            product_id TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            shop TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL DEFAULT '',
            image TEXT NOT NULL DEFAULT '',
            price_min INTEGER NOT NULL DEFAULT 0,
            price_max INTEGER NOT NULL DEFAULT 0,
            commission REAL NOT NULL DEFAULT 0,
            sold INTEGER,
            in_stock INTEGER NOT NULL DEFAULT 1,
            checks TEXT NOT NULL DEFAULT '[]',
            auto INTEGER NOT NULL DEFAULT 0,
            score INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'candidate',
            found_at TEXT NOT NULL,
            decided_at TEXT,
            UNIQUE (pkey, product_id)
        )
        """
    )
    cur.execute("PRAGMA table_info(advisor_tiktok_candidates)")
    have = {r["name"] for r in cur.fetchall()}
    for name, spec in CANDIDATE_COLUMNS.items():
        if name not in have:
            cur.execute(f"ALTER TABLE advisor_tiktok_candidates ADD COLUMN {name} {spec}")


CANDIDATE_COLUMNS = {
    "comm_known": "INTEGER NOT NULL DEFAULT 0",  # ACCESSTRADE gave a commission, so 0 is a real 0
    "read_v": "INTEGER NOT NULL DEFAULT 0",
    "kept": "INTEGER NOT NULL DEFAULT 0",  # "Xem lại": ask about it even though the app would skip it
    "answered": "TEXT NOT NULL DEFAULT ''",  # shop_key of the shop answer that settled it (for undo)
}


def shop_key(name: Any) -> str:
    return "".join(tm.fold_words(str(name or "")))


def _read_state(cur) -> Dict[str, Any]:
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (STATE_KEY,))
    row = cur.fetchone()
    try:
        data = json.loads(row["value"]) if row else {}
    except (TypeError, ValueError):
        data = {}
    data.setdefault("search", True)
    data.setdefault("trusted_shops", [])
    data.setdefault("blocked_shops", [])
    data.setdefault("answers", {})
    data.setdefault("searched", {})
    return data


def _write_state(cur, data: Dict[str, Any]) -> None:
    cur.execute(
        "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (STATE_KEY, json.dumps(data, ensure_ascii=False)),
    )


def settings(cur) -> Dict[str, Any]:
    st = _read_state(cur)
    return {"search": bool(st["search"]), "trusted_shops": list(st["trusted_shops"])}


def save_settings(cur, search: Optional[bool] = None, trusted_shops: Optional[List[str]] = None) -> None:
    st = _read_state(cur)
    if search is not None:
        st["search"] = bool(search)
    if trusted_shops is not None:
        clean = []
        for s in trusted_shops:
            s = " ".join(str(s or "").split())[:120]
            if s and s.lower() not in {x.lower() for x in clean}:
                clean.append(s)
        # A shop no longer trusted: what it still had to put up waits for an answer again.
        for key in {shop_key(s) for s in st["trusted_shops"]} - {shop_key(s) for s in clean}:
            cur.execute("UPDATE advisor_tiktok_candidates SET status = 'candidate', answered = '', decided_at = NULL WHERE status = 'accepted' AND answered = ?", (key,))
        st["trusted_shops"] = clean[:100]
    _write_state(cur, st)


# ---------- the two API calls ----------

def _calls_today(cur) -> int:
    """How many calls were made today. A day whose count was never written down but already had a
    run counts as used up: the owner told ACCESSTRADE "at most 80 a day"."""
    day = today().isoformat()
    if _calls["day"] != day:
        cur.execute("SELECT value FROM app_settings WHERE key = ?", (CALLS_KEY,))
        row = cur.fetchone()
        try:
            kept = json.loads(row["value"]) if row else None
            n = int(kept["n"]) if kept and kept["day"] == day else 0
        except (TypeError, ValueError, KeyError):
            kept, n = None, 0
        if kept is None and str(_read_state(cur).get("last_run") or "").startswith(day):
            n = daily_calls()
        _calls.update(day=day, n=n)
    return _calls["n"]


def _count_call() -> None:
    with db_cursor() as cur:
        if _calls_today(cur) >= daily_calls():
            raise StopToday("đã dùng hết lượt gọi hôm nay")
        _calls["n"] += 1
        cur.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (CALLS_KEY, json.dumps(_calls)),
        )


def _request(method: str, path: str, params: Optional[Dict[str, Any]] = None, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    key = api_key()
    if not key:
        raise FeedError("chưa có khoá API ACCESSTRADE")
    _count_call()
    wait = _last_call["at"] + CALL_GAP - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Token " + key)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            raw = res.read(2_000_000)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise StopToday("ACCESSTRADE báo gọi quá nhiều (429)") from None
        if exc.code in (401, 403):
            raise StopToday("ACCESSTRADE từ chối khoá API (khoá sai, hết hạn hoặc chưa được chiến dịch duyệt)") from None
        raise FeedError(f"ACCESSTRADE trả lỗi {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise FeedError("không kết nối được ACCESSTRADE") from None
    finally:
        _last_call["at"] = time.monotonic()
    try:
        out = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise FeedError("ACCESSTRADE trả về dữ liệu lạ") from None
    return out if isinstance(out, dict) else {}


def search(keywords: str) -> List[Dict[str, Any]]:
    out = _request("GET", SEARCH_PATH, params={"title_keywords": keywords, "sort_field": "RECOMMENDED", "limit": SEARCH_LIMIT})
    data = out.get("data") if isinstance(out.get("data"), dict) else out
    items = (data or {}).get("products") or []
    return [p for p in (tm.normalize(x) for x in items) if p]


def make_link(product_url: str, product_id: str = "") -> Optional[str]:
    """The affiliate link for one product page, or None when the product is not in the campaign."""
    body = {"product_url": product_url, "sub1": "smashpay-tuvan"}
    if product_id:
        body["product_id"] = product_id
    out = _request("POST", LINK_PATH, body=body)
    if out.get("status") is False:
        return None
    data = out.get("data") or {}
    for k in ("aff_short_url", "aff_url"):
        url = str(data.get(k) or "")
        if url.startswith("https://"):
            return url
    return None


# ---------- what to look for ----------

def _catalog_items(catalog: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """pkey → {kind, item, keywords}."""
    out: Dict[str, Dict[str, Any]] = {}
    for kind in ("rackets", "strings", "shoes", "shuttles"):
        for item in catalog.get(kind) or []:
            if not isinstance(item, dict) or not item.get("model"):
                continue
            key = links.catalog_key(item)
            if key in out:
                continue
            brand = str(item.get("brand") or "").split("(")[0].strip()
            model = " ".join(str(item.get("model")).split("(")[0].split())
            same = "".join(tm.fold_words(brand)) and "".join(tm.fold_words(brand)) in "".join(tm.fold_words(model))
            out[key] = {"kind": kind, "item": item, "keywords": model if same else f"{brand} {model}".strip()}
    for g in practice_gear.GEAR:
        out[links.gear_key(g["id"])] = {"kind": "gear", "item": g, "keywords": g["search"]}
    return out


def _approve(pkey: str, cand: Dict[str, Any], who: str) -> bool:
    """Make the affiliate link (network, no database lock held), then store it."""
    url = make_link(cand["url"], cand["product_id"])
    with db_cursor() as cur:
        ensure_tables(cur)
        if not url:
            cur.execute(
                "UPDATE advisor_tiktok_candidates SET status = 'gone', decided_at = ? WHERE pkey = ? AND product_id = ?",
                (now_text(), pkey, cand["product_id"]),
            )
            return False
        links.store(cur, pkey, url, today().isoformat(), source=who, product_url=cand["url"],
                    product_id=cand["product_id"], title=cand["title"], shop=cand["shop"])
        cur.execute(
            "UPDATE advisor_tiktok_candidates SET status = 'approved', decided_at = ? WHERE pkey = ? AND product_id = ?",
            (now_text(), pkey, cand["product_id"]),
        )
    return True


def _save_candidates(cur, pkey: str, found: List[Dict[str, Any]]) -> None:
    """What this search shows for one product, one listing per shop (three colours of one shoe used
    to fill the queue). What it no longer shows is out of date and leaves the queue."""
    cur.execute("SELECT product_id, status FROM advisor_tiktok_candidates WHERE pkey = ?", (pkey,))
    known = {r["product_id"]: r["status"] for r in cur.fetchall()}
    kept = 0
    shops: set = set()
    seen = [""]
    for c in found:
        if c["reject"] or known.get(c["id"]) in ("rejected", "gone"):
            continue
        shop = shop_key(c["shop"])
        if shop and shop in shops:
            continue
        if kept >= MAX_QUEUE_PER_PRODUCT:
            break
        kept += 1
        shops.add(shop)
        seen.append(c["id"])
        cur.execute(
            """
            INSERT INTO advisor_tiktok_candidates
                (pkey, product_id, title, shop, url, image, price_min, price_max, commission, comm_known, read_v, sold, in_stock, checks, auto, score, status, found_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'candidate', ?)
            ON CONFLICT(pkey, product_id) DO UPDATE SET
                title = excluded.title, shop = excluded.shop, url = excluded.url, image = excluded.image,
                price_min = excluded.price_min, price_max = excluded.price_max, commission = excluded.commission,
                comm_known = excluded.comm_known, read_v = excluded.read_v,
                sold = excluded.sold, in_stock = excluded.in_stock, checks = excluded.checks,
                auto = excluded.auto, score = excluded.score
            """,
            (
                pkey, c["id"], c["title"], c["shop"], c["url"], c["image"], c["price_min"], c["price_max"],
                c["commission"], 1 if c.get("comm_known") else 0, READ_VERSION, c["sold"], 1 if c["in_stock"] else 0,
                json.dumps(c["checks"], ensure_ascii=False), 1 if c["auto"] else 0, c["score"], now_text(),
            ),
        )
    cur.execute(
        f"DELETE FROM advisor_tiktok_candidates WHERE pkey = ? AND status = 'candidate' AND kept = 0 AND product_id NOT IN ({','.join('?' * len(seen))})",
        (pkey, *seen),
    )


def _judge_all(entry: Dict[str, Any], products: List[Dict[str, Any]], trusted: List[str], blocked: List[str]) -> List[Dict[str, Any]]:
    refused = {shop_key(s) for s in blocked}
    out = []
    for p in products:
        verdict = tm.judge(entry["item"], entry["kind"], p, trusted)
        if shop_key(p["shop"]) in refused:
            verdict = {**verdict, "auto": False, "reject": True}
        out.append({**p, **verdict})
    return tm.rank(out)


def _candidate_row(cur, pkey: str, product_id: str) -> Optional[Dict[str, Any]]:
    cur.execute("SELECT * FROM advisor_tiktok_candidates WHERE pkey = ? AND product_id = ?", (pkey, product_id))
    row = cur.fetchone()
    return dict(row) if row else None


# ---------- the day's job ----------

def run_once(catalog: Optional[Dict[str, Any]] = None, clicks: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    summary: Dict[str, Any] = {"renewed": 0, "searched": 0, "auto": 0, "queued": 0, "removed": 0, "errors": []}
    if not feature_on("tiktok_shop"):
        # The campaign is not approved yet: no ACCESSTRADE call at all, even with a key.
        summary["errors"].append("công tắc TikTok Shop đang tắt")
        return summary
    if not api_key():
        summary["errors"].append("chưa có khoá API ACCESSTRADE")
        return summary
    if not _lock.acquire(blocking=False):
        return {"running": True}
    try:
        if catalog is None:
            from api import advisor_products

            catalog = advisor_products.catalog()
        wanted = _catalog_items(catalog)
        with db_cursor() as cur:
            ensure_tables(cur)
            st = _read_state(cur)
            rows = links.all_rows(cur)
            if clicks is None:
                clicks = links.clicks(cur)
        day = today()
        try:
            # 1. renew links before they stop working
            for pkey, row in rows.items():
                if not row.get("product_url") or pkey not in wanted:
                    continue
                if links.age_days(row["made_on"], day) < RENEW_DAYS:
                    continue
                url = make_link(row["product_url"], row.get("product_id") or "")
                with db_cursor() as cur:
                    if url:
                        links.store(cur, pkey, url, day.isoformat(), source=row.get("source") or "auto",
                                    product_url=row["product_url"], product_id=row.get("product_id") or "",
                                    title=row.get("title") or "", shop=row.get("shop") or "")
                        summary["renewed"] += 1
                    else:
                        links.remove(cur, pkey)
                        summary["removed"] += 1
                        st["searched"].pop(pkey, None)
            # 2. check the app's own links once a week
            for pkey, row in rows.items():
                if row.get("source") != "auto" or pkey not in wanted:
                    continue
                last = row.get("checked_at") or row["made_on"]
                if links.age_days(str(last)[:10], day) < RECHECK_DAYS:
                    continue
                entry = wanted[pkey]
                found = _judge_all(entry, search(entry["keywords"]), st["trusted_shops"], st["blocked_shops"])
                same = next((c for c in found if c["id"] == row.get("product_id")), None)
                with db_cursor() as cur:
                    if same and same["in_stock"] and not same["reject"]:
                        links.mark_checked(cur, pkey, ok=True)
                    else:
                        misses = links.mark_checked(cur, pkey, ok=False)
                        if misses >= 2 or (same and (same["reject"] or not same["in_stock"])):
                            links.remove(cur, pkey)
                            summary["removed"] += 1
                            st["searched"].pop(pkey, None)
            # 3. listings the site owner said yes to, then the rest of the shops they trust by now
            summary["auto"] += make_accepted()["added"]
            if st["trusted_shops"]:
                summary["auto"] += _approve_trusted_shop(st["trusted_shops"])
            # 4. find products without a live link: those read by an older reader, then most clicked first
            with db_cursor() as cur:
                live = links.live_links(cur)
                cur.execute("SELECT DISTINCT pkey FROM advisor_tiktok_candidates WHERE status = 'candidate' AND kept = 0 AND read_v < ?", (READ_VERSION,))
                stale = {r["pkey"] for r in cur.fetchall()}
            for pkey in stale:
                st["searched"].pop(pkey, None)
            todo = [k for k in wanted if k not in live] if st["search"] else []
            todo.sort(key=lambda k: (k not in stale, -(clicks.get(links.click_id(wanted[k]["kind"], wanted[k]["item"]), 0))))
            for pkey in todo:
                last = st["searched"].get(pkey)
                if last and links.age_days(last, day) < SEARCH_EVERY_DAYS:
                    continue
                entry = wanted[pkey]
                found = _judge_all(entry, search(entry["keywords"]), st["trusted_shops"], st["blocked_shops"])
                summary["searched"] += 1
                st["searched"][pkey] = day.isoformat()
                with db_cursor() as cur:
                    ensure_tables(cur)
                    cur.execute("SELECT product_id FROM advisor_tiktok_candidates WHERE pkey = ? AND status IN ('rejected', 'gone')", (pkey,))
                    refused = {r["product_id"] for r in cur.fetchall()}
                    _save_candidates(cur, pkey, found)
                best = next((c for c in found if c["auto"] and c["id"] not in refused), None)
                if best:
                    if _approve(pkey, {"url": best["url"], "product_id": best["id"], "title": best["title"], "shop": best["shop"]}, "auto"):
                        summary["auto"] += 1
                        continue
                if any(not c["reject"] and c["id"] not in refused for c in found):
                    summary["queued"] += 1
        except StopToday as exc:
            summary["errors"].append(str(exc))
        except FeedError as exc:
            summary["errors"].append(str(exc))
        with db_cursor() as cur:
            fresh = _read_state(cur)
            fresh["searched"] = st["searched"]
            fresh["last_run"] = now_text()
            fresh["last"] = summary
            _write_state(cur, fresh)
    except Exception as exc:  # the job never takes the app down
        summary["errors"].append(f"lỗi: {type(exc).__name__}")
    finally:
        _lock.release()
    return summary


# ---------- the site owner's queue ----------

def queue(cur) -> List[Dict[str, Any]]:
    ensure_tables(cur)
    live = links.live_links(cur)
    cur.execute(
        "SELECT * FROM advisor_tiktok_candidates WHERE status = 'candidate' ORDER BY auto DESC, score DESC, COALESCE(sold, 0) DESC, id"
    )
    out = []
    for r in cur.fetchall():
        if r["pkey"] in live:
            continue
        item = dict(r)
        try:
            item["checks"] = json.loads(r["checks"])
        except (TypeError, ValueError):
            item["checks"] = []
        item["auto"] = bool(r["auto"])
        item["in_stock"] = bool(r["in_stock"])
        out.append(item)
    return out


def _waiting(cur) -> List[Dict[str, Any]]:
    """The queue as the site owner is asked about it: one listing per shop and product, each with
    `why` the app would skip it ('' = ask). What goes up by itself tonight is left out."""
    st = _read_state(cur)
    trusted = {shop_key(s) for s in st["trusted_shops"]}
    out, seen = [], set()
    for r in queue(cur):
        key = shop_key(r["shop"])
        if (key, r["pkey"]) in seen:
            continue
        seen.add((key, r["pkey"]))
        if key in trusted and r["in_stock"] and all(c.get("ok") is True for c in r["checks"] if c.get("key") != "shop"):
            continue
        out.append({**r, "shop_key": key, "why": "" if r["kept"] else tm.skip_reason({**r, "shop": key})})
    return out


def shops_waiting(cur, pkeys) -> int:
    """How many shops the site owner still has to answer about (Hôm nay, Cài đặt)."""
    return len({r["shop_key"] for r in _waiting(cur) if not r["why"] and r["pkey"] in pkeys})


def queue_view(cur, catalog: Dict[str, Any]) -> Dict[str, Any]:
    """/quan-tri → Link TikTok Shop: the shops to answer about, best selling first, and the
    listings the app skipped by itself, grouped by reason."""
    entries = _catalog_items(catalog)
    names = {p["pkey"]: p for p in links.products(catalog)}
    shops: Dict[str, Dict[str, Any]] = {}
    skipped: Dict[str, List[Dict[str, Any]]] = {k: [] for k in tm.SKIP_LABEL}
    for r in _waiting(cur):
        p, entry = names.get(r["pkey"]), entries.get(r["pkey"])
        if not p or not entry:
            continue
        item = {
            "id": r["id"], "name": f"{p['brand']} {p['name']}".strip(), "kind_label": p["kind_label"], "title": r["title"],
            "shop": r["shop"], "url": r["url"], "image": r["image"], "price": r["price_min"], "sold": r["sold"],
            "commission": r["commission"] if r["commission"] or r["comm_known"] else None,
            "note": tm.price_note(tm.price_ref(entry["item"], entry["kind"]), r["price_min"]),
        }
        if r["why"]:
            skipped[r["why"]].append(item)
            continue
        s = shops.setdefault(r["shop_key"], {"key": r["shop_key"], "shop": r["shop"], "sold": 0, "items": []})
        s["items"].append(item)
        s["sold"] += r["sold"] or 0
    for rows in skipped.values():
        rows.sort(key=lambda i: (-(i["sold"] or 0), i["name"]))
    return {
        "shops": sorted(shops.values(), key=lambda s: (-s["sold"], s["shop"].lower())),
        "skipped": [{"why": k, "label": tm.SKIP_LABEL[k], "items": v} for k, v in skipped.items() if v],
    }


def answer_shop(shop: str, action: str) -> Dict[str, int]:
    """One answer for a whole shop. trust: what waits from it goes up (now, or the next night when
    the day's calls are used up) and later listings that pass the checks go up alone. block: its
    listings leave the queue and are not proposed again. undo: as before the answer, links made by
    it taken down."""
    name = " ".join(str(shop or "").split())[:120]
    key = shop_key(name)
    if not key:
        raise FeedError("chưa rõ tên shop")
    if action == "trust" and not api_key():
        raise FeedError("chưa có khoá API ACCESSTRADE để tạo link — thêm SMASHPAY_ACCESSTRADE_API_KEY ở Botkeep → Environment")
    with db_cursor() as cur:
        ensure_tables(cur)
        st = _read_state(cur)
        lists = {k: [s for s in st[k] if shop_key(s) != key] for k in ("trusted_shops", "blocked_shops")}
        was = next((k for k in lists if len(lists[k]) != len(st[k])), "")
        if action == "trust":
            for r in _waiting(cur):
                if r["shop_key"] == key and not r["why"]:
                    cur.execute("UPDATE advisor_tiktok_candidates SET status = 'accepted', answered = ?, decided_at = ? WHERE id = ?", (key, now_text(), r["id"]))
            lists["trusted_shops"].append(name)
        elif action == "block":
            cur.execute("SELECT id, shop FROM advisor_tiktok_candidates WHERE status = 'candidate'")
            for r in cur.fetchall():
                if shop_key(r["shop"]) == key:
                    cur.execute("UPDATE advisor_tiktok_candidates SET status = 'rejected', answered = ?, decided_at = ? WHERE id = ?", (key, now_text(), r["id"]))
            lists["blocked_shops"].append(name)
        else:
            back = st["answers"].pop(key, {}).get("was", "")
            if back in lists:
                lists[back].append(name)
            rows = links.all_rows(cur)
            cur.execute("SELECT id, pkey, product_id, status FROM advisor_tiktok_candidates WHERE answered = ? AND status IN ('accepted', 'approved', 'rejected')", (key,))
            for r in cur.fetchall():
                if r["status"] == "approved" and (rows.get(r["pkey"]) or {}).get("product_id") == r["product_id"]:
                    links.remove(cur, r["pkey"])
                cur.execute("UPDATE advisor_tiktok_candidates SET status = 'candidate', answered = '', decided_at = NULL WHERE id = ?", (r["id"],))
        if action != "undo":
            st["answers"].pop(key, None)
            st["answers"][key] = {"was": was}
            st["answers"] = dict(list(st["answers"].items())[-100:])
        st.update({k: v[-100:] for k, v in lists.items()})
        _write_state(cur, st)
    return make_accepted(key, MAX_LINKS_PER_ANSWER) if action == "trust" else {"added": 0, "later": 0}


def make_accepted(key: str = "", most: int = 100) -> Dict[str, int]:
    """Links for the listings the site owner said yes to, best seller first. later = still to do."""
    with db_cursor() as cur:
        live = links.live_links(cur)
        cur.execute("SELECT * FROM advisor_tiktok_candidates WHERE status = 'accepted' ORDER BY COALESCE(sold, 0) DESC, id")
        rows = [dict(r) for r in cur.fetchall()]
    rows = [r for r in rows if r["pkey"] not in live and (not key or r["answered"] == key)]
    added, done = 0, set()
    for i, r in enumerate(rows):
        if r["pkey"] in done:
            continue
        if added >= most:
            return {"added": added, "later": len(rows) - i}
        try:
            if _approve(r["pkey"], {"url": r["url"], "product_id": r["product_id"], "title": r["title"], "shop": r["shop"]}, "auto"):
                added += 1
                done.add(r["pkey"])
        except FeedError:
            return {"added": added, "later": len(rows) - i}
    return {"added": added, "later": 0}


MAX_TRUST_FOLLOWUPS = 40


def decide(cand_id: int, action: str, trust_shop: bool = False) -> int:
    """The site owner's answer about one listing (keep = "Xem lại": ask about a listing the app
    skipped). Opens its own short database cursors: the affiliate link is made over the network
    with no write lock held."""
    with db_cursor() as cur:
        ensure_tables(cur)
        cur.execute("SELECT * FROM advisor_tiktok_candidates WHERE id = ?", (cand_id,))
        row = cur.fetchone()
        row = dict(row) if row else None
        if not row:
            raise FeedError("không tìm thấy sản phẩm này trong hàng chờ")
        if action == "reject":
            cur.execute("UPDATE advisor_tiktok_candidates SET status = 'rejected', decided_at = ? WHERE id = ?", (now_text(), cand_id))
            return 0
        if action == "keep":
            cur.execute("UPDATE advisor_tiktok_candidates SET kept = 1 WHERE id = ?", (cand_id,))
            return 0
        if not api_key():
            raise FeedError("chưa có khoá API ACCESSTRADE để tạo link — thêm SMASHPAY_ACCESSTRADE_API_KEY ở Botkeep → Environment")
        if trust_shop and row["shop"]:
            st = settings(cur)
            save_settings(cur, trusted_shops=st["trusted_shops"] + [row["shop"]])
    if not _approve(row["pkey"], {"url": row["url"], "product_id": row["product_id"], "title": row["title"], "shop": row["shop"]}, "approved"):
        raise FeedError("ACCESSTRADE báo sản phẩm này không còn trong chiến dịch")
    return _approve_trusted_shop([row["shop"]]) if trust_shop and row["shop"] else 0


def _approve_trusted_shop(shops: List[str]) -> int:
    """Shops the site owner trusts: their listings in the queue that failed only the shop check go
    up without another tap each, the best seller first; the day's calls used up = the rest go up
    on the next day's run."""
    names = {"".join(tm.fold_words(s)) for s in shops if s} - {""}
    with db_cursor() as cur:
        live = links.live_links(cur)
        cur.execute("SELECT * FROM advisor_tiktok_candidates WHERE status = 'candidate' ORDER BY score DESC, COALESCE(sold, 0) DESC, id")
        rows = [dict(r) for r in cur.fetchall()]
    done, seen = 0, set()
    for r in rows:
        if "".join(tm.fold_words(r["shop"])) not in names:
            continue
        if r["pkey"] in live or r["pkey"] in seen or done >= MAX_TRUST_FOLLOWUPS:
            continue
        try:
            checks = json.loads(r["checks"])
        except (TypeError, ValueError):
            continue
        if not all(c.get("ok") is True for c in checks if c.get("key") != "shop"):
            continue
        try:
            if _approve(r["pkey"], {"url": r["url"], "product_id": r["product_id"], "title": r["title"], "shop": r["shop"]}, "auto"):
                done += 1
                seen.add(r["pkey"])
        except FeedError:
            break
    return done


def overview(cur) -> Dict[str, Any]:
    st = _read_state(cur)
    return {
        "key": bool(api_key()),
        "search": bool(st["search"]),
        "trusted_shops": list(st["trusted_shops"]),
        "blocked_shops": list(st["blocked_shops"]),
        "last_run": st.get("last_run") or "",
        "last": st.get("last") or {},
        "calls_today": _calls_today(cur),
        "daily_calls": daily_calls(),
        "running": _lock.locked(),
    }


def from_product_link(pkey: str, product_url: str) -> bool:
    """The site owner pasted a TikTok product page (not an affiliate link): make the affiliate
    link now and keep the page so the app can renew it. False when there is no key."""
    if not api_key():
        return False
    try:
        url = make_link(product_url)
    except FeedError as exc:
        raise links.LinkError(f"Chưa tạo được link: {exc}.") from None
    if not url:
        raise links.LinkError("ACCESSTRADE báo sản phẩm này không thuộc chiến dịch TikTok Shop.")
    with db_cursor() as cur:
        links.store(cur, pkey, url, today().isoformat(), source="manual", product_url=product_url)
    return True
