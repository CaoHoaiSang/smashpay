"""Thẻ 10 buổi / gói tháng cho khách quen (Đợt 5.4). Host only, except what a session shows.

The holder pays the host (the receiver) once; every evening both attend, the holder's
court + shuttle share moves onto the receiver (calculator._apply_passes). Which evenings
a pass covered is worked out each time (session_passes.allocate), so nothing to keep in
sync when an evening is edited, back-dated or deleted.
"""

from datetime import date, timedelta
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import require_owner
from api.ledger import _assert_members_in_group, _load_session_full, pass_allocation
from api.money_log import actor_of, guard_session
from database import db_cursor
from monetization import record_monetization_event, today_vn
from session_passes import month_end, pass_status

router = APIRouter()

MAX_OPEN_PASSES = 200


class PassIn(BaseModel):
    member_id: int
    to_member_id: int
    kind: Literal["count", "month"] = "count"
    uses: int = Field(default=10, ge=1, le=60)
    price: int = Field(default=0, ge=0, le=50_000_000)
    starts_on: Optional[str] = Field(default=None, max_length=10)
    paid: bool = False
    note: str = Field(default="", max_length=120)


class PassPatch(BaseModel):
    paid: Optional[bool] = None
    closed: Optional[bool] = None


def _day(raw: Optional[str]) -> date:
    if not raw:
        return today_vn()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày bắt đầu không đúng (YYYY-MM-DD).")


def _touch(cur, session_id: int) -> None:
    cur.execute(
        "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
        (session_id,),
    )


def _pass_view(cur, group_id: int) -> Dict[str, Any]:
    passes, covered, attendance, names = pass_allocation(cur, group_id)
    if passes:
        ids = sorted({p["member_id"] for p in passes} | {p["to_member_id"] for p in passes})
        cur.execute(f"SELECT id, name FROM members WHERE id IN ({','.join('?' * len(ids))})", ids)
        names = {**{r["id"]: r["name"] for r in cur.fetchall()}, **names}
    today = today_vn()
    rows = []
    for p in passes:
        sids = covered.get(p["id"], [])
        status = pass_status(p, len(sids), today)
        rows.append(
            {
                "id": p["id"],
                "member_id": p["member_id"],
                "member_name": names.get(p["member_id"], ""),
                "to_member_id": p["to_member_id"],
                "to_name": names.get(p["to_member_id"], ""),
                "kind": p["kind"],
                "price": p["price"],
                "starts_on": p["starts_on"],
                "ends_on": p["ends_on"],
                "closed_on": p["closed_on"],
                "paid": bool(p["paid_at"]),
                "note": p["note"],
                "evenings": [{"session_id": sid, "day": attendance[sid]["day"]} for sid in sids],
                **status,
            }
        )
    rows.sort(key=lambda r: (not r["active"], r["member_name"].lower(), -r["id"]))
    return {"passes": rows, "today": today.isoformat()}


@router.get("/api/passes")
def list_passes(access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        return _pass_view(cur, access["group_id"])


@router.post("/api/passes")
def create_pass(payload: PassIn, access: Dict[str, Any] = Depends(require_owner)):
    if payload.member_id == payload.to_member_id:
        raise HTTPException(status_code=400, detail="Người mua thẻ và người nhận tiền phải khác nhau.")
    start = _day(payload.starts_on)
    today = today_vn()
    if start < today - timedelta(days=60) or start > today + timedelta(days=60):
        raise HTTPException(status_code=400, detail="Ngày bắt đầu chỉ trong khoảng 60 ngày trước hoặc sau hôm nay.")
    with db_cursor() as cur:
        _assert_members_in_group(cur, [payload.member_id, payload.to_member_id], access["group_id"])
        cur.execute(
            "SELECT COUNT(*) AS n FROM session_passes WHERE group_id = ? AND closed_on IS NULL",
            (access["group_id"],),
        )
        if int(cur.fetchone()["n"]) >= MAX_OPEN_PASSES:
            raise HTTPException(status_code=409, detail="Nhóm đã có quá nhiều thẻ đang mở. Đóng bớt thẻ cũ trước.")
        ends = month_end(start).isoformat() if payload.kind == "month" else None
        cur.execute(
            """
            INSERT INTO session_passes (group_id, member_id, to_member_id, kind, uses, price, starts_on, ends_on, paid_at, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CASE WHEN ? THEN datetime('now', 'localtime') END, ?)
            """,
            (
                access["group_id"],
                payload.member_id,
                payload.to_member_id,
                payload.kind,
                payload.uses if payload.kind == "count" else 0,
                payload.price,
                start.isoformat(),
                ends,
                1 if payload.paid else 0,
                payload.note.strip(),
            ),
        )
        new_id = cur.lastrowid
        record_monetization_event(cur, "session_pass", f"create_{payload.kind}", group_id=access["group_id"])
        view = _pass_view(cur, access["group_id"])
    return {**view, "created_id": new_id}


@router.patch("/api/passes/{pass_id}")
def update_pass(pass_id: int, payload: PassPatch, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute("SELECT id FROM session_passes WHERE id = ? AND group_id = ?", (pass_id, access["group_id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không thấy thẻ này.")
        if payload.paid is not None:
            cur.execute(
                "UPDATE session_passes SET paid_at = CASE WHEN ? THEN COALESCE(paid_at, datetime('now', 'localtime')) END WHERE id = ?",
                (1 if payload.paid else 0, pass_id),
            )
        if payload.closed is not None:
            cur.execute(
                "UPDATE session_passes SET closed_on = ? WHERE id = ?",
                (today_vn().isoformat() if payload.closed else None, pass_id),
            )
            if payload.closed:
                record_monetization_event(cur, "session_pass", "close", group_id=access["group_id"])
        return _pass_view(cur, access["group_id"])


@router.delete("/api/passes/{pass_id}")
def delete_pass(pass_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        view = _pass_view(cur, access["group_id"])
        row = next((p for p in view["passes"] if p["id"] == pass_id), None)
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy thẻ này.")
        if row["evenings"]:
            raise HTTPException(
                status_code=409,
                detail=f"Thẻ đã dùng {len(row['evenings'])} buổi. Bấm “Đóng thẻ” thay vì xóa, để tiền các buổi cũ không đổi.",
            )
        cur.execute("DELETE FROM session_passes WHERE id = ?", (pass_id,))
        return _pass_view(cur, access["group_id"])


@router.post("/api/sessions/{session_id}/passes/{pass_id}/skip")
def skip_pass(session_id: int, pass_id: int, access: Dict[str, Any] = Depends(require_owner)):
    """“Không trừ thẻ buổi này”: the holder pays this evening like everyone else."""
    with db_cursor() as cur:
        _load_session_full(cur, session_id, access["group_id"])  # 404 for another group's session
        guard_session(cur, session_id)
        cur.execute("SELECT id FROM session_passes WHERE id = ? AND group_id = ?", (pass_id, access["group_id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không thấy thẻ này.")
        cur.execute("INSERT OR IGNORE INTO session_pass_skips (pass_id, session_id) VALUES (?, ?)", (pass_id, session_id))
        _touch(cur, session_id)
        record_monetization_event(cur, "session_pass", "skip", group_id=access["group_id"])
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.delete("/api/sessions/{session_id}/passes/{pass_id}/skip")
def unskip_pass(session_id: int, pass_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        _load_session_full(cur, session_id, access["group_id"])
        guard_session(cur, session_id)
        cur.execute(
            "DELETE FROM session_pass_skips WHERE pass_id = ? AND session_id = ? AND pass_id IN (SELECT id FROM session_passes WHERE group_id = ?)",
            (pass_id, session_id, access["group_id"]),
        )
        _touch(cur, session_id)
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))
