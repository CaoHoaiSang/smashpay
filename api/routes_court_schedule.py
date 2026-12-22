"""Lịch của sân + Tự đăng giờ trống (đợt 3, mẫu ST7, ST8, 20/12/2026), behind
features.court_partners (off until SmashPay is registered as an e-commerce intermediary).

Court page (needs the court owner's approved login, like every /api/court/{token} route):
- GET    /api/court/{token}/schedule              how the court keeps its bookings, what the app read
- PUT    /api/court/{token}/schedule              {source, link?} Google Sheets / file / notebook
- POST   /api/court/{token}/schedule/read         read the Google Sheets link again now
- POST   /api/court/{token}/schedule/upload       {name, data} an .xlsx / .csv file for the coming days
- PUT    /api/court/{token}/schedule/options      "Sửa cách đọc": {orientation, color_taken, tab}
- POST   /api/court/{token}/schedule/confirm      "Đúng rồi": the grid the app read matches the courts
- PUT    /api/court/{token}/auto                  "Tự đăng giờ trống" and its rules
- POST / DELETE /api/court/{token}/push           the owner's phone for requests, warnings, 16:00

Only free / taken per court-hour is kept — never what a cell says (customers' names and phones).
The Google Sheets link opens the court's whole schedule, so it is sealed with
SMASHPAY_PARTNER_SECRET_KEY like a KiotViet secret and never sent back (only "đã nối").
The server reads it from docs.google.com (and Google's download host) only: no other site.
"""

import asyncio
import base64
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field

import court_auto as ca
import court_offers as co
import court_sheet as cs
import push_notify
from api import kiotviet
from api import routes_courts as rc
from api.routes_courts import SWITCH, _court_owner, _json, _now_text, _visible, court_page, now_vn
from api.schemas import PushKeysIn
from database import db_cursor
from monetization import record_monetization_event, today_vn

router = APIRouter()
FETCH_LIMIT = 3_000_000
FETCH_TIMEOUT = 12
FETCH_DEADLINE = 25
MAX_GRIDS = 40
MAX_PHONES = 5
UPLOAD_LIMIT = 2_000_000


# ---------- reading ----------

def _host_ok(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return urlparse(url).scheme == "https" and (host == "docs.google.com" or host.endswith(".googleusercontent.com"))


class _GoogleOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_ok(newurl):
            raise cs.SheetError("Link lịch chuyển sang một trang lạ — SmashPay không đọc.")
        _public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _public(url: str) -> None:
    from api.advisor_products import FeedError, _check_url

    try:
        _check_url(url)  # https only, no private address
    except FeedError as exc:
        raise cs.SheetError("Không đọc được link lịch.") from exc


def fetch_sheet(sheet_id: str, gid: str) -> bytes:
    """The schedule as .xlsx, straight from Google (merged cells and colours kept)."""
    url = cs.export_url(sheet_id, gid)
    if not _host_ok(url):
        raise cs.SheetError("Chỉ đọc link Google Sheets.")
    _public(url)
    opener = urllib.request.build_opener(_GoogleOnly)
    req = urllib.request.Request(url, headers={"User-Agent": "SmashPay/1.0 (lich san)", "Accept": "*/*"})
    try:
        with opener.open(req, timeout=FETCH_TIMEOUT) as res:
            if "text/html" in (res.headers.get("Content-Type") or ""):
                raise cs.SheetError("Google Sheets chưa cho xem bằng link — đặt “Bất kỳ ai có đường liên kết” · “Người xem”.")
            deadline = time.monotonic() + FETCH_DEADLINE
            chunks, size = [], 0
            while True:
                if time.monotonic() > deadline:
                    raise cs.SheetError("Google Sheets trả lời quá lâu — thử lại sau.")
                chunk = res.read(65536)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > FETCH_LIMIT:
                    raise cs.SheetError("Bảng lịch quá lớn — chia sẻ một trang lịch riêng, ít ô hơn.")
            return b"".join(chunks)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise cs.SheetError("Google Sheets chưa cho xem bằng link — đặt “Bất kỳ ai có đường liên kết” · “Người xem”.") from exc
        raise cs.SheetError("Google Sheets đang lỗi — app thử lại sau 5 phút.") from exc
    except cs.SheetError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise cs.SheetError("Không đọc được link lịch — app thử lại sau 5 phút.") from exc


def _grids_of(books: List[Dict[str, Any]], options: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Every schedule block of every tab, as labels and booleans only (nothing typed in a cell)."""
    out = []
    want_tab = str(options.get("tab") or "")
    for sheet in books:
        if want_tab and sheet["name"] != want_tab:
            continue
        for g in cs.find_grids(sheet, {"orientation": options.get("orientation", "auto"), "color_taken": options.get("color_taken", True)}):
            out.append(
                {
                    "tab": sheet["name"][:60],
                    "date": g["date"],
                    "dm": list(g["day_month"]) if g["day_month"] else None,
                    "courts": g["courts"],
                    "slots": [list(x) for x in g["slots"]],
                    "taken": g["taken"],
                }
            )
    return out[:MAX_GRIDS]


def _pick(grids: List[Dict[str, Any]], day) -> Optional[Dict[str, Any]]:
    """The grid for `day` (tab names may carry the date)."""
    shaped = [dict(g, day_month=tuple(g["dm"]) if g.get("dm") else None, slots=[tuple(x) for x in g["slots"]]) for g in grids]
    found = cs.grid_for_day(shaped, day)
    if found:
        return found
    for tab in {g["tab"] for g in shaped}:
        mine = [g for g in shaped if g["tab"] == tab]
        hit = cs.grid_for_day(mine, day, tab)
        if hit and (hit.get("date") or hit.get("day_month") or cs._sheet_name_matches_day(tab, day)):
            return hit
    return None


def _tabs(books: List[Dict[str, Any]]) -> List[str]:
    return [b["name"][:60] for b in books][:20]


# ---------- storage ----------

def _sched(cur, partner_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM court_schedules WHERE partner_id = ?", (int(partner_id),))
    row = cur.fetchone()
    if row:
        return dict(row)
    cur.execute("INSERT INTO court_schedules (partner_id, updated_at) VALUES (?, ?)", (int(partner_id), _now_text()))
    cur.execute("SELECT * FROM court_schedules WHERE partner_id = ?", (int(partner_id),))
    return dict(cur.fetchone())


def _save(cur, partner_id: int, **fields) -> None:
    if not fields:
        return
    fields["updated_at"] = _now_text()
    cols = ", ".join(f"{k} = ?" for k in fields)
    cur.execute(f"UPDATE court_schedules SET {cols} WHERE partner_id = ?", (*fields.values(), int(partner_id)))


def read_now(partner_id: int) -> None:
    """Read the court's Google Sheets once (no write lock held while Google answers)."""
    with db_cursor() as cur:
        s = _sched(cur, partner_id)
    if s["source"] != "sheets" or not s["link_sealed"]:
        return
    now = _now_text()
    try:
        link = cs.sheet_link(kiotviet.unseal(s["link_sealed"]))
        if not link:
            raise cs.SheetError("Link lịch không còn đúng — dán lại link Google Sheets.")
        books = cs.read_xlsx(fetch_sheet(*link))
        grids = _grids_of(books, _json(s["options"], {}))
        if not grids:
            raise cs.SheetError("Không thấy bảng giờ × sân trong lịch — bấm “Sửa cách đọc”.")
    except (cs.SheetError, kiotviet.KiotVietError) as exc:
        with db_cursor() as cur:
            _save(cur, partner_id, read_at=now, error=str(exc)[:200])
        return
    with db_cursor() as cur:
        before = _sched(cur, partner_id)
        changed_shape = _shape(_json(before["grids"], [])) != _shape(grids)
        fields = {"read_at": now, "ok_at": now, "error": "", "grids": json.dumps(grids), "tab": ",".join(_tabs(books))[:400], "warned_at": ""}
        recheck = changed_shape and bool(before["confirmed_at"])
        if recheck:
            # A different table (other courts / hours): the court looks at it again before posting.
            fields["confirmed_at"] = ""
        _save(cur, partner_id, **fields)
        cur.execute("SELECT token FROM partners WHERE id = ?", (int(partner_id),))
        token = cur.fetchone()["token"]
    if recheck:
        notify_court(partner_id, "Lịch của sân đổi dạng", "App tạm dừng tự đăng — xem lại bảng app đọc được rồi bấm “Đúng rồi”.", _page_url(token), f"court-shape-{partner_id}")


def _shape(grids: List[Dict[str, Any]]) -> List[Any]:
    return sorted({(tuple(g["courts"]), tuple(tuple(x) for x in g["slots"])) for g in grids})


# ---------- the posting itself ----------

def run_auto(cur, partner_id: int, now: Optional[datetime] = None) -> Dict[str, int]:
    """ST8: post today's free hours that are due, take down posts the schedule no longer backs."""
    now = now or now_vn()
    cur.execute("SELECT * FROM partners WHERE id = ?", (int(partner_id),))
    p = cur.fetchone()
    s = _sched(cur, partner_id)
    auto = ca.clean_auto(_json(s["auto"], {}))
    today = now.date()
    cur.execute("SELECT * FROM court_slots WHERE partner_id = ? AND auto = 1 AND status = 'open' AND day >= ?", (int(partner_id), today.isoformat()))
    mine = [dict(r) for r in cur.fetchall()]
    result = {"posted": 0, "down": 0}
    live = bool(p) and rc.feature_on(SWITCH) and p["status"] == "active" and _visible(p)
    usable = s["source"] == "sheets" and bool(s["confirmed_at"]) and not s["paused"] and not ca.stale(s["ok_at"], now)
    grid = _pick(_json(s["grids"], []), today) if usable else None
    if not (live and auto["on"] and usable and grid):
        for slot in mine:
            _take_down(cur, slot, "gone")
            result["down"] += 1
        return result
    free = ca.free_of(grid, ca.window_hours(auto))
    for slot in mine:
        if slot["day"] != today.isoformat() or not ca.still_free(slot, free):
            _take_down(cur, slot, "full", by="schedule")
            result["down"] += 1
    board = co.clean_board(_json(p["price_board"], []))
    for item in ca.plan(free, today, now, auto, board):
        if not item["due"]:
            continue
        cur.execute(
            "SELECT 1 FROM court_slots WHERE partner_id = ? AND day = ? AND court = ? AND status IN ('open', 'held') AND start < ? AND end > ?",
            (p["id"], today.isoformat(), item["court"], item["end"], item["start"]),
        )
        if cur.fetchone():
            continue
        cur.execute(
            "INSERT INTO court_slots (partner_id, day, court, start, end, list_price, price, hide_at, created_at, auto) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            (p["id"], today.isoformat(), item["court"], item["start"], item["end"], item["list_price"], item["price"], item["hide_at"], _now_text()),
        )
        result["posted"] += 1
    if result["posted"]:
        record_monetization_event(cur, "court_partner", "auto_post", None)
    return result


def _take_down(cur, slot: Dict[str, Any], status: str, by: str = "") -> None:
    cur.execute("UPDATE court_slots SET status = ?, full_by = ?, full_at = ? WHERE id = ? AND status = 'open'", (status, by, _now_text(), slot["id"]))
    cur.execute(
        "UPDATE court_holds SET status = 'declined', closed_at = ?, close_reason = 'full' WHERE slot_id = ? AND status = 'requested'",
        (_now_text(), slot["id"]),
    )


def owner_marked_full(cur, partner_id: int, slot_id: int) -> bool:
    """ST8 "Hay phải bấm “Sân đã kín” thì tạm dừng": called after the court marks one of the
    app's posts full. True when the posting was paused just now."""
    cur.execute("SELECT auto FROM court_slots WHERE id = ? AND partner_id = ?", (int(slot_id), int(partner_id)))
    row = cur.fetchone()
    if not row or not row["auto"]:
        return False
    cur.execute("UPDATE court_slots SET full_by = 'owner', full_at = ? WHERE id = ?", (_now_text(), int(slot_id)))
    since = (now_vn() - timedelta(days=ca.FULL_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("SELECT COUNT(*) AS n FROM court_slots WHERE partner_id = ? AND auto = 1 AND full_by = 'owner' AND full_at >= ?", (int(partner_id), since))
    if int(cur.fetchone()["n"] or 0) < ca.FULL_PAUSE:
        return False
    s = _sched(cur, partner_id)
    if s["paused"]:
        return False
    _save(cur, partner_id, paused="full")
    return True


# ---------- the court owner's phone ----------

def notify_court(partner_id: int, title: str, body: str, url: str, tag: str) -> int:
    """Push to the court owner's phones. Nothing about a player but what the court must answer."""
    if not push_notify.enabled():
        return 0
    with db_cursor() as cur:
        cur.execute("SELECT * FROM court_push WHERE partner_id = ?", (int(partner_id),))
        phones = [dict(r) for r in cur.fetchall()]
    sent = 0
    for ph in phones:
        result = push_notify.send(ph, {"title": title, "body": body, "url": url, "tag": tag}, ttl=900, urgency="high")
        with db_cursor() as cur:
            if result == "ok":
                sent += 1
                cur.execute("UPDATE court_push SET fails = 0 WHERE id = ?", (ph["id"],))
            elif result == "gone" or ph["fails"] >= 4:
                cur.execute("DELETE FROM court_push WHERE id = ?", (ph["id"],))
            else:
                cur.execute("UPDATE court_push SET fails = fails + 1 WHERE id = ?", (ph["id"],))
    return sent


def _page_url(token: str, extra: str = "") -> str:
    return f"/?san={token}{extra}"


# ---------- the loop ----------

def tick(now: Optional[datetime] = None) -> None:
    """Every minute while the switch is on: read schedules that are due, post / take down,
    warn about a schedule not read for 30 minutes, ask notebook courts at 16:00."""
    now = now or now_vn()
    if not rc.feature_on(SWITCH):
        return
    with db_cursor() as cur:
        cur.execute(
            "SELECT s.*, p.token, p.status AS pstatus FROM court_schedules s JOIN partners p ON p.id = s.partner_id WHERE p.kind = 'court' AND p.status = 'active'"
        )
        rows = [dict(r) for r in cur.fetchall()]
    for s in rows:
        pid = int(s["partner_id"])
        if s["source"] == "sheets" and s["link_sealed"] and ca.due_read(s["read_at"], now):
            read_now(pid)
        with db_cursor() as cur:
            run_auto(cur, pid, now)
            fresh = _sched(cur, pid)
        auto_on = ca.clean_auto(_json(fresh["auto"], {}))["on"]
        if fresh["source"] == "sheets" and auto_on and ca.stale(fresh["ok_at"], now) and not fresh["warned_at"]:
            with db_cursor() as cur:
                _save(cur, pid, warned_at=_now_text())
            notify_court(pid, "Tạm dừng tự đăng giờ trống", "Không đọc được lịch của sân hơn 30 phút — kiểm tra link Google Sheets.", _page_url(s["token"]), f"court-stale-{pid}")
        if fresh["source"] == "manual" and now.hour * 60 + now.minute >= ca.ASK_AT and fresh["asked_on"] != now.date().isoformat() and now.hour < 21:
            with db_cursor() as cur:
                _save(cur, pid, asked_on=now.date().isoformat())
            notify_court(pid, "Tối nay còn sân trống không?", "Chạm để đăng giờ trống — nhóm đang tìm sân sẽ thấy.", _page_url(s["token"], "&dang=1"), f"court-ask-{pid}")


async def schedule_loop() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(tick)
        except Exception:  # noqa: BLE001 — the loop must survive one bad schedule
            continue


# ---------- views ----------

def schedule_view(cur, p) -> Dict[str, Any]:
    s = _sched(cur, p["id"])
    now = now_vn()
    grids = _json(s["grids"], [])
    today = now.date()
    grid = _pick(grids, today)
    auto = ca.clean_auto(_json(s["auto"], {}))
    view_grid = None
    if grid:
        lo, hi = ca.window_hours(auto)
        hours = [h for h in ca._covered(grid)]
        free = ca.free_of(grid)
        view_grid = {
            "courts": grid["courts"],
            "hours": hours,
            "free": {c: free.get(c, []) for c in grid["courts"]},
            "window": [lo, hi],
        }
    preview = []
    if grid and s["source"] == "sheets":
        board = co.clean_board(_json(p["price_board"], []))
        preview = ca.plan(ca.free_of(grid, ca.window_hours(auto)), today, now, auto, board)
        cur.execute("SELECT court, start FROM court_slots WHERE partner_id = ? AND day = ? AND auto = 1 AND status IN ('open', 'held')", (p["id"], today.isoformat()))
        up = {(r["court"], r["start"]) for r in cur.fetchall()}
        for item in preview:
            item["posted"] = (item["court"], item["start"]) in up
    days = [today + timedelta(days=i) for i in range(8)]
    return {
        "source": s["source"],
        "connected": bool(s["link_sealed"]),
        "can_seal": kiotviet.can_seal(),
        "tabs": [t for t in (s["tab"] or "").split(",") if t],
        "options": {"orientation": "auto", "color_taken": True, "tab": "", **_json(s["options"], {})},
        "read_at": s["read_at"],
        "ok_at": s["ok_at"],
        "error": s["error"],
        "stale": bool(s["source"] == "sheets" and s["link_sealed"] and ca.stale(s["ok_at"], now)),
        "confirmed": bool(s["confirmed_at"]),
        "today": view_grid,
        "busy": ca.busy_by_day(grids, days, _pick),
        "auto": auto,
        "paused": s["paused"],
        "preview": preview,
        "phones": _phones(cur, p["id"]),
        "push": push_notify.enabled(),
        "push_key": push_notify.public_key() if push_notify.enabled() else "",
    }


def _phones(cur, partner_id: int) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM court_push WHERE partner_id = ?", (int(partner_id),))
    return int(cur.fetchone()["n"] or 0)


def _out(token: str, request: Request) -> Dict[str, Any]:
    return court_page(token, request)  # carries "schedule"


# ---------- routes ----------

@router.get("/api/court/{token}/schedule")
def court_schedule(token: str, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token)
        return schedule_view(cur, p)


class ScheduleIn(BaseModel):
    source: Literal["sheets", "file", "manual", ""] = ""
    link: str = Field(default="", max_length=500)


@router.put("/api/court/{token}/schedule")
def court_schedule_source(token: str, body: ScheduleIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        s = _sched(cur, p["id"])
        fields: Dict[str, Any] = {"source": body.source}
        if body.source == "sheets":
            if body.link.strip():
                if not cs.sheet_link(body.link):
                    raise HTTPException(status_code=400, detail="Dán link Google Sheets (docs.google.com/spreadsheets/d/…), quyền “Người xem”.")
                try:
                    fields["link_sealed"] = kiotviet.seal(body.link.strip())
                except kiotviet.KiotVietError as exc:
                    raise HTTPException(status_code=409, detail="Máy chủ chưa có khoá để cất link lịch — báo SmashPay.") from exc
                fields.update(grids="[]", ok_at="", read_at="", error="", confirmed_at="", warned_at="")
            elif not s["link_sealed"]:
                raise HTTPException(status_code=400, detail="Dán link Google Sheets của lịch sân.")
        else:
            # A file or a notebook: the link (and the posting from it) is dropped.
            fields.update(link_sealed="", confirmed_at="", auto=json.dumps({**ca.clean_auto(_json(s["auto"], {})), "on": False}))
            if body.source == "manual" or not body.source:
                fields["grids"] = "[]"
        _save(cur, p["id"], **fields)
        run_auto(cur, p["id"])
        record_monetization_event(cur, "court_partner", f"schedule_{body.source or 'none'}", None)
        pid = int(p["id"])
    if body.source == "sheets" and body.link.strip():
        read_now(pid)
    return _out(token, request)


@router.post("/api/court/{token}/schedule/read")
def court_schedule_read(token: str, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        pid = int(p["id"])
    read_now(pid)
    with db_cursor() as cur:
        run_auto(cur, pid)
    return _out(token, request)


class UploadIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    data: str = Field(..., min_length=4, max_length=2_800_000)  # base64


@router.post("/api/court/{token}/schedule/upload")
def court_schedule_upload(token: str, body: UploadIn, request: Request):
    """"File Excel trên máy": read now, kept for the coming days; the court posts from it (ST5b)."""
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        s = _sched(cur, p["id"])
    try:
        raw = base64.b64decode(body.data.split(",", 1)[-1], validate=False)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="File không đọc được.") from exc
    if len(raw) > UPLOAD_LIMIT:
        raise HTTPException(status_code=413, detail="File quá lớn — tối đa 2 MB.")
    try:
        books = cs.read_csv(raw) if body.name.lower().endswith(".csv") else cs.read_xlsx(raw)
        grids = _grids_of(books, _json(s["options"], {}))
    except cs.SheetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not grids:
        raise HTTPException(status_code=400, detail="Không thấy bảng giờ × sân trong file — xem mẫu ở dưới hoặc “Sửa cách đọc”.")
    with db_cursor() as cur:
        _save(cur, p["id"], source="file", link_sealed="", grids=json.dumps(grids), tab=",".join(_tabs(books))[:400], read_at=_now_text(), ok_at=_now_text(), error="", confirmed_at="")
        record_monetization_event(cur, "court_partner", "schedule_upload", None)
    return _out(token, request)


class OptionsIn(BaseModel):
    orientation: Literal["auto", "courts_rows", "hours_rows"] = "auto"
    color_taken: bool = True
    tab: str = Field(default="", max_length=60)


@router.put("/api/court/{token}/schedule/options")
def court_schedule_options(token: str, body: OptionsIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        s = _sched(cur, p["id"])
        _save(cur, p["id"], options=json.dumps(body.model_dump()), confirmed_at="")
        pid, source = int(p["id"]), s["source"]
    if source == "sheets":
        read_now(pid)
    return _out(token, request)


@router.post("/api/court/{token}/schedule/confirm")
def court_schedule_confirm(token: str, request: Request):
    """"Đúng rồi": the court looked at the grid the app read and it matches."""
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        s = _sched(cur, p["id"])
        if not _pick(_json(s["grids"], []), today_vn()):
            raise HTTPException(status_code=409, detail="App chưa đọc được lịch hôm nay — chưa xác nhận được.")
        _save(cur, p["id"], confirmed_at=_now_text())
    return _out(token, request)


class AutoIn(BaseModel):
    on: bool = False
    start: str = Field(default="17:00", pattern=r"^\d{2}:\d{2}$")
    end: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    lead: int = Field(default=3, ge=1, le=6)
    discount: int = Field(default=30, ge=0, le=50)
    floor: int = Field(default=0, ge=0, le=2_000_000)
    hide: int = Field(default=30, ge=0, le=120)


@router.put("/api/court/{token}/auto")
def court_auto_rules(token: str, body: AutoIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        s = _sched(cur, p["id"])
        auto = ca.clean_auto({"on": body.on, "from": body.start, "to": body.end, "lead": body.lead, "discount": body.discount, "floor": body.floor, "hide": body.hide})
        if auto["on"]:
            if p["status"] != "active":
                raise HTTPException(status_code=409, detail="Sân chưa được SmashPay bật — chưa tự đăng được.")
            if s["source"] != "sheets" or not s["link_sealed"]:
                raise HTTPException(status_code=409, detail="Tự đăng cần lịch Google Sheets — file tải lên chỉ đúng lúc tải.")
            if not s["confirmed_at"]:
                raise HTTPException(status_code=409, detail="Xem lịch app đọc được rồi bấm “Đúng rồi” trước.")
        _save(cur, p["id"], auto=json.dumps(auto), paused="" if auto["on"] else s["paused"])
        run_auto(cur, p["id"])
        record_monetization_event(cur, "court_partner", "auto_on" if auto["on"] else "auto_off", None)
    return _out(token, request)


class CourtPushIn(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=1000)
    keys: PushKeysIn


@router.post("/api/court/{token}/push")
def court_push_on(token: str, body: CourtPushIn, request: Request):
    if not push_notify.enabled():
        raise HTTPException(status_code=503, detail="Máy chủ chưa bật thông báo.")
    if not push_notify.endpoint_ok(body.endpoint):
        raise HTTPException(status_code=400, detail="Địa chỉ nhận thông báo không hợp lệ.")
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        from api.deps import login_account_id

        account_id = int(login_account_id(request) or 0)
        cur.execute("DELETE FROM court_push WHERE endpoint = ?", (body.endpoint,))
        if _phones(cur, p["id"]) >= MAX_PHONES:
            cur.execute("DELETE FROM court_push WHERE id = (SELECT id FROM court_push WHERE partner_id = ? ORDER BY id LIMIT 1)", (p["id"],))
        cur.execute(
            "INSERT INTO court_push (partner_id, account_id, endpoint, p256dh, auth, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (p["id"], account_id, body.endpoint, body.keys.p256dh, body.keys.auth, _now_text()),
        )
    return _out(token, request)


class CourtPushOffIn(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=1000)


@router.delete("/api/court/{token}/push")
def court_push_off(token: str, body: CourtPushOffIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        cur.execute("DELETE FROM court_push WHERE partner_id = ? AND endpoint = ?", (p["id"], body.endpoint))
    return _out(token, request)


def notify_new_hold(partner_id: int, court: str, start: str, end: str, day: str) -> None:
    """ST9: a group asked for a court-hour — the court has REPLY_MINUTES to answer."""
    with db_cursor() as cur:
        cur.execute("SELECT token FROM partners WHERE id = ?", (int(partner_id),))
        row = cur.fetchone()
    if not row:
        return
    when = "" if day == today_vn().isoformat() else f" · {day[8:10]}/{day[5:7]}"
    notify_court(
        partner_id,
        f"Có nhóm xin đặt {court} · {start}–{end}{when}",
        f"Xác nhận trong {co.REPLY_MINUTES} phút, không thì yêu cầu tự huỷ.",
        _page_url(row["token"]),
        f"court-hold-{partner_id}-{court}-{start}",
    )
