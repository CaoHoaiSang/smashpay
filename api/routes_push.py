"""Đợt 8.5 Web Push: a phone asks to be told "Đến lượt bạn" for the name it chose (Bạn là ai),
and the server sends it when the shared queue (routes_board) puts that name on a court.

- One subscription per phone per group (`device_hash` = sha256(device key)[:16], never the key).
- The endpoint must belong to a browser push service (push_notify.endpoint_ok).
- Nothing here asks for notification permission: the browser asks only after the person taps
  "Bật báo" in the app.
- Push is off (503 / enabled: false) until SMASHPAY_VAPID_PRIVATE_KEY is set on the server.
- 15/12/2026: a row carries what the phone asked for: `turn` ("Đến lượt bạn") and / or `stock`
  ("kho cầu sắp hết", api/shuttle_alerts.py). Each is switched on by its own button; turning
  the last one off deletes the row.
- 18/12/2026 (mẫu N0–N3): `fund` ("Quỹ của bạn", api/fund_confirm.py) and topic "all" (the
  switch at the top of the Thông báo page: every topic at once). Fund pushes reach the phone
  holding the name in Sổ quỹ, so turning `fund` on also claims the name there when the group
  has a fund (same one-phone-per-name rule as the Sổ quỹ link).
"""

import hashlib
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request

import push_notify
from api import consents
from api.deps import _client_ip, require_access
from api.schemas import PushEndpointIn, PushSubscribeIn
from database import db_cursor
from monetization import record_monetization_event
from rate_limit import SlidingWindowLimiter

router = APIRouter()

MAX_PER_GROUP = 300
TOPICS = ("turn", "stock", "fund")
_push_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)
OFF = "Báo khi tắt app chưa bật trên máy chủ."


def _device_hash(key: Optional[str]) -> str:
    key = str(key or "").strip()
    if len(key) < 8:
        raise HTTPException(status_code=400, detail="Thiếu mã máy.")
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _mine(cur, group_id: int, device: str):
    cur.execute("SELECT * FROM push_subscriptions WHERE group_id = ? AND device_hash = ?", (group_id, device))
    return cur.fetchone()


@router.get("/api/push/config")
def push_config():
    key = push_notify.public_key()
    return {"enabled": key is not None, "public_key": key}


@router.get("/api/push/me")
def push_me(access: Dict[str, Any] = Depends(require_access), x_device_key: Optional[str] = Header(default=None)):
    key = push_notify.public_key()
    row = None
    if x_device_key and len(x_device_key.strip()) >= 8:
        with db_cursor() as cur:
            row = _mine(cur, access["group_id"], _device_hash(x_device_key))
            # Rows from before 18/12/2026 learn which group phone they are on the next open.
            if row and (row["token_device"] or "") != (access.get("device_key") or ""):
                cur.execute("UPDATE push_subscriptions SET token_device = ? WHERE id = ?", (access.get("device_key") or "", row["id"]))
    return {
        "enabled": key is not None,
        "public_key": key,
        "subscribed": bool(row and row["turn"]),
        "stock": bool(row and row["stock"]),
        "fund": bool(row and row["fund"]),
        "member_id": int(row["member_id"]) if row else None,
    }


@router.post("/api/push/subscribe")
def push_subscribe(
    payload: PushSubscribeIn,
    request: Request,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(default=None),
):
    if not push_notify.enabled():
        raise HTTPException(status_code=503, detail=OFF)
    device = _device_hash(x_device_key)
    if not push_notify.endpoint_ok(payload.endpoint):
        raise HTTPException(status_code=400, detail="Trình duyệt này chưa hỗ trợ báo đẩy.")
    if not _push_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            "SELECT id FROM members WHERE id = ? AND group_id = ? AND COALESCE(is_active, 1) = 1",
            (payload.member_id, group_id),
        )
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy tên này trong nhóm.")
        # The same phone re-subscribing in this group replaces its old row (other groups keep
        # theirs) and keeps what it had already asked for.
        cur.execute(
            "SELECT MAX(turn) AS turn, MAX(stock) AS stock, MAX(fund) AS fund FROM push_subscriptions WHERE group_id = ? AND (endpoint = ? OR device_hash = ?)",
            (group_id, payload.endpoint, device),
        )
        had = cur.fetchone()
        topics = {k: bool(had and had[k]) for k in TOPICS}
        for key in TOPICS if payload.topic == "all" else (payload.topic,):
            topics[key] = True
        fund_note = ""
        if topics["fund"] and payload.topic in ("fund", "all"):
            fund_note = _claim_fund_name(cur, group_id, payload.member_id, x_device_key, strict=payload.topic == "fund")
        cur.execute(
            "DELETE FROM push_subscriptions WHERE group_id = ? AND (endpoint = ? OR device_hash = ?)",
            (group_id, payload.endpoint, device),
        )
        cur.execute("SELECT COUNT(*) AS n FROM push_subscriptions WHERE group_id = ?", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_PER_GROUP:
            raise HTTPException(status_code=409, detail="Nhóm đã có quá nhiều máy bật báo.")
        cur.execute(
            """
            INSERT INTO push_subscriptions (group_id, member_id, device_hash, endpoint, p256dh, auth, turn, stock, fund, token_device)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                payload.member_id,
                device,
                payload.endpoint,
                payload.keys.p256dh,
                payload.keys.auth,
                int(topics["turn"]),
                int(topics["stock"]),
                int(topics["fund"]),
                access.get("device_key") or "",
            ),
        )
        if (consents.latest(cur, device, "push") or {}).get("action") != "give":
            consents.note(cur, device, "push", "give", "settings")
        record_monetization_event(cur, "push", "subscribe" if payload.topic == "turn" else f"subscribe_{payload.topic}", group_id=group_id)
    return {"subscribed": topics["turn"], "stock": topics["stock"], "fund": topics["fund"], "fund_note": fund_note, "member_id": payload.member_id}


def _claim_fund_name(cur, group_id: int, member_id: int, device_key: Optional[str], strict: bool) -> str:
    """The fund pushes go to the phone that holds the name in Sổ quỹ: hold it now (when the
    group has a fund). strict = this was the "Quỹ của bạn" switch itself: say no out loud."""
    from api.routes_fund import _group_has_fund, claim_name

    if not _group_has_fund(cur, group_id):
        return ""
    try:
        claim_name(cur, group_id, member_id, str(device_key or "").strip()[:64])
    except HTTPException as err:
        if strict:
            raise
        return str(err.detail)
    return ""


@router.delete("/api/push/subscribe")
def push_unsubscribe(
    payload: Optional[PushEndpointIn] = None,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(default=None),
):
    device = _device_hash(x_device_key)
    endpoint = (payload.endpoint if payload else "") or ""
    topic = payload.topic if payload else "turn"
    where = "group_id = ? AND (device_hash = ? OR endpoint = ?)"
    args = (access["group_id"], device, endpoint)
    off = ", ".join(f"{k} = 0" for k in (TOPICS if topic == "all" else (topic,)))
    with db_cursor() as cur:
        # Only the topic asked for goes; a phone with nothing left to be told loses its row.
        cur.execute(f"UPDATE push_subscriptions SET {off} WHERE {where}", args)
        cur.execute(f"DELETE FROM push_subscriptions WHERE {where} AND turn = 0 AND stock = 0 AND fund = 0", args)
        cur.execute(f"SELECT MAX(turn) AS turn, MAX(stock) AS stock, MAX(fund) AS fund FROM push_subscriptions WHERE {where}", args)
        left = cur.fetchone()
        cur.execute("SELECT 1 FROM push_subscriptions WHERE device_hash = ? LIMIT 1", (device,))
        if not cur.fetchone() and (consents.latest(cur, device, "push") or {}).get("action") == "give":
            consents.note(cur, device, "push", "withdraw", "settings")
    return {"subscribed": bool(left and left["turn"]), "stock": bool(left and left["stock"]), "fund": bool(left and left["fund"])}


@router.post("/api/push/test")
def push_test(request: Request, access: Dict[str, Any] = Depends(require_access), x_device_key: Optional[str] = Header(default=None)):
    """Send one test notification to this phone, so people know it works before the evening."""
    if not push_notify.enabled():
        raise HTTPException(status_code=503, detail=OFF)
    device = _device_hash(x_device_key)
    if not _push_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        row = _mine(cur, access["group_id"], device)
        if not row:
            raise HTTPException(status_code=404, detail="Máy này chưa bật báo.")
        sub = dict(row)
    message = {
        "title": "🏸 SmashPay báo thử",
        "body": "Máy này sẽ được báo khi tới lượt bạn lên sân, kể cả khi đã tắt app.",
        "tag": "test",
        "url": "/?luot=1",
    }
    result = push_notify.send(sub, message)
    _after_send(sub, result, None)
    return {"result": result}


def _after_send(sub: Dict[str, Any], result: str, key: Optional[str]) -> None:
    with db_cursor() as cur:
        if result == "gone":
            cur.execute("DELETE FROM push_subscriptions WHERE id = ?", (sub["id"],))
        elif result == "ok":
            cur.execute(
                """
                UPDATE push_subscriptions SET fails = 0, last_ok_at = datetime('now', 'localtime'),
                    last_turn = COALESCE(?, last_turn) WHERE id = ?
                """,
                (key, sub["id"]),
            )
        else:
            cur.execute("UPDATE push_subscriptions SET fails = fails + 1 WHERE id = ?", (sub["id"],))
            cur.execute("DELETE FROM push_subscriptions WHERE id = ? AND fails >= ?", (sub["id"], push_notify.MAX_FAILS))


def notify_turns(group_id: int, calls: Dict[int, Dict[str, Any]], writer_device: str = "") -> int:
    """Run after the board was saved (a background task, so the PUT does not wait on the push
    services). Skips the phone that made the change (it already shows the toast) and a call
    already sent (same day:round:court). Returns how many were sent."""
    if not calls or not push_notify.enabled():
        return 0
    with db_cursor() as cur:
        cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
        group = cur.fetchone()
        marks = ",".join("?" * len(calls))
        cur.execute(
            f"SELECT * FROM push_subscriptions WHERE group_id = ? AND turn = 1 AND member_id IN ({marks})",
            (group_id, *calls.keys()),
        )
        subs = [dict(r) for r in cur.fetchall()]
    sent = 0
    for sub in subs:
        turn = calls.get(int(sub["member_id"]))
        if not turn or (writer_device and sub["device_hash"] == writer_device) or sub.get("last_turn") == turn["key"]:
            continue
        result = push_notify.send(sub, push_notify.turn_message(turn, group["name"] if group else ""))
        _after_send(sub, result, turn["key"])
        sent += result == "ok"
    if sent:
        with db_cursor() as cur:
            record_monetization_event(cur, "push", "turn", group_id=group_id)
    return sent
