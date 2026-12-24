"""Tìm kèo cho người lạ (Đợt 5.5) — off until the site owner turns on features.open_discovery.

A host (group owner) lists one of the group's sign-up sheets. Anyone, in a group or not,
sees listed sheets in Khám phá → Tìm kèo (time, place, price, wanted level, places left,
and the host's record: how many recent sheets really became an evening). A stranger asks
to join; the host approves (the name goes on the sheet, tied to the stranger's phone so
they can give up the place like everyone else) or declines (optionally blocking that phone
for the group). Listings never show who is going, contacts or device keys. A listing that
people on 3 different networks report in 30 days is hidden.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api import consents, profiles
from api.deps import _client_ip, login_account_id, require_admin, require_admin_write, require_owner
from api.routes_guests import zalo_url
from api.routes_signups import (
    _trust_book,
    TOKEN_ALPHABET,
    _add_entry,
    _cancel_hours,
    _entries,
    _has_started,
    _recruit_fields,
    _signup_for_group,
    _tag_list,
    name_key,
)
from api.schemas import Gender, LevelCode
from database import db_cursor
from keo import (
    KNOWN_MIN_SESSIONS,
    LIST_AHEAD_DAYS,
    MAX_LISTINGS_PER_DAY,
    RECORD_DAYS,
    REPORT_HIDE,
    fits_filters,
    host_record,
    matches,
    record_text,
    seats_left,
)
from monetization import VN_TZ, feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()

_keo_read_limiter = SlidingWindowLimiter(limit=240, window_seconds=600)
_keo_request_limiter = SlidingWindowLimiter(limit=10, window_seconds=3600)
_keo_report_limiter = SlidingWindowLimiter(limit=5, window_seconds=3600)

MAX_PENDING_PER_DEVICE = 5
MAX_PENDING_PER_SHEET = 30


def reset_keo_limiters() -> None:
    for limiter in (_keo_read_limiter, _keo_request_limiter, _keo_report_limiter):
        limiter.clear()


class KeoListIn(BaseModel):
    listed: bool


class KeoRequestIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    device_key: str = Field(..., min_length=8, max_length=64)
    gender: Gender = ""
    level: LevelCode = ""
    note: str = Field(default="", max_length=120)
    contact: str = Field(default="", max_length=60)
    with_profile: bool = False  # attach the login's "Hồ sơ của tôi" for the host


class KeoDeviceIn(BaseModel):
    device_key: str = Field(..., min_length=8, max_length=64)


class KeoDeclineIn(BaseModel):
    block: bool = False


class KeoReportIn(BaseModel):
    reason: Literal["spam", "fake", "rude", "other"] = "other"


def _gate() -> None:
    if not feature_on("open_discovery"):
        raise HTTPException(status_code=403, detail="Tìm kèo cho người ngoài nhóm chưa mở.")


def _hash(value: str) -> str:
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()[:16]


def _now() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _new_keo_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(10))
        cur.execute("SELECT 1 FROM signups WHERE keo_token = ? OR token = ?", (token, token))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được tin. Thử lại.")


def _records(cur, group_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    if not group_ids:
        return {}
    today = today_vn()
    since = (today - timedelta(days=RECORD_DAYS)).isoformat()
    marks = ",".join("?" * len(group_ids))
    cur.execute(
        f"SELECT group_id, substr(starts_at, 1, 10) AS day, session_id FROM signups WHERE group_id IN ({marks}) AND substr(starts_at, 1, 10) >= ?",
        (*group_ids, since),
    )
    sheets: Dict[int, List[Dict[str, Any]]] = {}
    for r in cur.fetchall():
        sheets.setdefault(r["group_id"], []).append({"day": r["day"], "session_id": r["session_id"]})
    cur.execute(
        f"SELECT group_id, substr(played_at, 1, 10) AS day FROM sessions WHERE group_id IN ({marks}) AND substr(played_at, 1, 10) >= ?",
        (*group_ids, since),
    )
    days: Dict[int, set] = {}
    for r in cur.fetchall():
        days.setdefault(r["group_id"], set()).add(r["day"])
    ninety = (today - timedelta(days=90)).isoformat()
    out = {}
    for gid in group_ids:
        rec = host_record(sheets.get(gid, []), days.get(gid, set()), today)
        rec["sessions_90d"] = sum(1 for d in days.get(gid, set()) if ninety <= d <= today.isoformat())
        rec["text"] = record_text(rec)
        out[gid] = rec
    return out


def _hidden_by_reports(cur, signup_id: int) -> bool:
    since = (today_vn() - timedelta(days=30)).isoformat()
    cur.execute(
        "SELECT COUNT(DISTINCT ip_hash) AS n FROM keo_reports WHERE signup_id = ? AND created_at >= ?",
        (signup_id, since),
    )
    return int(cur.fetchone()["n"]) >= REPORT_HIDE


def _listing(cur, row, record: Dict[str, Any], group_name: str) -> Optional[Dict[str, Any]]:
    """What a stranger sees: no names, contacts or device keys."""
    lists = _entries(cur, dict(row))
    left = seats_left(row["slots"], len(lists["going"]))
    return {
        "keo_token": row["keo_token"],
        "title": row["title"],
        "starts_at": row["starts_at"],
        "venue": row["venue"],
        "group_name": group_name,
        "slots": int(row["slots"] or 0),
        "going": len(lists["going"]),
        "seats_left": left,
        "guest_fee": int(row["guest_fee"] or 0),
        "deposit": int(row["deposit"] or 0),
        "notice_hours": _cancel_hours(row),
        "level": row["level"] or "",
        "tags": _tag_list(row["tags"]),
        **_recruit_fields(dict(row)),
        "host": record,
    }


def _open_listing_row(cur, keo_token: str):
    code = str(keo_token or "").strip().upper()
    cur.execute("SELECT * FROM signups WHERE keo_token = ?", (code,))
    row = cur.fetchone()
    if not row or row["status"] != "open" or row["session_id"] or _has_started(row) or _hidden_by_reports(cur, row["id"]):
        raise HTTPException(status_code=404, detail="Tin này đã hết hạn hoặc đã gỡ.")
    return row


# ---------- Public: list, ask to join, my requests, report ----------


@router.get("/api/keo")
def list_keo(request: Request, q: str = "", day: str = "", max_fee: int = 0, area: str = "", min_seats: int = 0):
    _gate()
    if not _keo_read_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Tải nhiều quá, chờ một chút nhé.")
    today = today_vn()
    until = (today + timedelta(days=LIST_AHEAD_DAYS)).isoformat()
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT s.*, g.name AS group_name FROM signups s JOIN groups g ON g.id = s.group_id
            WHERE s.keo_token IS NOT NULL AND s.status = 'open' AND s.session_id IS NULL
              AND substr(s.starts_at, 1, 10) BETWEEN ? AND ?
            ORDER BY s.starts_at ASC, s.id ASC LIMIT 200
            """,
            (today.isoformat(), until),
        )
        rows = [r for r in cur.fetchall() if not _has_started(r) and matches(q[:60], r["venue"], r["title"], r["group_name"])]
        rows = [r for r in rows if not _hidden_by_reports(cur, r["id"])]
        records = _records(cur, sorted({r["group_id"] for r in rows}))
        items = []
        for r in rows:
            item = _listing(cur, r, records[r["group_id"]], r["group_name"])
            if item["seats_left"] == 0:
                continue  # "Còn chỗ": a full listing never shows
            if not fits_filters(item, day[:10], max(0, int(max_fee or 0)), area[:40], max(0, min(int(min_seats or 0), 20))):
                continue
            items.append(item)
            if len(items) >= 30:
                break
        return {"items": items, "ahead_days": LIST_AHEAD_DAYS}


@router.post("/api/keo/{keo_token}/requests", status_code=201)
def ask_to_join(keo_token: str, payload: KeoRequestIn, request: Request):
    _gate()
    device = _hash(payload.device_key)
    with db_cursor() as cur:
        row = _open_listing_row(cur, keo_token)
        cur.execute(
            "SELECT * FROM keo_requests WHERE signup_id = ? AND device_hash = ? AND status IN ('pending', 'approved')",
            (row["id"], device),
        )
        existing = cur.fetchone()
        if existing:
            return {"request": _mine_view(cur, existing), "duplicate": True}
        consents.require(cur, request, payload.device_key)
        consents.ensure_adult(cur, request, payload.device_key)
        if not _keo_request_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Máy này đã xin vào nhiều kèo trong 1 giờ. Thử lại sau nhé.")
        cur.execute("SELECT 1 FROM keo_blocks WHERE group_id = ? AND device_hash = ?", (row["group_id"], device))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="Kèo này hiện không nhận thêm người. Hẹn bạn kèo khác nhé.")
        cur.execute("SELECT COUNT(*) AS n FROM keo_requests WHERE device_hash = ? AND status = 'pending'", (device,))
        if int(cur.fetchone()["n"]) >= MAX_PENDING_PER_DEVICE:
            raise HTTPException(status_code=409, detail="Bạn đang chờ duyệt 5 kèo rồi. Đợi trưởng nhóm trả lời hoặc hủy bớt nhé.")
        cur.execute("SELECT COUNT(*) AS n FROM keo_requests WHERE signup_id = ? AND status = 'pending'", (row["id"],))
        if int(cur.fetchone()["n"]) >= MAX_PENDING_PER_SHEET:
            raise HTTPException(status_code=409, detail="Kèo này đang có nhiều người xin vào. Thử kèo khác nhé.")
        name = " ".join(payload.name.split())[:40]
        # The profile goes along only when the person ticked it, from their own login.
        account_id = None
        if payload.with_profile and request.headers.get("x-smashpay-app") == "1":
            account_id = login_account_id(request)
            if account_id and profiles.profile_row(cur, account_id) is None:
                account_id = None
        cur.execute(
            """
            INSERT INTO keo_requests (signup_id, group_id, name, name_key, gender, level, note, contact, device_key, device_hash, account_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["id"],
                row["group_id"],
                name,
                name_key(name),
                payload.gender,
                payload.level,
                " ".join(payload.note.split()),
                payload.contact.strip(),
                payload.device_key,
                device,
                account_id,
            ),
        )
        new_id = cur.lastrowid
        record_monetization_event(cur, "keo", "request", row["group_id"])
        if _known_player(cur, row["group_id"], payload.device_key, name_key(name)):
            # Đợt 8.9: someone the group knows (same phone, same name, a few evenings, no
            # late give-ups or no-shows) goes straight onto the list; strangers wait for the host.
            cur.execute("SELECT * FROM keo_requests WHERE id = ?", (new_id,))
            try:
                _let_in(cur, cur.fetchone(), row)
                cur.execute("UPDATE keo_requests SET auto = 1 WHERE id = ?", (new_id,))
                record_monetization_event(cur, "keo", "auto_approve", row["group_id"])
            except HTTPException:
                pass  # a name clash: the host decides as usual
        cur.execute("SELECT * FROM keo_requests WHERE id = ?", (new_id,))
        return {"request": _mine_view(cur, cur.fetchone()), "duplicate": False}


def _known_player(cur, group_id: int, device_key: str, key: str) -> bool:
    """This phone already signed up with this name on the group's sheets, that name played
    at least KNOWN_MIN_SESSIONS evenings with the group, and has no strikes."""
    cur.execute(
        """
        SELECT 1 FROM signup_entries e JOIN signups s ON s.id = e.signup_id
        WHERE s.group_id = ? AND e.device_key = ? AND e.name_key = ? LIMIT 1
        """,
        (group_id, device_key, key),
    )
    if not cur.fetchone():
        return False
    cur.execute("SELECT id, name FROM members WHERE group_id = ?", (group_id,))
    ids = [int(r["id"]) for r in cur.fetchall() if name_key(r["name"]) == key]
    if not ids:
        return False
    marks = ",".join("?" * len(ids))
    cur.execute(
        f"""SELECT COUNT(DISTINCT sp.session_id) AS n FROM session_participants sp JOIN sessions s ON s.id = sp.session_id
            WHERE sp.member_id IN ({marks}) AND COALESCE(s.is_template, 0) = 0""",
        ids,
    )
    if int(cur.fetchone()["n"]) < KNOWN_MIN_SESSIONS:
        return False
    trust = _trust_book(cur, group_id, {key}).get(key, {})
    return not (int(trust.get("late", 0)) or int(trust.get("no_show", 0)))


def _mine_view(cur, req) -> Dict[str, Any]:
    cur.execute("SELECT s.*, g.name AS group_name FROM signups s JOIN groups g ON g.id = s.group_id WHERE s.id = ?", (req["signup_id"],))
    sheet = cur.fetchone()
    view = {
        "id": int(req["id"]),
        "name": req["name"],
        "status": req["status"],
        "created_at": req["created_at"],
        "title": sheet["title"] if sheet else "",
        "starts_at": sheet["starts_at"] if sheet else "",
        "venue": sheet["venue"] if sheet else "",
        "group_name": sheet["group_name"] if sheet else "",
        "keo_token": sheet["keo_token"] if sheet else None,
    }
    if req["status"] == "approved" and sheet:
        # Only the phone that asked learns the sheet link, so it can see its place and give it up.
        view["token"] = sheet["token"]
    return view


@router.post("/api/keo/requests/mine")
def my_requests(payload: KeoDeviceIn):
    _gate()
    with db_cursor() as cur:
        return _mine_list(cur, payload.device_key)


@router.post("/api/keo/requests/{request_id}/cancel")
def cancel_request(request_id: int, payload: KeoDeviceIn):
    _gate()
    with db_cursor() as cur:
        cur.execute("SELECT * FROM keo_requests WHERE id = ? AND device_hash = ?", (request_id, _hash(payload.device_key)))
        req = cur.fetchone()
        if not req:
            raise HTTPException(status_code=404, detail="Không thấy yêu cầu này trên máy bạn.")
        if req["status"] == "approved":
            raise HTTPException(status_code=409, detail="Trưởng nhóm đã nhận bạn rồi — mở kèo và bấm “Nhường chỗ” nếu bận nhé.")
        if req["status"] == "pending":
            cur.execute("UPDATE keo_requests SET status = 'cancelled', decided_at = ? WHERE id = ?", (_now(), request_id))
        return _mine_list(cur, payload.device_key)


def _mine_list(cur, device_key: str) -> Dict[str, Any]:
    since = (today_vn() - timedelta(days=30)).isoformat()
    cur.execute(
        "SELECT * FROM keo_requests WHERE device_hash = ? AND created_at >= ? ORDER BY id DESC LIMIT 20",
        (_hash(device_key), since),
    )
    return {"requests": [_mine_view(cur, r) for r in cur.fetchall()]}


@router.post("/api/keo/{keo_token}/report")
def report_listing(keo_token: str, payload: KeoReportIn, request: Request):
    _gate()
    ip = _client_ip(request)
    if not _keo_report_limiter.hit(ip):
        raise HTTPException(status_code=429, detail="Bạn đã báo nhiều tin rồi. Cảm ơn bạn!")
    with db_cursor() as cur:
        code = str(keo_token or "").strip().upper()
        cur.execute("SELECT id, group_id FROM signups WHERE keo_token = ?", (code,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Tin này đã gỡ.")
        cur.execute(
            "INSERT INTO keo_reports (signup_id, ip_hash, reason) VALUES (?, ?, ?)",
            (row["id"], _hash(ip), payload.reason),
        )
        record_monetization_event(cur, "keo", f"report_{payload.reason}", row["group_id"])
    return {"ok": True}


# ---------- Host: list a sheet, approve / decline ----------


def _request_host_view(r, cur=None) -> Dict[str, Any]:
    keys = r.keys() if hasattr(r, "keys") else []
    account_id = r["account_id"] if "account_id" in keys else None
    return {
        "profile": profiles.keo_card(cur, account_id, int(r["group_id"])) if (cur is not None and account_id) else None,
        "id": int(r["id"]),
        "name": r["name"],
        "gender": r["gender"] or "",
        "level": r["level"] or "",
        "note": r["note"] or "",
        "contact": r["contact"] or "",
        "zalo_url": zalo_url(r["contact"] or ""),
        "status": r["status"],
        "auto": bool(r["auto"]),
        "created_at": r["created_at"],
        "decided_at": r["decided_at"],
    }


def _host_view(cur, group_id: int) -> Dict[str, Any]:
    cur.execute(
        "SELECT id, keo_token FROM signups WHERE group_id = ? AND substr(starts_at, 1, 10) >= ?",
        (group_id, (today_vn() - timedelta(days=2)).isoformat()),
    )
    sheets = {int(r["id"]): {"listed": bool(r["keo_token"]), "pending": [], "decided": []} for r in cur.fetchall()}
    if sheets:
        marks = ",".join("?" * len(sheets))
        cur.execute(f"SELECT * FROM keo_requests WHERE signup_id IN ({marks}) ORDER BY id ASC", list(sheets))
        for r in cur.fetchall():
            bucket = "pending" if r["status"] == "pending" else "decided"
            sheets[int(r["signup_id"])][bucket].append(_request_host_view(r, cur))
        for s in sheets.values():
            s["decided"] = s["decided"][-10:]
    record = _records(cur, [group_id])[group_id]
    return {"enabled": True, "sheets": sheets, "record": record}


@router.get("/api/keo/host")
def host_overview(access: Dict[str, Any] = Depends(require_owner)):
    if not feature_on("open_discovery"):
        return {"enabled": False, "sheets": {}, "record": None}
    with db_cursor() as cur:
        return _host_view(cur, access["group_id"])


@router.put("/api/signups/{signup_id}/keo")
def list_sheet(signup_id: int, payload: KeoListIn, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    with db_cursor() as cur:
        row = _signup_for_group(cur, signup_id, access["group_id"])
        if payload.listed:
            if row["status"] != "open" or row["session_id"] or _has_started(row):
                raise HTTPException(status_code=409, detail="Chỉ đăng được lịch đang mở và chưa tới giờ.")
            if len(str(row["starts_at"] or "")) < 16:
                raise HTTPException(status_code=400, detail="Ghi giờ đánh trước khi đăng lên Tìm kèo nhé.")
            if not str(row["venue"] or "").strip():
                raise HTTPException(status_code=400, detail="Ghi sân trước khi đăng lên Tìm kèo nhé — người lạ cần biết chỗ.")
            if not row["keo_token"]:
                today = today_vn().isoformat()
                cur.execute(
                    "SELECT COUNT(*) AS n FROM signups WHERE group_id = ? AND substr(keo_listed_at, 1, 10) = ?",
                    (access["group_id"], today),
                )
                if int(cur.fetchone()["n"]) >= MAX_LISTINGS_PER_DAY:
                    raise HTTPException(
                        status_code=429,
                        detail=f"Mỗi nhóm đăng tối đa {MAX_LISTINGS_PER_DAY} tin Tìm kèo mỗi ngày (chống tin rác). Mai đăng tiếp nhé.",
                    )
                cur.execute(
                    "UPDATE signups SET keo_token = ?, keo_listed_at = datetime('now', 'localtime') WHERE id = ?",
                    (_new_keo_token(cur), signup_id),
                )
                record_monetization_event(cur, "keo", "list", access["group_id"])
        else:
            cur.execute("UPDATE signups SET keo_token = NULL WHERE id = ?", (signup_id,))
            cur.execute(
                "UPDATE keo_requests SET status = 'declined', decided_at = ? WHERE signup_id = ? AND status = 'pending'",
                (_now(), signup_id),
            )
        return _host_view(cur, access["group_id"])


def _host_request(cur, request_id: int, group_id: int):
    cur.execute("SELECT * FROM keo_requests WHERE id = ? AND group_id = ?", (request_id, group_id))
    req = cur.fetchone()
    if not req:
        raise HTTPException(status_code=404, detail="Không thấy yêu cầu này.")
    if req["status"] != "pending":
        raise HTTPException(status_code=409, detail="Yêu cầu này đã được trả lời rồi.")
    return req


def _request_with_profile(cur, request_id: int, group_id: int):
    """A request of this group whose sender attached their profile (any status: the host may
    look back at someone already let in)."""
    cur.execute("SELECT * FROM keo_requests WHERE id = ? AND group_id = ?", (request_id, group_id))
    req = cur.fetchone()
    if not req or not req["account_id"]:
        raise HTTPException(status_code=404, detail="Người này không gửi kèm hồ sơ.")
    return req


@router.get("/api/keo/host/requests/{request_id}/profile")
def request_profile(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    gid = int(access["group_id"])
    with db_cursor() as cur:
        req = _request_with_profile(cur, request_id, gid)
        card = profiles.keo_card(cur, int(req["account_id"]), gid, full=True)
        if not card:
            raise HTTPException(status_code=404, detail="Người này không gửi kèm hồ sơ.")
        record_monetization_event(cur, "keo", "profile_open", gid)
        return {"request": _request_host_view(req), "profile": card}


@router.get("/api/keo/host/requests/{request_id}/photo")
def request_photo(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    gid = int(access["group_id"])
    with db_cursor() as cur:
        req = _request_with_profile(cur, request_id, gid)
        profile = profiles.profile_row(cur, int(req["account_id"])) or {}
        cur.execute("SELECT 1 FROM profile_photo_reports WHERE account_id = ? AND group_id = ?", (req["account_id"], gid))
        reported = cur.fetchone() is not None
    path = profiles.photo_path(int(req["account_id"]), profile.get("photo") or "x") if profile.get("photo") else None
    if reported or not path or not path.exists():
        raise HTTPException(status_code=404, detail="Không có ảnh.")
    from fastapi.responses import Response

    return Response(path.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


@router.get("/api/keo/host/requests/{request_id}/cover")
def request_cover(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    gid = int(access["group_id"])
    with db_cursor() as cur:
        req = _request_with_profile(cur, request_id, gid)
        profile = profiles.profile_row(cur, int(req["account_id"])) or {}
        cur.execute("SELECT 1 FROM profile_photo_reports WHERE account_id = ? AND group_id = ?", (req["account_id"], gid))
        reported = cur.fetchone() is not None
    path = profiles.photo_path(int(req["account_id"]), profile["cover_photo"]) if profile.get("cover_photo") else None
    if reported or not path or not path.exists():
        raise HTTPException(status_code=404, detail="Không có ảnh bìa.")
    from fastapi.responses import Response

    return Response(path.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


@router.post("/api/keo/host/requests/{request_id}/report-photo")
def report_request_photo(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    """"Báo ảnh không phù hợp": the photo and the cover photo are gone for this group at once;
    hosts of PHOTO_REPORTS_TO_REMOVE different groups → both are removed from the profile."""
    _gate()
    gid = int(access["group_id"])
    with db_cursor() as cur:
        req = _request_with_profile(cur, request_id, gid)
        account_id = int(req["account_id"])
        profile = profiles.profile_row(cur, account_id) or {}
        cur.execute(
            "INSERT OR IGNORE INTO profile_photo_reports (account_id, group_id, photo, created_at) VALUES (?, ?, ?, ?)",
            (account_id, gid, profile.get("photo") or "", datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")),
        )
        cur.execute("SELECT COUNT(*) AS n FROM profile_photo_reports WHERE account_id = ?", (account_id,))
        removed = int(cur.fetchone()["n"]) >= profiles.PHOTO_REPORTS_TO_REMOVE and bool(profile.get("photo") or profile.get("cover_photo"))
        if removed:
            cur.execute(
                "UPDATE account_profiles SET photo = '', photo_at = '', cover_photo = '', cover_at = '' WHERE account_id = ?",
                (account_id,),
            )
        record_monetization_event(cur, "keo", "photo_report", gid)
    if removed:
        profiles.remove_photo(account_id, profile.get("photo") or "")
        profiles.remove_photo(account_id, profile.get("cover_photo") or "")
    return {"ok": True, "removed": removed}


@router.post("/api/keo/host/requests/{request_id}/approve")
def approve_request(request_id: int, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    with db_cursor() as cur:
        req = _host_request(cur, request_id, access["group_id"])
        sheet = _signup_for_group(cur, req["signup_id"], access["group_id"])
        _let_in(cur, req, sheet)
        record_monetization_event(cur, "keo", "approve", access["group_id"])
        return _host_view(cur, access["group_id"])


def _let_in(cur, req, sheet) -> None:
    """Put the asker on the sheet and mark the request approved."""
    if sheet["status"] != "open" or sheet["session_id"]:
        raise HTTPException(status_code=409, detail="Lịch này đã đóng — mở lại đăng ký trước khi nhận người.")
    name = req["name"]
    result = _add_entry(cur, sheet, name, req["device_key"], req["gender"], req["level"])
    if result["duplicate"]:
        # Someone on the sheet has the same name: keep both apart.
        name = f"{req['name'][:33]} (mới)"
        result = _add_entry(cur, sheet, name, req["device_key"], req["gender"], req["level"])
        if result["duplicate"]:
            raise HTTPException(status_code=409, detail="Danh sách đã có tên này. Thêm tay với tên khác nhé.")
    cur.execute(
        "UPDATE keo_requests SET status = 'approved', entry_id = ?, decided_at = ? WHERE id = ?",
        (result["entry_id"], _now(), req["id"]),
    )


@router.post("/api/keo/host/requests/{request_id}/decline")
def decline_request(request_id: int, payload: KeoDeclineIn, access: Dict[str, Any] = Depends(require_owner)):
    _gate()
    with db_cursor() as cur:
        req = _host_request(cur, request_id, access["group_id"])
        cur.execute("UPDATE keo_requests SET status = 'declined', decided_at = ? WHERE id = ?", (_now(), request_id))
        if payload.block:
            cur.execute(
                "INSERT OR IGNORE INTO keo_blocks (group_id, device_hash) VALUES (?, ?)",
                (access["group_id"], req["device_hash"]),
            )
            cur.execute(
                "UPDATE keo_requests SET status = 'declined', decided_at = ? WHERE group_id = ? AND device_hash = ? AND status = 'pending'",
                (_now(), access["group_id"], req["device_hash"]),
            )
        record_monetization_event(cur, "keo", "block" if payload.block else "decline", access["group_id"])
        return _host_view(cur, access["group_id"])


# ---------- Chủ web: tin bị báo cáo (Đợt 6.2, tab Việc cần làm) ----------
# Only listings with reports in the last 30 days. No IP, no device, no requester names.


def _reported(cur) -> List[Dict[str, Any]]:
    since = (today_vn() - timedelta(days=30)).isoformat()
    cur.execute(
        """
        SELECT r.signup_id, r.reason, COUNT(DISTINCT r.ip_hash) AS n, MAX(r.created_at) AS last_at,
               s.title, s.starts_at, s.venue, s.keo_token, s.group_id, g.name AS group_name
        FROM keo_reports r
        JOIN signups s ON s.id = r.signup_id
        JOIN groups g ON g.id = s.group_id
        WHERE r.created_at >= ?
        GROUP BY r.signup_id, r.reason
        ORDER BY last_at DESC
        """,
        (since,),
    )
    out: Dict[int, Dict[str, Any]] = {}
    for r in cur.fetchall():
        sid = int(r["signup_id"])
        item = out.setdefault(
            sid,
            {
                "signup_id": sid,
                "group_id": int(r["group_id"]),
                "group_name": r["group_name"],
                "title": r["title"] or "",
                "starts_at": r["starts_at"] or "",
                "venue": r["venue"] or "",
                "listed": bool(r["keo_token"]),
                "reasons": {},
                "last_at": r["last_at"],
            },
        )
        item["reasons"][r["reason"]] = int(r["n"])
        item["last_at"] = max(item["last_at"], r["last_at"])
    for sid, item in out.items():
        cur.execute(
            "SELECT COUNT(DISTINCT ip_hash) AS n FROM keo_reports WHERE signup_id = ? AND created_at >= ?",
            (sid, since),
        )
        item["reports"] = int(cur.fetchone()["n"])
        item["hidden"] = item["reports"] >= REPORT_HIDE
    items = sorted(out.values(), key=lambda i: i["last_at"], reverse=True)
    return sorted(items, key=lambda i: i["reports"], reverse=True)


@router.get("/api/admin/keo-reports")
def admin_keo_reports(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return {"items": _reported(cur), "hide_at": REPORT_HIDE, "enabled": feature_on("open_discovery")}


def _admin_sheet(cur, signup_id: int):
    cur.execute("SELECT id, group_id FROM signups WHERE id = ?", (signup_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch này.")
    return row


@router.post("/api/admin/keo-reports/{signup_id}/dismiss")
def admin_keo_dismiss(signup_id: int, _: str = Depends(require_admin_write)):
    """The listing is fine: forget its reports (it shows again if it was hidden)."""
    with db_cursor() as cur:
        row = _admin_sheet(cur, signup_id)
        cur.execute("DELETE FROM keo_reports WHERE signup_id = ?", (signup_id,))
        record_monetization_event(cur, "keo", "admin_dismiss", row["group_id"])
        return {"items": _reported(cur)}


@router.post("/api/admin/keo-reports/{signup_id}/unlist")
def admin_keo_unlist(signup_id: int, _: str = Depends(require_admin_write)):
    """Take the listing off Tìm kèo (the sheet and its names stay with the group)."""
    with db_cursor() as cur:
        row = _admin_sheet(cur, signup_id)
        cur.execute("UPDATE signups SET keo_token = NULL WHERE id = ?", (signup_id,))
        cur.execute(
            "UPDATE keo_requests SET status = 'declined', decided_at = ? WHERE signup_id = ? AND status = 'pending'",
            (_now(), signup_id),
        )
        cur.execute("DELETE FROM keo_reports WHERE signup_id = ?", (signup_id,))
        record_monetization_event(cur, "keo", "admin_unlist", row["group_id"])
        return {"items": _reported(cur)}
