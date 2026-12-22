"""Rời nhóm and handing over Trưởng nhóm (mockup V6, 19/12/2026).

Before: "Rời nhóm" only forgot the group on the phone. The server still counted that phone,
so a Trưởng nhóm who left kept the group's leader seat and nobody could take it ("nhóm bị
kẹt"). Now:

- POST /api/group/leave takes this phone out of the group on the server. The last Trưởng
  nhóm phone of a group that still has other phones gets 409 (code "leader_last"): hand the
  group over first.
- A Trưởng nhóm offers the seat to one phone of the group (POST /api/group/leader-offer,
  with what happens to the giver once it is taken: stay Phó nhóm, become a member, or leave).
  Nothing changes until that phone presses "Nhận". Then: it becomes Trưởng nhóm, every
  other leader phone stops leading, the owner code changes at once, and the giver's phones
  (every phone of the giver's login) get the role they chose — or leave the group.
"""

from typing import Any, Dict, List, Optional

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from api import accounts
from api.deps import heal_leader, require_access, require_leader
from api.money_log import now_vn_text
from api.routes_groups import _device_holds_leader, _fresh_code, _normalize_code
from api.schemas import LeaderOfferIn
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

AFTER = {"owner": "Ở lại làm Phó nhóm", "member": "Làm Thành viên", "leave": "Rời nhóm"}
OFFER_DAYS = 7  # an offer nobody answered goes away by itself


def _lock(cur) -> None:
    """Checks and writes in one transaction: two phones pressing at once cannot both pass."""
    cur.execute("BEGIN IMMEDIATE")


def _expired(offer) -> bool:
    try:
        made = datetime.strptime(str(offer["created_at"])[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    return datetime.strptime(now_vn_text()[:19], "%Y-%m-%d %H:%M:%S") - made > timedelta(days=OFFER_DAYS)


def _label(row) -> str:
    label = (row["label"] or "").strip() if "label" in row.keys() else ""
    if label:
        return label
    if row["role"] != "owner":
        return "Máy thành viên"
    return "Máy của Trưởng nhóm" if int(row["is_leader"] or 0) else "Máy Phó nhóm"


def _token_row(cur, token: str):
    cur.execute(
        "SELECT token, device_key, label, role, group_id, account_id, is_leader FROM access_tokens WHERE token = ? AND status = 'active'",
        (token,),
    )
    return cur.fetchone()


def _giver_rows(cur, giver) -> List[Any]:
    """The giver as a person: every active phone of the giver's login in this group (just the
    one phone when it is not logged in)."""
    if giver["account_id"]:
        cur.execute(
            """
            SELECT token, device_key, label, role, group_id, account_id, is_leader FROM access_tokens
            WHERE group_id = ? AND status = 'active' AND account_id = ?
            """,
            (giver["group_id"], giver["account_id"]),
        )
        return list(cur.fetchall())
    return [giver]


def _remove_phone(cur, row, why: str) -> None:
    cur.execute("DELETE FROM access_tokens WHERE token = ? AND group_id = ?", (row["token"], row["group_id"]))
    # A phone that left is not told about the group any more (turn, stock, fund pushes).
    if row["device_key"]:
        cur.execute("DELETE FROM push_subscriptions WHERE group_id = ? AND token_device = ?", (row["group_id"], row["device_key"]))
    accounts.device_removed(cur, dict(row), actor="Máy đó", why=why)


@router.post("/api/group/leave")
def leave_group(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _lock(cur)
        row = _token_row(cur, access["token"])
        if not row:
            return {"ok": True}
        group_id = int(row["group_id"])
        if _device_holds_leader(cur, row):
            # Another phone of the same leader (same login) still leads: this one may go.
            cur.execute(
                """
                SELECT COUNT(*) AS n FROM access_tokens
                WHERE group_id = ? AND status = 'active' AND token != ?
                  AND (is_leader = 1 OR (? IS NOT NULL AND account_id = ?))
                """,
                (group_id, row["token"], row["account_id"], row["account_id"]),
            )
            other_leader = int(cur.fetchone()["n"] or 0) > 0
            if row["account_id"]:
                # The seat stays with the same person: their other phones become leader phones
                # (a phone that only shares the login may not carry the flag yet).
                cur.execute(
                    """
                    UPDATE access_tokens SET is_leader = 1, role = 'owner'
                    WHERE group_id = ? AND status = 'active' AND account_id = ? AND token != ?
                    """,
                    (group_id, row["account_id"], row["token"]),
                )
            cur.execute(
                "SELECT COUNT(*) AS n FROM access_tokens WHERE group_id = ? AND status = 'active' AND token != ?",
                (group_id, row["token"]),
            )
            others = int(cur.fetchone()["n"] or 0)
            if not other_leader and others > 0:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "leader_last",
                        "message": "Bạn là Trưởng nhóm. Chuyển Trưởng nhóm cho người khác trước khi rời nhóm.",
                    },
                )
        _remove_phone(cur, row, "Tự rời nhóm")
        cur.execute(
            "UPDATE leader_offers SET status = 'cancelled', answered_at = ? WHERE status = 'pending' AND (from_token = ? OR to_token = ?)",
            (now_vn_text(), row["token"], row["token"]),
        )
        heal_leader(cur, group_id)
        record_monetization_event(cur, "leave", "leader" if int(row["is_leader"] or 0) else row["role"], group_id=group_id)
        return {"ok": True}


def _offer_view(cur, offer, me_token: str) -> Dict[str, Any]:
    giver = _token_row(cur, offer["from_token"])
    taker = _token_row(cur, offer["to_token"])
    return {
        "id": offer["id"],
        "after": offer["after"],
        "after_text": AFTER.get(offer["after"], ""),
        "from_label": _label(giver) if giver else "",
        "to_label": _label(taker) if taker else "",
        "to_device_key": taker["device_key"] if taker else "",
        "created_at": offer["created_at"],
        "for_me": offer["to_token"] == me_token,
        "from_me": offer["from_token"] == me_token,
    }


@router.get("/api/group/leader-offer")
def get_leader_offer(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM leader_offers WHERE group_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
            (access["group_id"],),
        )
        offer = cur.fetchone()
        if not offer:
            return {"offer": None}
        giver = _token_row(cur, offer["from_token"])
        if _expired(offer) or not giver or not _device_holds_leader(cur, giver):
            # Too old, or the giver no longer leads: the offer means nothing now.
            cur.execute("UPDATE leader_offers SET status = 'cancelled', answered_at = ? WHERE id = ?", (now_vn_text(), offer["id"]))
            return {"offer": None}
        view = _offer_view(cur, offer, access["token"])
        # Only the two phones (and the giver's other leader phones) see the offer.
        if not (view["for_me"] or view["from_me"] or access.get("is_leader")):
            return {"offer": None}
        return {"offer": view}


@router.post("/api/group/leader-offer")
def make_leader_offer(payload: LeaderOfferIn, access: Dict[str, Any] = Depends(require_leader)):
    key = _normalize_code(payload.device_key)
    with db_cursor() as cur:
        _lock(cur)
        cur.execute(
            """
            SELECT token, device_key, label, role, group_id, account_id, is_leader FROM access_tokens
            WHERE group_id = ? AND device_key = ? AND status = 'active'
            """,
            (access["group_id"], key),
        )
        taker = cur.fetchone()
        if not taker:
            raise HTTPException(status_code=404, detail="Không thấy máy này.")
        if taker["token"] == access["token"]:
            raise HTTPException(status_code=400, detail="Chọn máy của người khác.")
        if _device_holds_leader(cur, taker):
            raise HTTPException(status_code=400, detail="Máy này đã là Trưởng nhóm.")
        now = now_vn_text()
        cur.execute(
            "UPDATE leader_offers SET status = 'cancelled', answered_at = ? WHERE group_id = ? AND status = 'pending'",
            (now, access["group_id"]),
        )
        cur.execute(
            """
            INSERT INTO leader_offers (group_id, from_token, to_token, after, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
            """,
            (access["group_id"], access["token"], taker["token"], payload.after, now),
        )
        offer_id = cur.lastrowid
        record_monetization_event(cur, "leader", "offer", group_id=access["group_id"])
        cur.execute("SELECT * FROM leader_offers WHERE id = ?", (offer_id,))
        return {"offer": _offer_view(cur, cur.fetchone(), access["token"])}


def _pending_offer(cur, offer_id: int, group_id: int):
    cur.execute(
        "SELECT * FROM leader_offers WHERE id = ? AND group_id = ? AND status = 'pending'",
        (offer_id, group_id),
    )
    offer = cur.fetchone()
    if not offer or _expired(offer):
        raise HTTPException(status_code=404, detail="Lời chuyển này không còn.")
    return offer


@router.post("/api/group/leader-offer/{offer_id}/accept")
def accept_leader_offer(offer_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _lock(cur)
        offer = _pending_offer(cur, offer_id, access["group_id"])
        if offer["to_token"] != access["token"]:
            raise HTTPException(status_code=403, detail="Lời chuyển này dành cho máy khác.")
        giver = _token_row(cur, offer["from_token"])
        taker = _token_row(cur, access["token"])
        now = now_vn_text()
        if not giver or not _device_holds_leader(cur, giver):
            # The giver left or is no longer Trưởng nhóm: the offer means nothing now.
            # Answered (not raised) so the cancel is kept: an exception would roll it back.
            cur.execute("UPDATE leader_offers SET status = 'cancelled', answered_at = ? WHERE id = ?", (now, offer_id))
            return JSONResponse(status_code=409, content={"detail": "Người gửi không còn là Trưởng nhóm. Lời chuyển đã huỷ."})
        group_id = int(access["group_id"])
        givers = _giver_rows(cur, giver)
        cur.execute("UPDATE access_tokens SET is_leader = 0 WHERE group_id = ? AND status = 'active'", (group_id,))
        cur.execute("UPDATE access_tokens SET is_leader = 1, role = 'owner' WHERE token = ?", (taker["token"],))
        if taker["role"] != "owner":
            accounts.device_role_changed(cur, dict(taker), "owner")
            if taker["account_id"]:
                cur.execute(
                    "UPDATE access_tokens SET role = 'owner' WHERE group_id = ? AND status = 'active' AND account_id = ?",
                    (group_id, taker["account_id"]),
                )
        if taker["account_id"]:
            cur.execute(
                "UPDATE access_tokens SET is_leader = 1 WHERE group_id = ? AND status = 'active' AND account_id = ?",
                (group_id, taker["account_id"]),
            )
        after = offer["after"]
        for row in givers:
            if row["token"] == taker["token"]:
                continue
            if after == "leave":
                _remove_phone(cur, row, "Rời nhóm sau khi chuyển Trưởng nhóm")
            elif after == "member":
                cur.execute("UPDATE access_tokens SET role = 'member' WHERE token = ?", (row["token"],))
                accounts.device_role_changed(cur, dict(row), "member")
        cur.execute(
            "UPDATE groups SET owner_code = ? WHERE id = ?",
            (_fresh_code(cur, "owner_code", 10), group_id),
        )
        cur.execute("UPDATE leader_offers SET status = 'accepted', answered_at = ? WHERE id = ? AND status = 'pending'", (now, offer_id))
        record_monetization_event(cur, "leader", f"accept_{after}", group_id=group_id)
        return {"ok": True, "after": after}


@router.post("/api/group/leader-offer/{offer_id}/decline")
def decline_leader_offer(offer_id: int, access: Dict[str, Any] = Depends(require_access)):
    """The taker says no, or a leader phone takes the offer back."""
    with db_cursor() as cur:
        _lock(cur)
        offer = _pending_offer(cur, offer_id, access["group_id"])
        if offer["to_token"] != access["token"] and not access.get("is_leader"):
            raise HTTPException(status_code=403, detail="Lời chuyển này dành cho máy khác.")
        status = "declined" if offer["to_token"] == access["token"] else "cancelled"
        cur.execute("UPDATE leader_offers SET status = ?, answered_at = ? WHERE id = ?", (status, now_vn_text(), offer_id))
        return {"ok": True, "status": status}
