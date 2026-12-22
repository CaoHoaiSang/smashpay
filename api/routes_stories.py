"""Tin của nhóm (17/12/2026, owner approved mockups s1–s5: "làm cả đăng ảnh").

A player posts one square photo + one line for the group, like Locket. Only phones in the
group see it, and it is gone after STORY_HOURS. Others can drop an app icon (fire / cup) or
reply; a reply goes to the poster alone, never to the whole group.

- The photo is a JPEG the phone drew on a canvas (no location data there); the server checks
  it is a JPEG and still drops every APP1–APP15 / comment segment (EXIF, GPS, XMP) before it
  stores it, outside the database, under DATA_DIR/stories/<group>/.
- A photo is served only to a phone of the same group (Authorization header), never by a
  public address.
- Who posted / viewed / reacted is the group access token's phone (sha256(token)[:16]) plus
  the name the phone chose ("Bạn là ai"). A name a logged-in player owns (name_claims) posts
  only from that player's own login.
- The poster or the host removes a story at once (photo file deleted too); expired stories and
  their files are swept on every write.
"""

import base64
import binascii
import hashlib
import secrets
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import data_rights as dr
from api import consents, name_claims
from api.deps import _client_ip, login_account_id, require_access
from api.shuttle_alerts import now_vn
from database import DATA_DIR, db_cursor
from monetization import record_monetization_event
from rate_limit import SlidingWindowLimiter

router = APIRouter()

STORY_HOURS = 24
MAX_PHOTO_BYTES = 900_000
MAX_SIDE = 4096
MAX_PER_PHONE = 5  # alive at once, per phone per group
MAX_PER_GROUP = 40
CAPTION_MAX = 60
REPLY_MAX = 200
REACTIONS = ("fire", "cup")
STORIES_DIR = DATA_DIR / "stories"

_story_post_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_story_act_limiter = SlidingWindowLimiter(limit=240, window_seconds=600)
_last_orphan_sweep = [0.0]


class StoryIn(BaseModel):
    member_id: int
    caption: str = Field("", max_length=200)
    photo: str = Field(..., max_length=1_300_000)  # base64 JPEG


class StoryActIn(BaseModel):
    member_id: Optional[int] = None
    kind: str = Field("", max_length=10)
    text: str = Field("", max_length=600)


_tables_ready = [False]


def ensure_tables(cur) -> None:
    if _tables_ready[0]:
        return
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS group_stories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            caption TEXT NOT NULL DEFAULT '',
            photo TEXT NOT NULL,
            width INTEGER NOT NULL DEFAULT 0,
            height INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_group_stories_group ON group_stories(group_id, expires_at);
        CREATE TABLE IF NOT EXISTS story_views (
            story_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            member_id INTEGER,
            viewed_at TEXT NOT NULL,
            PRIMARY KEY (story_id, device_hash),
            FOREIGN KEY (story_id) REFERENCES group_stories(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS story_reactions (
            story_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            member_id INTEGER,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (story_id, device_hash, kind),
            FOREIGN KEY (story_id) REFERENCES group_stories(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS story_replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            member_id INTEGER,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (story_id) REFERENCES group_stories(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_story_replies_story ON story_replies(story_id);
        """
    )
    # "Ghim lên hồ sơ" (17/12/2026, owner approved mockup d1): the poster keeps a story on their
    # own profile past the 24 hours. The group stops seeing it at expires_at all the same.
    cur.execute("PRAGMA table_info(group_stories)")
    cols = {row[1] for row in cur.fetchall()}
    if "pinned_at" not in cols:
        cur.execute("ALTER TABLE group_stories ADD COLUMN pinned_at TEXT DEFAULT NULL")
    if "pinned_account" not in cols:
        cur.execute("ALTER TABLE group_stories ADD COLUMN pinned_account INTEGER DEFAULT NULL")
    # DL7 (22/12/2026): "Có ảnh của tôi" hides a Tin from the group until a host has looked at it.
    # hidden_at = when; kept_at = a host said it may stay, after which one more report does not
    # hide it again (nobody can switch other people's Tin off by reporting them over and over).
    for column in ("hidden_at", "kept_at"):
        if column not in cols:
            cur.execute(f"ALTER TABLE group_stories ADD COLUMN {column} TEXT DEFAULT NULL")
    cur.execute(
        """CREATE TABLE IF NOT EXISTS story_reports (
            story_id INTEGER NOT NULL REFERENCES group_stories(id) ON DELETE CASCADE,
            group_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL,
            settled_at TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (story_id, device_hash)
        )"""
    )
    _tables_ready[0] = True


# ---------- JPEG ----------
_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def clean_jpeg(raw: bytes) -> Tuple[bytes, int, int]:
    """A JPEG without its APP1–APP15 and comment segments (EXIF, GPS, XMP, ICC…), plus its size.
    Raises ValueError for anything that is not a plain JPEG."""
    if len(raw) < 64 or not raw.startswith(b"\xff\xd8"):
        raise ValueError("not a jpeg")
    out = bytearray(b"\xff\xd8")
    i, n, width, height = 2, len(raw), 0, 0
    while i < n:
        if raw[i] != 0xFF:
            raise ValueError("bad marker")
        while i < n and raw[i] == 0xFF:
            i += 1
        if i >= n:
            raise ValueError("truncated")
        marker = raw[i]
        i += 1
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            out += bytes((0xFF, marker))
            continue
        if marker == 0xD9:
            raise ValueError("no image data")
        if i + 2 > n:
            raise ValueError("truncated")
        size = int.from_bytes(raw[i : i + 2], "big")
        if size < 2 or i + size > n:
            raise ValueError("bad segment")
        seg = raw[i : i + size]
        if marker in _SOF and size >= 7:
            height = int.from_bytes(seg[3:5], "big")
            width = int.from_bytes(seg[5:7], "big")
        if not (0xE1 <= marker <= 0xEF or marker == 0xFE):
            out += bytes((0xFF, marker)) + seg
        i += size
        if marker == 0xDA:
            rest = raw[i:]
            if not rest.rstrip(b"\x00").endswith(b"\xff\xd9"):
                raise ValueError("truncated scan")
            out += rest
            if not (16 <= width <= MAX_SIDE and 16 <= height <= MAX_SIDE):
                raise ValueError("bad size")
            return bytes(out), width, height
    raise ValueError("no scan")


# ---------- helpers ----------
def _stamp(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _phone(access: Dict[str, Any]) -> str:
    return hashlib.sha256(str(access["token"]).encode()).hexdigest()[:16]


def _photo_path(group_id: int, name: str) -> Path:
    return STORIES_DIR / str(int(group_id)) / name


def _remove_file(group_id: int, name: str) -> None:
    try:
        _photo_path(group_id, name).unlink(missing_ok=True)
    except OSError:
        pass


def sweep(cur) -> None:
    """Expired stories go, with their photo files — unless the person who holds the name pinned
    the story to their profile (and still holds that name)."""
    now = _stamp(now_vn())
    cur.execute(
        """
        SELECT s.id, s.group_id, s.photo FROM group_stories s
        WHERE s.expires_at <= ?
          AND (s.pinned_at IS NULL OR NOT EXISTS (
                SELECT 1 FROM name_claims c WHERE c.member_id = s.member_id AND c.group_id = s.group_id
                AND c.account_id = s.pinned_account AND c.status = 'approved'))
        """,
        (now,),
    )
    gone = cur.fetchall()
    for row in gone:
        _remove_file(row["group_id"], row["photo"])
    if gone:
        cur.execute(f"DELETE FROM group_stories WHERE id IN ({','.join('?' * len(gone))})", [r["id"] for r in gone])
    # Files whose row is gone another way (a deleted group, a deleted member): once an hour.
    if time.monotonic() - _last_orphan_sweep[0] < 3600 or not STORIES_DIR.exists():
        return
    _last_orphan_sweep[0] = time.monotonic()
    cur.execute("SELECT group_id, photo FROM group_stories")
    alive = {(int(r["group_id"]), r["photo"]) for r in cur.fetchall()}
    for folder in STORIES_DIR.iterdir():
        if not folder.is_dir() or not folder.name.isdigit():
            continue
        gid = int(folder.name)
        for f in folder.iterdir():
            if (gid, f.name) not in alive:
                try:
                    f.unlink()
                except OSError:
                    pass
        try:
            next(folder.iterdir())
        except StopIteration:
            shutil.rmtree(folder, ignore_errors=True)


def _member(cur, group_id: int, member_id: Optional[int]) -> Optional[Dict[str, Any]]:
    if not member_id:
        return None
    cur.execute("SELECT id, name FROM members WHERE id = ? AND group_id = ?", (int(member_id), group_id))
    row = cur.fetchone()
    return dict(row) if row else None


def _story(cur, group_id: int, story_id: int) -> Dict[str, Any]:
    cur.execute(
        "SELECT * FROM group_stories WHERE id = ? AND group_id = ? AND expires_at > ?",
        (story_id, group_id, _stamp(now_vn())),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Tin này đã hết hạn hoặc đã gỡ.")
    return dict(row)


def _limited(limiter: SlidingWindowLimiter, request: Request) -> None:
    if not limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Chậm lại chút nhé, thử lại sau ít phút.")


# ---------- routes ----------
@router.get("/api/stories")
def list_stories(access: Dict[str, Any] = Depends(require_access)):
    gid = int(access["group_id"])
    phone = _phone(access)
    host = access.get("role") == "owner"
    with db_cursor() as cur:
        ensure_tables(cur)
        sweep(cur)
        cur.execute(
            """
            SELECT s.*, m.name AS member_name FROM group_stories s JOIN members m ON m.id = s.member_id
            WHERE s.group_id = ? AND s.expires_at > ? AND (s.hidden_at IS NULL OR s.device_hash = ?)
              AND NOT EXISTS (SELECT 1 FROM story_reports r WHERE r.story_id = s.id AND r.device_hash = ?)
            ORDER BY s.created_at, s.id
            """,
            (gid, _stamp(now_vn()), phone, phone),
        )
        stories = [dict(r) for r in cur.fetchall()]
        ids = [s["id"] for s in stories]
        views: Dict[int, List[Dict[str, Any]]] = {}
        reacts: Dict[int, List[Dict[str, Any]]] = {}
        replies: Dict[int, List[Dict[str, Any]]] = {}
        if ids:
            marks = ",".join("?" * len(ids))
            cur.execute(
                f"""SELECT v.*, m.name FROM story_views v LEFT JOIN members m ON m.id = v.member_id
                    WHERE v.story_id IN ({marks}) ORDER BY v.viewed_at""",
                ids,
            )
            for r in cur.fetchall():
                views.setdefault(r["story_id"], []).append(dict(r))
            cur.execute(f"SELECT * FROM story_reactions WHERE story_id IN ({marks})", ids)
            for r in cur.fetchall():
                reacts.setdefault(r["story_id"], []).append(dict(r))
            cur.execute(
                f"""SELECT r.*, m.name FROM story_replies r LEFT JOIN members m ON m.id = r.member_id
                    WHERE r.story_id IN ({marks}) ORDER BY r.created_at, r.id""",
                ids,
            )
            for r in cur.fetchall():
                replies.setdefault(r["story_id"], []).append(dict(r))
    now = now_vn()
    people: Dict[int, Dict[str, Any]] = {}
    for s in stories:
        mine = s["device_hash"] == phone
        sid = s["id"]
        seen_by = views.get(sid, [])
        others = [v for v in seen_by if v["device_hash"] != s["device_hash"]]
        names: List[str] = []
        for v in others:
            if v.get("name") and v["name"] not in names:
                names.append(v["name"])
        rs = reacts.get(sid, [])
        item = {
            "id": sid,
            "caption": s["caption"],
            "created_at": s["created_at"],
            "minutes_ago": max(0, int((now - datetime.strptime(s["created_at"], "%Y-%m-%d %H:%M:%S")).total_seconds() // 60)),
            "width": s["width"],
            "height": s["height"],
            "mine": mine,
            "seen": mine or any(v["device_hash"] == phone for v in seen_by),
            "viewers": [] if s["hidden_at"] else names,  # a hidden Tin: one name here would tell who spoke up
            "viewer_count": len(others),
            "reactions": {k: sum(1 for r in rs if r["kind"] == k) for k in REACTIONS},
            "reacted": {k: any(r["kind"] == k and r["device_hash"] == phone for r in rs) for k in REACTIONS},
            # a reply is the poster's to read; the one who wrote it sees their own
            "replies": [
                {"id": r["id"], "name": r.get("name") or "Ai đó", "text": r["text"], "at": r["created_at"], "mine": r["device_hash"] == phone}
                for r in replies.get(sid, [])
                if mine or r["device_hash"] == phone
            ],
            "can_delete": mine or host,
            "hidden": bool(s["hidden_at"]),  # only the poster ever sees this one: a host is looking at it
        }
        p = people.setdefault(s["member_id"], {"member_id": s["member_id"], "name": s["member_name"], "mine": False, "stories": []})
        p["stories"].append(item)
        p["mine"] = p["mine"] or mine
    out = []
    for p in people.values():
        p["unseen"] = any(not st["seen"] for st in p["stories"])
        p["latest"] = p["stories"][-1]["created_at"]
        out.append(p)
    alive_mine = sum(1 for s in stories if s["device_hash"] == phone)
    return {"people": out, "hours": STORY_HOURS, "left": max(0, MAX_PER_PHONE - alive_mine)}


@router.post("/api/stories")
def post_story(body: StoryIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _limited(_story_post_limiter, request)
    gid = int(access["group_id"])
    phone = _phone(access)
    caption = " ".join(str(body.caption or "").split())[:CAPTION_MAX]
    try:
        raw = base64.b64decode(body.photo.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="Ảnh không đọc được.")
    if len(raw) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Ảnh quá lớn.")
    try:
        photo, width, height = clean_jpeg(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Chỉ đăng được ảnh JPEG.")
    with db_cursor() as cur:
        ensure_tables(cur)
        consents.ensure_adult(cur, request)
        sweep(cur)
        member = _member(cur, gid, body.member_id)
        if not member:
            raise HTTPException(status_code=400, detail="Chọn tên của bạn trong nhóm trước.")
        claim = name_claims.approved_for_member(cur, gid, member["id"])
        if claim and claim.get("account_id") != login_account_id(request):
            raise HTTPException(status_code=403, detail="Tên này đã có người giữ. Đăng nhập đúng tài khoản để đăng tin.")
        now = now_vn()
        cur.execute("SELECT COUNT(*) AS n FROM group_stories WHERE group_id = ? AND device_hash = ? AND expires_at > ?", (gid, phone, _stamp(now)))
        if cur.fetchone()["n"] >= MAX_PER_PHONE:
            raise HTTPException(status_code=409, detail=f"Mỗi máy giữ tối đa {MAX_PER_PHONE} tin cùng lúc. Xoá bớt tin cũ nhé.")
        cur.execute("SELECT COUNT(*) AS n FROM group_stories WHERE group_id = ? AND expires_at > ?", (gid, _stamp(now)))
        if cur.fetchone()["n"] >= MAX_PER_GROUP:
            raise HTTPException(status_code=409, detail="Nhóm đang có nhiều tin quá. Đợi tin cũ hết hạn nhé.")
        name = f"{secrets.token_hex(12)}.jpg"
        folder = STORIES_DIR / str(gid)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(photo)
        cur.execute(
            """INSERT INTO group_stories (group_id, member_id, device_hash, caption, photo, width, height, created_at, expires_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (gid, member["id"], phone, caption, name, width, height, _stamp(now), _stamp(now + timedelta(hours=STORY_HOURS))),
        )
        story_id = cur.lastrowid
        record_monetization_event(cur, "story", "post", group_id=gid)
    return {"id": story_id, "expires_in_hours": STORY_HOURS}


@router.get("/api/stories/{story_id}/photo")
def story_photo(story_id: int, access: Dict[str, Any] = Depends(require_access)):
    gid = int(access["group_id"])
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
    if story["hidden_at"] and access.get("role") != "owner" and story["device_hash"] != _phone(access):
        raise HTTPException(status_code=404, detail="Tin này đang được Trưởng nhóm xem lại.")
    path = _photo_path(gid, story["photo"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Ảnh không còn.")
    return Response(
        path.read_bytes(),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/api/stories/{story_id}/view")
def view_story(story_id: int, body: StoryActIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _limited(_story_act_limiter, request)
    gid = int(access["group_id"])
    phone = _phone(access)
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
        if story["device_hash"] == phone:
            return {"ok": True}
        member = _member(cur, gid, body.member_id)
        cur.execute(
            """INSERT INTO story_views (story_id, device_hash, member_id, viewed_at) VALUES (?, ?, ?, ?)
               ON CONFLICT(story_id, device_hash) DO UPDATE SET member_id = COALESCE(excluded.member_id, story_views.member_id)""",
            (story_id, phone, member["id"] if member else None, _stamp(now_vn())),
        )
    return {"ok": True}


@router.post("/api/stories/{story_id}/react")
def react_story(story_id: int, body: StoryActIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _limited(_story_act_limiter, request)
    if body.kind not in REACTIONS:
        raise HTTPException(status_code=400, detail="Biểu tượng không hợp lệ.")
    gid = int(access["group_id"])
    phone = _phone(access)
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
        if story["device_hash"] == phone:
            raise HTTPException(status_code=400, detail="Đây là tin của bạn.")
        member = _member(cur, gid, body.member_id)
        cur.execute("DELETE FROM story_reactions WHERE story_id = ? AND device_hash = ? AND kind = ?", (story_id, phone, body.kind))
        on = cur.rowcount == 0
        if on:
            cur.execute(
                "INSERT INTO story_reactions (story_id, device_hash, member_id, kind, created_at) VALUES (?, ?, ?, ?, ?)",
                (story_id, phone, member["id"] if member else None, body.kind, _stamp(now_vn())),
            )
        cur.execute("SELECT kind, COUNT(*) AS n FROM story_reactions WHERE story_id = ? GROUP BY kind", (story_id,))
        counts = {k: 0 for k in REACTIONS}
        for r in cur.fetchall():
            counts[r["kind"]] = r["n"]
    return {"on": on, "reactions": counts}


@router.post("/api/stories/{story_id}/reply")
def reply_story(story_id: int, body: StoryActIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _limited(_story_act_limiter, request)
    text = " ".join(str(body.text or "").split())[:REPLY_MAX]
    if not text:
        raise HTTPException(status_code=400, detail="Viết vài chữ trước nhé.")
    gid = int(access["group_id"])
    phone = _phone(access)
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
        if story["device_hash"] == phone:
            raise HTTPException(status_code=400, detail="Đây là tin của bạn.")
        member = _member(cur, gid, body.member_id)
        cur.execute("SELECT COUNT(*) AS n FROM story_replies WHERE story_id = ? AND device_hash = ?", (story_id, phone))
        if cur.fetchone()["n"] >= 20:
            raise HTTPException(status_code=429, detail="Bạn đã trả lời tin này nhiều rồi.")
        cur.execute(
            "INSERT INTO story_replies (story_id, device_hash, member_id, text, created_at) VALUES (?, ?, ?, ?, ?)",
            (story_id, phone, member["id"] if member else None, text, _stamp(now_vn())),
        )
    return {"ok": True}


@router.delete("/api/stories/{story_id}")
def delete_story(story_id: int, access: Dict[str, Any] = Depends(require_access)):
    gid = int(access["group_id"])
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
        if story["device_hash"] != _phone(access) and access.get("role") != "owner":
            raise HTTPException(status_code=403, detail="Chỉ người đăng hoặc chủ nhóm gỡ được tin này.")
        cur.execute("DELETE FROM group_stories WHERE id = ?", (story_id,))
        _remove_file(gid, story["photo"])
    return {"ok": True}


# ---------- DL7: báo cáo Tin ----------
@router.post("/api/stories/{story_id}/report")
def report_story(story_id: int, body: StoryActIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """The Tin leaves the reporter's phone at once. "Có ảnh của tôi" hides it from the whole group
    until a host has looked. The poster is never told who reported it."""
    _limited(_story_act_limiter, request)
    gid = int(access["group_id"])
    phone = _phone(access)
    if body.kind not in dr.REPORT_REASONS:
        raise HTTPException(status_code=400, detail="Chọn lý do báo cáo nhé.")
    with db_cursor() as cur:
        ensure_tables(cur)
        story = _story(cur, gid, story_id)
        if story["device_hash"] == phone:
            raise HTTPException(status_code=400, detail="Tin của bạn thì bấm Xoá tin là xong.")
        cur.execute(
            """INSERT INTO story_reports (story_id, group_id, device_hash, reason, created_at) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(story_id, device_hash) DO NOTHING""",
            (story_id, gid, phone, body.kind, _stamp(now_vn())),
        )
        hide = body.kind == "me" and not story["kept_at"]
        if hide:
            cur.execute("UPDATE group_stories SET hidden_at = COALESCE(hidden_at, ?) WHERE id = ?", (_stamp(now_vn()), story_id))
        record_monetization_event(cur, "story", f"report_{body.kind}", group_id=gid)
    return {"ok": True, "hidden_for_all": hide}


def reported(cur, group_id: int, phone: str = "") -> List[Dict[str, Any]]:
    """What the hosts still have to look at. Their own Tin is left out: another host decides."""
    ensure_tables(cur)
    cur.execute(
        """SELECT s.id, s.caption, s.hidden_at, s.device_hash, m.name, r.reason FROM story_reports r
           JOIN group_stories s ON s.id = r.story_id JOIN members m ON m.id = s.member_id
           WHERE r.group_id = ? AND r.settled_at = '' AND s.expires_at > ? ORDER BY r.created_at""",
        (group_id, _stamp(now_vn())),
    )
    out: Dict[int, Dict[str, Any]] = {}
    for r in cur.fetchall():
        if phone and r["device_hash"] == phone:
            continue
        item = out.setdefault(r["id"], {"id": r["id"], "name": r["name"], "caption": r["caption"], "hidden": bool(r["hidden_at"]), "reasons": []})
        label = dr.REPORT_REASONS.get(r["reason"], "")
        if label and label not in item["reasons"]:
            item["reasons"].append(label)
    return list(out.values())


def settle_report(cur, group_id: int, story_id: int, keep: bool, access: Dict[str, Any]) -> None:
    ensure_tables(cur)
    story = _story(cur, group_id, story_id)
    if not keep:
        cur.execute("DELETE FROM group_stories WHERE id = ?", (story_id,))
        _remove_file(group_id, story["photo"])
        return
    if story["device_hash"] == _phone(access):
        raise HTTPException(status_code=403, detail="Tin này do máy bạn đăng: gỡ thì được, còn để lại thì nhờ Trưởng nhóm hoặc Phó nhóm khác xem.")
    now = _stamp(now_vn())
    cur.execute("UPDATE group_stories SET hidden_at = NULL, kept_at = ? WHERE id = ?", (now, story_id))
    cur.execute("UPDATE story_reports SET settled_at = ? WHERE story_id = ?", (now, story_id))


def reset_limiters() -> None:
    _story_post_limiter.clear()
    _story_act_limiter.clear()
