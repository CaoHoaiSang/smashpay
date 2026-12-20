"""Môn chơi của nhóm + Kho bóng pickleball (đợt 3, mẫu PB1, PB2, PB5; công tắc `multi_sport`).

Off: GET answers badminton only and `enabled: false`, every write is 403. Data already saved
(matches, balls) stays.
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api import cost_lock
from api.deps import require_access, require_owner
from api.ledger import _guard_fresh, _load_session_full, _session_participant_ids
from api.money_log import actor_of, guard_session
from database import db_cursor
from monetization import feature_on, record_monetization_event, today_vn
from shuttle_stock import allocate
import sports

router = APIRouter()
SWITCH = "multi_sport"
MAX_OPEN_BATCHES = 20


def _gate() -> None:
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Chưa mở chọn môn chơi.")


def group_sports(cur, group_id: int) -> List[str]:
    if not feature_on(SWITCH):
        return [sports.BADMINTON]
    cur.execute("SELECT sports FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    return sports.clean_sports(row["sports"] if row else "")


def _view(cur, group_id: int, access: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "enabled": feature_on(SWITCH),
        "sports": group_sports(cur, group_id),
        "labels": sports.LABELS,
        "can_edit": access.get("role") == "owner",
    }


class SportsIn(BaseModel):
    sports: List[str] = Field(..., min_length=1, max_length=4)


@router.get("/api/group/sports")
def get_sports(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _view(cur, access["group_id"], access)


@router.put("/api/group/sports")
def put_sports(payload: SportsIn, access: Dict[str, Any] = Depends(require_owner)):
    """PB2: Trưởng / Phó nhóm turn a sport on or off. At least one stays on; turning pickleball
    off hides its screens, its matches and balls are kept."""
    _gate()
    unknown = [s for s in payload.sports if str(s).strip().lower() not in sports.SPORTS]
    if unknown:
        raise HTTPException(status_code=400, detail="Không có môn này.")
    with db_cursor() as cur:
        clean = sports.clean_sports(payload.sports)
        cur.execute("UPDATE groups SET sports = ? WHERE id = ?", (sports.stored(clean), access["group_id"]))
        record_monetization_event(cur, "sports", ",".join(clean), group_id=access["group_id"])
        return _view(cur, access["group_id"], access)


def set_first_sport(cur, group_id: int, sport: str) -> None:
    """PB1: a new group made with "Pickleball" picked plays pickleball (the switch must be on)."""
    if feature_on(SWITCH) and sports.clean_sport(sport) == sports.PICKLEBALL:
        cur.execute("UPDATE groups SET sports = ? WHERE id = ?", (sports.PICKLEBALL, group_id))


# ---------- Kho bóng (PB5) ----------

def _ensure_pickleball(cur, group_id: int) -> None:
    _gate()
    if sports.PICKLEBALL not in group_sports(cur, group_id):
        raise HTTPException(status_code=403, detail="Nhóm chưa bật pickleball (Nhóm → Cài đặt → Nhóm dùng những gì).")


def _batches(cur, group_id: int, exclude_session: Optional[int] = None) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT b.*, m.name AS payer_name,
               COALESCE((SELECT SUM(u.count) FROM ball_usage u WHERE u.batch_id = b.id AND (? IS NULL OR u.session_id != ?)), 0) AS used
        FROM ball_batches b LEFT JOIN members m ON m.id = b.payer_id
        WHERE b.group_id = ? AND b.closed_at IS NULL
        ORDER BY b.bought_on ASC, b.id ASC
        """,
        (exclude_session, exclude_session, group_id),
    )
    out = []
    for r in cur.fetchall():
        total = int(r["boxes"]) * int(r["per_box"])
        used = int(r["used"] or 0)
        out.append(
            {
                "id": int(r["id"]),
                "brand": r["brand"],
                "boxes": int(r["boxes"]),
                "per_box": int(r["per_box"]),
                "price_per_box": int(r["price_per_box"]),
                "unit_price": round(int(r["price_per_box"]) / max(1, int(r["per_box"]))),
                "bought_on": r["bought_on"],
                "payer_id": r["payer_id"],
                "payer_name": r["payer_name"] or "",
                "total": total,
                "used": used,
                "remaining": max(0, total - used),
                # shuttle_stock.allocate speaks in tubes: a box is a tube here.
                "price_per_tube": int(r["price_per_box"]),
                "per_tube": int(r["per_box"]),
                "used_before": used,
            }
        )
    return out


def _session_lines(cur, session_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT u.batch_id, u.count, u.amount, b.brand, m.name AS payer_name
        FROM ball_usage u JOIN ball_batches b ON b.id = u.batch_id LEFT JOIN members m ON m.id = b.payer_id
        WHERE u.session_id = ? ORDER BY u.id
        """,
        (session_id,),
    )
    return [dict(r) for r in cur.fetchall()]


@router.get("/api/balls")
def get_balls(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        if not feature_on(SWITCH) or sports.PICKLEBALL not in group_sports(cur, access["group_id"]):
            return {"enabled": False, "batches": [], "available": 0}
        batches = _batches(cur, access["group_id"])
        return {"enabled": True, "batches": batches, "available": sum(b["remaining"] for b in batches)}


class BallBatchIn(BaseModel):
    brand: str = Field(default="", max_length=60)
    boxes: int = Field(..., ge=1, le=50)
    per_box: int = Field(default=3, ge=1, le=100)
    price_per_box: int = Field(..., ge=0, le=5_000_000)
    payer_id: Optional[int] = None
    bought_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


@router.post("/api/balls/batches", status_code=201)
def add_ball_batch(payload: BallBatchIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        _ensure_pickleball(cur, group_id)
        cur.execute("SELECT COUNT(*) AS n FROM ball_batches WHERE group_id = ? AND closed_at IS NULL", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_OPEN_BATCHES:
            raise HTTPException(status_code=409, detail="Kho bóng đã có nhiều lần mua chưa hết. Bấm “Đã hết” ở lần cũ trước.")
        if payload.payer_id is not None:
            cur.execute("SELECT id FROM members WHERE id = ? AND group_id = ?", (payload.payer_id, group_id))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không thấy người trả tiền trong nhóm.")
        if payload.price_per_box and payload.payer_id is None:
            raise HTTPException(status_code=400, detail="Chọn người bỏ tiền mua bóng.")
        cur.execute(
            "INSERT INTO ball_batches (group_id, bought_on, brand, boxes, per_box, price_per_box, payer_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (group_id, payload.bought_on or today_vn().isoformat(), " ".join(payload.brand.split())[:60], payload.boxes, payload.per_box, payload.price_per_box, payload.payer_id),
        )
        record_monetization_event(cur, "ball_batch", str(payload.boxes), group_id=group_id)
        batches = _batches(cur, group_id)
        return {"enabled": True, "batches": batches, "available": sum(b["remaining"] for b in batches)}


@router.post("/api/balls/batches/{batch_id}/close")
def close_ball_batch(batch_id: int, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        _ensure_pickleball(cur, group_id)
        cur.execute("UPDATE ball_batches SET closed_at = datetime('now', 'localtime') WHERE id = ? AND group_id = ?", (batch_id, group_id))
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Không thấy lần mua bóng này.")
        batches = _batches(cur, group_id)
        return {"enabled": True, "batches": batches, "available": sum(b["remaining"] for b in batches)}


def _session_state(cur, session_id: int, group_id: int) -> Dict[str, Any]:
    lines = _session_lines(cur, session_id)
    batches = [b for b in _batches(cur, group_id, exclude_session=session_id) if b["remaining"] > 0]
    return {
        "batches": batches,
        "applied": {"count": sum(int(l["count"]) for l in lines), "amount": sum(int(l["amount"]) for l in lines), "lines": lines} if lines else None,
        "participants": len(_session_participant_ids(cur, session_id)),
    }


@router.get("/api/sessions/{session_id}/balls")
def get_session_balls(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        _ensure_pickleball(cur, group_id)
        cur.execute("SELECT id FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh.")
        return _session_state(cur, session_id, group_id)


class BallPickIn(BaseModel):
    batch_id: int
    count: int = Field(..., ge=0, le=100)


class SessionBallsIn(BaseModel):
    picks: List[BallPickIn] = Field(default_factory=list, max_length=20)
    base_updated_at: Optional[str] = None


@router.put("/api/sessions/{session_id}/balls")
def use_session_balls(session_id: int, payload: SessionBallsIn, access: Dict[str, Any] = Depends(require_access)):
    """PB5: balls that cracked or got lost tonight. Replaces what the session had; each buyer
    gets one "Bóng nứt, mất" expense split evenly, paid back through the transfers."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        _ensure_pickleball(cur, group_id)
        cur.execute("SELECT id, updated_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, group_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        participants = sorted(_session_participant_ids(cur, session_id))
        total = sum(p.count for p in payload.picks)
        if total and not participants:
            raise HTTPException(status_code=400, detail="Buổi chưa có người tham gia để chia tiền bóng.")
        cur.execute("SELECT DISTINCT expense_id FROM ball_usage WHERE session_id = ?", (session_id,))
        for r in cur.fetchall():
            cur.execute("DELETE FROM expenses WHERE id = ? AND session_id = ?", (int(r["expense_id"]), session_id))
        cur.execute("DELETE FROM ball_usage WHERE session_id = ?", (session_id,))
        if total:
            batches = {b["id"]: b for b in _batches(cur, group_id, exclude_session=session_id) if b["remaining"] > 0}
            lines = []
            for pick in payload.picks:
                if not pick.count:
                    continue
                batch = batches.get(pick.batch_id)
                if not batch:
                    raise HTTPException(status_code=400, detail="Lần mua bóng này đã hết hoặc không còn.")
                try:
                    lines += allocate([batch], pick.count)
                except ValueError as exc:
                    raise HTTPException(status_code=400, detail=str(exc)) from exc
                batch["remaining"] -= pick.count
                batch["used_before"] += pick.count
            if any(l["payer_id"] is None and l["amount"] for l in lines):
                raise HTTPException(status_code=400, detail="Một lần mua bóng không còn người trả tiền. Bấm “Đã hết” ở lần đó rồi thử lại.")
            per_payer: Dict[Any, List[Dict[str, Any]]] = {}
            for line in lines:
                per_payer.setdefault(line["payer_id"], []).append(line)
            for payer, mine in per_payer.items():
                count = sum(l["count"] for l in mine)
                brands = {batches[l["batch_id"]]["brand"] for l in mine if batches[l["batch_id"]]["brand"]}
                title = f"Bóng nứt, mất · {count} quả" + (f" ({brands.pop()})" if len(brands) == 1 else "")
                cur.execute(
                    "INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee) VALUES (?, 'other', ?, 'equal_split', ?, ?, NULL, 0)",
                    (session_id, title, payer if payer is not None else participants[0], sum(l["amount"] for l in mine)),
                )
                expense_id = int(cur.lastrowid)
                for mid in participants:
                    cur.execute("INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)", (expense_id, mid))
                for l in mine:
                    cur.execute(
                        "INSERT INTO ball_usage (group_id, session_id, batch_id, count, amount, expense_id) VALUES (?, ?, ?, ?, ?, ?)",
                        (group_id, session_id, l["batch_id"], l["count"], l["amount"], expense_id),
                    )
            record_monetization_event(cur, "ball_use", str(total), group_id=group_id)
        cur.execute("UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?", (session_id,))
        return {"session": _load_session_full(cur, session_id, group_id, actor=actor_of(access)), "balls": _session_state(cur, session_id, group_id)}
