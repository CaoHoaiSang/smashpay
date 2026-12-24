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
   listing is judged by tiktok_match.judge; the best one that passes every check goes up on its own
   (switch "Tự duyệt", on by default), the others wait in the site owner's queue with the reasons;
3. check: a link put up by the app is looked up again every week; gone twice or out of stock or
   its price left the band → taken down, the product is searched again;
4. a listing waiting in the queue whose shop the site owner trusts by now goes up by itself.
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
MAX_QUEUE_PER_PRODUCT = 3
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


def _read_state(cur) -> Dict[str, Any]:
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (STATE_KEY,))
    row = cur.fetchone()
    try:
        data = json.loads(row["value"]) if row else {}
    except (TypeError, ValueError):
        data = {}
    data.setdefault("auto_approve", True)
    data.setdefault("trusted_shops", [])
    data.setdefault("searched", {})
    return data


def _write_state(cur, data: Dict[str, Any]) -> None:
    cur.execute(
        "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (STATE_KEY, json.dumps(data, ensure_ascii=False)),
    )


def settings(cur) -> Dict[str, Any]:
    st = _read_state(cur)
    return {"auto_approve": bool(st["auto_approve"]), "trusted_shops": list(st["trusted_shops"])}


def save_settings(cur, auto_approve: Optional[bool] = None, trusted_shops: Optional[List[str]] = None) -> None:
    st = _read_state(cur)
    if auto_approve is not None:
        st["auto_approve"] = bool(auto_approve)
    if trusted_shops is not None:
        clean = []
        for s in trusted_shops:
            s = " ".join(str(s or "").split())[:120]
            if s and s.lower() not in {x.lower() for x in clean}:
                clean.append(s)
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
    cur.execute("SELECT product_id, status FROM advisor_tiktok_candidates WHERE pkey = ?", (pkey,))
    known = {r["product_id"]: r["status"] for r in cur.fetchall()}
    kept = 0
    for c in found:
        if c["reject"] or known.get(c["id"]) in ("rejected", "gone"):
            continue
        if kept >= MAX_QUEUE_PER_PRODUCT:
            break
        kept += 1
        cur.execute(
            """
            INSERT INTO advisor_tiktok_candidates
                (pkey, product_id, title, shop, url, image, price_min, price_max, commission, sold, in_stock, checks, auto, score, status, found_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'candidate', ?)
            ON CONFLICT(pkey, product_id) DO UPDATE SET
                title = excluded.title, shop = excluded.shop, url = excluded.url, image = excluded.image,
                price_min = excluded.price_min, price_max = excluded.price_max, commission = excluded.commission,
                sold = excluded.sold, in_stock = excluded.in_stock, checks = excluded.checks,
                auto = excluded.auto, score = excluded.score
            """,
            (
                pkey, c["id"], c["title"], c["shop"], c["url"], c["image"], c["price_min"], c["price_max"],
                c["commission"], c["sold"], 1 if c["in_stock"] else 0, json.dumps(c["checks"], ensure_ascii=False),
                1 if c["auto"] else 0, c["score"], now_text(),
            ),
        )


def _judge_all(entry: Dict[str, Any], products: List[Dict[str, Any]], trusted: List[str]) -> List[Dict[str, Any]]:
    out = []
    for p in products:
        verdict = tm.judge(entry["item"], entry["kind"], p, trusted)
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
                found = _judge_all(entry, search(entry["keywords"]), st["trusted_shops"])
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
            # 3. listings already in the queue from a shop the site owner trusts by now
            if st["auto_approve"] and st["trusted_shops"]:
                summary["auto"] += _approve_trusted_shop(st["trusted_shops"])
            # 4. find products without a live link, most clicked first
            with db_cursor() as cur:
                live = links.live_links(cur)
            todo = [k for k in wanted if k not in live]
            todo.sort(key=lambda k: -(clicks.get(links.click_id(wanted[k]["kind"], wanted[k]["item"]), 0)))
            for pkey in todo:
                last = st["searched"].get(pkey)
                if last and links.age_days(last, day) < SEARCH_EVERY_DAYS:
                    continue
                entry = wanted[pkey]
                found = _judge_all(entry, search(entry["keywords"]), st["trusted_shops"])
                summary["searched"] += 1
                st["searched"][pkey] = day.isoformat()
                with db_cursor() as cur:
                    ensure_tables(cur)
                    cur.execute("SELECT product_id FROM advisor_tiktok_candidates WHERE pkey = ? AND status IN ('rejected', 'gone')", (pkey,))
                    refused = {r["product_id"] for r in cur.fetchall()}
                    _save_candidates(cur, pkey, found)
                best = next((c for c in found if c["auto"] and c["id"] not in refused), None)
                if best and st["auto_approve"]:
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


MAX_TRUST_FOLLOWUPS = 40


def decide(cand_id: int, action: str, trust_shop: bool = False) -> int:
    """The site owner's one tap in the queue. Opens its own short database cursors: the
    affiliate link is made over the network with no write lock held."""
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
        "auto_approve": bool(st["auto_approve"]),
        "trusted_shops": list(st["trusted_shops"]),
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
