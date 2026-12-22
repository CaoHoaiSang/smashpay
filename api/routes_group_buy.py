"""Mua chung cầu theo thùng (đợt 2, 19/12/2026, owner approved mockups O1–O4). Pure part: group_buy.py.

Behind the switch features.group_buy (off): whether gathering orders for a distributor makes
SmashPay an e-commerce intermediary needs a lawyer's answer first (AGENTS.md §0, 3).

Group (Trưởng nhóm, Phó nhóm, thủ quỹ order; every phone of the group reads):
- GET /api/group-buy — the open round (or the one this group still waits on), its shuttle types
  with how full each box is, the seller's legal details, and this group's order.
- POST /api/group-buy/orders — order / change: type, tubes, court, day, recipient + phone and the
  recipient's consent to give name + phone to the distributor (required).
- POST /api/group-buy/orders/{id}/cancel (before closing) · /received (prefills the Kho cầu entry).

Site owner: GET /api/admin/group-buy, PUT /api/admin/group-buy/rounds,
POST /api/admin/group-buy/rounds/{id}/{open|close|delivered|cancel},
POST /api/admin/group-buy/orders/{id}/{delivered|cancel}.

Money goes from the group to the distributor; nothing here takes or holds it. Phone numbers are only
for delivery and are wiped PHONE_KEEP_DAYS after delivery; group backups never contain orders.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import group_buy as gb
from api import fund_confirm
from api.deps import require_admin, require_admin_write
from api.money_log import actor_of, now_vn_text
from api.routes_fund import fund_access
from database import db_cursor
from monetization import VN_TZ, _safe_http_url, feature_on, record_monetization_event, today_vn

router = APIRouter()

WRITE_DENIED = "Chỉ Trưởng nhóm, Phó nhóm, thủ quỹ đặt mua chung được."


class OrderIn(BaseModel):
    round_id: int
    item_id: int
    tubes: int = Field(..., ge=1, le=gb.MAX_TUBES)
    venue: str = Field("", max_length=80)
    deliver_on: str = Field("", max_length=10)
    recipient: str = Field(..., min_length=1, max_length=40)
    phone: str = Field(..., max_length=20)
    consent: bool = False


class ItemIn(BaseModel):
    id: Optional[int] = None
    brand: str = Field(..., min_length=1, max_length=60)
    price_per_tube: int = Field(..., ge=1000, le=5_000_000)
    box_tubes: int = Field(50, ge=1, le=500)
    per_tube: int = Field(12, ge=1, le=24)


class RoundIn(BaseModel):
    id: Optional[int] = None
    seller: str = Field(..., min_length=1, max_length=60)
    seller_legal: str = Field("", max_length=120)
    seller_tax: str = Field("", max_length=20)
    seller_policy_url: str = Field("", max_length=300)
    fee_pct: float = Field(0, ge=0, le=30)
    close_at: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
    deliver_from: str = Field("", max_length=10)
    deliver_to: str = Field("", max_length=10)
    items: List[ItemIn] = Field(default_factory=list, max_length=8)


def _now() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _items(cur, round_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM group_buy_items WHERE round_id = ? ORDER BY id", (round_id,))
    return [dict(r) for r in cur.fetchall()]


def _orders(cur, round_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT o.*, i.brand, i.price_per_tube, i.per_tube, g.name AS group_name
        FROM group_buy_orders o JOIN group_buy_items i ON i.id = o.item_id LEFT JOIN groups g ON g.id = o.group_id
        WHERE o.round_id = ? ORDER BY o.created_at, o.id
        """,
        (round_id,),
    )
    return [dict(r) for r in cur.fetchall()]


def _maybe_close(cur, rnd: Dict[str, Any]) -> Dict[str, Any]:
    """Closing time passed: types that filled a box ship, the rest cancel themselves."""
    if rnd["status"] != "open" or not gb.closed(rnd["close_at"], _now()):
        return rnd
    return _close(cur, rnd)


def _close(cur, rnd: Dict[str, Any]) -> Dict[str, Any]:
    full = gb.full(_items(cur, int(rnd["id"])), _orders(cur, int(rnd["id"])))
    now = now_vn_text()
    for item_id, ok in full.items():
        cur.execute(
            "UPDATE group_buy_orders SET status = ?, updated_at = ? WHERE round_id = ? AND item_id = ? AND status = 'ordered'",
            ("confirmed" if ok else "short", now, int(rnd["id"]), item_id),
        )
    cur.execute("UPDATE group_buy_rounds SET status = 'closed', closed_at = ? WHERE id = ?", (now, int(rnd["id"])))
    rnd = dict(rnd)
    rnd["status"], rnd["closed_at"] = "closed", now
    return rnd


def _round(cur, round_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM group_buy_rounds WHERE id = ?", (round_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy đợt mua chung.")
    return dict(row)


def _round_view(cur, rnd: Dict[str, Any], group_id: Optional[int] = None) -> Dict[str, Any]:
    items = _items(cur, int(rnd["id"]))
    orders = _orders(cur, int(rnd["id"]))
    totals = gb.totals(orders)
    out = {
        "id": int(rnd["id"]),
        "seller": rnd["seller"],
        "seller_legal": rnd["seller_legal"],
        "seller_tax": rnd["seller_tax"],
        "seller_policy_url": rnd["seller_policy_url"],
        "close_at": rnd["close_at"],
        "deliver_from": rnd["deliver_from"],
        "deliver_to": rnd["deliver_to"],
        "status": rnd["status"],
        "groups": len({o["group_id"] for o in orders if o["status"] in gb.ACTIVE}),
        "items": [
            {
                "id": int(i["id"]),
                "brand": i["brand"],
                "price_per_tube": int(i["price_per_tube"]),
                "box_tubes": int(i["box_tubes"]),
                "per_tube": int(i["per_tube"]),
                "tubes": totals.get(int(i["id"]), {}).get("tubes", 0),
                "groups": totals.get(int(i["id"]), {}).get("groups", 0),
            }
            for i in items
        ],
    }
    if group_id is not None:
        mine = [o for o in orders if int(o["group_id"]) == int(group_id) and o["status"] != "cancelled"]
        out["order"] = _order_view(mine[-1]) if mine else None
    return out


def _order_view(o: Dict[str, Any], full_phone: bool = False) -> Dict[str, Any]:
    return {
        "id": int(o["id"]),
        "item_id": int(o["item_id"]),
        "brand": o["brand"],
        "tubes": int(o["tubes"]),
        "per_tube": int(o["per_tube"]),
        "price_per_tube": int(o["price_per_tube"]),
        "total": int(o["tubes"]) * int(o["price_per_tube"]),
        "venue": o["venue"],
        "deliver_on": o["deliver_on"],
        "recipient": o["recipient"],
        "phone": (o["phone"] if full_phone else gb.mask_phone(o["phone"])),
        "status": o["status"],
        "created_at": o["created_at"],
        "delivered_at": o["delivered_at"],
    }


def _group_round(cur, group_id: int) -> Optional[Dict[str, Any]]:
    """The open round, else the latest round this group still has an order waiting in."""
    cur.execute("SELECT * FROM group_buy_rounds WHERE status = 'open' ORDER BY id DESC LIMIT 1")
    row = cur.fetchone()
    if row:
        rnd = _maybe_close(cur, dict(row))
        if rnd["status"] == "open":
            return rnd
    cur.execute(
        """
        SELECT r.* FROM group_buy_rounds r JOIN group_buy_orders o ON o.round_id = r.id
        WHERE o.group_id = ? AND o.status IN ('ordered', 'confirmed', 'delivered', 'short')
          AND substr(o.updated_at, 1, 10) >= ?
        ORDER BY r.id DESC LIMIT 1
        """,
        (group_id, (today_vn() - timedelta(days=21)).isoformat()),
    )
    row = cur.fetchone()
    return _maybe_close(cur, dict(row)) if row else None


@router.get("/api/group-buy")
def group_buy(access: Dict[str, Any] = Depends(fund_access)):
    if not feature_on("group_buy"):
        return {"enabled": False}
    group_id = int(access["group_id"])
    with db_cursor() as cur:
        rnd = _group_round(cur, group_id)
        can = fund_confirm.writer(cur, access)["can_write"]
        return {"enabled": True, "can_order": can, "round": _round_view(cur, rnd, group_id) if rnd else None}


@router.post("/api/group-buy/orders", status_code=201)
def place_order(body: OrderIn, access: Dict[str, Any] = Depends(fund_access)):
    if not feature_on("group_buy"):
        raise HTTPException(status_code=403, detail="Mua chung chưa mở.")
    if not body.consent:
        raise HTTPException(status_code=400, detail="Cần người nhận đồng ý gửi tên và số điện thoại cho nhà phân phối để giao.")
    phone = gb.clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Số điện thoại người nhận chưa đúng.")
    group_id = int(access["group_id"])
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access, WRITE_DENIED)
        rnd = _maybe_close(cur, _round(cur, body.round_id))
        if rnd["status"] != "open":
            raise HTTPException(status_code=409, detail="Đợt này đã chốt.")
        if not any(int(i["id"]) == body.item_id for i in _items(cur, body.round_id)):
            raise HTTPException(status_code=404, detail="Không thấy loại cầu này trong đợt.")
        if body.deliver_on:
            try:
                day = date.fromisoformat(body.deliver_on)
            except ValueError:
                raise HTTPException(status_code=400, detail="Ngày giao chưa đúng.")
            lo, hi = rnd["deliver_from"] or "", rnd["deliver_to"] or ""
            if (lo and day.isoformat() < lo) or (hi and day.isoformat() > hi):
                raise HTTPException(status_code=400, detail="Nhà phân phối chỉ giao trong các ngày của đợt.")
        now = now_vn_text()
        fields = (body.item_id, body.tubes, gb.clean_text(body.venue, 80), body.deliver_on, gb.clean_text(body.recipient, 40), phone, now, actor_of(access), now)
        cur.execute("SELECT id FROM group_buy_orders WHERE round_id = ? AND group_id = ? AND status = 'ordered'", (body.round_id, group_id))
        old = cur.fetchone()
        if old:
            cur.execute(
                """UPDATE group_buy_orders SET item_id = ?, tubes = ?, venue = ?, deliver_on = ?, recipient = ?, phone = ?,
                   consent_at = ?, actor = ?, updated_at = ? WHERE id = ?""",
                (*fields, int(old["id"])),
            )
        else:
            cur.execute(
                """INSERT INTO group_buy_orders (item_id, tubes, venue, deliver_on, recipient, phone, consent_at, actor, updated_at,
                   round_id, group_id, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ordered', ?)""",
                (*fields, body.round_id, group_id, now),
            )
        record_monetization_event(cur, "group_buy", "order" if not old else "change", group_id)
        return {"enabled": feature_on("group_buy"), "can_order": True, "round": _round_view(cur, rnd, group_id)}


def _my_order(cur, order_id: int, group_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM group_buy_orders WHERE id = ? AND group_id = ?", (order_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy đơn này.")
    return dict(row)


@router.post("/api/group-buy/orders/{order_id}/cancel")
def cancel_order(order_id: int, access: Dict[str, Any] = Depends(fund_access)):
    group_id = int(access["group_id"])
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access, WRITE_DENIED)
        order = _my_order(cur, order_id, group_id)
        rnd = _maybe_close(cur, _round(cur, int(order["round_id"])))
        if order["status"] != "ordered" or rnd["status"] != "open":
            raise HTTPException(status_code=409, detail="Đợt đã chốt, không huỷ trong app được — nhắn nhà phân phối.")
        cur.execute("UPDATE group_buy_orders SET status = 'cancelled', phone = '', updated_at = ? WHERE id = ?", (now_vn_text(), order_id))
        record_monetization_event(cur, "group_buy", "cancel", group_id)
        return {"enabled": feature_on("group_buy"), "can_order": True, "round": _round_view(cur, rnd, group_id)}


@router.post("/api/group-buy/orders/{order_id}/received")
def order_received(order_id: int, access: Dict[str, Any] = Depends(fund_access)):
    group_id = int(access["group_id"])
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access, WRITE_DENIED)
        order = _my_order(cur, order_id, group_id)
        if order["status"] not in ("confirmed", "delivered", "received"):
            raise HTTPException(status_code=409, detail="Đơn này chưa giao.")
        cur.execute(
            "UPDATE group_buy_orders SET status = 'received', delivered_at = COALESCE(delivered_at, ?), updated_at = ? WHERE id = ?",
            (now_vn_text(), now_vn_text(), order_id),
        )
        cur.execute("SELECT * FROM group_buy_items WHERE id = ?", (int(order["item_id"]),))
        item = cur.fetchone()
        record_monetization_event(cur, "group_buy", "received", group_id)
    return {
        "prefill": {
            "brand": item["brand"],
            "tubes": int(order["tubes"]),
            "per_tube": int(item["per_tube"]),
            "price_per_tube": int(item["price_per_tube"]),
            "bought_on": today_vn().isoformat(),
        }
    }


# ---------- Site owner ----------


def _wipe_old_phones(cur) -> None:
    cutoff = (today_vn() - timedelta(days=gb.PHONE_KEEP_DAYS)).isoformat()
    cur.execute(
        "UPDATE group_buy_orders SET phone = '' WHERE phone != '' AND ((delivered_at IS NOT NULL AND substr(delivered_at, 1, 10) < ?) OR status IN ('cancelled', 'short'))",
        (cutoff,),
    )


def _admin_round(cur, rnd: Dict[str, Any]) -> Dict[str, Any]:
    rnd = _maybe_close(cur, rnd)
    view = _round_view(cur, rnd)
    orders = _orders(cur, int(rnd["id"]))
    prices = {i["id"]: i["price_per_tube"] for i in view["items"]}
    view["fee_pct"] = float(rnd["fee_pct"] or 0)
    view["fee"] = gb.fee(orders, prices, rnd["fee_pct"])
    view["created_at"] = rnd["created_at"]
    view["orders"] = [{**_order_view(o, full_phone=True), "group_id": int(o["group_id"]), "group": o["group_name"] or "", "consent_at": o["consent_at"]} for o in orders]
    return view


@router.get("/api/admin/group-buy")
def admin_group_buy(_key: str = Depends(require_admin)):
    with db_cursor() as cur:
        _wipe_old_phones(cur)
        cur.execute("SELECT * FROM group_buy_rounds ORDER BY id DESC LIMIT 6")
        rounds = [dict(r) for r in cur.fetchall()]
        return {"enabled": feature_on("group_buy"), "rounds": [_admin_round(cur, r) for r in rounds]}


@router.put("/api/admin/group-buy/rounds")
def admin_save_round(body: RoundIn, _key: str = Depends(require_admin_write)):
    url = body.seller_policy_url.strip()
    safe = _safe_http_url(url) if url else ""
    if url and not safe:
        raise HTTPException(status_code=400, detail="Link chính sách đổi trả phải bắt đầu bằng http:// hoặc https://")
    for d in (body.deliver_from, body.deliver_to):
        if d:
            try:
                date.fromisoformat(d)
            except ValueError:
                raise HTTPException(status_code=400, detail="Ngày giao phải có dạng YYYY-MM-DD.")
    now = now_vn_text()
    with db_cursor() as cur:
        vals = (body.seller.strip(), body.seller_legal.strip(), body.seller_tax.strip(), safe, body.fee_pct, body.close_at, body.deliver_from, body.deliver_to)
        if body.id:
            rnd = _round(cur, body.id)
            if rnd["status"] not in ("draft", "open"):
                raise HTTPException(status_code=409, detail="Đợt đã chốt, không sửa được.")
            cur.execute(
                """UPDATE group_buy_rounds SET seller = ?, seller_legal = ?, seller_tax = ?, seller_policy_url = ?, fee_pct = ?,
                   close_at = ?, deliver_from = ?, deliver_to = ? WHERE id = ?""",
                (*vals, body.id),
            )
            rid = body.id
        else:
            cur.execute(
                """INSERT INTO group_buy_rounds (seller, seller_legal, seller_tax, seller_policy_url, fee_pct, close_at, deliver_from,
                   deliver_to, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?)""",
                (*vals, now),
            )
            rid = int(cur.lastrowid)
        keep = []
        for it in body.items:
            if it.id:
                cur.execute(
                    "UPDATE group_buy_items SET brand = ?, price_per_tube = ?, box_tubes = ?, per_tube = ? WHERE id = ? AND round_id = ?",
                    (it.brand.strip(), it.price_per_tube, it.box_tubes, it.per_tube, it.id, rid),
                )
                keep.append(int(it.id))
            else:
                cur.execute(
                    "INSERT INTO group_buy_items (round_id, brand, price_per_tube, box_tubes, per_tube) VALUES (?, ?, ?, ?, ?)",
                    (rid, it.brand.strip(), it.price_per_tube, it.box_tubes, it.per_tube),
                )
                keep.append(int(cur.lastrowid))
        cur.execute("SELECT id FROM group_buy_items WHERE round_id = ?", (rid,))
        for r in cur.fetchall():
            if int(r["id"]) not in keep:
                cur.execute("SELECT 1 FROM group_buy_orders WHERE item_id = ? AND status != 'cancelled'", (int(r["id"]),))
                if cur.fetchone():
                    raise HTTPException(status_code=409, detail="Loại cầu đã có nhóm đặt, không bỏ được.")
                cur.execute("DELETE FROM group_buy_items WHERE id = ?", (int(r["id"]),))
        return _admin_round(cur, _round(cur, rid))


@router.post("/api/admin/group-buy/rounds/{round_id}/{action}")
def admin_round_action(round_id: int, action: Literal["open", "close", "delivered", "cancel"], _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        rnd = _round(cur, round_id)
        now = now_vn_text()
        if action == "open":
            missing = []
            if not rnd["seller_legal"] or not rnd["seller_tax"]:
                missing.append("tên công ty và mã số thuế của bên bán")
            if not _items(cur, round_id):
                missing.append("ít nhất một loại cầu")
            if gb.closed(rnd["close_at"], _now()):
                missing.append("giờ chốt ở tương lai")
            if missing:
                raise HTTPException(status_code=409, detail="Chưa mở được: cần " + ", ".join(missing) + ".")
            cur.execute("UPDATE group_buy_rounds SET status = 'open' WHERE id = ?", (round_id,))
        elif action == "close":
            if rnd["status"] != "open":
                raise HTTPException(status_code=409, detail="Đợt này không đang mở.")
            _close(cur, rnd)
        elif action == "delivered":
            if rnd["status"] != "closed":
                raise HTTPException(status_code=409, detail="Chốt đợt trước rồi mới ghi đã giao.")
            cur.execute(
                "UPDATE group_buy_orders SET status = 'delivered', delivered_at = ?, updated_at = ? WHERE round_id = ? AND status = 'confirmed'",
                (now, now, round_id),
            )
            cur.execute("UPDATE group_buy_rounds SET status = 'done' WHERE id = ?", (round_id,))
        else:
            cur.execute("UPDATE group_buy_orders SET status = 'cancelled', phone = '', updated_at = ? WHERE round_id = ? AND status IN ('ordered', 'confirmed')", (now, round_id))
            cur.execute("UPDATE group_buy_rounds SET status = 'cancelled' WHERE id = ?", (round_id,))
        record_monetization_event(cur, "group_buy", f"admin_{action}", None)
        return _admin_round(cur, _round(cur, round_id))


@router.post("/api/admin/group-buy/orders/{order_id}/{action}")
def admin_order_action(order_id: int, action: Literal["delivered", "cancel"], _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM group_buy_orders WHERE id = ?", (order_id,))
        order = cur.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không thấy đơn.")
        now = now_vn_text()
        if action == "delivered":
            if order["status"] not in ("confirmed",):
                raise HTTPException(status_code=409, detail="Chỉ đơn đã đủ thùng mới đánh dấu đã giao.")
            cur.execute("UPDATE group_buy_orders SET status = 'delivered', delivered_at = ?, updated_at = ? WHERE id = ?", (now, now, order_id))
        else:
            if order["status"] not in ("ordered", "confirmed"):
                raise HTTPException(status_code=409, detail="Đơn này không huỷ được nữa.")
            cur.execute("UPDATE group_buy_orders SET status = 'cancelled', phone = '', updated_at = ? WHERE id = ?", (now, order_id))
        return _admin_round(cur, _round(cur, int(order["round_id"])))
