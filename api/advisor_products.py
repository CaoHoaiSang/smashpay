"""Tư vấn tự cập nhật sản phẩm mới (19/12/2026): storage, page reading, Gemini, the daily job.

The rules (what counts as proof, the score, when a product is approved on its own) are in
advisor_feed.py (pure). Here:

- advisor_products: every product proposed after the hand-checked advisor_catalog.json
  (status candidate / approved / rejected / retired, the checks shown to the owner).
- read_page(): the server reads a brand page itself (https only, never a marketplace, never a
  private address, 1.5 MB, 12 s) — that page, not the model, is the proof.
- gemini(): Google Gemini over plain HTTPS (urllib, no library). Key only in the environment
  (SMASHPAY_GEMINI_API_KEY); model(s) in SMASHPAY_GEMINI_MODEL (comma list). Without a key
  everything still works: the research file is checked against brand pages, and the owner
  reviews by hand. Only product questions are ever sent — no user, group or player data.
- run_once(): the day's job (chủ web 19/12/2026: every brand, every product, spread over the
  week). Brands are shared over the 7 weekdays (feed.assign_days); each day reads that day's
  brands' product lists in full (following "Sau ›"), asks Gemini to name the models on each
  page and pick each model's own link from the page's links, checks every new candidate, and
  reads again every product of those brands checked more than 6 days ago — so nothing is more
  than a week old. Daily Gemini budget (SMASHPAY_GEMINI_DAILY_CALLS, default 100; a 429 stops
  the day). robots.txt is honoured and a site is read at most once every 1.5 s.
- catalog(): advisor_catalog.json + approved products, for the recommend code.
"""

import hashlib
import ipaddress
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import advisor
import advisor_feed as feed
from database import db_cursor
from monetization import feature_on

SWITCH = "advisor_feed"  # /quan-tri → Cài đặt: off = the daily job reads nothing, asks Gemini nothing

RESEARCH_PATH = Path(__file__).resolve().parent.parent / "advisor_candidates.json"
# Every brand's product lists (19/12/2026: 66 brands, researched page by page) — the shop's
# list where shopvnb.com has the brand, else the brand's own site.
SOURCES_PATH = Path(__file__).resolve().parent.parent / "advisor_sources.json"
LISTS_KEY = "advisor_feed_lists"
SETTINGS_KEY = "advisor_feed"
STATE_KEY = "advisor_feed_state"
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODELS = ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-2.5-flash")
# Every brand is read once a week, one share of the brands a day (chủ web 19/12/2026: spread
# the calls over 7 days instead of one big day). The daily budget is the free tier's share;
# a 429 from Gemini stops the day early.
DAILY_CALLS = 100
CALL_GAP_SECONDS = 8
MAX_LIST_PAGES = 40  # pages followed in one product list per day (Yonex rackets at shopvnb: ~26)
HOST_GAP_SECONDS = 3.0  # one read of the same site every 3 s at most
BUSY_PAUSE_SECONDS = 6 * 3600  # a site that answers 429 / 503 is left alone for 6 hours
ROBOTS_AGENT = "SmashPayAdvisor"
MAX_PAGE_BYTES = 1_500_000
PAGE_TIMEOUT = 12
PAGE_DEADLINE = 30
MAX_PAGES = 200
# What a model may not set by itself: prices shown as "Giá tham khảo" and the pick for
# players with arm pain (19/12/2026 review). The research file and the owner still can.
MODEL_ONLY_SKIP = ("price_vnd", "price_vnd_per_set", "price_vnd_per_tube", "arm_friendly")
CHECKS_PER_RUN = 600
# The lists are read every week (new models, prices, what is no longer sold); a product's own
# page (specs) again every 4 weeks, on its brand's day.
RECHECK_DAYS = 27
STALE_DAYS = 30  # a brand with no list page (research file only)
PRICE_KEYS = ("price_vnd", "price_vnd_per_set", "price_vnd_per_tube")
USER_AGENT = "Mozilla/5.0 (compatible; SmashPayAdvisor/1.0; +https://smashpay.bot-keep.xyz)"

# Pages besides the brands' own sites that count as proof (owner can edit in /quan-tri).
# shopvnb.com: the Vietnamese badminton specialist the hand-checked catalog was built from;
# not a marketplace.
DEFAULT_TRUSTED = ["shopvnb.com"]

# Product lists to read (the owner can change the list through the settings API).
def _default_pages() -> List[Dict[str, Any]]:
    try:
        rows = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
    return rows if isinstance(rows, list) else []


DEFAULT_PAGES = _default_pages()

_lock = threading.Lock()
_cache: Dict[str, Any] = {"key": None, "data": None, "at": 0.0}
_version = {"n": 0}


class FeedError(Exception):
    pass


class QuotaError(FeedError):
    pass


def now_vn() -> datetime:
    return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None)


def now_text() -> str:
    return now_vn().strftime("%Y-%m-%d %H:%M:%S")


def api_key() -> str:
    return (os.environ.get("SMASHPAY_GEMINI_API_KEY") or "").strip()


def daily_calls() -> int:
    try:
        n = int((os.environ.get("SMASHPAY_GEMINI_DAILY_CALLS") or "").strip() or DAILY_CALLS)
    except ValueError:
        n = DAILY_CALLS
    return max(1, min(n, 1000))


def models() -> List[str]:
    raw = (os.environ.get("SMASHPAY_GEMINI_MODEL") or "").strip()
    picked = [m.strip() for m in raw.split(",") if re.fullmatch(r"[a-z0-9.\-]{3,60}", m.strip())]
    return picked or list(DEFAULT_MODELS)


# ---------- settings and state (app_settings) ----------

def _read(cur, key: str) -> Dict[str, Any]:
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
    row = cur.fetchone()
    try:
        data = json.loads(row["value"]) if row else {}
    except (TypeError, ValueError):
        data = {}
    return data if isinstance(data, dict) else {}


def _write(cur, key: str, value: Dict[str, Any]) -> None:
    cur.execute(
        """INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', 'localtime'))
           ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
        (key, json.dumps(value, ensure_ascii=False)),
    )


def settings(cur) -> Dict[str, Any]:
    raw = _read(cur, SETTINGS_KEY)
    pages = []
    for p in raw.get("pages") if isinstance(raw.get("pages"), list) else DEFAULT_PAGES:
        if isinstance(p, dict) and p.get("kind") in feed.KINDS and str(p.get("url") or "").startswith("https://"):
            brand = feed.brand_name(p.get("brand")) or feed.brand_name(feed.domain(p["url"]).split(".")[0]) or ""
            pages.append({"brand": brand, "kind": p["kind"], "url": str(p["url"])[:300], **_paging(p)})
    trusted = [d for d in (raw.get("trusted") if isinstance(raw.get("trusted"), list) else DEFAULT_TRUSTED) if isinstance(d, str) and re.fullmatch(r"[a-z0-9.\-]{3,80}", d)]
    return {"auto": raw.get("auto", True) is not False, "pages": pages[:MAX_PAGES], "trusted": trusted[:40]}


def _paging(p: Dict[str, Any]) -> Dict[str, Any]:
    """How a list goes on to its next page when it has no "Sau ›" link: ?page=N or &offset=N,
    and about how many pages it has (est) — the week is balanced on that."""
    out: Dict[str, Any] = {}
    if p.get("paged") in ("page", "offset", "shopify"):
        out["paged"] = p["paged"]
        if p["paged"] == "shopify" and p.get("vnd"):
            out["vnd"] = True
        if p["paged"] == "offset":
            out["step"] = max(1, min(int(p.get("step") or 12), 100))
    try:
        out["est"] = max(1, min(int(p.get("est") or 1), MAX_LIST_PAGES))
    except (TypeError, ValueError):
        out["est"] = 1
    return out


def schedule(conf: Dict[str, Any]) -> Dict[str, int]:
    """Brand → weekday it is read on (0 = Monday), balanced on the lists' sizes."""
    per_brand: Dict[str, int] = {}
    for p in conf["pages"]:
        key = p.get("brand") or feed.domain(p["url"])
        per_brand[key] = per_brand.get(key, 0) + int(p.get("est") or 1)
    return feed.assign_days(per_brand)


def pages_for_day(conf: Dict[str, Any], weekday: int) -> List[Dict[str, Any]]:
    days = schedule(conf)
    return [p for p in conf["pages"] if days.get(p.get("brand") or feed.domain(p["url"])) == weekday]


def save_settings(cur, auto: Optional[bool], pages: Optional[List[Dict[str, Any]]], trusted: Optional[List[str]]) -> Dict[str, Any]:
    current = settings(cur)
    if auto is not None:
        current["auto"] = bool(auto)
    if pages is not None:
        clean = []
        for p in pages:
            url = str((p or {}).get("url") or "").strip()
            kind = str((p or {}).get("kind") or "")
            brand = feed.brand_name((p or {}).get("brand")) or ""
            if kind in feed.KINDS and url.startswith("https://") and not feed.is_marketplace(url):
                clean.append({"brand": brand, "kind": kind, "url": url[:300], **_paging(p or {})})
        current["pages"] = clean[:MAX_PAGES]
    if trusted is not None:
        current["trusted"] = [d.strip().lower().removeprefix("www.") for d in trusted if re.fullmatch(r"[a-z0-9.\-]{3,80}", d.strip().lower())][:40]
    _write(cur, SETTINGS_KEY, current)
    return current


def state(cur) -> Dict[str, Any]:
    data = _read(cur, STATE_KEY)
    day = now_vn().strftime("%Y-%m-%d")
    if data.get("day") != day:
        data["day"], data["calls"] = day, 0
    return data


# ---------- reading a brand page ----------

class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.port not in (None, 443):
        raise FeedError("chỉ đọc trang https")
    if feed.is_marketplace(url):
        raise FeedError("không đọc trang sàn thương mại điện tử")
    try:
        infos = socket.getaddrinfo(parsed.hostname, 443, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise FeedError("không tìm thấy trang") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            raise FeedError("địa chỉ không được phép")


_robots: Dict[str, Tuple[float, RobotFileParser]] = {}
_last_hit: Dict[str, float] = {}


def _robots_for(host: str) -> RobotFileParser:
    """The site's robots.txt (kept a day). Unreachable or 5xx = stay away (RFC 9309)."""
    cached = _robots.get(host)
    if cached and time.time() - cached[0] < 86400:
        return cached[1]
    rp = RobotFileParser()
    try:
        status, body = _get(f"https://{host}/robots.txt")
        if status == 200:
            rp.parse(body.splitlines())
        elif 400 <= status < 500:
            rp.allow_all = True
        else:
            rp.disallow_all = True
    except FeedError:
        rp.disallow_all = True
    _robots[host] = (time.time(), rp)
    return rp


def _polite(url: str) -> None:
    """Honour robots.txt and wait between two reads of the same site (at least
    HOST_GAP_SECONDS, or the site's Crawl-delay up to 10 s)."""
    host = urlparse(url).hostname or ""
    rp = _robots_for(host)
    if not rp.can_fetch(ROBOTS_AGENT, url):
        raise FeedError("robots.txt của trang không cho đọc")
    try:
        delay = float(rp.crawl_delay(ROBOTS_AGENT) or 0)
    except (TypeError, ValueError):
        delay = 0.0
    gap = max(HOST_GAP_SECONDS, min(delay, 10.0))
    wait = _last_hit.get(host, 0.0) + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.monotonic()


class SiteBusy(FeedError):
    """The site asked us to slow down: nothing about the product is wrong."""


_busy: Dict[str, float] = {}


def read_html(url: str) -> Tuple[int, str]:
    """(HTTP status, raw html) of a page the server may read."""
    _check_url(url)  # refuse before even asking the site for its robots.txt
    host = urlparse(url).hostname or ""
    if _busy.get(host, 0.0) > time.monotonic():
        raise SiteBusy("trang đang bận, đọc lại sau")
    _polite(url)
    status, html = _get(url)
    if status in (429, 503):
        _busy[host] = time.monotonic() + BUSY_PAUSE_SECONDS
        raise SiteBusy("trang đang bận, đọc lại sau")
    return status, html


def read_page(url: str) -> Tuple[int, str]:
    """(HTTP status, folded page text). Raises FeedError when the page cannot be read."""
    status, html = read_html(url)
    return status, feed.page_text(html)


def _get(url: str) -> Tuple[int, str]:
    status, body, charset = get_bytes(url, "text/html", MAX_PAGE_BYTES)
    return status, body.decode(charset or "utf-8", errors="replace")


def get_bytes(url: str, accept: str, limit: int) -> Tuple[int, bytes, str]:
    """(HTTP status, at most `limit` bytes, charset) — the one place the feed talks to a site
    (https only, no private address, no marketplace, a whole-read deadline)."""
    _check_url(url)
    opener = urllib.request.build_opener(_SafeRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "vi,en;q=0.8"})
    try:
        with opener.open(request, timeout=PAGE_TIMEOUT) as res:
            # A whole-page deadline too: the timeout above is per read, so a page sent a few
            # bytes at a time would otherwise hold the job (19/12/2026 review).
            deadline = time.monotonic() + PAGE_DEADLINE
            chunks, size = [], 0
            read = getattr(res, "read1", res.read)
            while size <= limit:
                if time.monotonic() > deadline:
                    raise FeedError("trang tải quá lâu")
                chunk = read(65536)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            if size > limit and limit != MAX_PAGE_BYTES:
                raise FeedError("tệp quá lớn")
            body = b"".join(chunks)[:limit]
            return res.status, body, res.headers.get_content_charset() or ""
    except urllib.error.HTTPError as exc:
        return exc.code, b"", ""
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise FeedError("không đọc được trang") from exc


def _free(cur) -> None:
    """Commit what this cursor wrote so far, so no write lock is held during a network call
    (every other write of the app waits for it — 19/12/2026 review)."""
    if cur.connection.in_transaction:
        cur.connection.commit()


# ---------- Gemini ----------

def gemini(cur, prompt: str) -> Any:
    """One JSON answer from Gemini, counted against the weekly budget."""
    key = api_key()
    if not key:
        raise FeedError("chưa có khoá Gemini")
    st = state(cur)
    if int(st.get("calls") or 0) >= daily_calls():
        raise QuotaError("hết lượt gọi Gemini của hôm nay")
    order = [st["model"]] + models() if st.get("model") in models() else models()
    body = json.dumps(
        {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 8192, "responseMimeType": "application/json"},
        }
    ).encode()
    last = "Gemini không trả lời"
    for model in dict.fromkeys(order):
        request = urllib.request.Request(
            f"{API_ROOT}/{model}:generateContent",
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        st["calls"] = int(st.get("calls") or 0) + 1
        _write(cur, STATE_KEY, st)
        _free(cur)  # never hold the database's write lock through a network call
        try:
            with urllib.request.urlopen(request, timeout=90) as res:
                data = json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise QuotaError("Gemini báo hết hạn mức (429)") from exc
            if exc.code in (400, 404):
                last = f"mô hình {model} không dùng được ({exc.code})"
                continue
            raise FeedError(f"Gemini lỗi {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise FeedError("không gọi được Gemini") from exc
        st["model"] = model
        _write(cur, STATE_KEY, st)
        parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        text = re.sub(r"^```(?:json)?|```$", "", text).strip()
        try:
            return json.loads(text)
        except ValueError as exc:
            raise FeedError("Gemini trả lời không đúng JSON") from exc
    raise FeedError(last)


FIELD_HELP = {
    "racket": 'brand, model, weights (list of "3U"/"4U"/"5U"/"6U"), balance ("head_light"|"even"|"slightly_head_heavy"|"head_heavy"), '
    'flex ("flexible"|"medium"|"stiff"|"extra_stiff"), max_tension_lbs (int), levels (subset of "new","casual","intermediate","advanced"), '
    'styles (subset of "attack","defense","allround","control"), formats (subset of "doubles","singles"), arm_friendly (bool)',
    "string": 'brand, model, gauge_mm (number), traits (subset of "durable","repulsion","sound","control","hold")',
    "shoe": 'brand, model, traits (subset of "cushion","stability","light","durable","wide_fit")',
    "shuttle": 'brand, model, grade ("training"|"club"|"tournament")',
}


def discovery_prompt(kind: str, url: str, text: str, links: Optional[List[Tuple[str, str]]] = None) -> str:
    link_lines = "\n".join(f"{t} -> {u}" for t, u in (links or [])[:400])
    return (
        f"Below is the visible text of a badminton product list page {url}, then the links on that page.\n"
        f"List every {kind} model named on this page. Use ONLY this page; never add models from memory. "
        "Skip colourways, junior sizes, bags, grips and other accessories.\n"
        f"Return a JSON array; each item has: kind (\"{kind}\"), {FIELD_HELP[kind]}, "
        "note_vi (one short plain Vietnamese sentence about who it suits, no hype, no prices, no links), "
        "released (\"YYYY\" or \"YYYY-MM\" if the page says, else \"\"), "
        "official_url (copy EXACTLY the link from LINKS that opens this model's own page; \"\" if there is none), "
        f"{PRICE_FIELD[kind]} (the price in VND this page shows for it, a number; null if none).\n"
        "Unknown fields = null. Do not guess numbers or specs the page does not state; levels/styles may be your judgement from the stated specs.\n\n"
        f"LINKS:\n{link_lines or '(none)'}\n\nPAGE TEXT:\n{text[:50000]}"
    )


PRICE_FIELD = {"racket": "price_vnd", "string": "price_vnd_per_set", "shoe": "price_vnd", "shuttle": "price_vnd_per_tube"}


def enrich_prompt(item: Dict[str, Any], text: str) -> str:
    return (
        f"Below is the visible text of the official page for the badminton {item['kind']} \"{item['brand']} {item['model']}\".\n"
        f"Return one JSON object with: {FIELD_HELP[item['kind']]}, note_vi (one short plain Vietnamese sentence), released.\n"
        "Only use what the text states; unknown = null. Never use marketplace data.\n\n"
        f"PAGE TEXT:\n{text[:40000]}"
    )


# ---------- storage ----------

def _bump() -> None:
    _version["n"] += 1


def _known_keys(cur) -> set:
    static = advisor.load_catalog()
    keys = {feed.product_key(x.get("brand"), x.get("model")) for kind in feed.KINDS.values() for x in static.get(kind) or []}
    return keys


def add_candidate(cur, raw: Any, source: str) -> Optional[int]:
    """Store a proposed product (or remember why it can never be used). None = already known."""
    item, problems = feed.clean_candidate(raw)
    if item is None:
        return None
    pkey = feed.product_key(item["brand"], item["model"])
    cur.execute("SELECT id FROM advisor_products WHERE pkey = ?", (pkey,))
    if cur.fetchone():
        return None
    fail = feed.hard_fail(item, problems, _known_keys(cur))
    if fail == "Đã có trong danh sách sản phẩm.":
        return None
    status = "rejected" if fail else "candidate"
    cur.execute(
        """INSERT INTO advisor_products (pkey, kind, data, status, source, reason, problems, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (pkey, item["kind"], json.dumps(item, ensure_ascii=False), status, source, fail, json.dumps(problems, ensure_ascii=False), now_text()),
    )
    _bump()
    return int(cur.lastrowid)


def import_research(cur) -> int:
    """advisor_candidates.json (researched by hand / by Grok, 19/12/2026) — candidates like any other."""
    try:
        rows = json.loads(RESEARCH_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    added = 0
    for raw in rows if isinstance(rows, list) else []:
        if add_candidate(cur, raw, "research"):
            added += 1
    return added


def check_one(cur, row, use_gemini: bool) -> Dict[str, Any]:
    """Read the official page, compare, score, decide. The owner's own decisions are kept."""
    item = json.loads(row["data"])
    problems = json.loads(row["problems"] or "[]")
    trusted = settings(cur)["trusted"]
    # The brand's own page first; else a page on a domain the owner trusts.
    pages = [u for u in [item.get("official_url")] + list(item.get("sources") or []) if u]
    official = next((u for u in pages if feed.is_official(u, item.get("brand", ""), trusted)), pages[0] if pages else "")
    evidence = None
    page_ok = False
    note = ""
    text = ""
    listing = official in {p["url"] for p in settings(cur)["pages"]}
    if official and feed.is_official(official, item.get("brand", ""), trusted):
        _free(cur)
        try:
            status, text = read_page(official)
            page_ok = status == 200 and bool(text.strip())
            note = "" if page_ok else f"trang hãng trả {status}"
        except SiteBusy:
            raise  # nothing learnt: the product waits for the next run, unchanged
        except FeedError as exc:
            note = str(exc)
        if page_ok:
            stated = {k: v for k, v in feed.page_specs(item.get("kind"), text).items() if item.get(k) in (None, "", [])}
            derived = feed.derive_fit({**item, **stated})
            if stated or derived.get("derived") != item.get("derived"):
                cleaned, again = feed.clean_candidate(derived)
                if cleaned:
                    item, problems = cleaned, again
            evidence = feed.page_evidence(item, text)
            evidence["where"] = feed.domain(official)
            missing = [p for p in problems if p.startswith("thiếu")]
            if use_gemini and missing and evidence.get("name"):
                try:
                    extra, _ = feed.clean_candidate({**item, **_dict(gemini(cur, enrich_prompt(item, text))), "kind": item["kind"], "brand": item["brand"], "model": item["model"]})
                    if extra:
                        for key, value in extra.items():
                            if key in MODEL_ONLY_SKIP:
                                continue
                            if value not in (None, "", []) and item.get(key) in (None, "", []):
                                item[key] = value
                        item, problems = feed.clean_candidate(item)
                        evidence = {**feed.page_evidence(item, text), "where": feed.domain(official)}
                except FeedError:
                    pass
    elif official:
        note = "chưa có trang chính hãng hay trang tin cậy để đối chiếu"
    else:
        note = "chưa có link để đối chiếu"
    if evidence is not None and listing:
        # A brand's list of products names many models: it proves the model exists, not its
        # specs, so it never approves by itself.
        evidence["listing"] = True
        note = note or "trang danh sách sản phẩm, chưa có trang riêng của mẫu này"
    value, checks = feed.score(item, problems, page_ok, evidence, trusted)
    if note:
        checks.insert(0, {"ok": False, "text": note[0].upper() + note[1:]})
    decided = feed.decide(item, value, evidence, settings(cur)["auto"]) if row["status"] == "candidate" and not row["reviewed_at"] else row["status"]
    cur.execute(
        """UPDATE advisor_products SET data = ?, problems = ?, score = ?, checks = ?, status = ?, checked_at = ?,
               page_ok_at = CASE WHEN ? THEN ? ELSE page_ok_at END,
               auto = CASE WHEN ? = 'approved' AND status = 'candidate' THEN 1 ELSE auto END
           WHERE id = ?""",
        (
            json.dumps(item, ensure_ascii=False),
            json.dumps(problems, ensure_ascii=False),
            value,
            json.dumps(checks, ensure_ascii=False),
            decided,
            now_text(),
            1 if page_ok else 0,
            now_text(),
            decided,
            row["id"],
        ),
    )
    _bump()
    return {"id": row["id"], "status": decided, "score": value}


def _dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return value if isinstance(value, dict) else {}


def _lists() -> Dict[str, Any]:
    with db_cursor() as cur:
        return _read(cur, LISTS_KEY)


def _save_lists(data: Dict[str, Any]) -> None:
    with db_cursor() as cur:
        _write(cur, LISTS_KEY, data)


def _read_list_page(page: Dict[str, Any], url: str, html: str, links: List[Tuple[str, str]], summary: Dict[str, Any]) -> List[str]:
    """One Gemini call: the models on this page. Prices count only when the page shows them; a
    product link only when it is one of the page's own links. Returns the products' keys."""
    allowed = {u for _, u in links}
    prices = feed.page_prices(html)
    today = now_vn().strftime("%Y-%m-%d")
    keys: List[str] = []
    with db_cursor() as cur:
        shown = feed.product_links(links, page.get("brand") or "")
        found = gemini(cur, discovery_prompt(page["kind"], url, feed.visible_text(html), shown))
        for raw in found if isinstance(found, list) else []:
            if not isinstance(raw, dict):
                continue
            raw["kind"] = page["kind"]
            raw.pop("arm_friendly", None)
            for key in PRICE_KEYS:
                if raw.get(key) not in (None, "", []) and not feed.price_confirmed(raw.get(key), prices):
                    raw.pop(key, None)
            if str(raw.get("official_url") or "") not in allowed:
                raw["official_url"] = ""
            raw["sources"] = [url]
            if not raw.get("brand") and page.get("brand"):
                raw["brand"] = page["brand"]
            raw["list"], raw["listed_at"] = page["url"], today
            item, _ = feed.clean_candidate(raw)
            if not item:
                continue
            keys.append(feed.product_key(item["brand"], item["model"]))
            if add_candidate(cur, raw, "gemini"):
                summary["added"] += 1
            else:
                _refresh_known(cur, item, today)
    return keys


def _refresh_known(cur, item: Dict[str, Any], today: str) -> None:
    """A product already known shows up in its list again: still sold; its price as the page
    shows it now."""
    cur.execute("SELECT id, data FROM advisor_products WHERE pkey = ? AND status IN ('candidate', 'approved')", (feed.product_key(item["brand"], item["model"]),))
    row = cur.fetchone()
    if not row:
        return
    data = json.loads(row["data"])
    field = PRICE_FIELD.get(data.get("kind"), "")
    if field and item.get(field):
        data[field] = item[field]
    data["listed_at"] = today
    data.setdefault("list", item.get("list") or "")
    data.pop("missing", None)
    cur.execute("UPDATE advisor_products SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), row["id"]))
    _bump()


def _mark_listed(list_url: str, keys: set) -> None:
    """After a whole list was read: what is no longer in it gets one more miss; two misses in a
    row and it leaves the recommendations (shown to the owner as "không còn trên trang")."""
    today = now_vn().strftime("%Y-%m-%d")
    with db_cursor() as cur:
        cur.execute("SELECT id, pkey, data FROM advisor_products WHERE status IN ('candidate', 'approved')")
        for row in cur.fetchall():
            data = json.loads(row["data"])
            if data.get("list") != list_url:
                continue
            if row["pkey"] in keys:
                data["listed_at"] = today
                data.pop("missing", None)
            else:
                data["missing"] = int(data.get("missing") or 0) + 1
            cur.execute("UPDATE advisor_products SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), row["id"]))
    _bump()


def _discover_page(page: Dict[str, Any], summary: Dict[str, Any], seen: Dict[str, Any]) -> None:
    """Read a whole product list: its "Sau ›" links, or ?page=N / &offset=N when the list pages
    with JavaScript, until a page brings no new product. A page that did not change since last
    week costs no model call. One Gemini call per changed page."""
    lists = _lists()
    first = page["url"]
    url, visited, all_links, keys = first, [], set(), set()
    number, offset, calls, complete = 1, 0, 0, False
    try:
        for _ in range(MAX_LIST_PAGES):
            if not url or url in visited:
                complete = True
                break
            visited.append(url)
            if page.get("paged") == "shopify":
                status, raw = read_html(first.split("?")[0].rstrip("/") + f"/products.json?limit=250&page={number}")
                html = feed.shopify_page(raw, url, bool(page.get("vnd"))) if status == 200 else ""
                if status == 200 and not html:
                    complete = True  # an empty page: past the last product
                    break
            else:
                status, html = read_html(url)
            if status != 200 or not html.strip():
                if len(visited) > 1 and status in (404, 410):
                    complete = True  # paged past the end
                    break
                raise FeedError(f"trang trả {status}")
            links = feed.page_links(html, url)
            fresh = [u for _, u in links if u not in all_links]
            if len(visited) > 1 and not fresh:
                complete = True  # the same products again: the list has ended
                break
            all_links.update(u for _, u in links)
            sig = hashlib.sha1(json.dumps([links, feed.page_prices(html)], ensure_ascii=False).encode("utf-8")).hexdigest()
            before = lists.get(url) if isinstance(lists.get(url), dict) else {}
            if before.get("sig") == sig:
                keys.update(before.get("keys") or [])
            else:
                page_keys = _read_list_page(page, url, html, links, summary)
                lists[url] = {"sig": sig, "keys": page_keys, "at": now_text()}
                keys.update(page_keys)
                calls += 1
                time.sleep(CALL_GAP_SECONDS)
            nxt = "" if page.get("paged") == "shopify" else feed.next_page_url(html, url)
            if page.get("paged") == "shopify":
                number += 1
                nxt = feed.with_param(first, "page", number)
            elif not nxt and page.get("paged") == "page":
                number += 1
                nxt = feed.with_param(first, "page", number)
            elif not nxt and page.get("paged") == "offset":
                offset += int(page.get("step") or 12)
                nxt = feed.with_param(first, "offset", offset)
            if not nxt:
                complete = True
                break
            url = nxt
    finally:
        _save_lists(lists)
    if complete:
        _mark_listed(first, keys)
    seen[first] = {
        "at": now_text(),
        "found": len(keys),
        "pages": len(visited),
        "calls": calls,
        "error": "" if complete else f"danh sách dài hơn {MAX_LIST_PAGES} trang, chưa đọc hết",
    }


def _rows_to_check(day_brands: set, scheduled: set) -> List[Any]:
    """New candidates first (any brand), then the brand of the day whose own page was read more
    than RECHECK_DAYS ago, then brands with no list once a month."""
    week_cut = (now_vn() - timedelta(days=RECHECK_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    stale_cut = (now_vn() - timedelta(days=STALE_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    with db_cursor() as cur:
        cur.execute(
            """SELECT * FROM advisor_products WHERE status IN ('candidate', 'approved')
               ORDER BY checked_at IS NOT NULL, checked_at, id"""
        )
        rows = cur.fetchall()
    out = []
    for row in rows:
        item = json.loads(row["data"])
        brand = feed.brand_name(item.get("brand")) or str(item.get("brand") or "")
        checked = row["checked_at"]
        if checked is None or (brand in day_brands and checked < week_cut) or (brand not in scheduled and checked < stale_cut):
            out.append(row)
        if len(out) >= CHECKS_PER_RUN:
            break
    return out


def run_once(reason: str = "schedule", discover: bool = True) -> Dict[str, Any]:
    """The day's job. One at a time; a second call while it runs returns at once."""
    if not _lock.acquire(blocking=False):
        return {"running": True}
    weekday = now_vn().weekday()
    summary: Dict[str, Any] = {"added": 0, "checked": 0, "approved": 0, "errors": [], "brands": []}
    seen: Dict[str, Any] = {}
    try:
        with db_cursor() as cur:
            st = state(cur)
            st.update({"running": True, "started_at": now_text(), "reason": reason})
            _write(cur, STATE_KEY, st)
            conf = settings(cur)
            from monetization import advisor_settings

            # Rà 20/12/2026 (E2): Tư vấn turned off on /quan-tri stops the whole daily job too.
            advisor_on = bool(advisor_settings().get("enabled"))
            feed_on = feature_on(SWITCH) and advisor_on
            summary["feed"] = feed_on
            if feed_on:
                summary["added"] += import_research(cur)
        days = schedule(conf)
        day_brands = {b for b, d in days.items() if d == weekday} if feed_on else set()
        summary["brands"] = sorted(day_brands)
        if feed_on and discover and api_key():
            for page in pages_for_day(conf, weekday):
                try:
                    _discover_page(page, summary, seen)
                except QuotaError as exc:
                    summary["errors"].append(str(exc))
                    seen[page["url"]] = {"at": now_text(), "found": 0, "pages": 0, "error": str(exc)}
                    break
                except FeedError as exc:
                    summary["errors"].append(f"{page['url']}: {exc}")
                    seen[page["url"]] = {"at": now_text(), "found": 0, "pages": 0, "error": str(exc)}
        for row in (_rows_to_check(day_brands, set(days)) if feed_on else []):
            try:
                with db_cursor() as cur:
                    result = check_one(cur, row, use_gemini=bool(api_key()))
            except SiteBusy:
                continue
            summary["checked"] += 1
            summary["approved"] += 1 if result["status"] == "approved" and row["status"] == "candidate" else 0
        # The brand's own photo of each product (api/advisor_images.py) — no Gemini call.
        from api import advisor_images

        summary["photos"] = advisor_images.run_once()
        # TikTok Shop links: find, check, renew (api/tiktok_feed.py) — only with an ACCESSTRADE key.
        from api import tiktok_feed

        if advisor_on and feature_on("tiktok_shop") and tiktok_feed.api_key():
            summary["tiktok"] = tiktok_feed.run_once()
    except Exception as exc:  # the job must never take the app down
        summary["errors"].append(f"lỗi: {type(exc).__name__}")
    finally:
        with db_cursor() as cur:
            st = state(cur)
            sources = st.get("sources") if isinstance(st.get("sources"), dict) else {}
            sources.update(seen)
            st.update({"running": False, "last_run": now_text(), "last": summary, "sources": sources})
            _write(cur, STATE_KEY, st)
        _lock.release()
    return summary


def due(cur) -> bool:
    """Once a day from 03:00 (VN); or right away when it never ran."""
    st = state(cur)
    last = str(st.get("last_run") or "")
    if not last:
        return True
    now = now_vn()
    return now.hour >= 3 and last[:10] != now.strftime("%Y-%m-%d")


# ---------- the catalog the advisor uses ----------

def approved_items(cur) -> List[Dict[str, Any]]:
    cur.execute("SELECT data, reviewed_at, checked_at FROM advisor_products WHERE status = 'approved' ORDER BY id")
    out = []
    for row in cur.fetchall():
        try:
            item = json.loads(row["data"])
        except ValueError:
            continue
        if int(item.get("missing") or 0) >= 2:
            continue  # two full reads of its list without it: no longer sold
        item["added_at"] = (row["reviewed_at"] or row["checked_at"] or "")[:10]
        out.append(item)
    return out


def catalog() -> Dict[str, Any]:
    """advisor_catalog.json + approved products (cached; rebuilt after any change or 5 minutes)."""
    static = advisor.load_catalog()
    key = (id(static), _version["n"])
    if _cache["key"] == key and time.time() - _cache["at"] < 300:
        return _cache["data"]
    try:
        with db_cursor() as cur:
            extra = approved_items(cur)
    except Exception:
        extra = []
    data = feed.merge(static, extra, now_vn().strftime("%Y-%m-%d"))
    _cache.update({"key": key, "data": data, "at": time.time()})
    return data


def review(cur, product_id: int, action: str, edits: Optional[Dict[str, Any]], who: str) -> Dict[str, Any]:
    cur.execute("SELECT * FROM advisor_products WHERE id = ?", (product_id,))
    row = cur.fetchone()
    if not row:
        raise FeedError("không tìm thấy sản phẩm")
    item = json.loads(row["data"])
    problems = json.loads(row["problems"] or "[]")
    if edits:
        merged = {**item, **{k: v for k, v in edits.items() if k not in ("kind", "id")}}
        cleaned, problems = feed.clean_candidate(merged)
        if cleaned is None:
            raise FeedError("dữ liệu sửa không hợp lệ")
        item = cleaned
    status = {"approve": "approved", "reject": "rejected", "retire": "retired", "wait": "candidate"}.get(action)
    if not status:
        raise FeedError("thao tác lạ")
    if status == "approved" and not feed.usable(item):
        raise FeedError("còn thiếu thông số để Tư vấn chấm điểm — sửa cho đủ rồi duyệt")
    cur.execute(
        "UPDATE advisor_products SET data = ?, problems = ?, status = ?, reviewed_at = ?, reviewed_by = ?, auto = 0 WHERE id = ?",
        (json.dumps(item, ensure_ascii=False), json.dumps(problems, ensure_ascii=False), status, now_text(), who[:40], product_id),
    )
    _bump()
    return row_view(_row(cur, product_id))


def _row(cur, product_id: int):
    cur.execute("SELECT * FROM advisor_products WHERE id = ?", (product_id,))
    return cur.fetchone()


def row_view(row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "kind": row["kind"],
        "status": row["status"],
        "source": row["source"],
        "auto": bool(row["auto"]),
        "score": row["score"],
        "item": json.loads(row["data"]),
        "checks": json.loads(row["checks"] or "[]"),
        "problems": json.loads(row["problems"] or "[]"),
        "reason": row["reason"],
        "created_at": row["created_at"],
        "checked_at": row["checked_at"],
        "reviewed_at": row["reviewed_at"],
    }


def overview(cur) -> Dict[str, Any]:
    cur.execute("SELECT status, COUNT(*) AS n FROM advisor_products GROUP BY status")
    counts = {r["status"]: r["n"] for r in cur.fetchall()}
    cur.execute("SELECT COUNT(*) AS n FROM advisor_products WHERE status = 'approved' AND auto = 1")
    counts["auto"] = cur.fetchone()["n"]
    st = state(cur)
    return {
        "has_key": bool(api_key()),
        "models": models(),
        "model": st.get("model") or "",
        "settings": settings(cur),
        "state": {k: st.get(k) for k in ("running", "last_run", "last", "calls", "day")},
        "daily_calls": daily_calls(),
        "calls_left": max(0, daily_calls() - int(st.get("calls") or 0)),
        "schedule": _schedule_view(settings(cur), st),
        "counts": counts,
        "static": {kind: len(advisor.load_catalog().get(kind) or []) for kind in feed.KINDS.values()},
    }


WEEKDAYS_VI = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")


def _schedule_view(conf: Dict[str, Any], st: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The week as the owner sees it: each day, its brands and their pages (last read, found)."""
    days = schedule(conf)
    seen = st.get("sources") if isinstance(st.get("sources"), dict) else {}
    out = [{"day": d, "label": WEEKDAYS_VI[d], "brands": []} for d in range(7)]
    by_brand: Dict[str, Dict[str, Any]] = {}
    for p in conf["pages"]:
        key = p.get("brand") or feed.domain(p["url"])
        entry = by_brand.setdefault(key, {"brand": key, "pages": []})
        entry["pages"].append({**p, "site": feed.domain(p["url"]), **(seen.get(p["url"]) or {})})
    for key, entry in sorted(by_brand.items()):
        out[days[key]]["brands"].append(entry)
    return out


def public_info() -> Dict[str, Any]:
    """Brands per kind and what is new — for the advisor's brand chips and "Mới ra" strip."""
    data = catalog()
    brands = {}
    fresh = []
    for kind_key, list_key in feed.KINDS.items():
        seen: Dict[str, Dict[str, Any]] = {}
        for x in data.get(list_key) or []:
            if not x.get("brand"):
                continue
            key = advisor._brand_key(x["brand"])
            entry = seen.setdefault(key, {"key": key, "name": feed.brand_name(x["brand"]) or x["brand"], "count": 0})
            entry["count"] += 1
        brands[kind_key] = sorted(seen.values(), key=lambda e: (-e["count"], e["name"]))
        for x in data.get(list_key) or []:
            if x.get("fresh"):
                fresh.append({"kind": kind_key, "brand": x.get("brand"), "model": x.get("model"), "id": x.get("id"), "added_at": x.get("added_at", "")})
    fresh.sort(key=lambda x: x.get("added_at") or "", reverse=True)
    return {"brands": brands, "fresh": fresh[:12], "counts": {k: len(data.get(v) or []) for k, v in feed.KINDS.items()}}


async def feed_loop() -> None:
    """Started by main.lifespan (SMASHPAY_ADVISOR_FEED=off stops it). Checks once an hour
    whether the day's run is due; the run itself happens in a thread, never in a request."""
    import asyncio
    import logging

    log = logging.getLogger("smashpay.advisor_feed")
    await asyncio.sleep(600)
    while True:
        try:
            with db_cursor() as cur:
                go = due(cur)
            if go:
                await asyncio.to_thread(run_once, "schedule")
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("advisor feed pass failed")
        await asyncio.sleep(3600)


def loop_enabled() -> bool:
    return (os.environ.get("SMASHPAY_ADVISOR_FEED") or "").strip().lower() not in ("off", "0", "false")
