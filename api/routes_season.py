"""Đợt 4.4–4.5: Buổi Khai xuân and Tích cầu cho cả nhóm.

GET  /api/khai-xuan                        every device of the group: season, the group's Khai
                                           xuân session, lì xì per player, badge holders, PRO gift
POST /api/sessions/{id}/lucky              owner: "Quay may mắn" picks who the group treats to a
                                           drink. Never changes any amount of the session.
GET  /api/shuttle-points                   every device: shuttles earned, who contributed, progress
POST /api/shuttle-points/redeem            owner: ask for a real tube (behind the owner's switch
                                           features.shuttle_redeem_orders, off by default)
POST /api/shuttle-points/redemptions/{id}/cancel   owner, while pending
GET  /api/admin/redemptions                site owner: requests to deliver, each with the evidence
                                           checks (evidence.py) and `ready` when all pass
POST /api/admin/redemptions/{id}/deliver   site owner: delivered -> contact wiped, tube in Kho cầu
POST /api/admin/redemptions/{id}/cancel    site owner ("Không giao"): declined -> contact wiped, points back
POST /api/admin/redemptions/{id}/approve   site owner ("Vẫn giao"): looked at the checks, will ship
"""

import secrets
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

import evidence as ev
import khai_xuan
import shuttle_points as sp
from api import evidence_data as evd
from api.deps import login_account_id, require_access, require_admin, require_admin_write, require_owner
from api.routes_league import close_months, league_points
from database import db_cursor
from monetization import VN_TZ, feature_on, record_monetization_event, today_vn

router = APIRouter()

MAX_SESSIONS = 3000


class RedeemIn(BaseModel):
    tube: Literal[6, 12]
    recipient: str = Field(..., min_length=1, max_length=60)
    phone: str = Field(..., pattern=r"^\+?[0-9 .]{9,15}$")
    address: str = Field(..., min_length=5, max_length=200)
    note: str = Field(default="", max_length=120)


def _now() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _day(text: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None


# ---------- Buổi Khai xuân ----------


def _khai_xuan_session(cur, group_id: int, season: Dict[str, Any]):
    cur.execute(
        """
        SELECT id, title, played_at, lucky_member_id, lucky_at, lucky_spins FROM sessions
        WHERE group_id = ? AND is_template = 0 AND substr(played_at, 1, 10) BETWEEN ? AND ?
        ORDER BY substr(played_at, 1, 10), id LIMIT 1
        """,
        (group_id, season["from"].isoformat(), season["to"].isoformat()),
    )
    return cur.fetchone()


def _players(cur, session_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT m.id, m.name FROM session_participants p JOIN members m ON m.id = p.member_id
        WHERE p.session_id = ? ORDER BY m.name COLLATE NOCASE, m.id
        """,
        (session_id,),
    )
    return [{"id": int(r["id"]), "name": r["name"]} for r in cur.fetchall()]


def _gift(cur, group_id: int, season: Dict[str, Any], session, players, grant: bool) -> Dict[str, Any]:
    """The PRO month for a group with a Khai xuân session: given once, the first time the
    session is a real evening (2+ players and some cost) during the season."""
    months = int(season.get("pro_gift_months") or 0)
    if months <= 0:
        return {"months": 0, "granted": False}
    if not feature_on("khai_xuan_pro"):
        # Rà 20/12/2026 (F13): two names and one expense were enough — off until the owner turns it on.
        cur.execute(
            "SELECT until FROM group_gifts WHERE group_id = ? AND kind = 'khai_xuan_pro' AND year = ?",
            (group_id, season["year"]),
        )
        row = cur.fetchone()
        return {"months": months, "granted": True, "until": row["until"]} if row else {"months": 0, "granted": False}
    cur.execute(
        "SELECT until FROM group_gifts WHERE group_id = ? AND kind = 'khai_xuan_pro' AND year = ?",
        (group_id, season["year"]),
    )
    row = cur.fetchone()
    if row:
        return {"months": months, "granted": True, "until": row["until"]}
    if not grant or not session or len(players) < 2:
        return {"months": months, "granted": False}
    cur.execute("SELECT COALESCE(SUM(total_amount), 0) AS t FROM expenses WHERE session_id = ?", (session["id"],))
    if int(cur.fetchone()["t"] or 0) <= 0:
        return {"months": months, "granted": False}
    cur.execute("SELECT plan, pro_until FROM groups WHERE id = ?", (group_id,))
    group = cur.fetchone()
    current = group["pro_until"] if group and group["plan"] == "pro" else ""
    until = khai_xuan.gift_until(today_vn(), current, months)
    cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (until, group_id))
    cur.execute(
        "INSERT OR IGNORE INTO group_gifts (group_id, kind, year, granted_at, until) VALUES (?, 'khai_xuan_pro', ?, ?, ?)",
        (group_id, season["year"], _now(), until),
    )
    record_monetization_event(cur, "khai_xuan", "pro_gift", group_id=group_id)
    return {"months": months, "granted": True, "until": until, "new": True}


def _lucky(cur, session, season, players) -> Optional[Dict[str, Any]]:
    if not session or not session["lucky_member_id"]:
        return None
    who = next((p for p in players if p["id"] == int(session["lucky_member_id"])), None)
    if not who:
        return None
    out = {
        "member_id": who["id"],
        "name": who["name"],
        "at": session["lucky_at"],
        "spins": int(session["lucky_spins"] or 0),
        "line": (season.get("lucky_line") or "🎉 {name} được cả nhóm bao nước!").replace("{name}", who["name"]),
    }
    prize = khai_xuan.lucky_prize(season, feature_on("prize_draw"))
    if prize:
        out["prize"] = prize
    return out


def _season_for_session(seasons, played_at) -> Optional[Dict[str, Any]]:
    day = _day(played_at)
    return khai_xuan.season_on(day, seasons) if day else None


@router.get("/api/khai-xuan")
def khai_xuan_state(access: Dict[str, Any] = Depends(require_access)):
    today = today_vn()
    seasons = khai_xuan.load_seasons()
    current = khai_xuan.season_on(today, seasons)
    shown = current or khai_xuan.badge_season(today, seasons)
    upcoming = next((s for s in seasons if s["from"] > today), None)
    group_id = access["group_id"]
    out: Dict[str, Any] = {
        "today": today.isoformat(),
        "active": bool(current),
        "season": khai_xuan.public_season(shown) if shown else None,
        "next": {"year": upcoming["year"], "from": upcoming["from"].isoformat()} if upcoming else None,
        "session": None,
        "badge": None,
        "lixi": {},
        "gift": None,
    }
    if not shown:
        return out
    with db_cursor() as cur:
        session = _khai_xuan_session(cur, group_id, shown)
        players = _players(cur, session["id"]) if session else []
        out["gift"] = _gift(cur, group_id, shown, session, players, grant=bool(current))
        if session:
            out["session"] = {
                "id": int(session["id"]),
                "title": session["title"],
                "played_at": session["played_at"],
                "lucky": _lucky(cur, session, shown, players),
            }
            out["badge"] = {"label": out["season"]["badge"], "member_ids": [p["id"] for p in players]}
            out["lixi"] = {str(p["id"]): {"name": p["name"], **khai_xuan.lixi(shown, int(session["id"]), p["id"])} for p in players}
    return out


@router.post("/api/sessions/{session_id}/lucky")
def lucky_spin(session_id: int, access: Dict[str, Any] = Depends(require_owner)):
    """Pick one player of the Khai xuân session at random (server side, so nobody re-rolls in
    secret: every spin is counted and shown). Amounts of the session never change."""
    seasons = khai_xuan.load_seasons()
    with db_cursor() as cur:
        cur.execute(
            "SELECT id, played_at FROM sessions WHERE id = ? AND group_id = ? AND is_template = 0",
            (session_id, access["group_id"]),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi chơi.")
        season = _season_for_session(seasons, row["played_at"])
        first = _khai_xuan_session(cur, access["group_id"], season) if season else None
        if not first or int(first["id"]) != session_id:
            raise HTTPException(status_code=409, detail="Quay may mắn chỉ có ở Buổi Khai xuân.")
        players = _players(cur, session_id)
        if len(players) < 2:
            raise HTTPException(status_code=409, detail="Cần ít nhất 2 người trong buổi để quay.")
        pick = secrets.choice(players)
        cur.execute(
            "UPDATE sessions SET lucky_member_id = ?, lucky_at = ?, lucky_spins = lucky_spins + 1 WHERE id = ?",
            (pick["id"], _now(), session_id),
        )
        record_monetization_event(cur, "khai_xuan", "lucky", group_id=access["group_id"])
        return _lucky(cur, _khai_xuan_session(cur, access["group_id"], season), season, players)


# ---------- Tích cầu cho cả nhóm ----------


def _referrals(cur, group_id: int, start: date) -> int:
    """Groups this group brought in that played a counted session with FRESH_DEVICES phones never
    seen in this group (a group split off from this one is not a new group)."""
    cur.execute("SELECT id FROM groups WHERE referred_by = ? AND id != ?", (group_id, group_id))
    referred = [int(r["id"]) for r in cur.fetchall()]
    if not referred:
        return 0
    mine = evd.group_devices(cur, [group_id], date(2000, 1, 1)).get(group_id, set())
    count = 0
    for gid in referred:
        cur.execute(
            """
            SELECT s.id FROM sessions s WHERE s.group_id = ? AND s.status = 'settled' AND s.is_template = 0
              AND substr(s.played_at, 1, 10) >= ?
              AND (SELECT COUNT(*) FROM session_participants p WHERE p.session_id = s.id) >= ?
            """,
            (gid, start.isoformat(), sp.MIN_PLAYERS),
        )
        devices = evd.session_devices(cur, [int(r["id"]) for r in cur.fetchall()])
        if any(len(d) >= ev.MIN_CHECKINS and ev.fresh(d, mine) >= ev.FRESH_DEVICES for d in devices.values()):
            count += 1
    return count


def _points_state(cur, group_id: int, owner: bool) -> Dict[str, Any]:
    cur.execute(
        "SELECT id, played_at, status FROM sessions WHERE group_id = ? AND is_template = 0 ORDER BY id DESC LIMIT ?",
        (group_id, MAX_SESSIONS),
    )
    rows = cur.fetchall()
    cur.execute(
        """
        SELECT p.session_id, p.member_id FROM session_participants p JOIN sessions s ON s.id = p.session_id
        WHERE s.group_id = ? AND s.is_template = 0
        """,
        (group_id,),
    )
    players: Dict[int, List[int]] = {}
    for r in cur.fetchall():
        players.setdefault(int(r["session_id"]), []).append(int(r["member_id"]))
    start = sp.count_from()
    today = today_vn()
    recent_ids = [int(r["id"]) for r in rows if (_day(r["played_at"]) or start) >= start]
    devices = evd.session_devices(cur, recent_ids)
    sessions = []
    for r in rows:
        day = _day(r["played_at"])
        if day:
            sid = int(r["id"])
            sessions.append({
                "id": sid,
                "day": day,
                "settled": r["status"] == "settled",
                "players": players.get(sid, []),
                "devices": len(devices.get(sid, ())),
            })
    doubles = set()
    for season in khai_xuan.load_seasons():
        first = _khai_xuan_session(cur, group_id, season)
        if first:
            doubles.add(int(first["id"]))
    counted = sp.counted_sessions(sessions, doubles, start)
    referrals = _referrals(cur, group_id, start)
    close_months(cur)
    total = sp.tally(counted, referrals, league=league_points(cur, group_id), today=today)
    cur.execute(
        "SELECT COALESCE(SUM(cost), 0) AS n FROM shuttle_redemptions WHERE group_id = ? AND status IN ('pending', 'delivered')",
        (group_id,),
    )
    spent = int(cur.fetchone()["n"] or 0)
    cur.execute("SELECT id, name FROM members WHERE group_id = ?", (group_id,))
    names = {int(r["id"]): r["name"] for r in cur.fetchall()}
    contributors = sorted(
        (
            {"member_id": mid, "name": names.get(mid, "Thành viên cũ"), "milli": milli}
            for mid, milli in total["by_member_milli"].items()
        ),
        key=lambda c: (-c["milli"], c["name"]),
    )
    this_week = sp.week_key(today)
    cur.execute(
        """
        SELECT id, tube, cost, status, created_at, closed_at, recipient, phone, address, note
        FROM shuttle_redemptions WHERE group_id = ? ORDER BY id DESC LIMIT 10
        """,
        (group_id,),
    )
    redemptions = []
    for r in cur.fetchall():
        item = {"id": int(r["id"]), "tube": int(r["tube"]), "cost": int(r["cost"]), "status": r["status"],
                "created_at": r["created_at"], "closed_at": r["closed_at"]}
        if owner and r["status"] == "pending":
            # Delivery details are for the owner and only until the tube is delivered.
            item.update({"recipient": r["recipient"], "phone": r["phone"], "address": r["address"], "note": r["note"]})
        redemptions.append(item)
    recent = sp.statuses(sessions, counted, today, start)
    for item in recent:
        item["double"] = item["session_id"] in doubles
        if item["status"] == "unpaid":
            # "Còn 2 bạn chưa trả tiền": a count only, never who.
            cur.execute(
                "SELECT COUNT(DISTINCT from_member_id) AS n FROM settlements WHERE session_id = ? AND COALESCE(is_paid, 0) = 0",
                (item["session_id"],),
            )
            item["owing"] = int(cur.fetchone()["n"] or 0)
    return {
        "total": total["total"],
        "earned": total["earned"],
        "gift": total["gift"],
        "league": total["league"],
        "referrals": min(referrals, sp.REFERRAL_CAP),
        "sessions": total["sessions"],
        **sp.progress(total["total"], spent, total["waiting"]),
        "contributors": contributors,
        "this_week": sum(1 for s in counted if s["week"] == this_week),
        "week_cap": sp.WEEK_CAP,
        "counted_from": start.isoformat(),
        "min_players": sp.MIN_PLAYERS,
        "min_checkins": ev.MIN_CHECKINS,
        "vest_days": ev.VEST_DAYS,
        "repeat_days": ev.REPEAT_DAYS,
        "recent": recent,
        "tubes": {str(size): cost for size, cost in sp.TUBES.items()},
        "redeem_open": feature_on("shuttle_redeem_orders"),
        "redemptions": redemptions,
    }


@router.get("/api/shuttle-points")
def shuttle_points_state(access: Dict[str, Any] = Depends(require_access)):
    if not feature_on("shuttle_points"):
        # Rà 20/12/2026 (F04): four browsers on one phone still pass the check-in rule — off until
        # the owner turns it on. Nothing is lost: points are counted again from the sessions.
        return {"enabled": False}
    with db_cursor() as cur:
        return _points_state(cur, access["group_id"], access.get("role") == "owner")


def _claimed_name(cur, group_id: int, account_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """The name this account holds in the group (approved by the host), or None."""
    if not account_id:
        return None
    cur.execute(
        """
        SELECT m.name, c.decided_at FROM name_claims c JOIN members m ON m.id = c.member_id
        WHERE c.group_id = ? AND c.account_id = ? AND c.status = 'approved' ORDER BY c.id DESC LIMIT 1
        """,
        (group_id, account_id),
    )
    row = cur.fetchone()
    if not row:
        return None
    day = _day(row["decided_at"])
    return {"name": row["name"], "since": f"{day.day}/{day.month}" if day else ""}


def _repeat(cur, kind: str, key: str, before: str, skip_id: int = 0) -> Optional[Dict[str, Any]]:
    """An earlier tube (any group) to the same phone number / address within REPEAT_DAYS."""
    if not key:
        return None
    try:
        since = (date.fromisoformat(str(before)[:10]) - timedelta(days=ev.REPEAT_DAYS)).isoformat()
    except ValueError:
        since = (today_vn() - timedelta(days=ev.REPEAT_DAYS)).isoformat()
    cur.execute(
        f"""
        SELECT id, group_id, created_at FROM shuttle_redemptions
        WHERE {kind}_hash = ? AND id != ? AND status IN ('pending', 'delivered') AND substr(created_at, 1, 10) >= ? AND created_at <= ?
        ORDER BY id DESC LIMIT 1
        """,
        (key, skip_id, since, before),
    )
    row = cur.fetchone()
    if not row:
        return None
    day = _day(row["created_at"])
    return {"group_id": int(row["group_id"]), "day": f"{day.day}/{day.month}" if day else ""}


@router.post("/api/shuttle-points/redeem", status_code=201)
def redeem_points(payload: RedeemIn, request: Request, access: Dict[str, Any] = Depends(require_owner)):
    if not feature_on("shuttle_redeem_orders"):
        raise HTTPException(status_code=403, detail="Đổi ống cầu sắp mở — SmashPay đang tìm shop giao cầu. Quả đã tích vẫn giữ nguyên.")
    group_id = access["group_id"]
    account_id = login_account_id(request)
    with db_cursor() as cur:
        if not _claimed_name(cur, group_id, account_id):
            raise HTTPException(
                status_code=403,
                detail="Người gửi yêu cầu đổi ống phải đăng nhập và đã nhận tên trong nhóm (Nhóm → Thành viên → “Đây là tôi”).",
            )
        cur.execute("SELECT 1 FROM shuttle_redemptions WHERE group_id = ? AND status = 'pending'", (group_id,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="Nhóm đang có 1 yêu cầu đổi chờ giao. Đợi giao xong rồi đổi tiếp nhé.")
        phone_key = ev.fingerprint("phone", payload.phone)
        address_key = ev.fingerprint("address", payload.address)
        now = _now()
        for kind, key, label in (("phone", phone_key, "Số điện thoại"), ("address", address_key, "Địa chỉ")):
            if _repeat(cur, kind, key, now):
                raise HTTPException(
                    status_code=409,
                    detail=f"{label} này đã nhận 1 ống cầu trong {ev.REPEAT_DAYS} ngày qua. Mỗi số điện thoại, mỗi địa chỉ nhận 1 ống / {ev.REPEAT_DAYS} ngày.",
                )
        state = _points_state(cur, group_id, True)
        cost = sp.TUBES[payload.tube]
        if state["available"] < cost:
            wait = f" ({state['waiting']} quả đang chờ đủ {ev.VEST_DAYS} ngày)" if state.get("waiting") else ""
            raise HTTPException(status_code=409, detail=f"Cần {cost} quả để đổi ống {payload.tube} — nhóm đang có {state['available']} quả đổi được{wait}.")
        try:
            cur.execute(
                """
                INSERT INTO shuttle_redemptions (group_id, tube, cost, recipient, phone, address, note, created_at, phone_hash, address_hash, account_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (group_id, payload.tube, cost, payload.recipient.strip(), payload.phone.strip(), payload.address.strip(), payload.note.strip(), now,
                 phone_key, address_key, account_id),
            )
        except sqlite3.IntegrityError:
            # Two orders at the same moment: the unique index lets only one through.
            raise HTTPException(status_code=409, detail="Nhóm đang có 1 yêu cầu đổi chờ giao. Đợi giao xong rồi đổi tiếp nhé.")
        record_monetization_event(cur, "shuttle_points", f"redeem_{payload.tube}", group_id=group_id)
        return _points_state(cur, group_id, True)


def _review(cur, row) -> Dict[str, Any]:
    """Evidence checks for one pending tube order (site owner only; never shown to the group)."""
    group_id = int(row["group_id"])
    today = today_vn()
    since = today - timedelta(weeks=ev.REVIEW_WEEKS)
    cur.execute(
        """
        SELECT s.id, s.played_at, s.status FROM sessions s
        WHERE s.group_id = ? AND s.is_template = 0 AND substr(s.played_at, 1, 10) >= ?
        """,
        (group_id, since.isoformat()),
    )
    sessions = [(int(r["id"]), r["status"]) for r in cur.fetchall()]
    devices = evd.session_devices(cur, [sid for sid, _ in sessions])
    counted = [len(devices.get(sid, ())) for sid, status in sessions if status == "settled" and len(devices.get(sid, ())) >= ev.MIN_CHECKINS]
    every = set().union(*devices.values()) if devices else set()
    info = {
        "sessions": len(counted),
        "min_devices": min(counted) if counted else 0,
        "max_devices": max(counted) if counted else 0,
        "devices": len(every),
        "conflicts": evd.conflict_count(cur, group_id, since),
        "recipient": _claimed_name(cur, group_id, row["account_id"] if "account_id" in row.keys() else None),
        "repeat_phone": _repeat(cur, "phone", row["phone_hash"] or "", row["created_at"], int(row["id"])),
        "repeat_address": _repeat(cur, "address", row["address_hash"] or "", row["created_at"], int(row["id"])),
        "cluster": ev.shared_with(evd.neighbours(cur, group_id, today - timedelta(days=ev.LOOKBACK_DAYS)), group_id),
    }
    checks = ev.redemption_checks(info)
    return {"checks": checks, "ready": ev.ready(checks)}


def _close(cur, redemption_id: int, status: str, group_id: Optional[int] = None):
    where, args = "id = ? AND status = 'pending'", [redemption_id]
    if group_id is not None:
        where += " AND group_id = ?"
        args.append(group_id)
    cur.execute(f"SELECT * FROM shuttle_redemptions WHERE {where}", args)
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không có yêu cầu đang chờ này.")
    batch_id = None
    if status == "delivered":
        cur.execute(
            """
            INSERT INTO shuttle_batches (group_id, bought_on, brand, tubes, per_tube, price_per_tube, payer_id)
            VALUES (?, ?, 'Quà SmashPay · tích cầu', 1, ?, 0, NULL)
            """,
            (row["group_id"], today_vn().isoformat(), int(row["tube"])),
        )
        batch_id = int(cur.lastrowid)
    # Name, phone and address were only for the delivery: wiped either way.
    cur.execute(
        """
        UPDATE shuttle_redemptions SET status = ?, closed_at = ?, batch_id = ?, recipient = '', phone = '', address = '', note = ''
        WHERE id = ?
        """,
        (status, _now(), batch_id, redemption_id),
    )
    return row


@router.post("/api/shuttle-points/redemptions/{redemption_id}/cancel")
def cancel_redemption(redemption_id: int, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        _close(cur, redemption_id, "cancelled", access["group_id"])
        return _points_state(cur, access["group_id"], True)


@router.get("/api/admin/redemptions")
def admin_redemptions(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT r.*, g.name AS group_name FROM shuttle_redemptions r JOIN groups g ON g.id = r.group_id
            WHERE r.status = 'pending' OR r.closed_at >= datetime('now', 'localtime', '-30 days')
            ORDER BY CASE r.status WHEN 'pending' THEN 0 ELSE 1 END, r.id DESC LIMIT 100
            """
        )
        return [
            {
                "id": int(r["id"]),
                "group_id": int(r["group_id"]),
                "group_name": r["group_name"],
                "tube": int(r["tube"]),
                "cost": int(r["cost"]),
                "status": r["status"],
                "recipient": r["recipient"],
                "phone": r["phone"],
                "address": r["address"],
                "note": r["note"],
                "created_at": r["created_at"],
                "closed_at": r["closed_at"],
                "approved": bool(r["approved_at"]) if "approved_at" in r.keys() else False,
                **(_review(cur, r) if r["status"] == "pending" else {}),
            }
            for r in cur.fetchall()
        ]


@router.post("/api/admin/redemptions/{redemption_id}/{action}")
def admin_close_redemption(
    redemption_id: int, action: Literal["deliver", "cancel", "approve"], _: str = Depends(require_admin_write)
):
    """deliver: shipped. approve ("Vẫn giao"): the owner looked at the checks and will ship it.
    cancel ("Không giao"): shuttles back to the group, which sees only "SmashPay sẽ liên hệ"."""
    with db_cursor() as cur:
        if action == "approve":
            cur.execute(
                "UPDATE shuttle_redemptions SET approved_at = ? WHERE id = ? AND status = 'pending'",
                (_now(), redemption_id),
            )
            if not cur.rowcount:
                raise HTTPException(status_code=404, detail="Không có yêu cầu đang chờ này.")
            cur.execute("SELECT group_id FROM shuttle_redemptions WHERE id = ?", (redemption_id,))
            group_id = int(cur.fetchone()["group_id"])
        else:
            group_id = int(_close(cur, redemption_id, "delivered" if action == "deliver" else "declined")["group_id"])
        record_monetization_event(cur, "shuttle_points", action, group_id=group_id)
        return {"ok": True}
