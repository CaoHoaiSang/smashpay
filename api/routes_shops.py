"""Shop gần sân + KiotViet (đợt 3, mẫu SH1–SH4). Behind features.shop_partners (off): a shop
listing works like a partner court — likely an e-commerce intermediary (Luật 122/2025) — and
KiotViet's API terms must be read first. Pure rules: shop_offers.py; KiotViet: api/kiotviet.py.

Site owner (/quan-tri → Hôm nay → Shop đối tác):
- GET  /api/admin/shops
- POST /api/admin/shops, PUT /api/admin/shops/{id}
- POST /api/admin/shops/{id}/{action}        approve | pause | rotate | owner_ok | owner_no

Shop page (/?shop=<token>, only the shop owner's approved login):
- GET  /api/shop/{token}
- POST /api/shop/{token}/claim
- PUT  /api/shop/{token}/kiotviet             SH1: connect (read only), DELETE = disconnect
- POST /api/shop/{token}/sync                 read stock now
- PUT  /api/shop/{token}/items/{id}           shown to players or not
- POST /api/shop/{token}/items                a service typed in (Đan cước)
- POST /api/shop/{token}/holds/{id}/{action}  confirm | out | done | no_show

Group (SH3–SH4):
- GET  /api/shops/near                        shops near the group's courts with shuttles in stock
- POST /api/shops/holds                       "Xin giữ" (login + the group)
- GET  /api/shops/holds/mine
- POST /api/shops/holds/{id}/{action}         cancel | picked

SmashPay never takes money: the player pays at the counter. The shop sees the holder's phone
only when the holder ticks "Gửi tên + số điện thoại cho shop".
"""

import asyncio
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

import shop_offers as so
from api import kiotviet, name_claims
from api.deps import _client_ip, login_account_id, require_access, require_admin, require_admin_write
from database import db_cursor
from monetization import VN_TZ, _safe_http_url, feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()
SWITCH = "shop_partners"
APP_HEADER = "x-smashpay-app"
MAX_OPEN_HOLDS = 3
_hold_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_page_limiter = SlidingWindowLimiter(limit=600, window_seconds=600)
_sync_limiter = SlidingWindowLimiter(limit=6, window_seconds=600)


def reset_limiters() -> None:
    _hold_limiter.clear()
    _page_limiter.clear()
    _sync_limiter.clear()


def now_vn() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _now_text() -> str:
    return now_vn().strftime("%Y-%m-%d %H:%M:%S")


def _gate() -> None:
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Shop đối tác chưa mở.")


def _login(request: Request, write: bool) -> int:
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới giữ hàng được — shop cần biết ai giữ.")
    return int(account_id)


def _shop(cur, partner_id: int):
    cur.execute("SELECT * FROM partners WHERE id = ? AND kind = 'shop'", (int(partner_id),))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy shop này.")
    return row


def _missing(p) -> List[str]:
    out = []
    if not p["legal_name"]:
        out.append("tên pháp lý / tên chủ hộ")
    if not p["tax_code"]:
        out.append("mã số thuế hoặc số đăng ký hộ kinh doanh")
    if not p["contract_on"]:
        out.append("ngày ký hợp đồng")
    if p["plan"] not in ("month", "per_use"):
        out.append("gói của shop (tháng hoặc theo lượt)")
    if not p["account_id"]:
        out.append("tài khoản đăng nhập của chủ shop")
    return out


def _visible(p) -> bool:
    if p["status"] != "active" or _missing(p):
        return False
    if p["plan"] == "month" and str(p["plan_until"] or "") < today_vn().isoformat():
        return False
    return True


def _link(cur, partner_id: int):
    cur.execute("SELECT * FROM shop_links WHERE partner_id = ?", (int(partner_id),))
    return cur.fetchone()


def _stock_fresh(link, now: datetime) -> bool:
    return bool(link) and link["status"] == "ok" and so.fresh(link["last_ok_at"], now)


def _sweep(cur) -> None:
    now = now_vn()
    cur.execute("SELECT id, status, created_at, day, pick_before FROM shop_holds WHERE status IN ('pending', 'held')")
    for h in cur.fetchall():
        to = so.hold_lapse(h["status"], h["created_at"], h["day"], h["pick_before"], now)
        if to:
            cur.execute("UPDATE shop_holds SET status = ?, decided_at = ? WHERE id = ? AND status = ?", (to, _now_text(), h["id"], h["status"]))
    # After the day a phone number is no longer needed; after 30 days the hold goes.
    today = today_vn().isoformat()
    cur.execute("UPDATE shop_holds SET phone = '' WHERE day < ? AND phone != ''", (today,))
    cur.execute("DELETE FROM shop_holds WHERE day < date(?, '-30 day')", (today,))


def _item_view(i, fresh_stock: bool) -> Dict[str, Any]:
    stocked = i["on_hand"] is not None and (fresh_stock or not i["ext_id"])
    return {
        "id": int(i["id"]),
        "name": i["name"],
        "kind": i["kind"],
        "unit": i["unit"] or so.UNITS.get(i["kind"], ""),
        "price": int(i["price"]),
        "on_hand": int(i["on_hand"]) if stocked else None,
        "shown": bool(i["shown"]),
        "note": i["note"],
        "from_kiotviet": bool(i["ext_id"]),
    }


def _hold_view(h, side: str) -> Dict[str, Any]:
    out = {
        "id": int(h["id"]),
        "item_name": h["item_name"],
        "count": int(h["count"]),
        "unit_price": int(h["unit_price"]),
        "total": int(h["count"]) * int(h["unit_price"]),
        "day": h["day"],
        "pick_before": h["pick_before"],
        "status": h["status"],
        "created_at": h["created_at"],
        "name": h["name"],
    }
    if side == "shop":
        out["phone"] = h["phone"] if h["share_ok"] else ""
        out["group_name"] = h["group_name"] if "group_name" in h.keys() else ""
        out["confirm_left"] = max(0, so.CONFIRM_MINUTES - int((now_vn() - datetime.strptime(h["created_at"][:19], "%Y-%m-%d %H:%M:%S")).total_seconds() // 60)) if h["status"] == "pending" else 0
    else:
        out["phone"] = so.mask_phone(h["phone"])
        out["shop_name"] = h["shop_name"] if "shop_name" in h.keys() else ""
        out["shop_address"] = h["shop_address"] if "shop_address" in h.keys() else ""
        out["kind"] = h["item_kind"] if "item_kind" in h.keys() else ""
    return out


# ---------- site owner ----------

class ShopIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    legal_name: str = Field(default="", max_length=120)
    tax_code: str = Field(default="", max_length=20, pattern=r"^[0-9A-Za-z\-]*$")
    address: str = Field(default="", max_length=160)
    area: str = Field(default="", max_length=60)
    near_note: str = Field(default="", max_length=80)
    maps_url: str = Field(default="", max_length=400)
    phone: str = Field(default="", max_length=20)
    open_until: str = Field(default="21:00", pattern=r"^\d{2}:\d{2}$")
    plan: Literal["", "month", "per_use"] = "month"
    plan_price: int = Field(default=0, ge=0, le=10_000_000)
    plan_until: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    contract_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


def _admin_view(cur, p) -> Dict[str, Any]:
    month = today_vn().strftime("%Y-%m")
    cur.execute("SELECT status, COUNT(*) AS n FROM shop_holds WHERE partner_id = ? AND substr(day, 1, 7) = ? GROUP BY status", (p["id"], month))
    counts = {r["status"]: int(r["n"]) for r in cur.fetchall()}

    def who(aid):
        if not aid:
            return None
        x = name_claims.person(cur, aid)
        return {"name": x["name"], "hint": x["hint"]}

    link = _link(cur, p["id"])
    cur.execute("SELECT COUNT(*) AS n FROM shop_items WHERE partner_id = ? AND shown = 1 AND gone = 0", (p["id"],))
    shown = int(cur.fetchone()["n"])
    return {
        "id": int(p["id"]),
        "name": p["name"],
        "legal_name": p["legal_name"],
        "tax_code": p["tax_code"],
        "address": p["address"],
        "area": p["area"],
        "near_note": p["near_note"],
        "maps_url": p["maps_url"],
        "phone": p["phone"],
        "open_until": p["open_until"],
        "plan": p["plan"],
        "plan_price": int(p["plan_price"]),
        "plan_until": p["plan_until"],
        "contract_on": p["contract_on"],
        "status": p["status"],
        "token": p["token"],
        "missing": _missing(p),
        "visible": _visible(p),
        "owner": who(p["account_id"]),
        "pending_owner": who(p["pending_account_id"]),
        "kiotviet": {"retailer": link["retailer"], "status": link["status"], "last_ok_at": link["last_ok_at"], "last_error": link["last_error"]} if link else None,
        "items_shown": shown,
        "month": {"asked": sum(counts.values()), "held": counts.get("held", 0) + counts.get("done", 0) + counts.get("no_show", 0), "done": counts.get("done", 0)},
    }


@router.get("/api/admin/shops")
def admin_shops(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        _sweep(cur)
        cur.execute("SELECT * FROM partners WHERE kind = 'shop' ORDER BY status = 'active' DESC, id DESC")
        return {"enabled": feature_on(SWITCH), "can_seal": kiotviet.can_seal(), "shops": [_admin_view(cur, p) for p in cur.fetchall()]}


def _clean(body: ShopIn) -> Dict[str, Any]:
    maps = body.maps_url.strip()
    if maps and not _safe_http_url(maps):
        raise HTTPException(status_code=400, detail="Link bản đồ phải là http(s).")
    return {
        "name": " ".join(body.name.split()),
        "legal_name": " ".join(body.legal_name.split()),
        "tax_code": body.tax_code.strip(),
        "address": " ".join(body.address.split()),
        "area": " ".join(body.area.split()),
        "near_note": " ".join(body.near_note.split()),
        "maps_url": maps,
        "phone": so.clean_phone(body.phone) or "",
        "open_until": body.open_until,
        "plan": body.plan,
        "plan_price": body.plan_price,
        "plan_until": body.plan_until,
        "contract_on": body.contract_on,
    }


@router.post("/api/admin/shops", status_code=201)
def admin_add_shop(body: ShopIn, _: str = Depends(require_admin_write)):
    v = _clean(body)
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO partners (kind, name, legal_name, tax_code, address, area, near_note, maps_url, phone, open_until,
                                  plan, plan_price, plan_until, contract_on, status, token, created_at, updated_at)
            VALUES ('shop', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (*[v[k] for k in ("name", "legal_name", "tax_code", "address", "area", "near_note", "maps_url", "phone", "open_until", "plan", "plan_price", "plan_until", "contract_on")], secrets.token_urlsafe(12), _now_text(), _now_text()),
        )
        new_id = int(cur.lastrowid)
        record_monetization_event(cur, "shop_partner", "add", None)
        return _admin_view(cur, _shop(cur, new_id))


@router.put("/api/admin/shops/{partner_id}")
def admin_edit_shop(partner_id: int, body: ShopIn, _: str = Depends(require_admin_write)):
    v = _clean(body)
    with db_cursor() as cur:
        _shop(cur, partner_id)
        cur.execute(
            """
            UPDATE partners SET name = ?, legal_name = ?, tax_code = ?, address = ?, area = ?, near_note = ?, maps_url = ?, phone = ?,
                                open_until = ?, plan = ?, plan_price = ?, plan_until = ?, contract_on = ?, updated_at = ?
            WHERE id = ? AND kind = 'shop'
            """,
            (*[v[k] for k in ("name", "legal_name", "tax_code", "address", "area", "near_note", "maps_url", "phone", "open_until", "plan", "plan_price", "plan_until", "contract_on")], _now_text(), partner_id),
        )
        return _admin_view(cur, _shop(cur, partner_id))


@router.post("/api/admin/shops/{partner_id}/{action}")
def admin_shop_action(partner_id: int, action: Literal["approve", "pause", "rotate", "owner_ok", "owner_no"], _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        p = _shop(cur, partner_id)
        if action == "approve":
            if not feature_on(SWITCH):
                raise HTTPException(status_code=409, detail="Công tắc “Shop đối tác” đang tắt — bật ở Cài đặt → Công tắc trước.")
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
                raise HTTPException(status_code=409, detail="Không có ai đang xin làm chủ trang shop này.")
            cur.execute("UPDATE partners SET account_id = pending_account_id, pending_account_id = NULL, updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        elif action == "owner_no":
            cur.execute("UPDATE partners SET pending_account_id = NULL, updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        record_monetization_event(cur, "shop_partner", action, None)
        return _admin_view(cur, _shop(cur, partner_id))


# ---------- the shop's page ----------

def _shop_by_token(cur, token: str):
    cur.execute("SELECT * FROM partners WHERE token = ? AND kind = 'shop'", (str(token or "")[:40],))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link trang shop không còn dùng được — hỏi SmashPay link mới.")
    return row


def _owner(cur, request: Request, token: str, write: bool = False):
    """The link alone opens nothing — the shop owner's approved login must be the one asking."""
    _gate()
    if not _page_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    p = _shop_by_token(cur, token)
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id or int(p["account_id"] or 0) != int(account_id):
        raise HTTPException(status_code=403, detail="Trang này chỉ mở bằng tài khoản của chủ shop đã được SmashPay xác nhận.")
    return p


def _page(cur, p) -> Dict[str, Any]:
    now = now_vn()
    link = _link(cur, p["id"])
    fresh_stock = _stock_fresh(link, now)
    cur.execute(
        """
        SELECT h.*, g.name AS group_name FROM shop_holds h LEFT JOIN groups g ON g.id = h.group_id
        WHERE h.partner_id = ? AND h.status IN ('pending', 'held') ORDER BY h.status = 'pending' DESC, h.id
        """,
        (p["id"],),
    )
    holds = [_hold_view(h, "shop") for h in cur.fetchall()]
    cur.execute("SELECT * FROM shop_items WHERE partner_id = ? AND gone = 0 ORDER BY shown DESC, kind = 'shuttle' DESC, name", (p["id"],))
    items = [_item_view(i, fresh_stock) for i in cur.fetchall()]
    return {
        "owner": True,
        "name": p["name"],
        "address": p["address"],
        "status": p["status"],
        "visible": _visible(p),
        "holds": holds,
        "items": items,
        "can_seal": kiotviet.can_seal(),
        "kiotviet": {
            "retailer": link["retailer"],
            "client_hint": f"{link['client_id'][:4]}••••{link['client_id'][-4:]}" if len(link["client_id"]) > 8 else "••••",
            "status": link["status"],
            "last_ok_at": link["last_ok_at"],
            "minutes_ago": so.minutes_ago(link["last_ok_at"], now),
            "fresh": fresh_stock,
            "last_error": link["last_error"],
            "every": so.SYNC_MINUTES,
        }
        if link
        else None,
    }


@router.get("/api/shop/{token}")
def shop_page(token: str, request: Request):
    _gate()
    with db_cursor() as cur:
        _sweep(cur)
        p = _shop_by_token(cur, token)
        account_id = login_account_id(request)
        if not account_id or int(p["account_id"] or 0) != int(account_id):
            return {
                "owner": False,
                "name": p["name"],
                "logged_in": bool(account_id),
                "asked": bool(account_id and int(p["pending_account_id"] or 0) == int(account_id)),
                "taken": bool(p["account_id"]),
            }
        return _page(cur, p)


@router.post("/api/shop/{token}/claim")
def shop_claim(token: str, request: Request):
    _gate()
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        p = _shop_by_token(cur, token)
        if p["account_id"]:
            raise HTTPException(status_code=409, detail="Trang shop này đã có chủ. Đúng là shop của bạn thì nhắn SmashPay.")
        cur.execute("UPDATE partners SET pending_account_id = ?, updated_at = ? WHERE id = ?", (account_id, _now_text(), p["id"]))
        record_monetization_event(cur, "shop_partner", "claim", None)
        return {"owner": False, "name": p["name"], "logged_in": True, "asked": True, "taken": False}


class KiotVietIn(BaseModel):
    retailer: str = Field(..., min_length=2, max_length=60, pattern=r"^[A-Za-z0-9_.\-]+$")
    client_id: str = Field(..., min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_\-]+$")
    client_secret: str = Field(..., min_length=8, max_length=200)


def _store_items(cur, partner_id: int, rows: List[Dict[str, Any]]) -> None:
    stamp = _now_text()
    seen = set()
    for r in rows[:500]:
        if not r["ext_id"]:
            continue
        seen.add(r["ext_id"])
        cur.execute("SELECT id FROM shop_items WHERE partner_id = ? AND ext_id = ?", (partner_id, r["ext_id"]))
        found = cur.fetchone()
        if found:
            cur.execute(
                "UPDATE shop_items SET name = ?, unit = ?, price = ?, on_hand = ?, synced_at = ?, gone = 0 WHERE id = ?",
                (r["name"], r["unit"], r["price"], r["on_hand"], stamp, found["id"]),
            )
        else:
            cur.execute(
                "INSERT INTO shop_items (partner_id, ext_id, name, kind, unit, price, on_hand, shown, synced_at) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)",
                (partner_id, r["ext_id"], r["name"], r["kind"], r["unit"], r["price"], r["on_hand"], stamp),
            )
    if seen:
        marks = ",".join("?" * len(seen))
        cur.execute(f"UPDATE shop_items SET gone = 1, shown = 0 WHERE partner_id = ? AND ext_id != '' AND ext_id NOT IN ({marks})", (partner_id, *seen))


def sync_shop(partner_id: int) -> Optional[str]:
    """Read one shop's stock now. Returns an error message for the shop owner, or None. The
    network call is made outside the database lock."""
    with db_cursor() as cur:
        link = _link(cur, partner_id)
        if not link:
            return "Shop chưa kết nối KiotViet."
        retailer, client_id, sealed = link["retailer"], link["client_id"], link["secret_sealed"]
        cur.execute("UPDATE shop_links SET last_try_at = ? WHERE partner_id = ?", (_now_text(), partner_id))
    try:
        secret = kiotviet.unseal(sealed)
        rows = so.parse_products(kiotviet.fetch(retailer, client_id, secret))
        error = None
    except Exception as exc:  # noqa: BLE001 — every failure becomes a message for the shop owner
        rows, error = [], kiotviet.describe(exc)
    with db_cursor() as cur:
        if error:
            cur.execute(
                "UPDATE shop_links SET last_error = ?, fails = fails + 1, status = CASE WHEN fails + 1 >= 3 THEN 'error' ELSE status END WHERE partner_id = ?",
                (error, partner_id),
            )
            return error
        _store_items(cur, partner_id, rows)
        cur.execute("UPDATE shop_links SET last_ok_at = ?, last_error = '', fails = 0, status = 'ok' WHERE partner_id = ?", (_now_text(), partner_id))
    return None


@router.put("/api/shop/{token}/kiotviet")
def shop_connect(token: str, body: KiotVietIn, request: Request):
    """SH1: paste the Client ID and the secret; SmashPay tries them once, then keeps the secret sealed."""
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        partner_id = int(p["id"])
    if not kiotviet.can_seal():
        raise HTTPException(status_code=503, detail="Máy chủ chưa có khoá để cất mã bảo mật — báo SmashPay.")
    try:
        rows = so.parse_products(kiotviet.fetch(body.retailer, body.client_id, body.client_secret))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=kiotviet.describe(exc)) from exc
    sealed = kiotviet.seal(body.client_secret)
    with db_cursor() as cur:
        cur.execute("DELETE FROM shop_links WHERE partner_id = ?", (partner_id,))
        cur.execute(
            "INSERT INTO shop_links (partner_id, retailer, client_id, secret_sealed, status, last_try_at, last_ok_at) VALUES (?, ?, ?, ?, 'ok', ?, ?)",
            (partner_id, body.retailer, body.client_id, sealed, _now_text(), _now_text()),
        )
        _store_items(cur, partner_id, rows)
        # Shuttle tubes start shown — the shop turns the rest on itself.
        cur.execute("UPDATE shop_items SET shown = 1 WHERE partner_id = ? AND kind = 'shuttle' AND gone = 0", (partner_id,))
        record_monetization_event(cur, "shop_partner", "kiotviet", None)
        return _page(cur, _shop(cur, partner_id))


@router.delete("/api/shop/{token}/kiotviet")
def shop_disconnect(token: str, request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        link = _link(cur, p["id"])
        if link:
            kiotviet.forget_token(link["client_id"])
        cur.execute("DELETE FROM shop_links WHERE partner_id = ?", (p["id"],))
        cur.execute("UPDATE shop_items SET on_hand = NULL, shown = 0 WHERE partner_id = ? AND ext_id != ''", (p["id"],))
        return _page(cur, p)


@router.post("/api/shop/{token}/sync")
def shop_sync(token: str, request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        partner_id = int(p["id"])
    if not _sync_limiter.hit(f"shop:{partner_id}"):
        raise HTTPException(status_code=429, detail="Vừa đọc kho xong — thử lại sau ít phút.")
    error = sync_shop(partner_id)
    if error:
        raise HTTPException(status_code=400, detail=error)
    with db_cursor() as cur:
        return _page(cur, _shop(cur, partner_id))


class ShopItemShowIn(BaseModel):
    shown: bool
    kind: Optional[Literal["shuttle", "grip", "string", "service", "other"]] = None


@router.put("/api/shop/{token}/items/{item_id}")
def shop_item_show(token: str, item_id: int, body: ShopItemShowIn, request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        cur.execute("SELECT * FROM shop_items WHERE id = ? AND partner_id = ? AND gone = 0", (item_id, p["id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không thấy món này.")
        if body.shown:
            cur.execute("SELECT COUNT(*) AS n FROM shop_items WHERE partner_id = ? AND shown = 1 AND gone = 0 AND id != ?", (p["id"], item_id))
            if int(cur.fetchone()["n"]) >= so.MAX_ITEMS_SHOWN:
                raise HTTPException(status_code=409, detail=f"Mỗi shop hiện tối đa {so.MAX_ITEMS_SHOWN} món.")
        cur.execute(
            "UPDATE shop_items SET shown = ?, kind = COALESCE(?, kind) WHERE id = ?",
            (1 if body.shown else 0, body.kind, item_id),
        )
        return _page(cur, p)


class ShopServiceIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=60)
    price: int = Field(..., ge=1000, le=5_000_000)
    note: str = Field(default="", max_length=60)


@router.post("/api/shop/{token}/items", status_code=201)
def shop_add_service(token: str, body: ShopServiceIn, request: Request):
    """A service with no stock (Đan cước · lấy trong ngày), typed in by the shop."""
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        cur.execute("SELECT COUNT(*) AS n FROM shop_items WHERE partner_id = ? AND ext_id = '' AND gone = 0", (p["id"],))
        if int(cur.fetchone()["n"]) >= 6:
            raise HTTPException(status_code=409, detail="Tối đa 6 dịch vụ gõ tay.")
        cur.execute(
            "INSERT INTO shop_items (partner_id, name, kind, price, shown, note, synced_at) VALUES (?, ?, 'service', ?, 1, ?, ?)",
            (p["id"], " ".join(body.name.split()), body.price, " ".join(body.note.split()), _now_text()),
        )
        return _page(cur, p)


@router.post("/api/shop/{token}/holds/{hold_id}/{action}")
def shop_hold_action(token: str, hold_id: int, action: Literal["confirm", "out", "done", "no_show"], request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        _sweep(cur)
        cur.execute("SELECT * FROM shop_holds WHERE id = ? AND partner_id = ?", (hold_id, p["id"]))
        h = cur.fetchone()
        if not h:
            raise HTTPException(status_code=404, detail="Không thấy lượt giữ hàng này.")
        allowed = {"confirm": ("pending",), "out": ("pending",), "done": ("held",), "no_show": ("held",)}[action]
        if h["status"] not in allowed:
            raise HTTPException(status_code=409, detail="Lượt này đã đổi trạng thái — tải lại trang.")
        to = {"confirm": "held", "out": "out", "done": "done", "no_show": "no_show"}[action]
        cur.execute("UPDATE shop_holds SET status = ?, decided_at = ? WHERE id = ?", (to, _now_text(), hold_id))
        record_monetization_event(cur, "shop_hold", action, None)
        return _page(cur, p)


# ---------- the group ----------

def _venues(cur, group_id: int) -> List[str]:
    cur.execute("SELECT venue FROM signups WHERE group_id = ? AND COALESCE(venue, '') != '' ORDER BY id DESC LIMIT 6", (group_id,))
    return [r["venue"] for r in cur.fetchall()]


@router.get("/api/shops/near")
def shops_near(access: Dict[str, Any] = Depends(require_access)):
    """SH3: shops by the group's courts with shuttle tubes in stock (fresh count only)."""
    if not feature_on(SWITCH):
        return {"enabled": False, "shops": []}
    now = now_vn()
    with db_cursor() as cur:
        _sweep(cur)
        venues = _venues(cur, access["group_id"])
        cur.execute("SELECT * FROM partners WHERE kind = 'shop' AND status = 'active'")
        out = []
        for p in cur.fetchall():
            if not _visible(p):
                continue
            link = _link(cur, p["id"])
            fresh_stock = _stock_fresh(link, now)
            cur.execute("SELECT * FROM shop_items WHERE partner_id = ? AND shown = 1 AND gone = 0 AND kind = 'shuttle' ORDER BY price", (p["id"],))
            items = [v for v in (_item_view(i, fresh_stock) for i in cur.fetchall()) if v["on_hand"]]
            if not items:
                continue
            out.append(
                {
                    "id": int(p["id"]),
                    "name": p["name"],
                    "address": p["address"],
                    "near_note": p["near_note"],
                    "maps_url": p["maps_url"],
                    "open_until": p["open_until"],
                    "legal_name": p["legal_name"],
                    "items": items,
                    "minutes_ago": so.minutes_ago(link["last_ok_at"], now) if link else None,
                    "picks": so.pick_choices(now, p["open_until"]),
                    "rank": so.near_rank(p["area"], p["near_note"], venues),
                }
            )
        out.sort(key=lambda s: (s["rank"], s["items"][0]["price"]))
        if out:
            record_monetization_event(cur, "shop_view", "near", access["group_id"])
        return {"enabled": True, "shops": out[:3]}


class ShopHoldIn(BaseModel):
    item_id: int
    count: int = Field(..., ge=1, le=so.MAX_TUBES)
    pick_before: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    name: str = Field(..., min_length=1, max_length=40)
    phone: str = Field(..., min_length=9, max_length=16)
    share_ok: bool = False


@router.post("/api/shops/holds", status_code=201)
def ask_shop_hold(body: ShopHoldIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _gate()
    account_id = _login(request, write=True)
    if not _hold_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Máy này vừa xin giữ nhiều lần — thử lại sau.")
    phone = so.clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Số điện thoại chưa đúng (10 số, bắt đầu bằng 0).")
    now = now_vn()
    with db_cursor() as cur:
        _sweep(cur)
        cur.execute("SELECT * FROM shop_items WHERE id = ? AND shown = 1 AND gone = 0", (body.item_id,))
        item = cur.fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Món này không còn hiện.")
        p = _shop(cur, item["partner_id"])
        if not _visible(p):
            raise HTTPException(status_code=409, detail="Shop này đang tạm ngừng nhận giữ hàng.")
        view = _item_view(item, _stock_fresh(_link(cur, p["id"]), now))
        if item["kind"] != "service" and (view["on_hand"] is None or view["on_hand"] < body.count):
            raise HTTPException(status_code=409, detail="Shop không còn đủ hàng (số tồn vừa đổi). Chọn ít hơn hoặc shop khác.")
        if body.pick_before not in so.pick_choices(now, p["open_until"], count=24):
            raise HTTPException(status_code=400, detail="Giờ lấy phải sau ít nhất 1 tiếng và trước giờ shop đóng cửa.")
        cur.execute("SELECT COUNT(*) AS n FROM shop_holds WHERE account_id = ? AND status IN ('pending', 'held')", (account_id,))
        if int(cur.fetchone()["n"]) >= MAX_OPEN_HOLDS:
            raise HTTPException(status_code=409, detail="Bạn đang giữ hàng ở nhiều nơi — lấy hoặc huỷ lượt cũ trước.")
        cur.execute(
            "SELECT 1 FROM shop_holds WHERE partner_id = ? AND group_id = ? AND day = ? AND status IN ('pending', 'held')",
            (p["id"], access["group_id"], today_vn().isoformat()),
        )
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="Nhóm đã xin giữ ở shop này hôm nay — xem ở Kho cầu.")
        cur.execute(
            """
            INSERT INTO shop_holds (partner_id, item_id, group_id, account_id, item_name, count, unit_price, day, pick_before,
                                    name, phone, share_ok, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (p["id"], item["id"], access["group_id"], account_id, item["name"], body.count, int(item["price"]), today_vn().isoformat(),
             body.pick_before, " ".join(body.name.split()), phone, 1 if body.share_ok else 0, _now_text()),
        )
        record_monetization_event(cur, "shop_hold", "ask", access["group_id"])
        return {"holds": _mine(cur, account_id)}


def _mine(cur, account_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT h.*, p.name AS shop_name, p.address AS shop_address, i.kind AS item_kind FROM shop_holds h
        JOIN partners p ON p.id = h.partner_id LEFT JOIN shop_items i ON i.id = h.item_id
        WHERE h.account_id = ? AND (h.status IN ('pending', 'held') OR h.day >= date(?, '-1 day'))
        ORDER BY h.id DESC LIMIT 10
        """,
        (account_id, today_vn().isoformat()),
    )
    return [_hold_view(h, "player") for h in cur.fetchall()]


@router.get("/api/shops/holds/mine")
def my_shop_holds(request: Request):
    if not feature_on(SWITCH):
        return {"enabled": False, "holds": []}
    account_id = login_account_id(request)
    if not account_id:
        return {"enabled": True, "holds": []}
    with db_cursor() as cur:
        _sweep(cur)
        return {"enabled": True, "holds": _mine(cur, int(account_id))}


@router.post("/api/shops/holds/{hold_id}/{action}")
def my_shop_hold_action(hold_id: int, action: Literal["cancel", "picked"], request: Request):
    _gate()
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        _sweep(cur)
        cur.execute("SELECT * FROM shop_holds WHERE id = ? AND account_id = ?", (hold_id, account_id))
        h = cur.fetchone()
        if not h:
            raise HTTPException(status_code=404, detail="Không thấy lượt giữ hàng này.")
        if action == "cancel":
            if h["status"] not in ("pending", "held"):
                raise HTTPException(status_code=409, detail="Lượt này đã xong hoặc đã huỷ.")
            cur.execute("UPDATE shop_holds SET status = 'cancelled', decided_at = ? WHERE id = ?", (_now_text(), hold_id))
        else:
            # "Đã lấy cầu": the app fills in a new purchase in Kho cầu from it.
            if h["status"] not in ("held", "done"):
                raise HTTPException(status_code=409, detail="Shop chưa xác nhận giữ lượt này.")
            cur.execute("UPDATE shop_holds SET status = 'done', decided_at = ? WHERE id = ?", (_now_text(), hold_id))
        record_monetization_event(cur, "shop_hold", action, h["group_id"])
        return {"holds": _mine(cur, account_id)}


async def sync_loop() -> None:
    """Every minute, read the stock of shops whose last read is SYNC_MINUTES old (switch on)."""
    while True:
        await asyncio.sleep(60)
        if not feature_on(SWITCH):
            continue
        try:
            with db_cursor() as cur:
                cur.execute(
                    """
                    SELECT l.partner_id FROM shop_links l JOIN partners p ON p.id = l.partner_id
                    WHERE p.status = 'active' AND l.status = 'ok' AND (l.last_try_at = '' OR l.last_try_at <= ?)
                    """,
                    ((now_vn() - timedelta(minutes=so.SYNC_MINUTES)).strftime("%Y-%m-%d %H:%M:%S"),),
                )
                due = [int(r["partner_id"]) for r in cur.fetchall()]
            for pid in due[:20]:
                await asyncio.to_thread(sync_shop, pid)
        except Exception:  # noqa: BLE001 — the loop must survive one bad shop
            continue
