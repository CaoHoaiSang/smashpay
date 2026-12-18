"""Tư vấn tự cập nhật sản phẩm mới (19/12/2026): storage, page reading, Gemini, the weekly job.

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
- run_once(): import the research file, ask Gemini what is new on the brand pages the owner
  listed (weekly budget), check every new candidate, approve or queue it.
- catalog(): advisor_catalog.json + approved products, for the recommend code.
"""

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

import advisor
import advisor_feed as feed
from database import db_cursor

RESEARCH_PATH = Path(__file__).resolve().parent.parent / "advisor_candidates.json"
SETTINGS_KEY = "advisor_feed"
STATE_KEY = "advisor_feed_state"
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODELS = ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-2.5-flash")
MAX_CALLS_WEEK = 24  # free tier: a handful of calls a week is plenty
CALL_GAP_SECONDS = 8
MAX_PAGE_BYTES = 1_500_000
PAGE_TIMEOUT = 12
PAGE_DEADLINE = 30
# What a model may not set by itself: prices shown as "Giá tham khảo" and the pick for
# players with arm pain (19/12/2026 review). The research file and the owner still can.
MODEL_ONLY_SKIP = ("price_vnd", "price_vnd_per_set", "price_vnd_per_tube", "arm_friendly")
CHECKS_PER_RUN = 40
RECHECK_DAYS = 30
USER_AGENT = "Mozilla/5.0 (compatible; SmashPayAdvisor/1.0; +https://smashpay.bot-keep.xyz)"

# Pages besides the brands' own sites that count as proof (owner can edit in /quan-tri).
# shopvnb.com: the Vietnamese badminton specialist the hand-checked catalog was built from;
# not a marketplace.
DEFAULT_TRUSTED = ["shopvnb.com"]

# Brand pages that list products. The owner edits the list in /quan-tri.
DEFAULT_PAGES = [
    {"kind": "racket", "url": "https://www.yonex.com/badminton/racquets"},
    {"kind": "string", "url": "https://www.yonex.com/badminton/strings"},
    {"kind": "shoe", "url": "https://www.yonex.com/badminton/shoes"},
    {"kind": "shuttle", "url": "https://www.yonex.com/badminton/shuttlecocks"},
    {"kind": "racket", "url": "https://www.victorsport.com/product-category/racket"},
]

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
            pages.append({"kind": p["kind"], "url": str(p["url"])[:300]})
    trusted = [d for d in (raw.get("trusted") if isinstance(raw.get("trusted"), list) else DEFAULT_TRUSTED) if isinstance(d, str) and re.fullmatch(r"[a-z0-9.\-]{3,80}", d)]
    return {"auto": raw.get("auto", True) is not False, "pages": pages[:20], "trusted": trusted[:40]}


def save_settings(cur, auto: Optional[bool], pages: Optional[List[Dict[str, Any]]], trusted: Optional[List[str]]) -> Dict[str, Any]:
    current = settings(cur)
    if auto is not None:
        current["auto"] = bool(auto)
    if pages is not None:
        clean = []
        for p in pages:
            url = str((p or {}).get("url") or "").strip()
            kind = str((p or {}).get("kind") or "")
            if kind in feed.KINDS and url.startswith("https://") and not feed.is_marketplace(url):
                clean.append({"kind": kind, "url": url[:300]})
        current["pages"] = clean[:20]
    if trusted is not None:
        current["trusted"] = [d.strip().lower().removeprefix("www.") for d in trusted if re.fullmatch(r"[a-z0-9.\-]{3,80}", d.strip().lower())][:40]
    _write(cur, SETTINGS_KEY, current)
    return current


def state(cur) -> Dict[str, Any]:
    data = _read(cur, STATE_KEY)
    week = now_vn().strftime("%G-W%V")
    if data.get("week") != week:
        data["week"], data["calls"] = week, 0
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


def read_page(url: str) -> Tuple[int, str]:
    """(HTTP status, folded page text). Raises FeedError when the page cannot be read."""
    _check_url(url)
    opener = urllib.request.build_opener(_SafeRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html", "Accept-Language": "vi,en;q=0.8"})
    try:
        with opener.open(request, timeout=PAGE_TIMEOUT) as res:
            # A whole-page deadline too: the timeout above is per read, so a page sent a few
            # bytes at a time would otherwise hold the job (19/12/2026 review).
            deadline = time.monotonic() + PAGE_DEADLINE
            chunks, size = [], 0
            read = getattr(res, "read1", res.read)
            while size <= MAX_PAGE_BYTES:
                if time.monotonic() > deadline:
                    raise FeedError("trang tải quá lâu")
                chunk = read(65536)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            body = b"".join(chunks)[:MAX_PAGE_BYTES]
            charset = res.headers.get_content_charset() or "utf-8"
            return res.status, feed.page_text(body.decode(charset, errors="replace"))
    except urllib.error.HTTPError as exc:
        return exc.code, ""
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
    if int(st.get("calls") or 0) >= MAX_CALLS_WEEK:
        raise QuotaError("hết lượt gọi Gemini của tuần")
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


def discovery_prompt(kind: str, url: str, text: str) -> str:
    return (
        f"Below is the visible text of the official badminton product page {url}.\n"
        f"List every {kind} model named on this page. Use ONLY this text; never add models from memory. "
        "Skip colourways and junior sizes as separate models.\n"
        f"Return a JSON array; each item has: kind (\"{kind}\"), {FIELD_HELP[kind]}, "
        "note_vi (one short plain Vietnamese sentence about who it suits, no hype), released (\"YYYY\" or \"YYYY-MM\" if the page says, else \"\"), "
        f"official_url (the product's own link if it appears in the text, else \"{url}\").\n"
        "Unknown fields = null. Do not guess numbers or specs the text does not state; levels/styles/note_vi may be your judgement from the stated specs.\n\n"
        f"PAGE TEXT:\n{text[:60000]}"
    )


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
        except FeedError as exc:
            note = str(exc)
        if page_ok:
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


def run_once(reason: str = "schedule", discover: bool = True) -> Dict[str, Any]:
    """The whole job. One at a time; a second call while it runs returns at once."""
    if not _lock.acquire(blocking=False):
        return {"running": True}
    summary = {"added": 0, "checked": 0, "approved": 0, "errors": []}
    try:
        with db_cursor() as cur:
            st = state(cur)
            st.update({"running": True, "started_at": now_text(), "reason": reason})
            _write(cur, STATE_KEY, st)
            summary["added"] += import_research(cur)
            conf = settings(cur)
        if discover and api_key():
            for page in conf["pages"][:6]:
                try:
                    status, text = read_page(page["url"])
                    if status != 200 or not text.strip():
                        summary["errors"].append(f"{page['url']}: trang trả {status}")
                        continue
                    with db_cursor() as cur:
                        found = gemini(cur, discovery_prompt(page["kind"], page["url"], text))
                        for raw in found if isinstance(found, list) else []:
                            if isinstance(raw, dict):
                                for key in MODEL_ONLY_SKIP:
                                    raw.pop(key, None)
                                raw["kind"] = page["kind"]
                                raw.setdefault("sources", [page["url"]])
                                if add_candidate(cur, raw, "gemini"):
                                    summary["added"] += 1
                    time.sleep(CALL_GAP_SECONDS)
                except QuotaError as exc:
                    summary["errors"].append(str(exc))
                    break
                except FeedError as exc:
                    summary["errors"].append(f"{page['url']}: {exc}")
        cutoff = (now_vn() - timedelta(days=RECHECK_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        with db_cursor() as cur:
            cur.execute(
                """SELECT * FROM advisor_products WHERE status IN ('candidate', 'approved')
                   AND (checked_at IS NULL OR checked_at < ?) ORDER BY checked_at IS NOT NULL, id LIMIT ?""",
                (cutoff, CHECKS_PER_RUN),
            )
            rows = cur.fetchall()
        for row in rows:
            with db_cursor() as cur:
                result = check_one(cur, row, use_gemini=bool(api_key()))
            summary["checked"] += 1
            summary["approved"] += 1 if result["status"] == "approved" and row["status"] == "candidate" else 0
    except Exception as exc:  # the job must never take the app down
        summary["errors"].append(f"lỗi: {type(exc).__name__}")
    finally:
        with db_cursor() as cur:
            st = state(cur)
            st.update({"running": False, "last_run": now_text(), "last": summary})
            _write(cur, STATE_KEY, st)
        _lock.release()
    return summary


def due(cur) -> bool:
    """Weekly, Sunday from 03:00 (VN); or when it never ran."""
    st = state(cur)
    last = st.get("last_run")
    if not last:
        return True
    now = now_vn()
    try:
        then = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return True
    return (now - then) > timedelta(days=7) or (now.weekday() == 6 and now.hour >= 3 and (now - then) > timedelta(hours=20))


# ---------- the catalog the advisor uses ----------

def approved_items(cur) -> List[Dict[str, Any]]:
    cur.execute("SELECT data, reviewed_at, checked_at FROM advisor_products WHERE status = 'approved' ORDER BY id")
    out = []
    for row in cur.fetchall():
        try:
            item = json.loads(row["data"])
        except ValueError:
            continue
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
        "state": {k: st.get(k) for k in ("running", "last_run", "last", "calls", "week")},
        "calls_left": max(0, MAX_CALLS_WEEK - int(st.get("calls") or 0)),
        "counts": counts,
        "static": {kind: len(advisor.load_catalog().get(kind) or []) for kind in feed.KINDS.values()},
    }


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
    whether the weekly run is due; the run itself happens in a thread, never in a request."""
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
