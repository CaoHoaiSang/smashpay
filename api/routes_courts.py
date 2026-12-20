"""Sân trống giờ chót (đợt 3, mẫu ST1–ST6, ST9, ST2b–ST5b; thiết kế lại sau lượt rà 20/12/2026).
Pure part: court_offers.py. Everything here is behind features.court_partners (off until
SmashPay has a company and is registered as an e-commerce intermediary — Luật 122/2025).

Site owner (/quan-tri → Đối tác → Sân):
- GET  /api/admin/courts                         partners, requests waiting, this month's numbers
- POST /api/admin/courts                         a new court (pending)
- PUT  /api/admin/courts/{id}                    its details, plan, contract, price board
- POST /api/admin/courts/{id}/{action}           approve | pause | rotate | owner_ok | owner_no | bank_ok

Court page (/?san=<token>, needs the court owner's login, approved by the site owner):
- GET  /api/court/{token}
- POST /api/court/{token}/claim                  "Đây là sân của tôi" (the site owner approves)
- PUT  /api/court/{token}/booking                how it takes holds (ST9)
- POST /api/court/{token}/slots                  post empty court-hours (ST5b)
- POST /api/court/{token}/slots/{id}/full        "Sân đã kín"
- POST /api/court/{token}/holds/{id}/{action}    confirm | decline | received | not_received | no_show | cancel

Places and search (SS1–SS3, 20/12/2026):
- GET  /api/courts/places?q=                     partner courts matching what the host types
- GET  /api/courts/search?day=&part=&at=         Khám phá → Sân trống (no group needed)

Group host (ST1–ST3b):
- GET  /api/courts/offers?signup_id=             empty hours at the sheet's own court, overlapping it
- POST /api/courts/holds                         ask to hold one (login + the group's host)
- GET  /api/courts/holds/mine                    this login's holds
- POST /api/courts/holds/{id}/paid | cancel | report
- POST /api/signups/{id}/court-add               "Mở thêm chỗ" for the people waiting

SmashPay never receives money: deposits go straight to the court's account.
"""

import json
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

import court_offers as co
from api import name_claims
from api.deps import _client_ip, login_account_id, require_access, require_admin, require_admin_write
from database import db_cursor
from monetization import VN_TZ, _safe_http_url, feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()
SWITCH = "court_partners"
APP_HEADER = "x-smashpay-app"
_hold_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_court_page_limiter = SlidingWindowLimiter(limit=600, window_seconds=600)
_search_limiter = SlidingWindowLimiter(limit=240, window_seconds=600)


def reset_limiters() -> None:
    _hold_limiter.clear()
    _court_page_limiter.clear()
    _search_limiter.clear()


def now_vn() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _now_text() -> str:
    return now_vn().strftime("%Y-%m-%d %H:%M:%S")


def _gate() -> None:
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Sân đối tác chưa mở.")


def _login(request: Request, write: bool) -> int:
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới đặt sân được — sân cần biết ai đặt.")
    return int(account_id)


def _vnd(n: int) -> str:
    return f"{int(n):,}".replace(",", ".") + "đ"


def _json(text: Any, default):
    try:
        out = json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
    return out if isinstance(out, type(default)) else default


def _partner(cur, partner_id: int):
    cur.execute("SELECT * FROM partners WHERE id = ? AND kind = 'court'", (int(partner_id),))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy sân này.")
    return row


def _held_count(cur, partner_id: int) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM court_holds WHERE partner_id = ? AND status IN ('held', 'done', 'no_show')", (int(partner_id),))
    return int(cur.fetchone()["n"] or 0)


def _is_new(cur, partner) -> bool:
    return co.is_new(partner["approved_at"], _held_count(cur, int(partner["id"])), today_vn())


def _missing(partner) -> List[str]:
    """What the site owner still needs before a court can be switched on (S1)."""
    out = []
    if not partner["legal_name"]:
        out.append("tên pháp lý / tên chủ hộ")
    if not partner["tax_code"]:
        out.append("mã số thuế hoặc số đăng ký hộ kinh doanh")
    if not partner["contract_on"]:
        out.append("ngày ký hợp đồng")
    if partner["plan"] not in ("month", "per_use"):
        out.append("gói của sân (tháng hoặc theo lượt)")
    if not co.clean_board(_json(partner["price_board"], [])):
        out.append("bảng giá niêm yết (ảnh chụp ở sân)")
    if not partner["account_id"]:
        out.append("tài khoản đăng nhập của chủ sân")
    return out


def _takes_money(partner) -> bool:
    return co.clean_booking(_json(partner["booking"], {}))["pay_mode"] != "venue"


def _visible(partner) -> bool:
    """Shown to groups: switched on, paperwork complete, plan paid, and if it takes money up
    front, its bank account checked by the site owner after the last change."""
    if partner["status"] != "active" or _missing(partner):
        return False
    if partner["plan"] == "month" and str(partner["plan_until"] or "") < today_vn().isoformat():
        return False
    if _takes_money(partner) and partner["bank_status"] != "ok":
        return False
    return True


# ---------- time passing (S2: a paid claim never expires by itself) ----------

def _free_slot(cur, slot_id: int) -> None:
    cur.execute(
        f"SELECT COUNT(*) AS n FROM court_holds WHERE slot_id = ? AND status IN ({','.join('?' * len(co.LIVE))})",
        (int(slot_id), *co.LIVE),
    )
    if int(cur.fetchone()["n"] or 0) == 0:
        cur.execute("UPDATE court_slots SET status = 'open' WHERE id = ? AND status = 'held'", (int(slot_id),))
        _merge_slot(cur, int(slot_id))


# ---------- Cách A: a group books its own hours inside a longer free window ----------

def _split_slot(cur, slot_id: int, start: str, end: str, status: str) -> None:
    """The court said yes (held) or no (full) to `start`–`end` inside a longer window: that part
    keeps the slot's id and takes `status`, the rest is posted again as open pieces. Requests for
    other hours of the window move to the piece they are in."""
    cur.execute("SELECT * FROM court_slots WHERE id = ?", (int(slot_id),))
    s = dict(cur.fetchone())
    rest = co.split_rest(s["start"], s["end"], start, end)
    if rest:
        cur.execute(
            "UPDATE court_slots SET start = ?, end = ?, hide_at = ? WHERE id = ?",
            (start, end, co.moved_hide_at(s["hide_at"], s["day"], s["start"], start), s["id"]),
        )
        cur.execute("SELECT id, start, end FROM court_holds WHERE slot_id = ? AND status = 'requested'", (s["id"],))
        asks = [dict(r) for r in cur.fetchall()]
        for a, b in rest:
            cur.execute(
                """INSERT INTO court_slots (partner_id, day, court, start, end, list_price, price, hide_at, status, views,
                    created_at, auto, split_of) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', 0, ?, ?, ?)""",
                (
                    s["partner_id"], s["day"], s["court"], a, b, s["list_price"], s["price"],
                    co.moved_hide_at(s["hide_at"], s["day"], s["start"], a), _now_text(), int(s.get("auto") or 0), s["id"],
                ),
            )
            piece = cur.lastrowid
            for h in asks:
                if co.inside(h["start"], h["end"], a, b):
                    cur.execute("UPDATE court_holds SET slot_id = ? WHERE id = ?", (piece, h["id"]))
    cur.execute("UPDATE court_slots SET status = ? WHERE id = ?", (status, s["id"]))


def _merge_slot(cur, slot_id: int) -> None:
    """A part that is open again joins the open pieces it was cut from (never two posts the
    court made apart). Live requests on a joined piece follow it."""
    while True:
        cur.execute("SELECT * FROM court_slots WHERE id = ?", (int(slot_id),))
        s = cur.fetchone()
        if not s or s["status"] != "open" or "split_of" not in s.keys():
            return
        cur.execute(
            """SELECT * FROM court_slots WHERE partner_id = ? AND day = ? AND court = ? AND status = 'open' AND id != ?
                 AND price = ? AND list_price = ? AND (end = ? OR start = ?)
                 AND (split_of = ? OR id = ? OR (split_of = ? AND split_of != 0)) ORDER BY id LIMIT 1""",
            (s["partner_id"], s["day"], s["court"], s["id"], s["price"], s["list_price"], s["start"], s["end"], s["id"], s["split_of"], s["split_of"]),
        )
        n = cur.fetchone()
        if not n:
            return
        keep, drop = (s, n) if s["id"] < n["id"] else (n, s)
        start, end = min(s["start"], n["start"]), max(s["end"], n["end"])
        cur.execute(
            "UPDATE court_slots SET start = ?, end = ?, hide_at = ? WHERE id = ?",
            (start, end, co.moved_hide_at(keep["hide_at"], keep["day"], keep["start"], start), keep["id"]),
        )
        cur.execute(
            f"UPDATE court_holds SET slot_id = ? WHERE slot_id = ? AND status IN ({','.join('?' * len(co.LIVE))})",
            (keep["id"], drop["id"], *co.LIVE),
        )
        cur.execute("UPDATE court_slots SET split_of = ? WHERE split_of = ?", (keep["id"], drop["id"]))
        cur.execute("UPDATE court_slots SET status = 'gone' WHERE id = ?", (drop["id"],))
        slot_id = keep["id"]


def _sweep(cur) -> None:
    now = now_vn()
    cur.execute(f"SELECT * FROM court_holds WHERE status IN ({','.join('?' * len(co.LIVE))})", co.LIVE)
    for h in [dict(r) for r in cur.fetchall()]:
        new = co.swept(h, now)
        if new:
            cur.execute(
                "UPDATE court_holds SET status = ?, closed_at = ?, close_reason = ? WHERE id = ?",
                (new, _now_text(), "time" if new == "expired" else "", h["id"]),
            )
            if new == "expired":
                _free_slot(cur, h["slot_id"])
    keep = (now - timedelta(days=co.PHONE_KEEP_DAYS)).strftime("%Y-%m-%d")
    cur.execute("UPDATE court_holds SET phone = '' WHERE phone != '' AND day < ?", (keep,))
    cur.execute("UPDATE court_slots SET status = 'gone' WHERE status = 'open' AND day < ?", (today_vn().isoformat(),))


# ---------- views ----------

def _policy(h) -> Dict[str, Any]:
    return _json(h["policy"], {})


def _hold_view(cur, h, side: str) -> Dict[str, Any]:
    """side: 'player' (the login that asked), 'court' (the court's page), 'admin'."""
    pol = _policy(h)
    now = now_vn()
    out = {
        "id": h["id"],
        "code": h["code"],
        "status": h["status"],
        "day": h["day"],
        "court": h["court"],
        "start": h["start"],
        "end": h["end"],
        "price": h["price"],
        "amount": h["amount"],
        "deposit": h["deposit"],
        "at_venue": h["amount"] - h["deposit"],
        "pay_mode": pol.get("mode", "venue"),
        "cancel_hours": pol.get("cancel_hours", 24),
        "refund": bool(pol.get("refund")),
        "requested_at": h["requested_at"],
        "confirmed_at": h["confirmed_at"],
        "pay_deadline": h["pay_deadline"],
        "claimed_at": h["claimed_at"],
        "close_reason": h["close_reason"],
        "stale": co.claim_stale(dict(h), now),
        "name": h["name"],
        "main": bool(h["main"]) if "main" in h.keys() else False,
    }
    if h["status"] == "requested":
        asked = datetime.strptime(h["requested_at"], "%Y-%m-%d %H:%M:%S")
        out["reply_left"] = max(0, int((asked + timedelta(minutes=co.REPLY_MINUTES) - now).total_seconds()))
    if h["status"] == "confirmed" and h["pay_deadline"]:
        due = datetime.strptime(h["pay_deadline"], "%Y-%m-%d %H:%M:%S")
        out["pay_left"] = max(0, int((due - now).total_seconds()))
    partner = _partner(cur, h["partner_id"])
    if side == "player":
        out["court_name"] = partner["name"]
        out["address"] = partner["address"]
        out["maps_url"] = partner["maps_url"]
        out["pay_note"] = h["pay_note"]
        booking = co.clean_booking(_json(partner["booking"], {}))
        out["contact"] = {
            "zalo": partner["zalo"] if booking["zalo"] else "",
            "messenger": partner["messenger"] if booking["messenger"] else "",
            "phone": partner["phone"] if booking["sms"] else "",
        }
        out["seller"] = {"legal_name": partner["legal_name"], "tax_code": partner["tax_code"]}
        # The court's account only once it said yes, and only while money is due (S1).
        if h["deposit"] and h["status"] in ("confirmed", "paid_claimed") and partner["bank_status"] == "ok":
            out["bank"] = {"bank_id": partner["bank_id"], "account_no": partner["account_no"], "account_name": partner["account_name"]}
        out["message"] = co.message_text(partner["name"], h["name"], h["court"], h["day"], h["start"], h["end"], h["code"], h["deposit"] if h["status"] in ("paid_claimed", "held") else 0, h["pay_note"])
        out["refund_now"] = co.refund_due(pol, h["day"], h["start"], now)
        out["added"] = bool(h["added_to_signup"])
        out["signup_id"] = h["signup_id"]
    if side == "court":
        # S3: the full phone only while the hold is live and the evening has not passed.
        live = h["status"] in co.LIVE and h["day"] >= today_vn().isoformat()
        out["phone"] = h["phone"] if live else co.mask_phone(h["phone"])
        cur.execute(
            "SELECT COUNT(*) AS n FROM court_holds WHERE account_id = ? AND status = 'no_show' AND day >= ?",
            (h["account_id"], (today_vn() - timedelta(days=co.NO_SHOW_DAYS)).isoformat()),
        )
        out["no_shows"] = int(cur.fetchone()["n"] or 0)
        if h["group_id"]:
            cur.execute("SELECT name FROM groups WHERE id = ?", (h["group_id"],))
            g = cur.fetchone()
            out["group"] = g["name"] if g else ""
    if side == "admin":
        out["phone"] = co.mask_phone(h["phone"])
        out["reported_at"] = h["reported_at"]
    return out


def _slot_view(s, partner=None) -> Dict[str, Any]:
    out = {
        "id": s["id"],
        "day": s["day"],
        "court": s["court"],
        "start": s["start"],
        "end": s["end"],
        "price": s["price"],
        "list_price": s["list_price"],
        "discount": co.discount_pct(s["list_price"], s["price"]),
        "amount": co.amount_for(s["price"], s["start"], s["end"]),
        "list_amount": co.amount_for(s["list_price"], s["start"], s["end"]),
        "hours": co.hours_of(s["start"], s["end"]),
        "hide_at": s["hide_at"],
        "status": s["status"],
        "views": s["views"],
    }
    if partner is not None:
        out["partner"] = {
            "id": partner["id"],
            "name": partner["name"],
            "address": partner["address"],
            "area": partner["area"],
            "maps_url": partner["maps_url"],
            "zalo": bool(partner["zalo"]),
            "legal_name": partner["legal_name"],
            "tax_code": partner["tax_code"],
            # The court's own place (a business address): the phone works out how far it is.
            "lat": _coord(partner, "lat"),
            "lng": _coord(partner, "lng"),
        }
    return out


def _coord(partner, key: str) -> Optional[float]:
    try:
        v = partner[key]
    except (KeyError, IndexError):
        return None
    return round(float(v), 6) if v is not None else None


def _partner_admin_view(cur, p) -> Dict[str, Any]:
    month = today_vn().strftime("%Y-%m")
    cur.execute(
        "SELECT status, COUNT(*) AS n FROM court_holds WHERE partner_id = ? AND substr(day, 1, 7) = ? GROUP BY status",
        (p["id"], month),
    )
    counts = {r["status"]: int(r["n"]) for r in cur.fetchall()}
    pending = None
    if p["pending_account_id"]:
        who = name_claims.person(cur, p["pending_account_id"])
        pending = {"name": who["name"], "hint": who["hint"], "provider": who["provider"]}
    owner = None
    if p["account_id"]:
        who = name_claims.person(cur, p["account_id"])
        owner = {"name": who["name"], "hint": who["hint"], "provider": who["provider"]}
    cur.execute("SELECT COUNT(*) AS n FROM court_holds WHERE partner_id = ? AND status = 'paid_claimed' AND reported_at != ''", (p["id"],))
    reported = int(cur.fetchone()["n"] or 0)
    return {
        "id": p["id"],
        "name": p["name"],
        "legal_name": p["legal_name"],
        "tax_code": p["tax_code"],
        "address": p["address"],
        "area": p["area"],
        "maps_url": p["maps_url"],
        "lat": _coord(p, "lat"),
        "lng": _coord(p, "lng"),
        "phone": p["phone"],
        "zalo": p["zalo"],
        "messenger": p["messenger"],
        "courts": p["courts"],
        "plan": p["plan"],
        "plan_price": p["plan_price"],
        "plan_until": p["plan_until"],
        "contract_on": p["contract_on"],
        "price_board": co.clean_board(_json(p["price_board"], [])),
        "price_board_at": p["price_board_at"],
        "booking": co.clean_booking(_json(p["booking"], {})),
        "bank": {"bank_id": p["bank_id"], "account_no": p["account_no"], "account_name": p["account_name"], "status": p["bank_status"], "changed_at": p["bank_changed_at"]},
        "status": p["status"],
        "visible": _visible(p),
        "missing": _missing(p),
        "owner": owner,
        "pending_owner": pending,
        "token": p["token"],
        "month": {"asked": sum(counts.values()), "held": counts.get("held", 0) + counts.get("done", 0), "no_show": counts.get("no_show", 0)},
        "reported": reported,
        "created_at": p["created_at"],
        "approved_at": p["approved_at"],
    }


# ---------- site owner ----------

class CourtPartnerIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    legal_name: str = Field(default="", max_length=120)
    tax_code: str = Field(default="", max_length=20, pattern=r"^[0-9A-Za-z\-]*$")
    address: str = Field(default="", max_length=160)
    area: str = Field(default="", max_length=60)
    maps_url: str = Field(default="", max_length=400)
    phone: str = Field(default="", max_length=20)
    courts: int = Field(default=0, ge=0, le=60)
    plan: Literal["", "month", "per_use"] = ""
    plan_price: int = Field(default=0, ge=0, le=50_000_000)
    plan_until: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    contract_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    price_board: List[Dict[str, Any]] = Field(default_factory=list, max_length=co.MAX_BOARD_ROWS)
    # SS3 "Gần": the court's place, e.g. copied from Google Maps ("21.0285, 105.8048").
    lat: Optional[float] = Field(default=None, ge=8.0, le=24.0)
    lng: Optional[float] = Field(default=None, ge=102.0, le=110.0)


def _maps_ok(url: str) -> str:
    url = _safe_http_url(url)
    if not url:
        return ""
    host = url.split("/")[2].lower() if url.count("/") >= 2 else ""
    ok = host in ("maps.app.goo.gl", "goo.gl", "maps.google.com", "www.google.com", "google.com") or host.endswith(".google.com")
    if not ok:
        raise HTTPException(status_code=400, detail="Link vị trí phải là link Google Maps.")
    return url


@router.get("/api/admin/courts")
def admin_courts(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        _sweep(cur)
        cur.execute("SELECT * FROM partners WHERE kind = 'court' ORDER BY status = 'active' DESC, id DESC")
        rows = [_partner_admin_view(cur, p) for p in cur.fetchall()]
        cur.execute("SELECT * FROM court_holds WHERE status = 'paid_claimed' ORDER BY claimed_at ASC")
        stale = [_hold_view(cur, h, "admin") | {"court_name": _partner(cur, h["partner_id"])["name"]} for h in cur.fetchall() if co.claim_stale(dict(h), now_vn()) or h["reported_at"]]
        return {"enabled": feature_on(SWITCH), "courts": rows, "stale": stale}


@router.post("/api/admin/courts", status_code=201)
def admin_add_court(body: CourtPartnerIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        token = secrets.token_urlsafe(12)
        board = co.clean_board(body.price_board)
        cur.execute(
            """
            INSERT INTO partners (kind, name, legal_name, tax_code, address, area, maps_url, phone, courts, plan, plan_price,
                plan_until, contract_on, price_board, price_board_at, token, created_at, updated_at, booking)
            VALUES ('court', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.name.strip(), body.legal_name.strip(), body.tax_code.strip(), body.address.strip(), body.area.strip(),
                _maps_ok(body.maps_url), body.phone.strip(), body.courts, body.plan, body.plan_price, body.plan_until,
                body.contract_on, json.dumps(board, ensure_ascii=False), _now_text() if board else "", token,
                _now_text(), _now_text(), json.dumps(co.clean_booking({}), ensure_ascii=False),
            ),
        )
        pid = cur.lastrowid
        cur.execute("UPDATE partners SET lat = ?, lng = ? WHERE id = ?", (*_place_of(body), pid))
        record_monetization_event(cur, "court_partner", "add", None)
        return _partner_admin_view(cur, _partner(cur, pid))


@router.put("/api/admin/courts/{partner_id}")
def admin_edit_court(partner_id: int, body: CourtPartnerIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        p = _partner(cur, partner_id)
        board = co.clean_board(body.price_board)
        board_at = p["price_board_at"]
        if json.dumps(board, ensure_ascii=False) != json.dumps(co.clean_board(_json(p["price_board"], [])), ensure_ascii=False):
            board_at = _now_text() if board else ""
        cur.execute(
            """
            UPDATE partners SET name = ?, legal_name = ?, tax_code = ?, address = ?, area = ?, maps_url = ?, phone = ?, courts = ?,
                plan = ?, plan_price = ?, plan_until = ?, contract_on = ?, price_board = ?, price_board_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                body.name.strip(), body.legal_name.strip(), body.tax_code.strip(), body.address.strip(), body.area.strip(),
                _maps_ok(body.maps_url), body.phone.strip(), body.courts, body.plan, body.plan_price, body.plan_until,
                body.contract_on, json.dumps(board, ensure_ascii=False), board_at, _now_text(), partner_id,
            ),
        )
        cur.execute("UPDATE partners SET lat = ?, lng = ? WHERE id = ?", (*_place_of(body), partner_id))
        # A slot posted above the new board price is taken down (S5).
        for s in _open_slots(cur, partner_id):
            day = datetime.strptime(s["day"], "%Y-%m-%d").date()
            if co.check_price(co.board_price(board, day, s["start"]), s["price"]):
                cur.execute("UPDATE court_slots SET status = 'gone' WHERE id = ?", (s["id"],))
        return _partner_admin_view(cur, _partner(cur, partner_id))


def _place_of(body: "CourtPartnerIn"):
    """Both numbers or neither: half a place would sort the court wrongly."""
    if body.lat is None or body.lng is None:
        return (None, None)
    return (round(body.lat, 6), round(body.lng, 6))


def _open_slots(cur, partner_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM court_slots WHERE partner_id = ? AND status = 'open'", (int(partner_id),))
    return [dict(r) for r in cur.fetchall()]


@router.post("/api/admin/courts/{partner_id}/{action}")
def admin_court_action(
    partner_id: int,
    action: Literal["approve", "pause", "rotate", "owner_ok", "owner_no", "bank_ok"],
    _: str = Depends(require_admin_write),
):
    with db_cursor() as cur:
        p = _partner(cur, partner_id)
        if action == "approve":
            if not feature_on(SWITCH):
                raise HTTPException(status_code=409, detail="Công tắc “Sân đối tác” đang tắt — bật ở Cài đặt → Công tắc trước.")
            missing = _missing(p)
            if missing:
                raise HTTPException(status_code=409, detail="Chưa bật được, còn thiếu: " + ", ".join(missing) + ".")
            cur.execute(
                "UPDATE partners SET status = 'active', approved_at = CASE WHEN approved_at = '' THEN ? ELSE approved_at END, updated_at = ? WHERE id = ?",
                (_now_text(), _now_text(), partner_id),
            )
        elif action == "pause":
            cur.execute("UPDATE partners SET status = 'paused', updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        elif action == "rotate":
            cur.execute("UPDATE partners SET token = ?, updated_at = ? WHERE id = ?", (secrets.token_urlsafe(12), _now_text(), partner_id))
        elif action == "owner_ok":
            if not p["pending_account_id"]:
                raise HTTPException(status_code=409, detail="Không có ai đang xin làm chủ trang sân này.")
            cur.execute(
                "UPDATE partners SET account_id = pending_account_id, pending_account_id = NULL, updated_at = ? WHERE id = ?",
                (_now_text(), partner_id),
            )
        elif action == "owner_no":
            cur.execute("UPDATE partners SET pending_account_id = NULL, updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        elif action == "bank_ok":
            if not (p["bank_id"] and p["account_no"] and p["account_name"]):
                raise HTTPException(status_code=409, detail="Sân chưa nhập tài khoản nhận tiền.")
            cur.execute("UPDATE partners SET bank_status = 'ok', updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        record_monetization_event(cur, "court_partner", action, None)
        return _partner_admin_view(cur, _partner(cur, partner_id))


# ---------- the court's page ----------

def _court_by_token(cur, token: str):
    cur.execute("SELECT * FROM partners WHERE token = ? AND kind = 'court'", (str(token or "")[:40],))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link trang sân không còn dùng được — hỏi SmashPay link mới.")
    return row


def _court_owner(cur, request: Request, token: str, write: bool = False):
    """S3: the link alone opens nothing — the court owner's login must be the one approved."""
    _gate()
    if not _court_page_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    p = _court_by_token(cur, token)
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id or int(p["account_id"] or 0) != int(account_id):
        raise HTTPException(status_code=403, detail="Trang này chỉ mở bằng tài khoản của chủ sân đã được SmashPay xác nhận.")
    return p


@router.get("/api/court/{token}")
def court_page(token: str, request: Request):
    _gate()
    with db_cursor() as cur:
        _sweep(cur)
        p = _court_by_token(cur, token)
        account_id = login_account_id(request)
        if not account_id or int(p["account_id"] or 0) != int(account_id):
            # Somebody else holding the link sees the court's name and how to get in — no phones.
            return {
                "owner": False,
                "name": p["name"],
                "logged_in": bool(account_id),
                "asked": bool(account_id and int(p["pending_account_id"] or 0) == int(account_id)),
            }
        cur.execute(
            f"SELECT * FROM court_holds WHERE partner_id = ? AND status IN ({','.join('?' * len(co.LIVE))}) ORDER BY requested_at ASC",
            (p["id"], *co.LIVE),
        )
        live = [_hold_view(cur, h, "court") for h in cur.fetchall()]
        today = today_vn().isoformat()
        cur.execute(
            "SELECT * FROM court_slots WHERE partner_id = ? AND day >= ? AND status IN ('open', 'held') ORDER BY day, start, court",
            (p["id"], today),
        )
        slots = [_slot_view(s) for s in cur.fetchall()]
        month = today_vn().strftime("%Y-%m")
        cur.execute(
            "SELECT status, COUNT(*) AS n, SUM((CAST(substr(end, 1, 2) AS INTEGER) * 60 + CAST(substr(end, 4, 2) AS INTEGER)) - (CAST(substr(start, 1, 2) AS INTEGER) * 60 + CAST(substr(start, 4, 2) AS INTEGER))) AS mins FROM court_holds WHERE partner_id = ? AND substr(day, 1, 7) = ? GROUP BY status",
            (p["id"], month),
        )
        stats = {r["status"]: (int(r["n"]), int(r["mins"] or 0)) for r in cur.fetchall()}
        held = sum(stats.get(k, (0, 0))[0] for k in ("held", "done", "no_show"))
        return {
            "owner": True,
            "name": p["name"],
            "address": p["address"],
            "courts": p["courts"],
            "visible": _visible(p),
            "missing": _missing(p),
            "status": p["status"],
            "new_court": _is_new(cur, p),
            "board": co.clean_board(_json(p["price_board"], [])),
            "booking": co.clean_booking(_json(p["booking"], {})),
            "bank": {"bank_id": p["bank_id"], "account_no": p["account_no"], "account_name": p["account_name"], "status": p["bank_status"]},
            "contact": {"zalo": p["zalo"], "messenger": p["messenger"], "phone": p["phone"], "maps_url": p["maps_url"]},
            "plan": {"plan": p["plan"], "until": p["plan_until"], "price": p["plan_price"]},
            "holds": live,
            "slots": slots,
            "month": {
                "asked": sum(v[0] for v in stats.values()),
                "held": held,
                "hours": round(sum(stats.get(k, (0, 0))[1] for k in ("held", "done")) / 60, 1),
            },
            "today": today,
            "photos": _photo_counts(cur, p),
            "schedule": _schedule_view(cur, p),
        }


def _schedule_view(cur, p) -> Dict[str, Any]:
    from api.routes_court_schedule import schedule_view  # imported late: it imports this module

    return schedule_view(cur, p)


def _photo_counts(cur, p) -> Dict[str, Any]:
    from api.routes_court_photos import owner_summary  # imported late: it imports this module

    s = owner_summary(cur, p)
    return {"have": s["have"], "total": s["total"], "missing": s["missing"], "old": s["old"], "waiting": sum(1 for c in s["courts"] + s["amenities"] if c["waiting"])}


@router.post("/api/court/{token}/claim")
def court_claim(token: str, request: Request):
    """"Đây là sân của tôi": the site owner approves the login before the page opens."""
    _gate()
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        p = _court_by_token(cur, token)
        if p["account_id"]:
            raise HTTPException(status_code=409, detail="Trang sân này đã có chủ. Đúng là sân của bạn thì nhắn SmashPay.")
        cur.execute("UPDATE partners SET pending_account_id = ?, updated_at = ? WHERE id = ?", (account_id, _now_text(), p["id"]))
        record_monetization_event(cur, "court_partner", "claim", None)
        return {"owner": False, "name": p["name"], "logged_in": True, "asked": True}


class CourtBookingIn(BaseModel):
    pay_mode: Literal["venue", "deposit", "full"] = "venue"
    deposit_pct: int = Field(default=0, ge=0, le=100)
    deposit_fixed: int = Field(default=0, ge=0, le=2_000_000)
    pay_minutes: int = Field(default=co.PAY_MINUTES, ge=5, le=60)
    cancel_hours: int = Field(default=24, ge=0, le=72)
    refund: bool = True
    zalo_on: bool = True
    messenger_on: bool = False
    sms_on: bool = False
    zalo: str = Field(default="", max_length=20)
    messenger: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=20)
    maps_url: str = Field(default="", max_length=400)
    bank_id: str = Field(default="", max_length=20)
    account_no: str = Field(default="", max_length=30, pattern=r"^[0-9]*$")
    account_name: str = Field(default="", max_length=80)


@router.put("/api/court/{token}/booking")
def court_booking(token: str, body: CourtBookingIn, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        booking = co.clean_booking(
            {
                "pay_mode": body.pay_mode,
                "deposit_pct": body.deposit_pct,
                "deposit_fixed": body.deposit_fixed,
                "pay_minutes": body.pay_minutes,
                "cancel_hours": body.cancel_hours,
                "refund": body.refund,
                "zalo": body.zalo_on,
                "messenger": body.messenger_on,
                "sms": body.sms_on,
            }
        )
        bank_changed = (body.bank_id, body.account_no, body.account_name.strip().upper()) != (p["bank_id"], p["account_no"], p["account_name"])
        cur.execute(
            """
            UPDATE partners SET booking = ?, zalo = ?, messenger = ?, phone = ?, maps_url = ?, bank_id = ?, account_no = ?, account_name = ?,
                bank_status = ?, bank_changed_at = ?, updated_at = ? WHERE id = ?
            """,
            (
                json.dumps(booking, ensure_ascii=False), body.zalo.strip(), _safe_http_url(body.messenger) if body.messenger else "",
                body.phone.strip(), _maps_ok(body.maps_url), body.bank_id.strip(), body.account_no.strip(),
                body.account_name.strip().upper(),
                # S1: a new account for the court's money hides its slots until the site owner checks it.
                "pending" if bank_changed else p["bank_status"],
                _now_text() if bank_changed else p["bank_changed_at"],
                _now_text(), p["id"],
            ),
        )
        record_monetization_event(cur, "court_partner", "booking", None)
    return court_page(token, request)


class CourtSlotsIn(BaseModel):
    day: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    cells: List[List[Any]] = Field(..., min_length=1, max_length=400)  # [[court label, hour], ...]
    discount_pct: int = Field(default=0, ge=0, le=90)
    hide_minutes: int = Field(default=30)


@router.post("/api/court/{token}/slots", status_code=201)
def court_post_slots(token: str, body: CourtSlotsIn, request: Request):
    """ST5b: everything chosen is posted; hours in a row on one court become one slot. The
    price is the approved board price less the discount — the court never types the struck price."""
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        if p["status"] != "active":
            raise HTTPException(status_code=409, detail="Sân chưa được SmashPay bật — chưa đăng được.")
        day = datetime.strptime(body.day, "%Y-%m-%d").date()
        if day < today_vn() or day > today_vn() + timedelta(days=7):
            raise HTTPException(status_code=400, detail="Chỉ đăng giờ trống từ hôm nay tới 7 ngày tới.")
        hide = body.hide_minutes if body.hide_minutes in co.HIDE_BEFORE_MINUTES else 30
        board = co.clean_board(_json(p["price_board"], []))
        made, skipped = [], []
        for court, start_h, end_h in co.merge_cells((c[0], c[1]) for c in body.cells if len(c) == 2):
            start, end = co.hm_text(start_h * 60), co.hm_text(end_h * 60)
            begin = co.starts_at(body.day, start)
            if begin <= now_vn():
                skipped.append(f"{court} {start}")
                continue
            list_price = co.board_price(board, day, start)
            price = int(round(list_price * (100 - body.discount_pct) / 100.0 / 1000.0)) * 1000
            if co.check_price(list_price, price):
                skipped.append(f"{court} {start}")
                continue
            cur.execute(
                "SELECT 1 FROM court_slots WHERE partner_id = ? AND day = ? AND court = ? AND status IN ('open', 'held') AND start < ? AND end > ?",
                (p["id"], body.day, court, end, start),
            )
            if cur.fetchone():
                skipped.append(f"{court} {start}")
                continue
            hide_at = (begin - timedelta(minutes=hide)).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO court_slots (partner_id, day, court, start, end, list_price, price, hide_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (p["id"], body.day, court, start, end, list_price, price, hide_at, _now_text()),
            )
            made.append(cur.lastrowid)
        record_monetization_event(cur, "court_partner", "post", None)
    out = court_page(token, request)
    out["posted"] = len(made)
    out["skipped"] = skipped
    return out


@router.post("/api/court/{token}/slots/{slot_id}/full")
def court_slot_full(token: str, slot_id: int, request: Request):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        cur.execute("UPDATE court_slots SET status = 'full' WHERE id = ? AND partner_id = ? AND status = 'open'", (slot_id, p["id"]))
        # Requests still waiting for this slot are answered "Sân đã kín" at once.
        cur.execute(
            "UPDATE court_holds SET status = 'declined', closed_at = ?, close_reason = 'full' WHERE slot_id = ? AND status = 'requested'",
            (_now_text(), slot_id),
        )
        # ST8: an app post the court had to mark full — twice in a week pauses the posting.
        from api.routes_court_schedule import owner_marked_full, run_auto

        if owner_marked_full(cur, p["id"], slot_id):
            run_auto(cur, p["id"])
    return court_page(token, request)


class HoldActionIn(BaseModel):
    reason: str = Field(default="", max_length=160)


@router.post("/api/court/{token}/holds/{hold_id}/{action}")
def court_hold_action(
    token: str,
    hold_id: int,
    action: Literal["confirm", "decline", "received", "not_received", "no_show", "cancel"],
    body: HoldActionIn,
    request: Request,
):
    with db_cursor() as cur:
        p = _court_owner(cur, request, token, write=True)
        _sweep(cur)
        cur.execute("SELECT * FROM court_holds WHERE id = ? AND partner_id = ?", (hold_id, p["id"]))
        h = cur.fetchone()
        if not h:
            raise HTTPException(status_code=404, detail="Không thấy lượt giữ này.")
        status = h["status"]
        reason = " ".join(body.reason.split())[:160]
        if action == "confirm":
            if status != "requested":
                raise HTTPException(status_code=409, detail="Lượt này không còn chờ sân trả lời.")
            pol = _policy(h)
            if h["deposit"] > 0:
                due = (now_vn() + timedelta(minutes=int(pol.get("pay_minutes") or co.PAY_MINUTES))).strftime("%Y-%m-%d %H:%M:%S")
                cur.execute("UPDATE court_holds SET status = 'confirmed', confirmed_at = ?, pay_deadline = ? WHERE id = ?", (_now_text(), due, hold_id))
            else:
                cur.execute("UPDATE court_holds SET status = 'held', confirmed_at = ?, held_at = ? WHERE id = ?", (_now_text(), _now_text(), hold_id))
            _split_slot(cur, h["slot_id"], h["start"], h["end"], "held")
            # One court-hour, one player: the other requests for it are answered at once
            # (requests for the rest of a longer window moved to their own piece above).
            cur.execute(
                "UPDATE court_holds SET status = 'declined', closed_at = ?, close_reason = 'taken' WHERE slot_id = ? AND status = 'requested' AND id != ?",
                (_now_text(), h["slot_id"], hold_id),
            )
        elif action == "decline":
            if status != "requested":
                raise HTTPException(status_code=409, detail="Lượt này không còn chờ sân trả lời.")
            cur.execute("UPDATE court_holds SET status = 'declined', closed_at = ?, close_reason = 'full' WHERE id = ?", (_now_text(), hold_id))
            cur.execute("SELECT status FROM court_slots WHERE id = ?", (h["slot_id"],))
            if (cur.fetchone() or {"status": ""})["status"] == "open":
                # Only these hours are taken; the rest of a longer window stays open (Cách A).
                _split_slot(cur, h["slot_id"], h["start"], h["end"], "full")
                cur.execute(
                    "UPDATE court_holds SET status = 'declined', closed_at = ?, close_reason = 'full' WHERE slot_id = ? AND status = 'requested'",
                    (_now_text(), h["slot_id"]),
                )
        elif action == "received":
            if status not in ("confirmed", "paid_claimed"):
                raise HTTPException(status_code=409, detail="Lượt này không chờ tiền.")
            cur.execute("UPDATE court_holds SET status = 'held', held_at = ? WHERE id = ?", (_now_text(), hold_id))
        elif action == "not_received":
            # S2: only the court ends a hold the player says is paid — and must say why.
            if status != "paid_claimed":
                raise HTTPException(status_code=409, detail="Người giữ chưa báo đã chuyển.")
            if not reason:
                raise HTTPException(status_code=400, detail="Ghi lý do để người giữ biết (ví dụ: chưa thấy tiền về tài khoản).")
            cur.execute(
                "UPDATE court_holds SET status = 'cancelled', closed_at = ?, close_reason = ? WHERE id = ?",
                (_now_text(), "court_no_money: " + reason, hold_id),
            )
            _free_slot(cur, h["slot_id"])
            _unlink_from_signup(cur, h)
        elif action == "no_show":
            if status != "held":
                raise HTTPException(status_code=409, detail="Chỉ ghi vắng cho sân đã giữ.")
            begin = co.starts_at(h["day"], h["start"])
            if begin and now_vn() < begin + timedelta(minutes=15):
                raise HTTPException(status_code=409, detail="Chưa quá giờ bắt đầu 15 phút.")
            cur.execute("UPDATE court_holds SET status = 'no_show', closed_at = ? WHERE id = ?", (_now_text(), hold_id))
        elif action == "cancel":
            if status not in co.LIVE:
                raise HTTPException(status_code=409, detail="Lượt này đã xong.")
            if not reason:
                raise HTTPException(status_code=400, detail="Ghi lý do huỷ để người giữ biết.")
            cur.execute(
                "UPDATE court_holds SET status = 'cancelled', closed_at = ?, close_reason = ? WHERE id = ?",
                (_now_text(), "court: " + reason, hold_id),
            )
            _free_slot(cur, h["slot_id"])
            _unlink_from_signup(cur, h)
        record_monetization_event(cur, "court_hold", "court_" + action, h["group_id"])
    return court_page(token, request)


# ---------- the group's host ----------

def _signup_of(cur, signup_id: int, group_id: int):
    cur.execute("SELECT * FROM signups WHERE id = ? AND group_id = ?", (int(signup_id), int(group_id)))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy lịch ghi tên này.")
    return row


def _host(access: Dict[str, Any]) -> None:
    if access.get("role") != "owner":
        raise HTTPException(status_code=403, detail="Trưởng nhóm, Phó nhóm mới thêm sân cho lịch được.")


def _offer_view(cur, slot: Dict[str, Any], p) -> Dict[str, Any]:
    """One empty court-hour as a group / a player sees it (ST2b, AS4, SS2, SS3)."""
    from api.routes_court_photos import offer_photos  # imported late: it imports this module

    view = _slot_view(slot, p)
    if slot.get("book_start") and (slot["book_start"], slot["book_end"]) != (slot["start"], slot["end"]):
        # Cách A: the group pays for its own hours; start / end stay the court's free window.
        view["book_start"], view["book_end"] = slot["book_start"], slot["book_end"]
        view["amount"] = co.amount_for(slot["price"], slot["book_start"], slot["book_end"])
        view["list_amount"] = co.amount_for(slot["list_price"], slot["book_start"], slot["book_end"])
        view["hours"] = co.hours_of(slot["book_start"], slot["book_end"])
    booking = co.clean_booking(_json(p["booking"], {}))
    # What the court asks before the player sends anything (ST2b); the server works it out
    # again when asked, with the player's own record (S4).
    view["pay"] = co.payment(booking, view["amount"], _is_new(cur, p))
    view["cancel_hours"] = booking["cancel_hours"]
    view["refund"] = booking["refund"]
    # Ảnh sân (AS4/AS5): only this court's own photo; offers with one come first.
    view["photos"] = offer_photos(cur, p, slot["court"])
    if "shift" in slot:
        view["shift"] = slot["shift"]
    return view


def _count_views(cur, offers: List[Dict[str, Any]]) -> None:
    if offers:
        marks = ",".join("?" * len(offers))
        cur.execute(f"UPDATE court_slots SET views = views + 1 WHERE id IN ({marks})", tuple(o["id"] for o in offers))


def place_id(cur, partner_id: Any) -> Optional[int]:
    """SS1: a sheet links only to a court players can see (switch on, court switched on)."""
    if not feature_on(SWITCH):
        return None
    try:
        p = _partner(cur, int(partner_id))
    except (HTTPException, TypeError, ValueError):
        return None
    return int(p["id"]) if _visible(p) else None


def place_view(cur, partner_id: int) -> Optional[Dict[str, Any]]:
    """The court a sheet is linked to (SS1c, SS2). Nothing while the switch is off."""
    if not feature_on(SWITCH):
        return None
    cur.execute("SELECT * FROM partners WHERE id = ? AND kind = 'court'", (int(partner_id),))
    p = cur.fetchone()
    if not p:
        return None
    return {"id": int(p["id"]), "name": p["name"], "address": p["address"], "area": p["area"], "courts": int(p["courts"] or 0), "visible": _visible(p)}


@router.get("/api/courts/places")
def court_places(q: str = Query("", max_length=60), access: Dict[str, Any] = Depends(require_access)):
    """SS1b: partner courts whose name / address / district has every word typed. The court is
    never told which group picked it."""
    if not feature_on(SWITCH):
        return {"enabled": False, "places": []}
    if len(q.strip()) < 2:
        return {"enabled": True, "places": []}
    with db_cursor() as cur:
        cur.execute("SELECT * FROM partners WHERE kind = 'court' AND status = 'active'")
        found = []
        for p in cur.fetchall():
            if not _visible(p):
                continue
            score = co.place_matches(q, p["name"], p["address"], p["area"])
            if score:
                found.append((-score, p["name"], p))
        found.sort(key=lambda x: (x[0], x[1]))
        return {
            "enabled": True,
            "places": [{"id": int(p["id"]), "name": p["name"], "address": p["address"], "area": p["area"], "courts": int(p["courts"] or 0)} for _, _, p in found[:5]],
        }


@router.get("/api/courts/search")
def court_search(
    request: Request,
    day: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    part: Literal["", "morning", "afternoon", "evening"] = "",
    at: str = Query("", pattern=r"^(\d{2}:\d{2})?$"),
    until: str = Query("", pattern=r"^(\d{2}:\d{2})?$"),
):
    """SS3 Khám phá → Sân trống: empty court-hours of every court players can see, on one day
    (today to 7 days ahead), for one part of the day or near a time. The phone sorts them (giờ,
    giá, gần — distance is worked out on the phone, the place never leaves it). No group needed;
    the list is the courts' own paid listings, so no ranking is sold."""
    if not feature_on(SWITCH):
        return {"enabled": False, "slots": [], "areas": []}
    if not _search_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    today = today_vn()
    try:
        when = datetime.strptime(day, "%Y-%m-%d").date() if day else today
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày chưa đúng.")
    if when < today or when > today + timedelta(days=7):
        raise HTTPException(status_code=400, detail="Chỉ xem được từ hôm nay tới 7 ngày tới.")
    with db_cursor() as cur:
        _sweep(cur)
        cur.execute("SELECT * FROM partners WHERE kind = 'court' AND status = 'active'")
        partners = {int(p["id"]): p for p in cur.fetchall() if _visible(p)}
        areas = sorted({str(p["area"]).strip() for p in partners.values() if str(p["area"] or "").strip()})
        if not partners:
            return {"enabled": True, "day": when.isoformat(), "slots": [], "areas": areas}
        cur.execute(
            f"SELECT * FROM court_slots WHERE day = ? AND status = 'open' AND partner_id IN ({','.join('?' * len(partners))})",
            (when.isoformat(), *partners),
        )
        slots = co.search_slots([dict(r) for r in cur.fetchall()], when.isoformat(), now_vn(), part, at, until=until)[:60]
        out = [_offer_view(cur, s, partners[int(s["partner_id"])]) for s in slots]
        _count_views(cur, out)
        return {"enabled": True, "day": when.isoformat(), "slots": out, "areas": areas}


def _main_booking(cur, signup_id: int) -> Optional[Dict[str, Any]]:
    """SS1c: the request sent with the sheet for its own court (any phone of the group sees how it
    stands; only the login that sent it can pay / cancel it)."""
    cur.execute("SELECT * FROM court_holds WHERE signup_id = ? AND main = 1 ORDER BY id DESC LIMIT 1", (int(signup_id),))
    h = cur.fetchone()
    if not h:
        return None
    p = _partner(cur, h["partner_id"])
    return {"id": h["id"], "status": h["status"], "court": h["court"], "start": h["start"], "end": h["end"], "price": h["price"], "court_name": p["name"], "close_reason": h["close_reason"]}


@router.get("/api/courts/offers")
def court_offers(signup_id: int = Query(...), access: Dict[str, Any] = Depends(require_access)):
    """SS2: empty hours at the sheet's own court (signups.partner_id) that share the group's
    hours — the people waiting play with the group. Other courts are in Sân trống (SS3)."""
    if not feature_on(SWITCH):
        return {"enabled": False, "offers": []}
    with db_cursor() as cur:
        _sweep(cur)
        s = _signup_of(cur, signup_id, access["group_id"])
        booking = _main_booking(cur, signup_id)
        pid = s["partner_id"] if "partner_id" in s.keys() else None
        venue = place_view(cur, pid) if pid else None
        if not venue or not venue["visible"]:
            return {"enabled": True, "offers": [], "venue": venue, "booking": booking}
        p = _partner(cur, pid)
        day, _, start = str(s["starts_at"] or "").partition(" ")
        end = s["end_time"] if "end_time" in s.keys() else ""
        cur.execute("SELECT * FROM court_slots WHERE day = ? AND status = 'open' AND partner_id = ?", (day, pid))
        slots = co.overlap_offers([dict(r) for r in cur.fetchall()], day, start, end or "", now_vn())
        out = [_offer_view(cur, slot, p) for slot in slots]
        out.sort(key=lambda o: o["photos"]["rank"])  # stable: closest to the group's hours within each rank
        out = out[:8]
        _count_views(cur, out)
        return {"enabled": True, "offers": out, "venue": venue, "booking": booking}


class CourtHoldIn(BaseModel):
    slot_id: int
    signup_id: int
    name: str = Field(..., min_length=1, max_length=40)
    phone: str = Field(..., min_length=9, max_length=16)
    share_ok: bool = False
    # SS1c: sent with "Tạo lịch · gửi yêu cầu đặt Sân N" — the sheet's own court, not an extra one.
    main: bool = False


@router.post("/api/courts/holds", status_code=201)
def ask_hold(body: CourtHoldIn, request: Request, background: BackgroundTasks, access: Dict[str, Any] = Depends(require_access)):
    _gate()
    _host(access)
    account_id = _login(request, write=True)
    if not _hold_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    if not body.share_ok:
        raise HTTPException(status_code=400, detail="Cần đồng ý gửi tên và số điện thoại cho sân để sân giữ chỗ.")
    phone = co.clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Số điện thoại chưa đúng (10 số, bắt đầu bằng 0).")
    with db_cursor() as cur:
        _sweep(cur)
        sheet = _signup_of(cur, body.signup_id, access["group_id"])
        cur.execute("SELECT * FROM court_slots WHERE id = ?", (body.slot_id,))
        slot = cur.fetchone()
        if not slot or slot["status"] != "open":
            raise HTTPException(status_code=409, detail="Giờ này vừa có người giữ hoặc sân đã kín.")
        p = _partner(cur, slot["partner_id"])
        if not _visible(p):
            raise HTTPException(status_code=409, detail="Sân này đang tạm ẩn.")
        if body.main:
            if int(sheet["partner_id"] or 0) != int(p["id"]) or slot["day"] != str(sheet["starts_at"] or "")[:10]:
                raise HTTPException(status_code=409, detail="Giờ này không thuộc sân và ngày của lịch.")
            cur.execute(
                f"SELECT 1 FROM court_holds WHERE signup_id = ? AND main = 1 AND status IN ({','.join('?' * len(co.LIVE))})",
                (body.signup_id, *co.LIVE),
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Lịch này đã gửi yêu cầu đặt sân rồi.")
        cur.execute("SELECT * FROM court_holds WHERE account_id = ?", (account_id,))
        mine = [dict(r) for r in cur.fetchall()]
        why = co.limits(mine, now_vn())
        if why:
            raise HTTPException(status_code=409, detail=why)
        # Cách A: only the sheet's own hours of a longer free window are asked for.
        _, _, want = str(sheet["starts_at"] or "").partition(" ")
        start, end = co.book_window(slot["start"], slot["end"], want, (sheet["end_time"] if "end_time" in sheet.keys() else "") or "")
        amount = co.amount_for(slot["price"], start, end)
        booking = co.clean_booking(_json(p["booking"], {}))
        pay = co.payment(booking, amount, _is_new(cur, p), co.strikes(mine, today_vn()))
        policy = {**booking, "mode": pay["mode"], "note": pay["note"]}
        code = "G" + "".join(secrets.choice("0123456789") for _ in range(4))
        for _ in range(20):
            cur.execute("SELECT 1 FROM court_holds WHERE code = ?", (code,))
            if not cur.fetchone():
                break
            code = "G" + "".join(secrets.choice("0123456789") for _ in range(5))
        pay_note = f"GIU {code[1:]}"
        cur.execute(
            """
            INSERT INTO court_holds (code, slot_id, partner_id, group_id, signup_id, account_id, name, phone, day, court, start, end,
                price, amount, deposit, policy, pay_note, requested_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code, slot["id"], p["id"], access["group_id"], body.signup_id, account_id, " ".join(body.name.split())[:40], phone,
                slot["day"], slot["court"], start, end, slot["price"], amount, pay["deposit"],
                json.dumps(policy, ensure_ascii=False), pay_note, _now_text(),
            ),
        )
        hid = cur.lastrowid
        if body.main:
            cur.execute("UPDATE court_holds SET main = 1 WHERE id = ?", (hid,))
        record_monetization_event(cur, "court_hold", "ask", access["group_id"])
        from api.routes_court_schedule import notify_new_hold

        # ST9: the court's phones hear of it at once (it has REPLY_MINUTES to answer).
        background.add_task(notify_new_hold, int(p["id"]), slot["court"], start, end, slot["day"])
        cur.execute("SELECT * FROM court_holds WHERE id = ?", (hid,))
        return _hold_view(cur, cur.fetchone(), "player")


@router.get("/api/courts/holds/mine")
def my_holds(request: Request, signup_id: Optional[int] = Query(None)):
    if not feature_on(SWITCH):
        return {"enabled": False, "holds": []}
    account_id = login_account_id(request)
    if not account_id:
        return {"enabled": True, "holds": []}
    with db_cursor() as cur:
        _sweep(cur)
        since = (today_vn() - timedelta(days=1)).isoformat()
        if signup_id:
            cur.execute("SELECT * FROM court_holds WHERE account_id = ? AND signup_id = ? ORDER BY id DESC LIMIT 10", (account_id, signup_id))
        else:
            cur.execute("SELECT * FROM court_holds WHERE account_id = ? AND day >= ? ORDER BY id DESC LIMIT 10", (account_id, since))
        return {"enabled": True, "holds": [_hold_view(cur, h, "player") for h in cur.fetchall()]}


def _my_hold(cur, hold_id: int, account_id: int):
    cur.execute("SELECT * FROM court_holds WHERE id = ? AND account_id = ?", (hold_id, account_id))
    h = cur.fetchone()
    if not h:
        raise HTTPException(status_code=404, detail="Không thấy lượt giữ sân này.")
    return h


def _unlink_from_signup(cur, h) -> None:
    """A court that was added to a sheet and then fell through: its price leaves the sheet's
    plan (no "Sân thêm" cost on the session). The seats stay — the host decides who goes."""
    if not h["added_to_signup"] or not h["signup_id"]:
        return
    cur.execute("SELECT price_plan FROM signups WHERE id = ?", (h["signup_id"],))
    row = cur.fetchone()
    if not row:
        return
    plan = _json(row["price_plan"], {})
    extra = plan.get("extra_courts") if isinstance(plan.get("extra_courts"), list) else []
    kept = [x for x in extra if not (isinstance(x, dict) and int(x.get("hold_id") or 0) == int(h["id"]))]
    if len(kept) == len(extra):
        return
    plan["extra_courts"] = kept
    cur.execute("UPDATE signups SET price_plan = ? WHERE id = ?", (json.dumps(plan, ensure_ascii=False), h["signup_id"]))


@router.post("/api/courts/holds/{hold_id}/{action}")
def hold_player_action(hold_id: int, action: Literal["paid", "cancel", "report"], request: Request):
    _gate()
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        _sweep(cur)
        h = _my_hold(cur, hold_id, account_id)
        if action == "paid":
            if h["status"] != "confirmed" or not h["deposit"]:
                raise HTTPException(status_code=409, detail="Lượt này không chờ bạn chuyển tiền.")
            cur.execute("UPDATE court_holds SET status = 'paid_claimed', claimed_at = ? WHERE id = ?", (_now_text(), hold_id))
        elif action == "cancel":
            if h["status"] not in co.LIVE:
                raise HTTPException(status_code=409, detail="Lượt này đã xong.")
            cur.execute("UPDATE court_holds SET status = 'cancelled', closed_at = ?, close_reason = 'player' WHERE id = ?", (_now_text(), hold_id))
            _free_slot(cur, h["slot_id"])
            _unlink_from_signup(cur, h)
        elif action == "report":
            # "Sân không trả lời": the site owner sees it on the court list (S2).
            if h["status"] != "paid_claimed":
                raise HTTPException(status_code=409, detail="Chỉ báo khi bạn đã chuyển mà sân chưa xác nhận.")
            cur.execute("UPDATE court_holds SET reported_at = ? WHERE id = ?", (_now_text(), hold_id))
        record_monetization_event(cur, "court_hold", "player_" + action, h["group_id"])
        cur.execute("SELECT * FROM court_holds WHERE id = ?", (hold_id,))
        return _hold_view(cur, cur.fetchone(), "player")


class CourtAddIn(BaseModel):
    hold_id: int


@router.post("/api/signups/{signup_id}/court-add")
def signup_court_add(signup_id: int, body: CourtAddIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """ST3 "Mở thêm chỗ": the held court adds SEATS_PER_COURT places (the first people waiting
    move up) and the court's price joins the sheet's price plan for the evening."""
    _gate()
    _host(access)
    account_id = _login(request, write=True)
    from api import routes_signups

    with db_cursor() as cur:
        s = _signup_of(cur, signup_id, access["group_id"])
        h = _my_hold(cur, body.hold_id, account_id)
        if int(h["signup_id"] or 0) != signup_id or h["status"] != "held":
            # Seats open only once the court is really held: a court not yet paid for or not yet
            # confirmed can still fall through, and people moved up would have nowhere to play.
            raise HTTPException(status_code=409, detail="Sân này chưa được giữ cho lịch này — chờ sân xác nhận đã giữ.")
        if h["added_to_signup"]:
            raise HTTPException(status_code=409, detail="Sân này đã được thêm vào lịch rồi.")
        if "main" in h.keys() and h["main"]:
            raise HTTPException(status_code=409, detail="Đây là sân chính của lịch, không phải sân thêm.")
        waiting_before = {e["id"] for e in routes_signups._entries(cur, dict(s))["waitlist"]}
        plan = _json(s["price_plan"], {})
        extra = plan.get("extra_courts") if isinstance(plan.get("extra_courts"), list) else []
        extra.append({"hold_id": h["id"], "label": f"{h['court']} · {_partner(cur, h['partner_id'])['name']}", "price": h["price"], "amount": h["amount"], "start": h["start"], "end": h["end"]})
        plan["extra_courts"] = extra[:6]
        cur.execute(
            "UPDATE signups SET slots = slots + ?, courts = courts + 1, price_plan = ? WHERE id = ?",
            (co.SEATS_PER_COURT if int(s["slots"] or 0) > 0 else 0, json.dumps(plan, ensure_ascii=False), signup_id),
        )
        cur.execute("UPDATE court_holds SET added_to_signup = 1 WHERE id = ?", (h["id"],))
        moved = routes_signups._promote(cur, s, waiting_before)
        record_monetization_event(cur, "court_hold", "add_to_signup", access["group_id"])
        return {"moved": moved, "seats": co.SEATS_PER_COURT}
