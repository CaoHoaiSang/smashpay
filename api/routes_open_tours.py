"""Giải mở có lệ phí: open tournaments any player can register for at /?giai=<token>.

The organising group creates the tournament with its events (Đôi nam, Đơn nữ...), the fee
of each and who receives it (a member with a bank account: the money goes straight there,
the app never holds it). Players register from the public link; the organiser ticks who
paid (or SePay does, through a payment code "lp"), seeds the strong pairs and draws each
event into a knockout bracket, then enters the scores. The public page shows the lists,
then the brackets and the winners.

A tournament takes pro.tour_free_entries registrations for free; past that the organiser
asks to unlock it (a pro_requests row with plan_id "tour:<id>"), pays the site owner by
VietQR and the owner unlocks it from /#admin-stats.
"""

import json
import re
import secrets
import string
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from api.deps import _client_ip, _open_tour_entry_limiter, _pro_request_limiter, require_access, require_admin_write
from api.paycodes import entry_fee_codes
from api.routes_tournaments import _match_view
from api.schemas import (
    OpenTourDrawIn,
    OpenTourEntryEdit,
    OpenTourEntryIn,
    OpenTourIn,
    OpenTourUnlockIn,
    OpenTourUpdate,
    SignupCancelIn,
    SignupPaidIn,
    TournamentScoreIn,
)
from database import db_cursor
from monetization import VN_TZ, ascii_note, load_monetization_config, pro_settings, record_monetization_event, today_vn
from open_tour import (
    MAX_ENTRIES,
    entry_key,
    entry_name,
    make_bracket,
    cap_state,
    split_entries,
)
from tournament import (
    KNOCKOUT,
    blocking_matches,
    is_scored,
    knockout_champion,
    knockout_placements,
    knockout_sources,
    sync_knockout,
)

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_RE = re.compile(r"^[A-Z0-9]{6,16}$")
MAX_ACTIVE = 5  # tournaments not finished yet, per group
LIST_LIMIT = 20
STATUSES = ("open", "closed", "finished")


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _clean(text: Any, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(10))
        cur.execute("SELECT 1 FROM open_tours WHERE token = ?", (token,))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được link giải. Thử lại.")


def _receiver(cur, group_id: int, member_id: Any) -> Optional[Dict[str, Any]]:
    if not member_id:
        return None
    cur.execute(
        "SELECT id, name, bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
        (member_id, group_id),
    )
    row = cur.fetchone()
    if not row or not str(row["account_no"] or "").strip():
        return None
    return {
        "member_id": int(row["id"]),
        "name": row["name"],
        "bank_id": row["bank_id"] or "",
        "account_no": row["account_no"],
        "account_name": row["account_name"] or "",
    }


def _events(cur, tour_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM open_tour_events WHERE tour_id = ? ORDER BY position, id", (tour_id,))
    return [dict(r) for r in cur.fetchall()]


def _entries(cur, tour_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM open_tour_entries WHERE tour_id = ? ORDER BY created_at, id", (tour_id,))
    return [dict(r) for r in cur.fetchall()]


def _cap(cur, tour) -> Dict[str, Any]:
    pro = pro_settings()
    cur.execute("SELECT COUNT(*) AS n FROM open_tour_entries WHERE tour_id = ?", (tour["id"],))
    count = int(cur.fetchone()["n"])
    state = cap_state(count, int(pro.get("tour_free_entries") or 0), int(pro.get("tour_price") or 0), bool(tour["unlocked"]))
    return {**state, "count": count, "price": int(pro.get("tour_price") or 0), "free_entries": int(pro.get("tour_free_entries") or 0)}


def _reg_open(tour) -> bool:
    today = today_vn().isoformat()
    if tour["status"] != "open" or today > tour["starts_on"]:
        return False
    return not tour["reg_deadline"] or today <= tour["reg_deadline"]


def _bracket(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(event.get("bracket") or "")
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("matches") else None


def _bracket_view(data: Dict[str, Any], names: Dict[int, str]) -> Dict[str, Any]:
    matches = data["matches"]
    rounds = max((int(m["round"]) for m in matches), default=1)
    sources = knockout_sources(matches)
    winner = knockout_champion(matches)
    return {
        "rounds": rounds,
        "teams": len(data.get("teams", [])),
        "matches": [_match_view(m, names, rounds, KNOCKOUT, sources) for m in matches],
        "placements": [{**p, "name": names.get(p["team_id"], "")} for p in knockout_placements(data.get("teams", []), matches)],
        "champion": {"team_id": winner, "name": names.get(winner, "")} if winner else None,
        "progress": {"done": sum(1 for m in matches if is_scored(m)), "total": len(matches)},
    }


def _view(cur, tour, private: bool) -> Dict[str, Any]:
    tour = dict(tour)
    group_id = int(tour["group_id"])
    receiver = _receiver(cur, group_id, tour["receiver_member_id"])
    events = _events(cur, tour["id"])
    entries = _entries(cur, tour["id"])
    names = {int(e["id"]): entry_name(e) for e in entries}
    finished = tour["status"] == "finished"
    unpaid_in: List[int] = []
    event_views = []
    for ev in events:
        mine = [e for e in entries if int(e["event_id"]) == int(ev["id"])]
        going, waiting = split_entries(mine, int(ev["max_entries"] or 0))
        if int(ev["fee"] or 0) and not finished:
            unpaid_in += [int(e["id"]) for e in going if not int(e["paid_amount"] or 0)]
        event_views.append((ev, going, waiting))
    codes = entry_fee_codes(cur, group_id, receiver["member_id"] if receiver else None, unpaid_in) if unpaid_in else {}

    def entry_view(e: Dict[str, Any], waiting: bool) -> Dict[str, Any]:
        view = {
            "id": int(e["id"]),
            "name": names[int(e["id"])],
            "player1": e["player1"],
            "player2": e["player2"],
            "club": e["club"],
            "fee": int(e["fee"] or 0),
            "paid": int(e["paid_amount"] or 0) > 0,
            "waiting": waiting,
        }
        if int(e["id"]) in codes:
            view["pay_code"] = codes[int(e["id"])]
        if private:
            view.update(
                contact=e["contact"],
                seed=int(e["seed"]) if e["seed"] else None,
                paid_amount=int(e["paid_amount"] or 0),
                paid_at=e["paid_at"],
                created_at=e["created_at"],
            )
        return view

    out_events = []
    for ev, going, waiting in event_views:
        data = _bracket(ev)
        out_events.append(
            {
                "id": int(ev["id"]),
                "name": ev["name"],
                "kind": ev["kind"],
                "fee": int(ev["fee"] or 0),
                "max_entries": int(ev["max_entries"] or 0),
                "entries": [entry_view(e, False) for e in going] + [entry_view(e, True) for e in waiting],
                "count": len(going),
                "waiting": len(waiting),
                "paid": sum(1 for e in going if int(e["paid_amount"] or 0) > 0),
                "drawn": bool(data),
                "bracket": _bracket_view(data, names) if data else None,
            }
        )
    cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
    group = cur.fetchone()
    cap = _cap(cur, tour)
    view = {
        "token": tour["token"],
        "title": tour["title"],
        "starts_on": tour["starts_on"],
        "start_time": tour["start_time"],
        "venue": tour["venue"],
        "reg_deadline": tour["reg_deadline"],
        "note": tour["note"],
        "points": int(tour["points"]),
        "third_place": bool(tour["third_place"]),
        "status": tour["status"],
        "reg_open": _reg_open(tour) and not cap["blocked"],
        "full": cap["blocked"],
        "group_name": group["name"] if group else "",
        "receiver": receiver,
        "events": out_events,
        "total_entries": len(entries),
    }
    if private:
        view.update(
            id=int(tour["id"]),
            receiver_member_id=tour["receiver_member_id"],
            unlocked=bool(tour["unlocked"]),
            cap=cap,
            unlock=_unlock_info(cur, tour) if cap["selling"] else None,
            created_at=tour["created_at"],
        )
    return view


def _unlock_info(cur, tour) -> Dict[str, Any]:
    cur.execute(
        """
        SELECT * FROM pro_requests WHERE plan_id = ? AND group_id = ? AND status IN ('new', 'contacted')
        ORDER BY id DESC LIMIT 1
        """,
        (f"tour:{int(tour['id'])}", tour["group_id"]),
    )
    row = cur.fetchone()
    pro = load_monetization_config().get("pro") or {}
    return {
        "request": {key: row[key] for key in ("id", "price", "transfer_note", "status", "created_at")} if row else None,
        "payment": pro.get("payment") or _tip_payment(),
        "note": _unlock_note(tour),
    }


def _tip_payment() -> Optional[Dict[str, Any]]:
    tip = load_monetization_config().get("tip") or {}
    if tip.get("bank_id") and tip.get("account_no"):
        return {key: tip.get(key, "") for key in ("bank_id", "account_no", "account_name")}
    return None


def _unlock_note(tour) -> str:
    return ascii_note(f"GIAI {tour['token']}", 50)


def _tour(cur, tour_id: int, group_id: int):
    cur.execute("SELECT * FROM open_tours WHERE id = ? AND group_id = ?", (tour_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy giải này.")
    return row


def _event(cur, tour, event_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM open_tour_events WHERE id = ? AND tour_id = ?", (event_id, tour["id"]))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung thi đấu này.")
    return dict(row)


def _entry(cur, tour, entry_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM open_tour_entries WHERE id = ? AND tour_id = ?", (entry_id, tour["id"]))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy đăng ký này.")
    return dict(row)


def _touch(cur, tour) -> None:
    cur.execute("UPDATE open_tours SET updated_at = datetime('now', 'localtime') WHERE id = ?", (tour["id"],))


def _check_events(payload: OpenTourIn) -> None:
    seen = set()
    for ev in payload.events:
        key = " ".join(ev.name.lower().split())
        if not key:
            raise HTTPException(status_code=400, detail="Đặt tên cho mỗi nội dung (VD Đôi nam).")
        if key in seen:
            raise HTTPException(status_code=400, detail=f"Nội dung “{ev.name.strip()}” bị trùng tên.")
        seen.add(key)


def _check_receiver(cur, group_id: int, payload: OpenTourIn) -> Optional[int]:
    if not any(ev.fee > 0 for ev in payload.events):
        return payload.receiver_member_id if _receiver(cur, group_id, payload.receiver_member_id) else None
    if not payload.receiver_member_id:
        raise HTTPException(status_code=400, detail="Chọn người nhận lệ phí (thành viên có số tài khoản).")
    if not _receiver(cur, group_id, payload.receiver_member_id):
        raise HTTPException(
            status_code=400,
            detail="Người nhận lệ phí phải là thành viên nhóm và đã có số tài khoản (thêm STK ở tab Thành viên).",
        )
    return int(payload.receiver_member_id)


def _add_entry(cur, tour, payload: OpenTourEntryIn, device_key: str, public: bool) -> Dict[str, Any]:
    event = _event(cur, tour, payload.event_id)
    if _bracket(event):
        raise HTTPException(status_code=409, detail=f"Nội dung {event['name']} đã bốc thăm, không nhận thêm đăng ký.")
    p1 = _clean(payload.player1, 40)
    p2 = _clean(payload.player2, 40) if event["kind"] == "doubles" else ""
    if not p1:
        raise HTTPException(status_code=400, detail="Nhập tên vận động viên.")
    if event["kind"] == "doubles" and not p2:
        raise HTTPException(status_code=400, detail=f"{event['name']} là đánh đôi — nhập tên cả 2 vận động viên.")
    key = entry_key(event["kind"], p1, p2)
    cur.execute("SELECT id FROM open_tour_entries WHERE event_id = ? AND entry_key = ?", (event["id"], key))
    existing = cur.fetchone()
    if existing:
        return {"entry_id": int(existing["id"]), "duplicate": True}
    cap = _cap(cur, tour)
    if cap["blocked"]:
        if public:
            raise HTTPException(
                status_code=409,
                detail=f"Giải đã nhận đủ {cap['limit']} đăng ký của bản miễn phí — nhắn ban tổ chức mở thêm chỗ nhé.",
            )
        raise HTTPException(
            status_code=402,
            detail=f"Đã đủ {cap['limit']} đăng ký miễn phí. Bấm “Mở khóa giải lớn” để nhận thêm.",
        )
    if cap["count"] >= MAX_ENTRIES:
        raise HTTPException(status_code=409, detail="Giải đã quá nhiều đăng ký.")
    cur.execute(
        """
        INSERT INTO open_tour_entries (tour_id, event_id, player1, player2, club, contact, entry_key, device_key, fee)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tour["id"],
            event["id"],
            p1,
            p2,
            _clean(payload.club, 40),
            _clean(payload.contact, 40),
            key,
            str(device_key or "")[:64],
            int(event["fee"] or 0),
        ),
    )
    entry_id = int(cur.lastrowid)  # before the event row below takes lastrowid
    record_monetization_event(cur, "open_tour_entry", "public" if public else "manual", group_id=int(tour["group_id"]))
    _touch(cur, tour)
    return {"entry_id": entry_id, "duplicate": False}


# ---------- Organiser (any device of the group) ----------


@router.get("/api/open-tours")
def list_open_tours(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT t.id, t.token, t.title, t.starts_on, t.start_time, t.venue, t.status, t.unlocked,
                   (SELECT COUNT(*) FROM open_tour_events v WHERE v.tour_id = t.id) AS events,
                   (SELECT COUNT(*) FROM open_tour_entries e WHERE e.tour_id = t.id) AS entries,
                   (SELECT COUNT(*) FROM open_tour_entries e WHERE e.tour_id = t.id AND e.paid_amount > 0) AS paid
            FROM open_tours t WHERE t.group_id = ?
            ORDER BY CASE WHEN t.status = 'finished' THEN 1 ELSE 0 END, t.starts_on DESC, t.id DESC
            LIMIT ?
            """,
            (access["group_id"], LIST_LIMIT),
        )
        return [
            {**dict(r), "events": int(r["events"]), "entries": int(r["entries"]), "paid": int(r["paid"]), "unlocked": bool(r["unlocked"])}
            for r in cur.fetchall()
        ]


@router.post("/api/open-tours", status_code=201)
def create_open_tour(payload: OpenTourIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    if payload.date < today_vn().isoformat():
        raise HTTPException(status_code=400, detail="Ngày thi đấu đã qua — chọn ngày từ hôm nay trở đi.")
    if payload.reg_deadline and payload.reg_deadline > payload.date:
        raise HTTPException(status_code=400, detail="Hạn đăng ký phải trước hoặc đúng ngày thi đấu.")
    _check_events(payload)
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM open_tours WHERE group_id = ? AND status != 'finished'", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_ACTIVE:
            raise HTTPException(status_code=409, detail=f"Nhóm đang có {MAX_ACTIVE} giải chưa kết thúc — kết thúc hoặc xóa bớt giải cũ.")
        receiver = _check_receiver(cur, group_id, payload)
        cur.execute(
            """
            INSERT INTO open_tours (group_id, token, title, starts_on, start_time, venue, reg_deadline, note,
                                    receiver_member_id, points, third_place)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                _new_token(cur),
                _clean(payload.title, 120),
                payload.date,
                payload.time,
                _clean(payload.venue, 120),
                payload.reg_deadline,
                str(payload.note or "").strip()[:500],
                receiver,
                payload.points,
                1 if payload.third_place else 0,
            ),
        )
        tour_id = int(cur.lastrowid)
        for position, ev in enumerate(payload.events):
            cur.execute(
                "INSERT INTO open_tour_events (tour_id, position, name, kind, fee, max_entries) VALUES (?, ?, ?, ?, ?, ?)",
                (tour_id, position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries),
            )
        record_monetization_event(cur, "open_tour_create", "paid" if receiver else "free", group_id=group_id)
        return _view(cur, _tour(cur, tour_id, group_id), private=True)


@router.get("/api/open-tours/{tour_id}")
def get_open_tour(tour_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _view(cur, _tour(cur, tour_id, access["group_id"]), private=True)


@router.put("/api/open-tours/{tour_id}")
def edit_open_tour(tour_id: int, payload: OpenTourIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    if payload.reg_deadline and payload.reg_deadline > payload.date:
        raise HTTPException(status_code=400, detail="Hạn đăng ký phải trước hoặc đúng ngày thi đấu.")
    _check_events(payload)
    with db_cursor() as cur:
        _tour(cur, tour_id, group_id)  # 404 for another group's tournament
        receiver = _check_receiver(cur, group_id, payload)
        current ={int(ev["id"]): ev for ev in _events(cur, tour_id)}
        cur.execute("SELECT event_id, COUNT(*) AS n FROM open_tour_entries WHERE tour_id = ? GROUP BY event_id", (tour_id,))
        counts = {int(r["event_id"]): int(r["n"]) for r in cur.fetchall()}
        kept = {int(ev.id) for ev in payload.events if ev.id}
        unknown = kept - set(current)
        if unknown:
            raise HTTPException(status_code=400, detail="Nội dung thi đấu không thuộc giải này.")
        for event_id, ev in current.items():
            if event_id not in kept and (counts.get(event_id) or _bracket(ev)):
                raise HTTPException(
                    status_code=409,
                    detail=f"Nội dung {ev['name']} đã có {counts.get(event_id, 0)} đăng ký — xóa các đăng ký trước rồi mới bỏ nội dung.",
                )
        for event_id in set(current) - kept:
            cur.execute("DELETE FROM open_tour_events WHERE id = ?", (event_id,))
        for position, ev in enumerate(payload.events):
            if ev.id:
                old = current[int(ev.id)]
                if ev.kind != old["kind"] and counts.get(int(ev.id)):
                    raise HTTPException(status_code=409, detail=f"Nội dung {old['name']} đã có đăng ký — không đổi đơn/đôi được nữa.")
                cur.execute(
                    "UPDATE open_tour_events SET position = ?, name = ?, kind = ?, fee = ?, max_entries = ? WHERE id = ?",
                    (position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries, ev.id),
                )
                # People who have not paid yet pay the new fee; paid ones keep theirs.
                cur.execute(
                    "UPDATE open_tour_entries SET fee = ? WHERE event_id = ? AND paid_amount = 0",
                    (ev.fee, ev.id),
                )
            else:
                cur.execute(
                    "INSERT INTO open_tour_events (tour_id, position, name, kind, fee, max_entries) VALUES (?, ?, ?, ?, ?, ?)",
                    (tour_id, position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries),
                )
        cur.execute(
            """
            UPDATE open_tours SET title = ?, starts_on = ?, start_time = ?, venue = ?, reg_deadline = ?, note = ?,
                   receiver_member_id = ?, points = ?, third_place = ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (
                _clean(payload.title, 120),
                payload.date,
                payload.time,
                _clean(payload.venue, 120),
                payload.reg_deadline,
                str(payload.note or "").strip()[:500],
                receiver,
                payload.points,
                1 if payload.third_place else 0,
                tour_id,
            ),
        )
        return _view(cur, _tour(cur, tour_id, group_id), private=True)


@router.patch("/api/open-tours/{tour_id}")
def update_open_tour(tour_id: int, payload: OpenTourUpdate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if payload.status:
            cur.execute(
                "UPDATE open_tours SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (payload.status, tour_id),
            )
        return _view(cur, _tour(cur, tour["id"], access["group_id"]), private=True)


@router.delete("/api/open-tours/{tour_id}")
def delete_open_tour(tour_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        cur.execute("DELETE FROM open_tours WHERE id = ?", (tour["id"],))
    return {"ok": True}


@router.post("/api/open-tours/{tour_id}/entries", status_code=201)
def add_open_tour_entry(tour_id: int, payload: OpenTourEntryIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if tour["status"] == "finished":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc.")
        result = _add_entry(cur, tour, payload, "", public=False)
        return {**_view(cur, tour, private=True), **result}


@router.put("/api/open-tours/{tour_id}/entries/{entry_id}")
def edit_open_tour_entry(tour_id: int, entry_id: int, payload: OpenTourEntryEdit, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        event = _event(cur, tour, int(entry["event_id"]))
        changes: Dict[str, Any] = {}
        if payload.player1 is not None:
            changes["player1"] = _clean(payload.player1, 40)
            if not changes["player1"]:
                raise HTTPException(status_code=400, detail="Nhập tên vận động viên.")
        if payload.player2 is not None and event["kind"] == "doubles":
            changes["player2"] = _clean(payload.player2, 40)
            if not changes["player2"]:
                raise HTTPException(status_code=400, detail="Đánh đôi cần tên cả 2 vận động viên.")
        if payload.club is not None:
            changes["club"] = _clean(payload.club, 40)
        if payload.contact is not None:
            changes["contact"] = _clean(payload.contact, 40)
        if payload.seed is not None:
            if _bracket(event):
                raise HTTPException(status_code=409, detail="Đã bốc thăm — hủy nhánh đấu rồi mới đổi hạt giống.")
            changes["seed"] = payload.seed or None
        if "player1" in changes or "player2" in changes:
            key = entry_key(event["kind"], changes.get("player1", entry["player1"]), changes.get("player2", entry["player2"]))
            cur.execute(
                "SELECT 1 FROM open_tour_entries WHERE event_id = ? AND entry_key = ? AND id != ?",
                (event["id"], key, entry_id),
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Đã có đăng ký trùng tên trong nội dung này.")
            changes["entry_key"] = key
        if changes:
            cur.execute(
                f"UPDATE open_tour_entries SET {', '.join(f'{k} = ?' for k in changes)} WHERE id = ?",
                (*changes.values(), entry_id),
            )
            _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.delete("/api/open-tours/{tour_id}/entries/{entry_id}")
def delete_open_tour_entry(tour_id: int, entry_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        if _bracket(_event(cur, tour, int(entry["event_id"]))):
            raise HTTPException(status_code=409, detail="Nội dung này đã bốc thăm — hủy nhánh đấu trước rồi mới xóa đăng ký.")
        cur.execute("DELETE FROM open_tour_entries WHERE id = ?", (entry_id,))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/entries/{entry_id}/paid")
def mark_open_tour_paid(tour_id: int, entry_id: int, payload: SignupPaidIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        if payload.paid:
            event = _event(cur, tour, int(entry["event_id"]))
            amount = int(entry["fee"] or 0) or int(event["fee"] or 0)
            cur.execute(
                "UPDATE open_tour_entries SET paid_amount = ?, paid_at = ? WHERE id = ?",
                (max(1, amount), _now_vn(), entry_id),
            )
        else:
            cur.execute("UPDATE open_tour_entries SET paid_amount = 0, paid_at = NULL WHERE id = ?", (entry_id,))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/events/{event_id}/draw")
def draw_open_tour_event(tour_id: int, event_id: int, payload: OpenTourDrawIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if tour["status"] == "finished":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc.")
        event = _event(cur, tour, event_id)
        if _bracket(event):
            raise HTTPException(status_code=409, detail="Nội dung này đã bốc thăm rồi.")
        cur.execute("SELECT * FROM open_tour_entries WHERE event_id = ? ORDER BY created_at, id", (event_id,))
        entries = [dict(r) for r in cur.fetchall()]
        if payload.only_paid and int(event["fee"] or 0):
            entries = [e for e in entries if int(e["paid_amount"] or 0) > 0]
        players, _waiting = split_entries(entries, int(event["max_entries"] or 0))
        try:
            data = make_bracket(players, bool(tour["third_place"]))
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        cur.execute("UPDATE open_tour_events SET bracket = ? WHERE id = ?", (json.dumps(data, separators=(",", ":")), event_id))
        record_monetization_event(cur, "open_tour_draw", str(len(players)), group_id=int(tour["group_id"]))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.delete("/api/open-tours/{tour_id}/events/{event_id}/draw")
def undo_open_tour_draw(tour_id: int, event_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event = _event(cur, tour, event_id)
        data = _bracket(event)
        if data and any(is_scored(m) for m in data["matches"]):
            raise HTTPException(status_code=409, detail="Đã có tỷ số — xóa hết tỷ số của nội dung này rồi mới bốc thăm lại.")
        cur.execute("UPDATE open_tour_events SET bracket = '' WHERE id = ?", (event_id,))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


def _score_target(cur, tour, event_id: int, match_no: int):
    if tour["status"] == "finished":
        raise HTTPException(status_code=409, detail="Giải đã kết thúc, không sửa tỷ số được nữa.")
    event = _event(cur, tour, event_id)
    data = _bracket(event)
    if not data:
        raise HTTPException(status_code=409, detail="Nội dung này chưa bốc thăm.")
    match = next((m for m in data["matches"] if int(m["no"]) == match_no), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy trận này.")
    later = sorted(int(m["no"]) for m in blocking_matches(data["matches"], match))
    if later:
        nos = " và ".join(str(no) for no in later)
        raise HTTPException(status_code=409, detail=f"Trận {nos} đã có tỷ số và phụ thuộc trận này. Xóa tỷ số trận {nos} trước rồi sửa.")
    return event, data, match


def _save_bracket(cur, tour, event, data) -> None:
    data["matches"] = sync_knockout(data["matches"])
    cur.execute("UPDATE open_tour_events SET bracket = ? WHERE id = ?", (json.dumps(data, separators=(",", ":")), event["id"]))
    _touch(cur, tour)


@router.put("/api/open-tours/{tour_id}/events/{event_id}/matches/{match_no}")
def score_open_tour_match(
    tour_id: int, event_id: int, match_no: int, payload: TournamentScoreIn, access: Dict[str, Any] = Depends(require_access)
):
    if payload.score_a == payload.score_b:
        raise HTTPException(status_code=400, detail="Một trận không thể hòa — nhập tỷ số có đội thắng.")
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event, data, match = _score_target(cur, tour, event_id, match_no)
        if match.get("a") is None or match.get("b") is None:
            raise HTTPException(status_code=409, detail="Trận này chưa đủ 2 đội — chờ kết quả vòng trước.")
        match["score_a"], match["score_b"] = payload.score_a, payload.score_b
        _save_bracket(cur, tour, event, data)
        return _view(cur, tour, private=True)


@router.delete("/api/open-tours/{tour_id}/events/{event_id}/matches/{match_no}")
def clear_open_tour_match(tour_id: int, event_id: int, match_no: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event, data, match = _score_target(cur, tour, event_id, match_no)
        match["score_a"] = match["score_b"] = None
        _save_bracket(cur, tour, event, data)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/unlock-request")
def request_open_tour_unlock(tour_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, group_id)
        cap = _cap(cur, tour)
        if not cap["selling"] or tour["unlocked"]:
            raise HTTPException(status_code=409, detail="Giải này không cần mở khóa.")
        info = _unlock_info(cur, tour)
        if not info["request"]:
            if not _pro_request_limiter.hit(_client_ip(request)):
                raise HTTPException(status_code=429, detail="Máy này đã tạo nhiều yêu cầu trong 1 giờ. Thử lại sau.")
            cur.execute(
                """
                INSERT INTO pro_requests (group_id, group_name, plan_id, plan_label, price, days, contact, transfer_note)
                VALUES (?, ?, ?, ?, ?, 0, '', ?)
                """,
                (
                    group_id,
                    str(access["name"] or "")[:80],
                    f"tour:{int(tour['id'])}",
                    f"Mở khóa giải: {tour['title']}"[:120],
                    cap["price"],
                    _unlock_note(tour),
                ),
            )
            record_monetization_event(cur, "open_tour_unlock", "request", group_id=group_id)
        return _view(cur, tour, private=True)


# ---------- Public link /?giai=<token> ----------


def _public_tour(cur, token: str):
    code = str(token or "").strip().upper()
    if not TOKEN_RE.match(code):
        raise HTTPException(status_code=404, detail="Link giải không đúng hoặc giải đã bị xóa.")
    cur.execute("SELECT * FROM open_tours WHERE token = ?", (code,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link giải không đúng hoặc giải đã bị xóa.")
    return row


@router.get("/api/public/open-tours/{token}")
def public_open_tour(token: str):
    with db_cursor() as cur:
        return _view(cur, _public_tour(cur, token), private=False)


@router.post("/api/public/open-tours/{token}/entries", status_code=201)
def public_register(token: str, payload: OpenTourEntryIn, request: Request):
    with db_cursor() as cur:
        tour = _public_tour(cur, token)
        if not _reg_open(tour):
            raise HTTPException(status_code=409, detail="Giải đã đóng đăng ký.")
        if not _open_tour_entry_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Máy này đã đăng ký nhiều lần trong 1 giờ. Thử lại sau.")
        result = _add_entry(cur, tour, payload, payload.device_key, public=True)
        return {**_view(cur, tour, private=False), **result}


@router.post("/api/public/open-tours/{token}/entries/{entry_id}/cancel")
def public_withdraw(token: str, entry_id: int, payload: SignupCancelIn):
    with db_cursor() as cur:
        tour = _public_tour(cur, token)
        cur.execute(
            "SELECT device_key, paid_amount, event_id FROM open_tour_entries WHERE id = ? AND tour_id = ?",
            (entry_id, tour["id"]),
        )
        entry = cur.fetchone()
        if not entry or not entry["device_key"] or entry["device_key"] != payload.device_key:
            raise HTTPException(status_code=403, detail="Chỉ máy đã đăng ký mới rút tên được. Nhắn ban tổ chức nhé.")
        if int(entry["paid_amount"] or 0) > 0:
            raise HTTPException(status_code=409, detail="Bạn đã đóng lệ phí — nhắn ban tổ chức để rút tên và nhận lại tiền.")
        if _bracket(_event(cur, tour, int(entry["event_id"]))):
            raise HTTPException(status_code=409, detail="Nội dung đã bốc thăm — nhắn ban tổ chức nếu không đi được.")
        cur.execute("DELETE FROM open_tour_entries WHERE id = ?", (entry_id,))
        record_monetization_event(cur, "open_tour_entry", "withdraw", group_id=int(tour["group_id"]))
        _touch(cur, tour)
        return _view(cur, tour, private=False)


# ---------- Site owner: unlock a big tournament after the payment arrived ----------


@router.post("/api/admin/open-tours/{tour_id}/unlock")
def admin_unlock_open_tour(tour_id: int, payload: OpenTourUnlockIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM open_tours WHERE id = ?", (tour_id,))
        tour = cur.fetchone()
        if not tour:
            raise HTTPException(status_code=404, detail="Không tìm thấy giải.")
        cur.execute("UPDATE open_tours SET unlocked = ? WHERE id = ?", (1 if payload.unlocked else 0, tour_id))
        if payload.request_id:
            cur.execute(
                """
                UPDATE pro_requests SET status = 'done', updated_at = datetime('now', 'localtime')
                WHERE id = ? AND plan_id = ?
                """,
                (payload.request_id, f"tour:{tour_id}"),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Yêu cầu không khớp với giải này.")
        if payload.unlocked:
            record_monetization_event(cur, "open_tour_unlock", "admin", group_id=int(tour["group_id"]))
        return {"ok": True, "tour_id": tour_id, "unlocked": bool(payload.unlocked), "title": tour["title"]}
