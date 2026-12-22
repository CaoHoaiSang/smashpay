"""Ảnh sân (đợt 3, mẫu AS1–AS7 bản 3; behind features.court_partners, off). Pure rules: court_photos.py.

Court owner (the court page /?san=<token>, the court owner's approved login):
- GET    /api/court/{token}/photos                 one row per court + the four optional amenity photos + facts
- POST   /api/court/{token}/photos                 a photo taken in the app's camera {slot, photo (base64 JPEG)}
- DELETE /api/court/{token}/photos/{id}            take a photo back (pending or shown)
- PUT    /api/court/{token}/amenities              the facts the court ticks
- GET    /api/court/{token}/photos/{id}/img        the court owner's own photo, any status

Players:
- GET  /api/courts/photos/{id}/img                 a photo players may see (approved, fresh, not hidden)
- GET  /api/courts/photo-asks                      "Sân 5 có như ảnh không?" for this phone (checked in by QR)
- POST /api/courts/photo-checks/{hold_id}          the answer, once per phone and evening

Site owner (/quan-tri → Đối tác → Ảnh sân):
- GET  /api/admin/court-photos                     waiting photos by court, player reports, photos getting old
- POST /api/admin/court-photos/decide              approve these, send these back with a reason
- GET  /api/admin/court-photos/{id}/img

Photos are of the business, never of people: a photo with people is sent back. The server strips every
metadata block (routes_stories.clean_jpeg); the court number and date are drawn on the picture by the
app's camera screen. Player answers carry no name — the court only ever sees counts.
"""

import base64
import json
import os
import secrets
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import court_photos as cp
from api.deps import _client_ip, require_access, require_admin, require_admin_write
from api.routes_checkin import _device_hash
from api.routes_courts import SWITCH, _court_by_token, _court_owner, _gate, _now_text, _visible
from api.routes_stories import clean_jpeg
from database import db_cursor
from monetization import feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()
_upload_limiter = SlidingWindowLimiter(limit=60, window_seconds=3600)
_check_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)


def reset_limiters() -> None:
    _upload_limiter.clear()
    _check_limiter.clear()


def _dir(partner_id: int) -> Path:
    base = Path(os.getenv("DATA_DIR", "data")) / "court_photos" / str(int(partner_id))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _path(row) -> Optional[Path]:
    name = str(row["file"] or "")
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    p = _dir(int(row["partner_id"])) / name
    return p if p.is_file() else None


def _send(row) -> FileResponse:
    p = _path(row)
    if not p:
        raise HTTPException(status_code=404, detail="Không thấy ảnh.")
    return FileResponse(
        str(p),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'"},
    )


def _json(text: Any, default):
    try:
        out = json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
    return out if isinstance(out, type(default)) else default


def _photos(cur, partner_id: int, statuses=("pending", "ok", "rejected")) -> List[Dict[str, Any]]:
    marks = ",".join("?" * len(statuses))
    cur.execute(f"SELECT * FROM court_photos WHERE partner_id = ? AND status IN ({marks}) ORDER BY id", (int(partner_id), *statuses))
    return [dict(r) for r in cur.fetchall()]


def _photo_view(p: Dict[str, Any], today) -> Dict[str, Any]:
    return {
        "id": p["id"],
        "slot": p["slot"],
        "status": p["status"],
        "reason": dict(cp.REJECT_REASONS).get(p["reason"], p["reason"]),
        "taken_at": p["taken_at"][:10],
        "age": cp.age_days(p["taken_at"], today),
        "fresh": cp.freshness(p["taken_at"], today),
        "hidden": bool(p["hidden_at"]),
    }


def owner_summary(cur, partner) -> Dict[str, Any]:
    """AS1: one entry per court and per amenity — the photo players see now, and a newer one waiting."""
    today = today_vn()
    rows = _photos(cur, partner["id"])
    labels = cp.court_labels(partner["courts"])

    def entry(slot: str) -> Dict[str, Any]:
        mine = [p for p in rows if p["slot"] == slot]
        shown = [p for p in mine if p["status"] == "ok"]
        waiting = [p for p in mine if p["status"] == "pending"]
        sent_back = [p for p in mine if p["status"] == "rejected"]
        cur_photo = shown[-1] if shown else None
        return {
            "slot": slot,
            "label": cp.slot_label(slot),
            "photo": _photo_view(cur_photo, today) if cur_photo else None,
            "waiting": _photo_view(waiting[-1], today) if waiting else None,
            "sent_back": _photo_view(sent_back[-1], today) if sent_back and not waiting and (not cur_photo or sent_back[-1]["id"] > cur_photo["id"]) else None,
        }

    courts = [entry(c) for c in labels]
    amenities = [entry(k) for k in cp.AMENITY_KEYS]
    # A court counts once it has a photo shown or one waiting for review (mẫu AS1: "5/8 sân có ảnh").
    missing = cp.missing_courts(labels, [c["slot"] for c in courts if c["photo"] or c["waiting"]])
    old = [c for c in courts if c["photo"] and c["photo"]["fresh"] == "old"]
    return {
        "courts": courts,
        "amenities": amenities,
        "facts": cp.clean_facts(_json(partner["amenities"] if "amenities" in partner.keys() else "", {})),
        "fact_list": [{"key": k, "label": label} for k, label in cp.FACTS],
        "have": len(labels) - len(missing),
        "total": len(labels),
        "missing": missing,
        "old": [{"slot": c["slot"], "age": c["photo"]["age"], "until": (today + timedelta(days=cp.FRESH_DAYS - int(c["photo"]["age"] or 0))).isoformat()} for c in old],
        "fresh_days": cp.FRESH_DAYS,
        "remind_days": cp.REMIND_DAYS,
    }


@router.get("/api/court/{token}/photos")
def court_photos_page(token: str, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token)
        return owner_summary(cur, p)


class CourtPhotoIn(BaseModel):
    slot: str = Field(..., min_length=1, max_length=24)
    photo: str = Field(..., min_length=100, max_length=1_300_000)


@router.post("/api/court/{token}/photos", status_code=201)
def court_photo_upload(token: str, body: CourtPhotoIn, request: Request):
    if not _upload_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    raw_text = body.photo.split(",", 1)[1] if body.photo.startswith("data:") else body.photo
    try:
        raw = base64.b64decode(raw_text, validate=True)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Ảnh không đọc được.")
    if len(raw) > cp.MAX_BYTES:
        raise HTTPException(status_code=413, detail="Ảnh quá lớn.")
    try:
        clean, width, height = clean_jpeg(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Chỉ nhận ảnh chụp trong app (JPEG).")
    if min(width, height) < cp.MIN_SIDE or max(width, height) > cp.MAX_SIDE:
        raise HTTPException(status_code=400, detail="Ảnh quá nhỏ hoặc quá lớn — chụp lại trong app nhé.")
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        slot = cp.clean_slot(body.slot, p["courts"])
        if not slot:
            raise HTTPException(status_code=400, detail="Chọn đúng số sân hoặc mục tiện ích trước khi chụp.")
        name = f"{secrets.token_hex(10)}.jpg"
        (_dir(p["id"]) / name).write_bytes(clean)
        # A newer photo waiting for the same slot replaces the older one still waiting.
        cur.execute("SELECT * FROM court_photos WHERE partner_id = ? AND slot = ? AND status = 'pending'", (p["id"], slot))
        for old in cur.fetchall():
            f = _path(old)
            if f:
                f.unlink(missing_ok=True)
            cur.execute("DELETE FROM court_photos WHERE id = ?", (old["id"],))
        cur.execute(
            "INSERT INTO court_photos (partner_id, slot, file, width, height, taken_at, account_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (p["id"], slot, name, width, height, _now_text(), p["account_id"]),
        )
        record_monetization_event(cur, "court_photo", "upload", None)
        return owner_summary(cur, p)


@router.delete("/api/court/{token}/photos/{photo_id}")
def court_photo_delete(token: str, photo_id: int, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        cur.execute("SELECT * FROM court_photos WHERE id = ? AND partner_id = ?", (photo_id, p["id"]))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy ảnh.")
        f = _path(row)
        if f:
            f.unlink(missing_ok=True)
        cur.execute("UPDATE court_photos SET status = 'removed', file = '' WHERE id = ?", (photo_id,))
        return owner_summary(cur, p)


class AmenitiesIn(BaseModel):
    facts: Dict[str, Optional[bool]] = Field(default_factory=dict)


@router.put("/api/court/{token}/amenities")
def court_amenities(token: str, body: AmenitiesIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        facts = cp.clean_facts(body.facts)
        cur.execute("UPDATE partners SET amenities = ? WHERE id = ?", (json.dumps(facts), p["id"]))
        cur.execute("SELECT * FROM partners WHERE id = ?", (p["id"],))
        return owner_summary(cur, cur.fetchone())


@router.get("/api/court/{token}/photos/{photo_id}/img")
def court_photo_owner_img(token: str, photo_id: int, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token)
        cur.execute("SELECT * FROM court_photos WHERE id = ? AND partner_id = ?", (photo_id, p["id"]))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy ảnh.")
        return _send(row)


# ---------------- players ----------------
def offer_photos(cur, partner, court: str) -> Dict[str, Any]:
    """AS4 / AS5: what an offer of `court` shows. Never another court's photo."""
    today = today_vn()
    rows = _photos(cur, partner["id"], ("ok",))
    pick = cp.for_offer(rows, court, today)

    def view(p):
        return {"id": p["id"], "slot": p["slot"], "label": cp.slot_label(p["slot"]), "age": cp.age_days(p["taken_at"], today), "taken_at": p["taken_at"][:10]} if p else None

    since = (today - timedelta(days=90)).isoformat()
    cur.execute(
        "SELECT verdict, COUNT(*) AS n FROM court_photo_checks WHERE partner_id = ? AND court = ? AND created_at >= ? GROUP BY verdict",
        (partner["id"], court, since),
    )
    counts = {r["verdict"]: int(r["n"]) for r in cur.fetchall()}
    total = counts.get("same", 0) + counts.get("diff", 0)
    facts = cp.clean_facts(_json(partner["amenities"] if "amenities" in partner.keys() else "", {}))
    return {
        "kind": pick["kind"],
        "main": view(pick["main"]),
        "hall": view(pick["hall"]),
        "extras": [view(x) for x in pick["extras"]],
        "facts": cp.fact_labels(facts),
        "match": {"same": counts.get("same", 0), "total": total} if cp.match_line(counts.get("same", 0), total) else None,
        "rank": cp.rank(pick["kind"]),
    }


@router.get("/api/courts/photos/{photo_id}/img")
def court_photo_public(photo_id: int):
    if not feature_on(SWITCH):
        raise HTTPException(status_code=404, detail="Không thấy ảnh.")
    with db_cursor() as cur:
        cur.execute("SELECT * FROM court_photos WHERE id = ?", (photo_id,))
        row = cur.fetchone()
        if not row or not cp.shown(dict(row), today_vn()):
            raise HTTPException(status_code=404, detail="Không thấy ảnh.")
        cur.execute("SELECT * FROM partners WHERE id = ?", (row["partner_id"],))
        partner = cur.fetchone()
        if not partner or not _visible(partner):
            raise HTTPException(status_code=404, detail="Không thấy ảnh.")
        return _send(row)


def _asks(cur, group_id: int, dev: str) -> List[Dict[str, Any]]:
    """Evenings of this group booked through the app (held / done) in the last ASK_DAYS days, after
    they ended, where this phone checked in by QR without a flag and has not answered yet."""
    if not dev:
        return []
    today = today_vn()
    since = (today - timedelta(days=cp.ASK_DAYS)).isoformat()
    now = _now_text()
    cur.execute(
        """
        SELECT h.*, s.session_id AS sess_id, p.name AS court_name
        FROM court_holds h JOIN signups s ON s.id = h.signup_id JOIN partners p ON p.id = h.partner_id
        WHERE h.group_id = ? AND h.status IN ('held', 'done') AND h.day >= ? AND h.day <= ? AND s.session_id IS NOT NULL
        ORDER BY h.day DESC, h.start DESC
        """,
        (group_id, since, today.isoformat()),
    )
    out = []
    for h in cur.fetchall():
        if f"{h['day']} {h['end']}:00" > now:
            continue
        cur.execute(
            "SELECT 1 FROM session_checkins WHERE session_id = ? AND device_hash = ? AND COALESCE(flag, '') = ''",
            (h["sess_id"], dev),
        )
        if not cur.fetchone():
            continue
        cur.execute("SELECT 1 FROM court_photo_checks WHERE hold_id = ? AND device_hash = ?", (h["id"], dev))
        if cur.fetchone():
            continue
        cur.execute("SELECT * FROM partners WHERE id = ?", (h["partner_id"],))
        partner = cur.fetchone()
        photos = offer_photos(cur, partner, h["court"])
        if photos["kind"] != "court" and not photos["extras"]:
            continue  # nothing of this court to compare with
        out.append(
            {
                "hold_id": h["id"],
                "court": h["court"],
                "court_name": h["court_name"],
                "day": h["day"],
                "start": h["start"],
                "end": h["end"],
                "photos": photos,
            }
        )
    return out


@router.get("/api/courts/photo-asks")
def photo_asks(access: Dict[str, Any] = Depends(require_access), x_device_key: Optional[str] = Header(None)):
    if not feature_on(SWITCH):
        return {"enabled": False, "asks": [], "reasons": []}
    with db_cursor() as cur:
        asks = _asks(cur, int(access["group_id"]), _device_hash(x_device_key) if x_device_key else "")
        return {"enabled": True, "asks": asks, "reasons": [{"key": k, "label": label} for k, label in cp.PLAYER_REASONS]}


class PhotoCheckIn(BaseModel):
    verdict: Literal["same", "diff"]
    reasons: List[str] = Field(default_factory=list, max_length=6)


def _rehide(cur, partner_id: int, court: str, target: str) -> None:
    """HIDE_REPORTS phones said "khác ảnh" about the photo in REPORT_DAYS → hide that one photo."""
    slot = court if target == "court" else target
    cur.execute("SELECT * FROM court_photos WHERE partner_id = ? AND slot = ? AND status = 'ok' AND hidden_at = '' ORDER BY id DESC LIMIT 1", (partner_id, slot))
    photo = cur.fetchone()
    if not photo:
        return
    cur.execute("SELECT * FROM court_photo_checks WHERE partner_id = ? AND court = ? AND verdict = 'diff'", (partner_id, court))
    reports = [dict(r) for r in cur.fetchall()]
    if target == "wc":
        reports = [r for r in reports if "wc_dirty" in _json(r["reasons"], [])]
    else:
        reports = [r for r in reports if any(cp.reason_target(x) == "court" for x in _json(r["reasons"], [])) or not _json(r["reasons"], [])]
    if cp.should_hide(reports, photo["decided_at"], today_vn()):
        cur.execute("UPDATE court_photos SET hidden_at = ? WHERE id = ?", (_now_text(), photo["id"]))


@router.post("/api/courts/photo-checks/{hold_id}")
def photo_check(
    hold_id: int,
    body: PhotoCheckIn,
    request: Request,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(None),
):
    _gate()
    if not _check_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    dev = _device_hash(x_device_key) if x_device_key else ""
    reasons = cp.clean_reasons(body.reasons) if body.verdict == "diff" else []
    with db_cursor() as cur:
        ask = next((a for a in _asks(cur, int(access["group_id"]), dev) if a["hold_id"] == hold_id), None)
        if not ask:
            raise HTTPException(status_code=403, detail="Chỉ người đã điểm danh QR ở buổi đó được trả lời, mỗi máy một lần.")
        cur.execute("SELECT partner_id FROM court_holds WHERE id = ?", (hold_id,))
        partner_id = int(cur.fetchone()["partner_id"])
        cur.execute(
            "INSERT INTO court_photo_checks (hold_id, partner_id, court, device_hash, verdict, reasons, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (hold_id, partner_id, ask["court"], dev, body.verdict, json.dumps(reasons), _now_text()),
        )
        if body.verdict == "diff":
            _rehide(cur, partner_id, ask["court"], "court")
            if "wc_dirty" in reasons:
                _rehide(cur, partner_id, ask["court"], "wc")
        record_monetization_event(cur, "court_photo", "check_" + body.verdict, access["group_id"])
        return {"ok": True}


# ---------------- site owner ----------------
def admin_view(cur) -> Dict[str, Any]:
    today = today_vn()
    cur.execute("SELECT * FROM partners WHERE kind = 'court' ORDER BY name")
    partners = {int(p["id"]): p for p in cur.fetchall()}
    waiting: Dict[int, List[Dict[str, Any]]] = {}
    cur.execute("SELECT * FROM court_photos WHERE status = 'pending' ORDER BY id")
    for r in cur.fetchall():
        waiting.setdefault(int(r["partner_id"]), []).append({"id": r["id"], "slot": r["slot"], "label": cp.slot_label(r["slot"]), "taken_at": r["taken_at"]})
    pending = [
        {"partner_id": pid, "name": partners[pid]["name"], "photos": photos} for pid, photos in waiting.items() if pid in partners
    ]
    since = (today - timedelta(days=cp.REPORT_DAYS)).isoformat()
    cur.execute("SELECT partner_id, court, device_hash, reasons FROM court_photo_checks WHERE verdict = 'diff' AND created_at >= ?", (since,))
    reported: Dict[tuple, Dict[str, Any]] = {}
    for r in cur.fetchall():
        key = (int(r["partner_id"]), r["court"])
        item = reported.setdefault(key, {"devices": set(), "reasons": {}})
        item["devices"].add(r["device_hash"])
        for x in _json(r["reasons"], []):
            item["reasons"][x] = item["reasons"].get(x, 0) + 1
    reports = []
    for (pid, court), item in reported.items():
        if pid not in partners:
            continue
        cur.execute("SELECT 1 FROM court_photos WHERE partner_id = ? AND slot = ? AND status = 'ok' AND hidden_at != ''", (pid, court))
        reports.append(
            {
                "partner_id": pid,
                "name": partners[pid]["name"],
                "court": court,
                "count": len(item["devices"]),
                "reasons": [f"{dict(cp.PLAYER_REASONS).get(k, k)} {n}" for k, n in sorted(item["reasons"].items(), key=lambda kv: -kv[1])],
                "hidden": bool(cur.fetchone()),
            }
        )
    old = []
    for pid, p in partners.items():
        ages = [cp.age_days(r["taken_at"], today) or 0 for r in _photos(cur, pid, ("ok",)) if cp.freshness(r["taken_at"], today) == "old"]
        if ages:
            old.append({"partner_id": pid, "name": p["name"], "count": len(ages), "age": max(ages), "days_left": cp.FRESH_DAYS - max(ages)})
    old.sort(key=lambda x: x["days_left"])
    return {
        "enabled": feature_on(SWITCH),
        "pending": pending,
        "reports": sorted(reports, key=lambda x: -x["count"]),
        "old": old,
        "reject_reasons": [{"key": k, "label": label} for k, label in cp.REJECT_REASONS],
        "hide_reports": cp.HIDE_REPORTS,
    }


@router.get("/api/admin/court-photos")
def admin_court_photos(_: Any = Depends(require_admin)):
    with db_cursor() as cur:
        return admin_view(cur)


class DecideIn(BaseModel):
    approve: List[int] = Field(default_factory=list, max_length=200)
    reject: Dict[str, str] = Field(default_factory=dict)


@router.post("/api/admin/court-photos/decide")
def admin_decide(body: DecideIn, _: Any = Depends(require_admin_write)):
    now = _now_text()
    with db_cursor() as cur:
        for raw_id, reason in body.reject.items():
            if reason not in cp.REJECT_REASON_KEYS:
                raise HTTPException(status_code=400, detail="Chọn lý do trả ảnh.")
            cur.execute("UPDATE court_photos SET status = 'rejected', reason = ?, decided_at = ? WHERE id = ? AND status = 'pending'", (reason, now, int(raw_id)))
        rejected = {int(k) for k in body.reject}
        for pid in body.approve:
            if int(pid) in rejected:
                continue
            cur.execute("SELECT * FROM court_photos WHERE id = ? AND status = 'pending'", (int(pid),))
            row = cur.fetchone()
            if not row:
                continue
            # The new photo replaces the one players saw for this slot; reports start from zero.
            cur.execute("UPDATE court_photos SET status = 'replaced' WHERE partner_id = ? AND slot = ? AND status = 'ok'", (row["partner_id"], row["slot"]))
            cur.execute("UPDATE court_photos SET status = 'ok', decided_at = ?, hidden_at = '' WHERE id = ?", (now, row["id"]))
        record_monetization_event(cur, "court_photo", "decide", None)
        return admin_view(cur)


@router.get("/api/admin/court-photos/{photo_id}/img")
def admin_court_photo_img(photo_id: int, _: Any = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM court_photos WHERE id = ?", (photo_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy ảnh.")
        return _send(row)
