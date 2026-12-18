"""Giải mở: báo VĐV "Mời bạn vào Sân N" và "Sắp tới trận" kể cả khi đã đóng trang (12/2026).

A player who registered from a phone taps "Bật báo trận" on the tournament page /?giai=.
From then on the server pushes, once per match, when a referee calls one of that phone's
matches to a court, and when fewer matches wait before it than there are courts.

- One row per phone per tournament (`device_hash` = sha256(device key)[:16]). Which entries
  belong to the phone is worked out from the entries it registered; the key is not stored again.
- Only a phone that has an entry in the tournament can switch it on.
- The browser asks for permission only after the button is tapped (app.js pushSubscribe).
- No links in the notification but the tournament's own page; no adverts (AGENTS.md 4.6).
- Push is off until SMASHPAY_VAPID_PRIVATE_KEY is set on the server.
"""

import hashlib
import json
from datetime import date
from typing import Any, Dict, List, Optional, Set

from fastapi import APIRouter, Header, HTTPException, Request

import push_notify
from api.deps import _client_ip
from api.schemas import OpenTourPushIn
from database import db_cursor
from monetization import record_monetization_event, today_vn
from open_tour import alert_message, player_alerts
from rate_limit import SlidingWindowLimiter

router = APIRouter()

MAX_PER_TOUR = 600
SENT_KEEP = 80  # alert keys remembered per phone, so nothing is sent twice
LIVE_DAYS = 2  # a tournament spread over a weekend still gets alerts on day 2 and 3
CALL_TTL = 600
SOON_TTL = 1200
OFF = "Báo khi đóng trang chưa bật trên máy chủ."
_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)


def _hash(key: str) -> str:
    return hashlib.sha256(str(key or "").encode()).hexdigest()[:16]


def _device(key: Optional[str]) -> str:
    key = str(key or "").strip()
    if len(key) < 8:
        raise HTTPException(status_code=400, detail="Thiếu mã máy.")
    return _hash(key[:64])


def _tour(cur, token: str):
    from api.routes_open_tours import _public_tour

    return _public_tour(cur, token)


def _phone_entries(cur, tour_id: int) -> Dict[str, Set[int]]:
    """{device hash: entry ids registered from that phone}."""
    cur.execute(
        "SELECT id, device_key FROM open_tour_entries WHERE tour_id = ? AND device_key != ''",
        (tour_id,),
    )
    out: Dict[str, Set[int]] = {}
    for row in cur.fetchall():
        out.setdefault(_hash(row["device_key"]), set()).add(int(row["id"]))
    return out


def _mine(cur, tour_id: int, device: str):
    cur.execute("SELECT * FROM open_tour_push WHERE tour_id = ? AND device_hash = ?", (tour_id, device))
    return cur.fetchone()


@router.get("/api/public/open-tours/{token}/push")
def open_tour_push_me(token: str, x_device_key: Optional[str] = Header(default=None)):
    key = push_notify.public_key()
    with db_cursor() as cur:
        tour = _tour(cur, token)
        device = _device(x_device_key) if x_device_key and len(x_device_key.strip()) >= 8 else ""
        row = _mine(cur, int(tour["id"]), device) if device else None
        has_entry = bool(device) and bool(_phone_entries(cur, int(tour["id"])).get(device))
    return {
        "enabled": key is not None,
        "public_key": key,
        "subscribed": bool(row),
        "can": has_entry and tour["status"] != "finished",
        # T3: the Thông báo page names each tournament (both shown on the public page anyway)
        "title": tour["title"],
        "starts_on": tour["starts_on"],
    }


@router.post("/api/public/open-tours/{token}/push")
def open_tour_push_on(
    token: str, payload: OpenTourPushIn, request: Request, x_device_key: Optional[str] = Header(default=None)
):
    if not push_notify.enabled():
        raise HTTPException(status_code=503, detail=OFF)
    device = _device(x_device_key)
    if not push_notify.endpoint_ok(payload.endpoint):
        raise HTTPException(status_code=400, detail="Trình duyệt này chưa hỗ trợ báo đẩy.")
    if not _limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        tour = _tour(cur, token)
        tour_id = int(tour["id"])
        if tour["status"] == "finished":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc.")
        if not _phone_entries(cur, tour_id).get(device):
            raise HTTPException(status_code=403, detail="Máy này chưa có đăng ký nào trong giải — đăng ký thi đấu trước rồi bật báo.")
        had = _mine(cur, tour_id, device)
        cur.execute("DELETE FROM open_tour_push WHERE tour_id = ? AND (device_hash = ? OR endpoint = ?)", (tour_id, device, payload.endpoint))
        cur.execute("SELECT COUNT(*) AS n FROM open_tour_push WHERE tour_id = ?", (tour_id,))
        if int(cur.fetchone()["n"]) >= MAX_PER_TOUR:
            raise HTTPException(status_code=409, detail="Giải đã có quá nhiều máy bật báo.")
        cur.execute(
            "INSERT INTO open_tour_push (tour_id, device_hash, endpoint, p256dh, auth, sent) VALUES (?, ?, ?, ?, ?, ?)",
            (tour_id, device, payload.endpoint, payload.keys.p256dh, payload.keys.auth, had["sent"] if had else "[]"),
        )
        record_monetization_event(cur, "open_tour_push", "on", group_id=int(tour["group_id"]))
    return {"subscribed": True}


@router.delete("/api/public/open-tours/{token}/push")
def open_tour_push_off(token: str, x_device_key: Optional[str] = Header(default=None)):
    device = _device(x_device_key)
    with db_cursor() as cur:
        tour = _tour(cur, token)
        cur.execute("DELETE FROM open_tour_push WHERE tour_id = ? AND device_hash = ?", (int(tour["id"]), device))
    return {"subscribed": False}


def _rows(view: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Every match as the public page shows it, scheduled or not."""
    rows = []
    for ev in view["events"]:
        b = ev.get("bracket")
        if not b:
            continue
        for m in [x for g in b.get("groups") or [] for x in g["matches"]] + b["matches"]:
            rows.append({**m, "event_id": ev["id"], "event_name": ev["name"]})
    return rows


def _live(tour) -> bool:
    """Alerts only around the tournament days, never for scores typed in days later."""
    try:
        start = date.fromisoformat(str(tour["starts_on"] or "")[:10])
    except ValueError:
        return True
    return 0 <= (today_vn() - start).days <= LIVE_DAYS


def notify_tour(tour_id: int) -> int:
    """Run after a call or a score (a background task: the referee does not wait on the push
    services). Returns how many notifications went out."""
    if not push_notify.enabled():
        return 0
    from api.routes_open_tours import _view

    with db_cursor() as cur:
        cur.execute("SELECT * FROM open_tours WHERE id = ?", (tour_id,))
        tour = cur.fetchone()
        if not tour or tour["status"] == "finished" or not _live(tour):
            return 0
        cur.execute("SELECT * FROM open_tour_push WHERE tour_id = ?", (tour_id,))
        subs = [dict(r) for r in cur.fetchall()]
        if not subs:
            return 0
        view = _view(cur, tour, private=False)
        phones = _phone_entries(cur, tour_id)
    rows = _rows(view)
    url = f"/?giai={tour['token']}"
    sent = 0
    for sub in subs:
        mine = phones.get(sub["device_hash"])
        if not mine:
            continue
        try:
            done = [str(k) for k in json.loads(sub.get("sent") or "[]")]
        except ValueError:
            done = []
        todo = [a for a in player_alerts(rows, sorted(mine), view["courts"], view["match_minutes"]) if a["key"] not in done]
        if not todo:
            continue
        result = "ok"
        for alert in todo:
            call = alert["kind"] == "call"
            result = push_notify.send(
                sub, alert_message(alert, view["title"], url), ttl=CALL_TTL if call else SOON_TTL, urgency="high" if call else "normal"
            )
            if result != "ok":
                break
            done.append(alert["key"])
            sent += 1
        _after(sub, result, done)
    if sent:
        with db_cursor() as cur:
            record_monetization_event(cur, "open_tour_push", "sent", group_id=int(tour["group_id"]))
    return sent


def _after(sub: Dict[str, Any], result: str, done: List[str]) -> None:
    with db_cursor() as cur:
        if result == "gone":
            cur.execute("DELETE FROM open_tour_push WHERE id = ?", (sub["id"],))
        elif result == "error":
            cur.execute("UPDATE open_tour_push SET fails = fails + 1, sent = ? WHERE id = ?", (json.dumps(done[-SENT_KEEP:]), sub["id"]))
            cur.execute("DELETE FROM open_tour_push WHERE id = ? AND fails >= ?", (sub["id"], push_notify.MAX_FAILS))
        else:
            cur.execute("UPDATE open_tour_push SET fails = 0, sent = ? WHERE id = ?", (json.dumps(done[-SENT_KEEP:]), sub["id"]))
