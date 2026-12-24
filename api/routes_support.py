"""Hỏi Bông — the support chat (22/12/2026, mockups TC1–TC7, behind features.support_chat).

Player side (every phone, in a group or not; header X-Device-Key):
- `GET /api/support`: Bông's ready answers (support.ANSWERS + the owner's own) and this phone's
  messages. The phone matches what is typed by itself: nothing is sent before "Gửi".
- `POST /api/support/tickets`: a question for a person, a bug, an idea, a complaint, a scam
  report — with the picture and phone details the person chose to add.
- `POST …/{id}/messages`, `…/{id}/result {ok}`, `…/{id}/read`, `DELETE …/{id}`.

Owner side (/quan-tri → Hôm nay → Hỗ trợ): list, picture, reply, close, own answers.

A message is tied to the phone (sha256 of its device key), never to an account; the name is the
member name picked on the phone, checked against that phone's own group. SmashPay holds no money,
so nothing here changes a payment. Finished messages are deleted after support.KEEP_DAYS.
"""

import asyncio
import base64
import binascii
import re
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import support
from api.deps import _client_ip, _optional_group_id, require_admin, require_admin_write
from api.name_claims import device_hash as _hash_key
from api.routes_stories import clean_jpeg
from api.shuttle_alerts import now_vn
from database import DATA_DIR, db_cursor
from monetization import feature_on, record_monetization_event
from rate_limit import SlidingWindowLimiter

router = APIRouter()

PHOTOS = DATA_DIR / "support"
MAX_PHOTO_BYTES = 600_000
MAX_PHOTOS = 200  # on disk at once
MAX_WAITING = 5  # messages of one phone waiting for an answer
MAX_MESSAGES = 60  # in one thread
TEXT_MAX = 1000
SWEEP_SECONDS = 6 * 3600

_send_limiter = SlidingWindowLimiter(limit=10, window_seconds=3600)
_say_limiter = SlidingWindowLimiter(limit=60, window_seconds=3600)


class TicketIn(BaseModel):
    kind: str = Field(..., max_length=20)
    text: str = Field(..., max_length=TEXT_MAX)
    info: str = Field("", max_length=300)
    photo: str = Field("", max_length=900_000)  # base64 JPEG
    member_id: Optional[int] = None


class SayIn(BaseModel):
    text: str = Field(..., max_length=TEXT_MAX)


class ResultIn(BaseModel):
    ok: bool


class ReplyIn(BaseModel):
    text: str = Field(..., max_length=TEXT_MAX)
    fixed: bool = False


class AnswerIn(BaseModel):
    question: str = Field(..., max_length=160)
    answer: str = Field(..., max_length=TEXT_MAX)
    id: Optional[int] = None


def _stamp(when: Optional[datetime] = None) -> str:
    return (when or now_vn()).strftime("%Y-%m-%d %H:%M:%S")


def _clean(text: str, lines: bool = True) -> str:
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(text or "").replace("\r\n", "\n"))
    if not lines:
        return re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _phone(key: Optional[str]) -> str:
    key = str(key or "").strip()
    if not 16 <= len(key) <= 128:
        raise HTTPException(status_code=400, detail="Máy này chưa sẵn sàng. Tải lại trang rồi thử lại nhé.")
    return _hash_key(key)


def _from_app(request: Request) -> None:
    if request.headers.get("x-smashpay-app") != "1":
        raise HTTPException(status_code=403, detail="Chỉ gửi được từ trong app.")


# ---------- retention ----------
def _drop_photo(name: str) -> None:
    if name and re.fullmatch(r"[a-f0-9]{32}\.jpg", name):
        (PHOTOS / name).unlink(missing_ok=True)


def sweep(cur, now: Optional[datetime] = None) -> int:
    """Answered and silent for AUTO_CLOSE_DAYS → done; done for KEEP_DAYS → deleted, picture too."""
    now = now or now_vn()
    cur.execute(
        "UPDATE support_tickets SET status = 'done', closed_at = ?, unread = 0 WHERE status = 'answered' AND updated_at < ?",
        (_stamp(now), _stamp(now - timedelta(days=support.AUTO_CLOSE_DAYS))),
    )
    cur.execute(
        "SELECT id, photo FROM support_tickets WHERE status = 'done' AND closed_at != '' AND closed_at < ?",
        (_stamp(now - timedelta(days=support.KEEP_DAYS)),),
    )
    old = cur.fetchall()
    for row in old:
        cur.execute("DELETE FROM support_tickets WHERE id = ?", (row["id"],))
        _drop_photo(row["photo"])
    if PHOTOS.is_dir():
        cur.execute("SELECT photo FROM support_tickets WHERE photo != ''")
        kept = {r["photo"] for r in cur.fetchall()}
        for path in PHOTOS.glob("*.jpg"):
            if path.name not in kept:
                path.unlink(missing_ok=True)
    return len(old)


async def sweep_loop() -> None:
    while True:
        try:
            from api import routes_data  # Dữ liệu của bạn: proofs older than two years

            with db_cursor() as cur:
                sweep(cur)
                routes_data.sweep(cur)
        except Exception as exc:  # the next round tries again
            print(f"support sweep: {type(exc).__name__}")
        await asyncio.sleep(SWEEP_SECONDS)


# ---------- views ----------
def _messages(cur, ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
    out: Dict[int, List[Dict[str, Any]]] = {i: [] for i in ids}
    if ids:
        marks = ",".join("?" * len(ids))
        cur.execute(f"SELECT ticket_id, who, body, created_at FROM support_messages WHERE ticket_id IN ({marks}) ORDER BY id", ids)
        for r in cur.fetchall():
            out[int(r["ticket_id"])].append({"who": r["who"], "text": r["body"], "at": r["created_at"]})
    return out


def _mine(cur, phone: str) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM support_tickets WHERE device_hash = ? ORDER BY updated_at DESC, id DESC LIMIT 20", (phone,))
    rows = [dict(r) for r in cur.fetchall()]
    said = _messages(cur, [int(r["id"]) for r in rows])
    return [
        {
            "id": int(r["id"]),
            "kind": r["kind"],
            "status": r["status"],
            "fixed": bool(r["fixed"]),
            "unread": bool(r["unread"]),
            "photo": bool(r["photo"]),
            "at": r["created_at"],
            "messages": said[int(r["id"])],
        }
        for r in rows
    ]


def _own_answers(cur) -> List[Dict[str, Any]]:
    cur.execute("SELECT id, question, answer FROM support_answers ORDER BY id")
    return [{"id": int(r["id"]), "question": r["question"], "answer": r["answer"]} for r in cur.fetchall()]


def _ticket(cur, phone: str, ticket_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM support_tickets WHERE id = ? AND device_hash = ?", (ticket_id, phone))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy tin này trên máy của bạn. Có thể tin đã tự xoá.")
    return dict(row)


def _say(cur, ticket_id: int, who: str, text: str) -> None:
    cur.execute("SELECT COUNT(*) AS n FROM support_messages WHERE ticket_id = ?", (ticket_id,))
    if int(cur.fetchone()["n"]) >= MAX_MESSAGES:
        raise HTTPException(status_code=409, detail="Tin này dài quá rồi. Gửi một tin mới nhé.")
    cur.execute(
        "INSERT INTO support_messages (ticket_id, who, body, created_at) VALUES (?, ?, ?, ?)",
        (ticket_id, who, text, _stamp()),
    )


# ---------- player ----------
@router.get("/api/support")
def support_home(x_device_key: Optional[str] = Header(default=None)):
    on = feature_on("support_chat")
    phone = _phone(x_device_key)
    with db_cursor() as cur:
        answers = [
            {k: a[k] for k in ("id", "topic", "q", "also", "a", "go", "top") if k in a}
            for a in support.ANSWERS
            if not a.get("needs") or feature_on(a["needs"])
        ]
        own = [{"id": f"own{a['id']}", "topic": "", "q": a["question"], "also": [], "a": a["answer"]} for a in _own_answers(cur)]
        return {
            "enabled": on,
            "reply_days": support.REPLY_DAYS,
            "keep_days": support.KEEP_DAYS,
            "topics": support.TOPICS,
            "answers": own + answers,
            "tickets": _mine(cur, phone),
        }


@router.get("/api/support/mine")
def support_mine(x_device_key: Optional[str] = Header(default=None)):
    """For the bell and Cài đặt của bạn; the app only asks on a phone that sent something."""
    with db_cursor() as cur:
        return {"tickets": _mine(cur, _phone(x_device_key))}


def _save_photo(data: str) -> str:
    try:
        raw = base64.b64decode(data.split(",", 1)[-1], validate=True)
        if len(raw) > MAX_PHOTO_BYTES:
            raise ValueError("too big")
        jpeg, _, _ = clean_jpeg(raw)
    except (ValueError, binascii.Error):
        raise HTTPException(status_code=400, detail="Ảnh này không gửi được. Chọn ảnh khác, hoặc gửi không kèm ảnh.")
    PHOTOS.mkdir(parents=True, exist_ok=True)
    if sum(1 for _ in PHOTOS.glob("*.jpg")) >= MAX_PHOTOS:
        raise HTTPException(status_code=409, detail="Đang có quá nhiều ảnh chờ xem. Bỏ ảnh ra rồi gửi lại nhé.")
    name = f"{secrets.token_hex(16)}.jpg"
    (PHOTOS / name).write_bytes(jpeg)
    return name


@router.post("/api/support/tickets", status_code=201)
def send_ticket(
    payload: TicketIn,
    request: Request,
    x_device_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    _from_app(request)
    if not feature_on("support_chat"):
        raise HTTPException(status_code=403, detail="Hỏi Bông đang tạm nghỉ. Bạn thử lại sau nhé.")
    if payload.kind not in support.KINDS:
        raise HTTPException(status_code=400, detail="Chọn lại loại tin nhé.")
    text = _clean(payload.text)
    if len(text) < 3:
        raise HTTPException(status_code=400, detail="Bạn viết thêm vài chữ nhé.")
    phone = _phone(x_device_key)
    if not _send_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn gửi nhiều tin quá. Một tiếng nữa gửi tiếp nhé.")
    group_id = _optional_group_id(authorization)
    photo = ""
    try:
        with db_cursor() as cur:
            cur.execute("BEGIN IMMEDIATE")
            # the same words again within two minutes = a second tap, not a second message
            cur.execute(
                """
                SELECT t.id FROM support_tickets t JOIN support_messages m ON m.ticket_id = t.id
                WHERE t.device_hash = ? AND t.kind = ? AND m.body = ? AND t.created_at >= ? LIMIT 1
                """,
                (phone, payload.kind, text, _stamp(now_vn() - timedelta(minutes=2))),
            )
            again = cur.fetchone()
            if again:
                return {"id": int(again["id"]), "tickets": _mine(cur, phone)}
            cur.execute("SELECT COUNT(*) AS n FROM support_tickets WHERE device_hash = ? AND status = 'open'", (phone,))
            if int(cur.fetchone()["n"]) >= MAX_WAITING:
                raise HTTPException(status_code=409, detail=f"Bạn đang có {MAX_WAITING} tin chờ trả lời. Viết thêm vào một tin cũ nhé.")
            name = ""
            if group_id and payload.member_id:
                cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (payload.member_id, group_id))
                row = cur.fetchone()
                name = row["name"] if row else ""
            if payload.photo:
                photo = _save_photo(payload.photo)
            now = _stamp()
            cur.execute(
                """
                INSERT INTO support_tickets (kind, device_hash, from_group, name, info, photo, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (payload.kind, phone, group_id, name, _clean(payload.info, lines=False), photo, now, now),
            )
            ticket_id = int(cur.lastrowid)
            _say(cur, ticket_id, "player", text)
            record_monetization_event(cur, "support", payload.kind)
            return {"id": ticket_id, "tickets": _mine(cur, phone)}
    except Exception:
        _drop_photo(photo)
        raise


@router.post("/api/support/tickets/{ticket_id}/messages")
def say_more(ticket_id: int, payload: SayIn, request: Request, x_device_key: Optional[str] = Header(default=None)):
    _from_app(request)
    phone = _phone(x_device_key)
    text = _clean(payload.text)
    if not text:
        raise HTTPException(status_code=400, detail="Bạn chưa viết gì.")
    if not _say_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn viết nhiều quá. Nghỉ một chút rồi gửi tiếp nhé.")
    with db_cursor() as cur:
        _ticket(cur, phone, ticket_id)
        _say(cur, ticket_id, "player", text)
        cur.execute(
            "UPDATE support_tickets SET status = 'open', closed_at = '', unread = 0, updated_at = ? WHERE id = ?",
            (_stamp(), ticket_id),
        )
        return {"tickets": _mine(cur, phone)}


@router.post("/api/support/tickets/{ticket_id}/result")
def say_result(ticket_id: int, payload: ResultIn, request: Request, x_device_key: Optional[str] = Header(default=None)):
    """"Hết lỗi chưa?" — Hết rồi: done. Vẫn còn: back to the owner."""
    _from_app(request)
    phone = _phone(x_device_key)
    with db_cursor() as cur:
        row = _ticket(cur, phone, ticket_id)
        if row["status"] == "answered":
            if payload.ok:
                cur.execute(
                    "UPDATE support_tickets SET status = 'done', closed_at = ?, unread = 0 WHERE id = ?", (_stamp(), ticket_id)
                )
            else:
                _say(cur, ticket_id, "player", "Vẫn còn lỗi." if row["kind"] == "bug" else "Mình vẫn chưa rõ.")
                cur.execute(
                    "UPDATE support_tickets SET status = 'open', fixed = 0, unread = 0, updated_at = ? WHERE id = ?",
                    (_stamp(), ticket_id),
                )
            record_monetization_event(cur, "support", "ok" if payload.ok else "not_ok")
        return {"tickets": _mine(cur, phone)}


@router.post("/api/support/tickets/{ticket_id}/read")
def mark_read(ticket_id: int, request: Request, x_device_key: Optional[str] = Header(default=None)):
    _from_app(request)
    phone = _phone(x_device_key)
    with db_cursor() as cur:
        cur.execute("UPDATE support_tickets SET unread = 0 WHERE id = ? AND device_hash = ?", (ticket_id, phone))
        return {"tickets": _mine(cur, phone)}


@router.delete("/api/support/tickets/{ticket_id}")
def delete_ticket(ticket_id: int, request: Request, x_device_key: Optional[str] = Header(default=None)):
    """The person takes their message back: words and picture are gone at once."""
    _from_app(request)
    phone = _phone(x_device_key)
    with db_cursor() as cur:
        row = _ticket(cur, phone, ticket_id)
        cur.execute("DELETE FROM support_tickets WHERE id = ?", (ticket_id,))
        tickets = _mine(cur, phone)
    _drop_photo(row["photo"])
    return {"tickets": tickets}


# ---------- owner (/quan-tri → Hôm nay → Hỗ trợ) ----------
_LINK = re.compile(r"[?&](tra|dk|quy|giai)=([A-Za-z0-9_-]{6,64})")
_LINK_GROUP = {
    "tra": "SELECT group_id FROM sessions WHERE pay_token = ?",
    "dk": "SELECT group_id FROM signups WHERE token = ?",
    "quy": "SELECT group_id FROM fund_settings WHERE share_token = ?",
    "giai": "SELECT group_id FROM open_tours WHERE token = ?",
}


def _reported_group(cur, texts: List[str]) -> Optional[Dict[str, Any]]:
    """A scam report usually pastes the link it got: which group is behind it."""
    for text in texts:
        for kind, token in _LINK.findall(text):
            cur.execute(_LINK_GROUP[kind], (token,))
            row = cur.fetchone()
            if row:
                cur.execute("SELECT id, name FROM groups WHERE id = ?", (row["group_id"],))
                group = cur.fetchone()
                if group:
                    return {"id": int(group["id"]), "name": group["name"]}
    return None


def _admin_view(cur) -> Dict[str, Any]:
    cur.execute(
        """
        SELECT t.*, g.name AS group_name FROM support_tickets t LEFT JOIN groups g ON g.id = t.from_group
        WHERE t.status = 'open' OR t.updated_at >= ? ORDER BY t.updated_at
        """,
        (_stamp(now_vn() - timedelta(days=support.KEEP_DAYS + support.AUTO_CLOSE_DAYS)),),
    )
    rows = [dict(r) for r in cur.fetchall()]
    said = _messages(cur, [int(r["id"]) for r in rows])
    late = _stamp(now_vn() - timedelta(days=support.REPLY_DAYS))
    items = []
    for r in rows:
        msgs = said[int(r["id"])]
        mine = [m["text"] for m in msgs if m["who"] == "player"]
        items.append(
            {
                "id": int(r["id"]),
                "kind": r["kind"],
                "status": r["status"],
                "fixed": bool(r["fixed"]),
                "name": r["name"],
                "group_id": r["from_group"],
                "group_name": r["group_name"] or "",
                "info": r["info"],
                "photo": bool(r["photo"]),
                "at": r["created_at"],
                "updated_at": r["updated_at"],
                "late": r["status"] == "open" and r["updated_at"] < late,
                "messages": msgs,
                "about": _reported_group(cur, mine) if r["kind"] in ("scam", "complaint") else None,
            }
        )
    # A scam report first, then whoever has waited longest; answered ones newest first.
    waiting = sorted((i for i in items if i["status"] == "open"), key=lambda i: (i["kind"] != "scam", i["updated_at"]))
    rest = sorted((i for i in items if i["status"] != "open"), key=lambda i: i["updated_at"], reverse=True)
    own = _own_answers(cur)
    since = _stamp(now_vn() - timedelta(days=support.MISS_DAYS))
    asked = [
        {"text": said[int(r["id"])][0]["text"], "who": r["device_hash"]}
        for r in rows
        if r["kind"] == "ask" and r["created_at"] >= since and said[int(r["id"])]
    ]
    return {
        "enabled": feature_on("support_chat"),
        "reply_days": support.REPLY_DAYS,
        "keep_days": support.KEEP_DAYS,
        "items": waiting + rest,
        "waiting": len(waiting),
        "misses": support.group_misses(asked, [a["question"] for a in own])[:10],
        "answers": own,
        "ready": [{"q": a["q"], "a": a["a"].replace("**", "")} for a in support.ANSWERS],
    }


@router.get("/api/admin/support")
def admin_support(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        sweep(cur)
        return _admin_view(cur)


@router.get("/api/admin/support/{ticket_id}/photo")
def admin_support_photo(ticket_id: int, _: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT photo FROM support_tickets WHERE id = ?", (ticket_id,))
        row = cur.fetchone()
    name = row["photo"] if row else ""
    path = PHOTOS / name
    if not name or not path.is_file():
        raise HTTPException(status_code=404, detail="Tin này không có ảnh.")
    return Response(
        path.read_bytes(),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'"},
    )


def _admin_ticket(cur, ticket_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy tin này. Có thể người gửi vừa xoá.")
    return dict(row)


@router.post("/api/admin/support/{ticket_id}/reply")
def admin_reply(ticket_id: int, payload: ReplyIn, _: str = Depends(require_admin_write)):
    text = _clean(payload.text)
    if not text:
        raise HTTPException(status_code=400, detail="Bạn chưa viết câu trả lời.")
    with db_cursor() as cur:
        row = _admin_ticket(cur, ticket_id)
        _say(cur, ticket_id, "team", text)
        cur.execute(
            "UPDATE support_tickets SET status = 'answered', fixed = ?, unread = 1, updated_at = ?, closed_at = '' WHERE id = ?",
            (1 if payload.fixed and row["kind"] == "bug" else 0, _stamp(), ticket_id),
        )
        return _admin_view(cur)


@router.post("/api/admin/support/{ticket_id}/close")
def admin_close(ticket_id: int, _: str = Depends(require_admin_write)):
    """Nothing to answer (spam, a thank-you): done, no message to the person."""
    with db_cursor() as cur:
        _admin_ticket(cur, ticket_id)
        cur.execute(
            "UPDATE support_tickets SET status = 'done', closed_at = ?, updated_at = ? WHERE id = ?", (_stamp(), _stamp(), ticket_id)
        )
        return _admin_view(cur)


@router.post("/api/admin/support/answers")
def admin_save_answer(payload: AnswerIn, _: str = Depends(require_admin_write)):
    question, answer = _clean(payload.question, lines=False), _clean(payload.answer)
    if len(question) < 5 or len(answer) < 5:
        raise HTTPException(status_code=400, detail="Viết đủ câu hỏi và câu trả lời nhé.")
    with db_cursor() as cur:
        if payload.id:
            cur.execute(
                "UPDATE support_answers SET question = ?, answer = ?, updated_at = ? WHERE id = ?",
                (question, answer, _stamp(), payload.id),
            )
            if not cur.rowcount:
                raise HTTPException(status_code=404, detail="Không thấy câu này.")
        else:
            cur.execute("SELECT COUNT(*) AS n FROM support_answers")
            if int(cur.fetchone()["n"]) >= 200:
                raise HTTPException(status_code=409, detail="Đã có 200 câu. Xoá bớt câu cũ trước nhé.")
            cur.execute(
                "INSERT INTO support_answers (question, answer, updated_at) VALUES (?, ?, ?)", (question, answer, _stamp())
            )
        return _admin_view(cur)


@router.delete("/api/admin/support/answers/{answer_id}")
def admin_delete_answer(answer_id: int, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("DELETE FROM support_answers WHERE id = ?", (answer_id,))
        return _admin_view(cur)
