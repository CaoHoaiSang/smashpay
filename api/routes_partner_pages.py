"""Trang của nhà phân phối và nhà tài trợ + trang quản trị Đối tác (đợt 3, mẫu NP1, TT1, AD1).

Behind features.partner_pages (off). A distributor or sponsor is a row of `partners` with kind
'distributor' / 'sponsor'; a group-buy round (group_buy_rounds.partner_id) or a monthly challenge
(challenges.partner_id) points at it. Like a court or a shop, the link alone opens nothing: the
partner's login must be the one the site owner confirmed.

Site owner (/quan-tri → Hôm nay → Đối tác):
- GET  /api/admin/partners/overview            AD1: what needs a look, what runs well
- GET  /api/admin/partner-pages                distributors + sponsors, rounds / challenges to link
- POST /api/admin/partner-pages, PUT /api/admin/partner-pages/{id}
- POST /api/admin/partner-pages/{id}/{action}  owner_ok | owner_no | pause | approve
- POST /api/admin/partners/{id}/rotate         new link for any partner (court, shop, distributor, sponsor)

Distributor (NP1) / sponsor (TT1) page (/?doitac=<token>):
- GET  /api/partner/{token}, POST /api/partner/{token}/claim
- POST /api/partner/{token}/orders/{id}/delivered     distributor: one delivery done
- GET  /api/partner/{token}/deliveries.csv            distributor: who to deliver to
- POST /api/partner/{token}/codes                     sponsor: paste more gift codes
- GET  /api/partner/{token}/report.csv                sponsor: counts per day, no names

Players: POST /api/challenge/{id}/code-report — "Mã không dùng được" (TT1 counts these).

The distributor sees recipient name + phone only for orders that ship (the group ticked consent to
give them to the distributor) and the phone is wiped 30 days after delivery as before. The sponsor
never sees a name, a phone or a group.
"""

import csv
import io
import secrets
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import challenge as chl
import group_buy as gb
from api import name_claims
from api.deps import _client_ip, login_account_id, require_admin, require_admin_write
from database import db_cursor
from monetization import VN_TZ, feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()
SWITCH = "partner_pages"
KINDS = ("distributor", "sponsor")
APP_HEADER = "x-smashpay-app"
STALE_HOURS = 24  # AD1: tell the site owner only when a broken connection stays broken a day
_page_limiter = SlidingWindowLimiter(limit=600, window_seconds=600)
_report_limiter = SlidingWindowLimiter(limit=10, window_seconds=3600)


def reset_limiters() -> None:
    _page_limiter.clear()
    _report_limiter.clear()


def now_vn() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def _now_text() -> str:
    return now_vn().strftime("%Y-%m-%d %H:%M:%S")


def _gate() -> None:
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Trang đối tác chưa mở.")


def _partner(cur, partner_id: int, kinds=KINDS):
    cur.execute(f"SELECT * FROM partners WHERE id = ? AND kind IN ({','.join('?' for _ in kinds)})", (int(partner_id), *kinds))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy đối tác này.")
    return row


def _parse(text: str) -> Optional[datetime]:
    try:
        return datetime.strptime(str(text or "")[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _dm(day: str) -> str:
    try:
        d = date.fromisoformat(str(day)[:10])
    except ValueError:
        return ""
    return f"{d.day}/{d.month}"


# ---------- what a distributor / sponsor runs ----------

def _round_of(cur, partner_id: int):
    """The distributor's round to show: an open one, else the latest that still has deliveries."""
    cur.execute(
        "SELECT * FROM group_buy_rounds WHERE partner_id = ? AND status IN ('open', 'closed', 'done') ORDER BY status = 'open' DESC, id DESC LIMIT 1",
        (int(partner_id),),
    )
    row = cur.fetchone()
    if not row:
        return None
    from api.routes_group_buy import _maybe_close

    return _maybe_close(cur, dict(row))


def _challenge_of(cur, partner_id: int):
    cur.execute(
        "SELECT * FROM challenges WHERE partner_id = ? AND status != 'draft' ORDER BY status = 'open' DESC, month DESC LIMIT 1",
        (int(partner_id),),
    )
    return cur.fetchone()


def _round_items(cur, rnd: Dict[str, Any]) -> List[Dict[str, Any]]:
    from api.routes_group_buy import _items, _orders

    items = _items(cur, int(rnd["id"]))
    # What the groups ordered, kept after closing: a box that did not fill still shows "12/50"
    # (status 'short'), and a box the group already took in ('received') still counts.
    counted = [{**o, "status": "ordered"} for o in _orders(cur, int(rnd["id"])) if o["status"] in ("ordered", "confirmed", "delivered", "received", "short")]
    totals = gb.totals(counted)
    out = []
    for i in items:
        t = totals.get(int(i["id"]), {})
        tubes, box = int(t.get("tubes", 0)), int(i["box_tubes"])
        out.append({"id": int(i["id"]), "brand": i["brand"], "tubes": tubes, "box_tubes": box, "groups": int(t.get("groups", 0)), "full": tubes >= box})
    return out


def _deliveries(cur, rnd: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Orders that ship: confirmed (box full, round closed), delivered, received."""
    cur.execute(
        """
        SELECT o.*, i.brand FROM group_buy_orders o JOIN group_buy_items i ON i.id = o.item_id
        WHERE o.round_id = ? AND o.status IN ('confirmed', 'delivered', 'received')
        ORDER BY o.status = 'confirmed' DESC, o.deliver_on, o.id
        """,
        (int(rnd["id"]),),
    )
    return [
        {
            "id": int(o["id"]),
            "brand": o["brand"],
            "tubes": int(o["tubes"]),
            "venue": o["venue"],
            "deliver_on": o["deliver_on"],
            "recipient": o["recipient"],
            "phone": o["phone"],
            "status": "todo" if o["status"] == "confirmed" else "done",
        }
        for o in cur.fetchall()
    ]


def _challenge_view(cur, ch) -> Dict[str, Any]:
    from api.routes_challenge import _public

    pub = _public(cur, ch)
    cid = int(ch["id"])
    cur.execute("SELECT status, COUNT(*) AS n FROM challenge_entries WHERE challenge_id = ? GROUP BY status", (cid,))
    counts = {r["status"]: int(r["n"]) for r in cur.fetchall()}
    month = today_vn().strftime("%Y-%m")
    cur.execute("SELECT COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ? AND reported_at != '' AND substr(reported_at, 1, 7) = ?", (cid, month))
    reports = int(cur.fetchone()["n"] or 0)
    return {
        "id": cid,
        "month": pub["month"],
        "month_no": pub["month_no"],
        "title": pub["title"],
        "goal": pub["goal"],
        "status": pub["status"],
        "joined": sum(n for s, n in counts.items() if s != "left"),
        "given": counts.get("given", 0),
        "codes": pub["codes"],
        "codes_left": pub["codes_left"],
        "days_left": pub["days_left"],
        "ends": pub["ends"],
        "reports": reports,
    }


# ---------- site owner ----------

class PartnerPageIn(BaseModel):
    kind: Literal["distributor", "sponsor"] = "distributor"
    name: str = Field(..., min_length=2, max_length=80)
    legal_name: str = Field(default="", max_length=120)
    tax_code: str = Field(default="", max_length=20, pattern=r"^[0-9A-Za-z\-]*$")
    phone: str = Field(default="", max_length=20)
    contract_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    link_id: Optional[int] = None  # the group-buy round / challenge this partner runs


def _owner_view(cur, account_id) -> Optional[Dict[str, Any]]:
    if not account_id:
        return None
    who = name_claims.person(cur, account_id)
    return {"name": who["name"], "hint": who["hint"]}


def _link_view(cur, p) -> Optional[Dict[str, Any]]:
    if p["kind"] == "distributor":
        rnd = _round_of(cur, p["id"])
        if not rnd:
            return None
        items = _round_items(cur, rnd)
        return {"id": int(rnd["id"]), "close_at": rnd["close_at"], "status": rnd["status"], "tubes": sum(i["tubes"] for i in items)}
    ch = _challenge_of(cur, p["id"])
    return _challenge_view(cur, ch) if ch else None


def _admin_view(cur, p) -> Dict[str, Any]:
    return {
        "id": int(p["id"]),
        "kind": p["kind"],
        "name": p["name"],
        "legal_name": p["legal_name"],
        "tax_code": p["tax_code"],
        "phone": p["phone"],
        "contract_on": p["contract_on"],
        "status": p["status"],
        "token": p["token"],
        "owner": _owner_view(cur, p["account_id"]),
        "pending_owner": _owner_view(cur, p["pending_account_id"]),
        "link": _link_view(cur, p),
    }


def _attach(cur, p_id: int, kind: str, link_id: Optional[int]) -> None:
    table = "group_buy_rounds" if kind == "distributor" else "challenges"
    if link_id is None:
        return
    cur.execute(f"UPDATE {table} SET partner_id = NULL WHERE partner_id = ?", (p_id,))
    if link_id:
        cur.execute(f"SELECT id FROM {table} WHERE id = ?", (int(link_id),))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không thấy đợt mua chung / thử thách này.")
        cur.execute(f"UPDATE {table} SET partner_id = ? WHERE id = ?", (p_id, int(link_id)))


@router.get("/api/admin/partner-pages")
def admin_partner_pages(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM partners WHERE kind IN ('distributor', 'sponsor') ORDER BY kind, id DESC")
        partners = [_admin_view(cur, p) for p in cur.fetchall()]
        cur.execute("SELECT id, seller, close_at, status, partner_id FROM group_buy_rounds WHERE status IN ('draft', 'open', 'closed') ORDER BY id DESC LIMIT 12")
        rounds = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT id, month, sponsor, status, partner_id FROM challenges ORDER BY month DESC LIMIT 12")
        challenges = [dict(r) for r in cur.fetchall()]
        return {"enabled": feature_on(SWITCH), "partners": partners, "rounds": rounds, "challenges": challenges}


@router.post("/api/admin/partner-pages", status_code=201)
def admin_add_partner_page(body: PartnerPageIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO partners (kind, name, legal_name, tax_code, phone, contract_on, status, token, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)""",
            (body.kind, body.name.strip(), body.legal_name.strip(), body.tax_code.strip(), body.phone.strip(), body.contract_on, secrets.token_urlsafe(12), _now_text(), _now_text()),
        )
        pid = int(cur.lastrowid)
        _attach(cur, pid, body.kind, body.link_id)
        record_monetization_event(cur, "partner_page", f"add_{body.kind}", None)
        return _admin_view(cur, _partner(cur, pid))


@router.put("/api/admin/partner-pages/{partner_id}")
def admin_edit_partner_page(partner_id: int, body: PartnerPageIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        p = _partner(cur, partner_id)
        cur.execute(
            "UPDATE partners SET name = ?, legal_name = ?, tax_code = ?, phone = ?, contract_on = ?, updated_at = ? WHERE id = ?",
            (body.name.strip(), body.legal_name.strip(), body.tax_code.strip(), body.phone.strip(), body.contract_on, _now_text(), partner_id),
        )
        _attach(cur, partner_id, p["kind"], body.link_id)
        return _admin_view(cur, _partner(cur, partner_id))


@router.post("/api/admin/partner-pages/{partner_id}/{action}")
def admin_partner_page_action(partner_id: int, action: Literal["owner_ok", "owner_no", "pause", "approve"], _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        p = _partner(cur, partner_id)
        if action == "owner_ok":
            if not p["pending_account_id"]:
                raise HTTPException(status_code=409, detail="Không có ai đang xin làm chủ trang này.")
            cur.execute("UPDATE partners SET account_id = pending_account_id, pending_account_id = NULL, updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        elif action == "owner_no":
            cur.execute("UPDATE partners SET pending_account_id = NULL, updated_at = ? WHERE id = ?", (_now_text(), partner_id))
        else:
            cur.execute("UPDATE partners SET status = ?, updated_at = ? WHERE id = ?", ("paused" if action == "pause" else "active", _now_text(), partner_id))
        record_monetization_event(cur, "partner_page", action, None)
        return _admin_view(cur, _partner(cur, partner_id))


@router.post("/api/admin/partners/{partner_id}/rotate")
def admin_rotate_partner(partner_id: int, _: str = Depends(require_admin_write)):
    """AD1 "Đổi link một đối tác": a new private link for any partner; the old one stops at once."""
    with db_cursor() as cur:
        p = _partner(cur, partner_id, kinds=("court", "shop", *KINDS))
        token = secrets.token_urlsafe(12)
        cur.execute("UPDATE partners SET token = ?, updated_at = ? WHERE id = ?", (token, _now_text(), partner_id))
        record_monetization_event(cur, "partner_page", "rotate", None)
        param = {"court": "san", "shop": "shop"}.get(p["kind"], "doitac")
        return {"id": int(p["id"]), "kind": p["kind"], "name": p["name"], "token": token, "param": param}


def _stale(text: str, now: datetime) -> bool:
    t = _parse(text)
    return t is None or now - t > timedelta(hours=STALE_HOURS)


@router.get("/api/admin/partners/overview")
def admin_partners_overview(_: str = Depends(require_admin)):
    """AD1: connections fix themselves or hide; the site owner hears only what stays broken a day."""
    now = now_vn()
    month = today_vn().strftime("%Y-%m")
    review: List[Dict[str, Any]] = []
    with db_cursor() as cur:
        cur.execute("SELECT * FROM partners ORDER BY id")
        partners = [dict(p) for p in cur.fetchall()]
        for p in partners:
            if p["pending_account_id"]:
                review.append({"id": p["id"], "kind": p["kind"], "name": p["name"], "text": "Có người xin làm chủ trang — gọi hỏi đúng người chưa", "tag": "Chờ xác nhận"})
        # courts: a deposit someone says they sent that the court has not confirmed
        cur.execute("SELECT partner_id, COUNT(*) AS n FROM court_holds WHERE status = 'paid_claimed' AND (reported_at != '' OR claimed_at < ?) GROUP BY partner_id", ((now - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),))
        for r in cur.fetchall():
            p = next((x for x in partners if x["id"] == r["partner_id"]), None)
            if p:
                review.append({"id": p["id"], "kind": "court", "name": p["name"], "text": f"{r['n']} lượt báo đã chuyển cọc chưa được xác nhận", "tag": "Chưa xác nhận"})
        # shops: KiotViet broken for a day
        cur.execute("SELECT l.*, p.name FROM shop_links l JOIN partners p ON p.id = l.partner_id WHERE p.status = 'active'")
        links = [dict(r) for r in cur.fetchall()]
        for l in links:
            ok_at = _parse(l["last_ok_at"])
            broken = l["status"] != "ok" or ok_at is None or now - ok_at > timedelta(minutes=30)
            if broken and _stale(l["last_ok_at"], now):
                review.append({"id": l["partner_id"], "kind": "shop", "name": l["name"], "text": l["last_error"] or "Chưa đọc được tồn kho từ KiotViet", "tag": "Mất kết nối"})
        # distributors: a closed round whose delivery days passed with boxes not delivered
        cur.execute(
            """SELECT r.id, r.deliver_to, p.id AS pid, p.name, COUNT(o.id) AS n FROM group_buy_rounds r JOIN partners p ON p.id = r.partner_id
               JOIN group_buy_orders o ON o.round_id = r.id AND o.status = 'confirmed'
               WHERE r.status = 'closed' AND r.deliver_to != '' AND r.deliver_to < ? GROUP BY r.id""",
            (today_vn().isoformat(),),
        )
        for r in cur.fetchall():
            review.append({"id": r["pid"], "kind": "distributor", "name": r["name"], "text": f"{r['n']} nhóm chưa được giao — quá ngày giao {_dm(r['deliver_to'])}", "tag": "Chưa giao"})
        # sponsors: an open challenge out of codes while people wait
        cur.execute("SELECT c.*, p.id AS pid, p.name AS pname FROM challenges c JOIN partners p ON p.id = c.partner_id WHERE c.status = 'open'")
        for ch in cur.fetchall():
            cur.execute("SELECT COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ? AND entry_id IS NULL", (int(ch["id"]),))
            left = int(cur.fetchone()["n"] or 0)
            cur.execute("SELECT COUNT(*) AS n FROM challenge_entries WHERE challenge_id = ? AND status = 'no_codes'", (int(ch["id"]),))
            waiting = int(cur.fetchone()["n"] or 0)
            if not left and waiting:
                review.append({"id": ch["pid"], "kind": "sponsor", "name": ch["pname"], "text": f"Hết mã quà, {waiting} người đạt đang chờ", "tag": "Hết mã"})

        courts = [p for p in partners if p["kind"] == "court" and p["status"] == "active"]
        cur.execute("SELECT COUNT(*) AS n FROM court_holds WHERE substr(day, 1, 7) = ? AND status IN ('held', 'done')", (month,))
        court_holds = int(cur.fetchone()["n"] or 0)
        shops = [p for p in partners if p["kind"] == "shop" and p["status"] == "active"]
        cur.execute("SELECT COUNT(*) AS n FROM shop_holds WHERE substr(day, 1, 7) = ? AND status IN ('held', 'picked', 'done')", (month,))
        shop_holds = int(cur.fetchone()["n"] or 0)
        kv = sum(1 for l in links if l["status"] == "ok")
        dists = [p for p in partners if p["kind"] == "distributor" and p["status"] == "active"]
        dist_sub = ""
        for p in dists:
            rnd = _round_of(cur, p["id"])
            if rnd:
                tubes = sum(i["tubes"] for i in _round_items(cur, rnd))
                dist_sub = f"{p['name']} · đợt chốt {_dm(rnd['close_at'])} · {tubes} ống"
                break
        spons = [p for p in partners if p["kind"] == "sponsor" and p["status"] == "active"]
        spon_sub = ""
        for p in spons:
            ch = _challenge_of(cur, p["id"])
            if ch:
                v = _challenge_view(cur, ch)
                spon_sub = f"{p['name']} · Thử thách tháng {v['month_no']}" + (f" · còn {v['days_left']} ngày" if v["status"] == "open" else "")
                break
        running = [
            {"kind": "court", "page": "courts", "title": f"Sân · {len(courts)}", "sub": f"Đăng giờ trống trên trang sân · {court_holds} lượt giữ tháng này"},
            {"kind": "shop", "page": "shops", "title": f"Shop · {len(shops)}", "sub": f"KiotViet {kv} · tồn kho đọc 5 phút một lần · {shop_holds} lượt giữ"},
            {"kind": "distributor", "page": "pages", "title": f"Nhà phân phối · {len(dists)}", "sub": dist_sub or "Chưa gắn đợt mua chung nào"},
            {"kind": "sponsor", "page": "pages", "title": f"Nhà tài trợ · {len(spons)}", "sub": spon_sub or "Chưa gắn thử thách nào"},
        ]
        rotatable = [{"id": p["id"], "kind": p["kind"], "name": p["name"]} for p in partners if p["kind"] in ("court", "shop", *KINDS)]
        return {
            "enabled": {k: feature_on(k) for k in ("court_partners", "shop_partners", "partner_pages", "group_buy", "challenge")},
            "review": review,
            "running": running,
            "running_count": len(courts) + len(shops) + len(dists) + len(spons),
            "partners": rotatable,
        }


# ---------- the partner's page ----------

def _by_token(cur, token: str):
    cur.execute("SELECT * FROM partners WHERE token = ? AND kind IN ('distributor', 'sponsor')", (str(token or "")[:40],))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link trang đối tác không còn dùng được — hỏi SmashPay link mới.")
    return row


def _owner(cur, request: Request, token: str, write: bool = False):
    _gate()
    if not _page_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    p = _by_token(cur, token)
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id or int(p["account_id"] or 0) != int(account_id):
        raise HTTPException(status_code=403, detail="Trang này chỉ mở bằng tài khoản của đối tác đã được SmashPay xác nhận.")
    if p["status"] != "active":
        raise HTTPException(status_code=403, detail="Trang này đang tạm dừng — nhắn SmashPay.")
    return p


def _page(cur, p) -> Dict[str, Any]:
    out: Dict[str, Any] = {"owner": True, "kind": p["kind"], "name": p["name"]}
    if p["kind"] == "distributor":
        rnd = _round_of(cur, p["id"])
        if rnd:
            out["round"] = {
                "id": int(rnd["id"]),
                "close_at": rnd["close_at"],
                "deliver_from": rnd["deliver_from"],
                "deliver_to": rnd["deliver_to"],
                "status": rnd["status"],
                "items": _round_items(cur, rnd),
            }
            out["deliveries"] = _deliveries(cur, rnd)
        else:
            out["round"], out["deliveries"] = None, []
        out["keep_days"] = gb.PHONE_KEEP_DAYS
    else:
        ch = _challenge_of(cur, p["id"])
        out["challenge"] = _challenge_view(cur, ch) if ch else None
    return out


@router.get("/api/partner/{token}")
def partner_page(token: str, request: Request):
    _gate()
    if not _page_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        p = _by_token(cur, token)
        account_id = login_account_id(request)
        if not account_id or int(p["account_id"] or 0) != int(account_id):
            return {
                "owner": False,
                "kind": p["kind"],
                "name": p["name"],
                "logged_in": bool(account_id),
                "asked": bool(account_id and int(p["pending_account_id"] or 0) == int(account_id)),
                "taken": bool(p["account_id"]),
            }
        if p["status"] != "active":
            raise HTTPException(status_code=403, detail="Trang này đang tạm dừng — nhắn SmashPay.")
        return _page(cur, p)


@router.post("/api/partner/{token}/claim")
def partner_claim(token: str, request: Request):
    _gate()
    if request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập trước nhé.")
    with db_cursor() as cur:
        p = _by_token(cur, token)
        if p["account_id"]:
            raise HTTPException(status_code=409, detail="Trang này đã có chủ. Đúng là trang của bạn thì nhắn SmashPay.")
        cur.execute("UPDATE partners SET pending_account_id = ?, updated_at = ? WHERE id = ?", (int(account_id), _now_text(), p["id"]))
        record_monetization_event(cur, "partner_page", "claim", None)
        return {"owner": False, "kind": p["kind"], "name": p["name"], "logged_in": True, "asked": True, "taken": False}


@router.post("/api/partner/{token}/orders/{order_id}/delivered")
def partner_delivered(token: str, order_id: int, request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        if p["kind"] != "distributor":
            raise HTTPException(status_code=404, detail="Không thấy đơn này.")
        cur.execute(
            "SELECT o.* FROM group_buy_orders o JOIN group_buy_rounds r ON r.id = o.round_id WHERE o.id = ? AND r.partner_id = ?",
            (order_id, int(p["id"])),
        )
        order = cur.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không thấy đơn này.")
        if order["status"] != "confirmed":
            raise HTTPException(status_code=409, detail="Đơn này đã giao hoặc chưa đủ thùng.")
        cur.execute("UPDATE group_buy_orders SET status = 'delivered', delivered_at = ?, updated_at = ? WHERE id = ?", (_now_text(), _now_text(), order_id))
        record_monetization_event(cur, "partner_page", "delivered", None)
        return _page(cur, p)


def _cell(value: Any) -> str:
    text = str(value if value is not None else "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _csv(rows: List[List[Any]], name: str) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    for r in rows:
        writer.writerow([_cell(v) for v in r])
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )


@router.get("/api/partner/{token}/deliveries.csv")
def partner_deliveries_csv(token: str, request: Request):
    with db_cursor() as cur:
        p = _owner(cur, request, token)
        if p["kind"] != "distributor":
            raise HTTPException(status_code=404, detail="Không có danh sách giao.")
        rnd = _round_of(cur, p["id"])
        rows = [["Người nhận", "Số điện thoại", "Sân", "Ngày giao", "Loại cầu", "Số ống", "Đã giao"]]
        for d in _deliveries(cur, rnd) if rnd else []:
            rows.append([d["recipient"], d["phone"], d["venue"], d["deliver_on"], d["brand"], d["tubes"], "x" if d["status"] == "done" else ""])
        record_monetization_event(cur, "partner_page", "csv_deliveries", None)
    return _csv(rows, "giao-cau.csv")


class CodesIn(BaseModel):
    codes: str = Field("", max_length=200_000)


@router.post("/api/partner/{token}/codes")
def partner_add_codes(token: str, body: CodesIn, request: Request):
    codes = chl.clean_codes(body.codes)
    if not codes:
        raise HTTPException(status_code=400, detail="Không đọc được mã nào (mỗi dòng một mã, 4–40 chữ / số).")
    with db_cursor() as cur:
        p = _owner(cur, request, token, write=True)
        ch = _challenge_of(cur, p["id"]) if p["kind"] == "sponsor" else None
        if not ch:
            raise HTTPException(status_code=404, detail="Chưa có thử thách nào gắn với trang này.")
        cur.execute("SELECT COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ?", (int(ch["id"]),))
        before = int(cur.fetchone()["n"] or 0)
        cur.executemany("INSERT OR IGNORE INTO challenge_codes (challenge_id, code) VALUES (?, ?)", [(int(ch["id"]), c) for c in codes])
        cur.execute("SELECT COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ?", (int(ch["id"]),))
        added = int(cur.fetchone()["n"] or 0) - before
        # people who reached the goal while the codes had run out get theirs now
        from api.routes_challenge import _give

        cur.execute("SELECT id FROM challenge_entries WHERE challenge_id = ? AND status = 'no_codes' ORDER BY reached_at", (int(ch["id"]),))
        for e in cur.fetchall():
            if not _give(cur, ch, int(e["id"])):
                break
        record_monetization_event(cur, "partner_page", "codes", None)
        return {**_page(cur, p), "added": added}


@router.get("/api/partner/{token}/report.csv")
def partner_report_csv(token: str, request: Request):
    """TT1 "Tải báo cáo tháng": counts per day only — never a name, a phone or a group."""
    with db_cursor() as cur:
        p = _owner(cur, request, token)
        ch = _challenge_of(cur, p["id"]) if p["kind"] == "sponsor" else None
        if not ch:
            raise HTTPException(status_code=404, detail="Chưa có thử thách nào gắn với trang này.")
        cid = int(ch["id"])
        days: Dict[str, Dict[str, int]] = {}
        cur.execute("SELECT substr(joined_at, 1, 10) AS d, COUNT(*) AS n FROM challenge_entries WHERE challenge_id = ? GROUP BY d", (cid,))
        for r in cur.fetchall():
            days.setdefault(r["d"], {})["joined"] = int(r["n"])
        cur.execute("SELECT substr(given_at, 1, 10) AS d, COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ? AND given_at IS NOT NULL GROUP BY d", (cid,))
        for r in cur.fetchall():
            days.setdefault(r["d"], {})["given"] = int(r["n"])
        cur.execute("SELECT substr(reported_at, 1, 10) AS d, COUNT(*) AS n FROM challenge_codes WHERE challenge_id = ? AND reported_at != '' GROUP BY d", (cid,))
        for r in cur.fetchall():
            days.setdefault(r["d"], {})["reported"] = int(r["n"])
        rows = [["Ngày", "Người tham gia mới", "Mã đã phát", "Báo mã lỗi"]]
        for d in sorted(k for k in days if k):
            v = days[d]
            rows.append([d, v.get("joined", 0), v.get("given", 0), v.get("reported", 0)])
        record_monetization_event(cur, "partner_page", "csv_report", None)
    return _csv(rows, f"thu-thach-{ch['month']}.csv")


# ---------- players ----------

@router.post("/api/challenge/{challenge_id}/code-report")
def report_code(challenge_id: int, request: Request):
    """"Mã không dùng được": the sponsor sees how many, never who."""
    if request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập trước nhé.")
    if not _report_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        cur.execute(
            """SELECT k.id, k.reported_at FROM challenge_codes k JOIN challenge_entries e ON e.id = k.entry_id
               WHERE k.challenge_id = ? AND e.account_id = ?""",
            (challenge_id, int(account_id)),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Bạn chưa có mã của thử thách này.")
        if not row["reported_at"]:
            cur.execute("UPDATE challenge_codes SET reported_at = ? WHERE id = ?", (_now_text(), int(row["id"])))
            record_monetization_event(cur, "challenge", "code_report", None)
        return {"reported": True}
