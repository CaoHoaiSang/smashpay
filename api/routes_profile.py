"""Avatars and "Hồ sơ của tôi" (17/12/2026, owner approved mockups a0–a5). Helpers: api/profiles.py.

- GET/PUT /api/profile, POST/DELETE/GET /api/profile/photo — the logged-in person's own profile
  (cookie + X-SmashPay-App on writes; no login → 403, never 401, so the app keeps its group).
- POST/DELETE/GET /api/profile/cover — their own 16:9 cover photo (ảnh bìa, mockups d1–d5); a
  drawn cover is just PUT /api/profile {cover}.
- GET /api/profile/stories (+ /{id}/photo), POST /api/profile/stories/{id}/pin, DELETE
  /api/profile/stories/{id} — "Tin của bạn": stories posted under names they hold.
- PUT /api/members/{id}/avatar — a character for a name: any phone of the group while nobody
  holds the name; once a logged-in person holds it, only that person (their profile avatar).
- POST /api/members/{id}/photo-hidden — the host takes a profile photo off a name in this group.
- GET /api/members/{id}/photo — the photo of a held name, to phones of the same group only.
"""

import base64
import binascii
import secrets
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api import profiles
from api.deps import _client_ip, login_account_id, require_access, require_owner
from api.money_log import now_vn_text
from api import routes_stories
from api.routes_stories import clean_jpeg
from api.shuttle_alerts import now_vn
from database import db_cursor
from monetization import record_monetization_event
from rate_limit import SlidingWindowLimiter

router = APIRouter()

APP_HEADER = "x-smashpay-app"
PHOTO_MAX_BYTES = 200_000
PHOTO_MIN_SIDE = 96
PHOTO_MAX_SIDE = 1024
COVER_MAX_BYTES = 400_000
COVER_MIN_WIDTH = 320
COVER_MAX_WIDTH = 1600
AREA_MAX = 40
INTRO_MAX = 80

_profile_write_limiter = SlidingWindowLimiter(limit=60, window_seconds=3600)
_photo_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)


def reset_limiters() -> None:
    _profile_write_limiter.clear()
    _photo_limiter.clear()


class ProfileIn(BaseModel):
    avatar: str = Field("", max_length=20)
    level: str = Field("", max_length=4)
    plays: List[str] = Field(default_factory=list, max_length=3)
    area: str = Field("", max_length=120)
    free_time: Dict[str, List[str]] = Field(default_factory=dict)  # {"slots": ["T6:sang", ...]}
    gender: Optional[str] = Field(None, max_length=2)  # None = keep (a phone on the older app)
    intro: str = Field("", max_length=300)
    share_stats: bool = True
    cover: str = Field("", max_length=20)


class PhotoIn(BaseModel):
    photo: str = Field(..., max_length=300_000)  # base64 JPEG


class CoverIn(BaseModel):
    photo: str = Field(..., max_length=560_000)  # base64 JPEG, 16:9


class PinIn(BaseModel):
    pinned: bool = True


class AvatarIn(BaseModel):
    avatar: str = Field("", max_length=20)


class HiddenIn(BaseModel):
    hidden: bool = True


def _login(request: Request, write: bool = True) -> int:
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới có hồ sơ được.")
    return int(account_id)


def _limited(limiter: SlidingWindowLimiter, request: Request) -> None:
    if not limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thao tác nhiều quá, thử lại sau ít phút nhé.")


def _view(cur, account_id: int) -> Dict[str, Any]:
    from api import name_claims

    who = name_claims.person(cur, account_id)
    profile = profiles.profile_row(cur, account_id)
    return {
        "logged_in": True,
        "name": who.get("name") or "",
        "hint": who.get("hint") or "",
        "provider": who.get("provider") or "",
        "profile": profiles.public_fields(profile),
        "has_profile": profile is not None,
        "facts": profiles.facts(cur, account_id),
        "held": len(profiles._claimed(cur, account_id)),
    }


@router.get("/api/profile")
def get_profile(request: Request):
    account_id = login_account_id(request)
    if not account_id:
        return {"logged_in": False}
    with db_cursor() as cur:
        return _view(cur, int(account_id))


@router.put("/api/profile")
def put_profile(body: ProfileIn, request: Request):
    account_id = _login(request)
    _limited(_profile_write_limiter, request)
    level = body.level if body.level in profiles.LEVELS else ""
    with db_cursor() as cur:
        before = profiles.ensure_profile(cur, account_id)
        gender = profiles.clean_gender(before.get("gender") if body.gender is None else body.gender)
        cur.execute(
            """
            UPDATE account_profiles SET avatar = ?, level = ?, plays = ?, area = ?, free_time = ?, intro = ?,
                   share_stats = ?, cover = ?, gender = ?, updated_at = ? WHERE account_id = ?
            """,
            (
                profiles.clean_avatar(body.avatar),
                level,
                profiles.clean_plays(body.plays),
                profiles.one_line(body.area, AREA_MAX),
                profiles.clean_free_time(body.free_time),
                profiles.one_line(body.intro, INTRO_MAX),
                1 if body.share_stats else 0,
                profiles.clean_cover(body.cover),
                gender,
                now_vn_text(),
                account_id,
            ),
        )
        record_monetization_event(cur, "profile", "save", None)
        return _view(cur, account_id)


@router.post("/api/profile/photo")
def put_photo(body: PhotoIn, request: Request):
    account_id = _login(request)
    _limited(_photo_limiter, request)
    try:
        raw = base64.b64decode(body.photo.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="Ảnh không đọc được.")
    if len(raw) > PHOTO_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Ảnh lớn quá.")
    try:
        photo, width, height = profiles_clean(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Chỉ nhận ảnh JPEG vuông.")
    name = f"{secrets.token_hex(12)}.jpg"
    with db_cursor() as cur:
        old = profiles.ensure_profile(cur, account_id).get("photo") or ""
        path = profiles.photo_path(account_id, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(photo)
        cur.execute(
            "UPDATE account_profiles SET photo = ?, photo_at = ?, updated_at = ? WHERE account_id = ?",
            (name, now_vn_text(), now_vn_text(), account_id),
        )
        # A new photo is a fresh start for reports about the old one.
        cur.execute("DELETE FROM profile_photo_reports WHERE account_id = ?", (account_id,))
        record_monetization_event(cur, "profile", "photo", None)
        result = _view(cur, account_id)
    profiles.remove_photo(account_id, old)
    return result


def profiles_clean(raw: bytes):
    photo, width, height = clean_jpeg(raw)
    if width != height or not (PHOTO_MIN_SIDE <= width <= PHOTO_MAX_SIDE):
        raise ValueError("not a square avatar")
    return photo, width, height


@router.delete("/api/profile/photo")
def delete_photo(request: Request):
    account_id = _login(request)
    with db_cursor() as cur:
        profile = profiles.profile_row(cur, account_id) or {}
        cur.execute("UPDATE account_profiles SET photo = '', photo_at = '', updated_at = ? WHERE account_id = ?", (now_vn_text(), account_id))
        result = _view(cur, account_id)
    profiles.remove_photo(account_id, profile.get("photo") or "")
    return result


def _jpeg(path) -> Response:
    return Response(
        path.read_bytes(),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/api/profile/photo")
def get_own_photo(request: Request):
    account_id = _login(request, write=False)
    with db_cursor() as cur:
        profile = profiles.profile_row(cur, account_id) or {}
    path = profiles.photo_path(account_id, profile.get("photo") or "x") if profile.get("photo") else None
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Chưa có ảnh.")
    return _jpeg(path)


# ---------- avatars of names in a group ----------
def _member(cur, group_id: int, member_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM members WHERE id = ? AND group_id = ?", (member_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy tên này trong nhóm.")
    return dict(row)


@router.put("/api/members/{member_id}/avatar")
def set_member_avatar(member_id: int, body: AvatarIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _limited(_profile_write_limiter, request)
    gid = int(access["group_id"])
    code = profiles.clean_avatar(body.avatar)
    with db_cursor() as cur:
        _member(cur, gid, member_id)
        cur.execute(
            "SELECT account_id FROM name_claims WHERE group_id = ? AND member_id = ? AND status = 'approved'",
            (gid, member_id),
        )
        holder = cur.fetchone()
        if holder:
            me = login_account_id(request) if request.headers.get(APP_HEADER) == "1" else None
            if not me or int(me) != int(holder["account_id"]):
                raise HTTPException(status_code=403, detail="Tên này đã có người giữ — chỉ người đó đổi ảnh đại diện.")
            profiles.ensure_profile(cur, int(me))
            cur.execute("UPDATE account_profiles SET avatar = ?, updated_at = ? WHERE account_id = ?", (code, now_vn_text(), int(me)))
        cur.execute("UPDATE members SET avatar = ? WHERE id = ?", (code, member_id))
        record_monetization_event(cur, "profile", "avatar", gid)
        face = profiles.member_faces(cur, gid).get(member_id)
        return {"ok": True, "avatar": face["avatar"] if face else code, "photo_v": face["photo_v"] if face else ""}


@router.post("/api/members/{member_id}/photo-hidden")
def hide_member_photo(member_id: int, body: HiddenIn, access: Dict[str, Any] = Depends(require_owner)):
    gid = int(access["group_id"])
    with db_cursor() as cur:
        _member(cur, gid, member_id)
        cur.execute("UPDATE members SET photo_hidden = ? WHERE id = ?", (1 if body.hidden else 0, member_id))
        record_monetization_event(cur, "profile", "photo_hidden" if body.hidden else "photo_shown", gid)
    return {"ok": True, "hidden": body.hidden}


@router.get("/api/members/{member_id}/photo")
def member_photo(member_id: int, access: Dict[str, Any] = Depends(require_access)):
    gid = int(access["group_id"])
    with db_cursor() as cur:
        path = profiles.member_photo_file(cur, gid, member_id)
    if not path:
        raise HTTPException(status_code=404, detail="Tên này chưa có ảnh.")
    return _jpeg(path)


# ---------- ảnh bìa: the person's own 16:9 photo ----------
def cover_clean(raw: bytes):
    photo, width, height = clean_jpeg(raw)
    if not (COVER_MIN_WIDTH <= width <= COVER_MAX_WIDTH) or abs(width * 9 - height * 16) > width // 20:
        raise ValueError("not a 16:9 cover")
    return photo, width, height


@router.post("/api/profile/cover")
def put_cover(body: CoverIn, request: Request):
    account_id = _login(request)
    _limited(_photo_limiter, request)
    try:
        raw = base64.b64decode(body.photo.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="Ảnh không đọc được.")
    if len(raw) > COVER_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Ảnh lớn quá.")
    try:
        photo, _w, _h = cover_clean(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Chỉ nhận ảnh JPEG khổ 16:9.")
    name = f"c{secrets.token_hex(12)}.jpg"
    with db_cursor() as cur:
        old = profiles.ensure_profile(cur, account_id).get("cover_photo") or ""
        path = profiles.photo_path(account_id, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(photo)
        cur.execute(
            "UPDATE account_profiles SET cover_photo = ?, cover_at = ?, updated_at = ? WHERE account_id = ?",
            (name, now_vn_text(), now_vn_text(), account_id),
        )
        cur.execute("DELETE FROM profile_photo_reports WHERE account_id = ?", (account_id,))
        record_monetization_event(cur, "profile", "cover_photo", None)
        result = _view(cur, account_id)
    profiles.remove_photo(account_id, old)
    return result


@router.delete("/api/profile/cover")
def delete_cover(request: Request):
    account_id = _login(request)
    with db_cursor() as cur:
        profile = profiles.profile_row(cur, account_id) or {}
        cur.execute("UPDATE account_profiles SET cover_photo = '', cover_at = '', updated_at = ? WHERE account_id = ?", (now_vn_text(), account_id))
        result = _view(cur, account_id)
    profiles.remove_photo(account_id, profile.get("cover_photo") or "")
    return result


@router.get("/api/profile/cover")
def get_own_cover(request: Request):
    account_id = _login(request, write=False)
    with db_cursor() as cur:
        profile = profiles.profile_row(cur, account_id) or {}
    path = profiles.photo_path(account_id, profile["cover_photo"]) if profile.get("cover_photo") else None
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Chưa có ảnh bìa.")
    return _jpeg(path)


# ---------- "Tin của bạn" ----------
def _stamp_now() -> str:
    return now_vn().strftime("%Y-%m-%d %H:%M:%S")


def _own_story(cur, account_id: int, story_id: int) -> Dict[str, Any]:
    for row in profiles.own_stories(cur, account_id, _stamp_now()):
        if int(row["id"]) == int(story_id):
            return row
    raise HTTPException(status_code=404, detail="Tin này đã hết hạn hoặc đã gỡ.")


def _own_story_extras(cur, ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """Who saw each Tin (names, not the poster's own phone), the icons and every reply."""
    out: Dict[int, Dict[str, Any]] = {}
    if not ids:
        return out
    marks = ",".join("?" * len(ids))
    for sid in ids:
        out[int(sid)] = {"viewers": [], "reactions": {k: 0 for k in routes_stories.REACTIONS}, "replies": []}
    cur.execute(
        f"""SELECT v.story_id, m.name FROM story_views v
            JOIN group_stories s ON s.id = v.story_id
            LEFT JOIN members m ON m.id = v.member_id
            WHERE v.story_id IN ({marks}) AND v.device_hash != s.device_hash ORDER BY v.viewed_at""",
        ids,
    )
    for r in cur.fetchall():
        names = out[int(r["story_id"])]["viewers"]
        if r["name"] and r["name"] not in names:
            names.append(r["name"])
    cur.execute(f"SELECT story_id, kind, COUNT(*) AS n FROM story_reactions WHERE story_id IN ({marks}) GROUP BY story_id, kind", ids)
    for r in cur.fetchall():
        if r["kind"] in out[int(r["story_id"])]["reactions"]:
            out[int(r["story_id"])]["reactions"][r["kind"]] = int(r["n"])
    cur.execute(
        f"""SELECT r.id, r.story_id, r.text, r.created_at, m.name FROM story_replies r
            LEFT JOIN members m ON m.id = r.member_id WHERE r.story_id IN ({marks}) ORDER BY r.created_at, r.id""",
        ids,
    )
    for r in cur.fetchall():
        out[int(r["story_id"])]["replies"].append({"id": r["id"], "name": r["name"] or "Ai đó", "text": r["text"], "at": r["created_at"]})
    return out


@router.get("/api/profile/stories")
def list_own_stories(request: Request):
    account_id = _login(request, write=False)
    now = now_vn()
    with db_cursor() as cur:
        routes_stories.ensure_tables(cur)
        routes_stories.sweep(cur)
        rows = profiles.own_stories(cur, account_id, now.strftime("%Y-%m-%d %H:%M:%S"))
        extra = _own_story_extras(cur, [r["id"] for r in rows])
    out = []
    for r in rows:
        alive = r["expires_at"] > now.strftime("%Y-%m-%d %H:%M:%S")
        left = 0
        if alive:
            left = max(0, int((datetime.strptime(r["expires_at"], "%Y-%m-%d %H:%M:%S") - now.replace(tzinfo=None)).total_seconds() // 3600))
        out.append(
            {
                "id": r["id"],
                "group_name": r["group_name"],
                "caption": r["caption"],
                "created_at": r["created_at"],
                "alive": alive,
                "hours_left": left,
                "pinned": bool(r["pinned_at"]),
                "views": int(r["views"] or 0),
                "v": str(r["photo"]).split(".", 1)[0][:12],
                # L3 (19/12/2026): the poster sees on the profile what Thành tích shows them.
                **extra.get(int(r["id"]), {"viewers": [], "reactions": {k: 0 for k in routes_stories.REACTIONS}, "replies": []}),
            }
        )
    return {"stories": out, "max_pins": profiles.MAX_PINS}


@router.get("/api/profile/stories/{story_id}/photo")
def own_story_photo(story_id: int, request: Request):
    account_id = _login(request, write=False)
    with db_cursor() as cur:
        routes_stories.ensure_tables(cur)
        row = _own_story(cur, account_id, story_id)
    path = routes_stories._photo_path(int(row["group_id"]), row["photo"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Ảnh không còn.")
    return _jpeg(path)


@router.post("/api/profile/stories/{story_id}/pin")
def pin_own_story(story_id: int, body: PinIn, request: Request):
    account_id = _login(request)
    _limited(_profile_write_limiter, request)
    with db_cursor() as cur:
        routes_stories.ensure_tables(cur)
        row = _own_story(cur, account_id, story_id)
        if body.pinned:
            if row["expires_at"] <= _stamp_now():
                raise HTTPException(status_code=409, detail="Tin này đã hết 24 giờ, không ghim được nữa.")
            cur.execute("SELECT COUNT(*) AS n FROM group_stories WHERE pinned_account = ? AND pinned_at IS NOT NULL AND id != ?", (account_id, story_id))
            if int(cur.fetchone()["n"]) >= profiles.MAX_PINS:
                raise HTTPException(status_code=409, detail=f"Ghim tối đa {profiles.MAX_PINS} Tin. Bỏ ghim một Tin khác trước nhé.")
            cur.execute("UPDATE group_stories SET pinned_at = ?, pinned_account = ? WHERE id = ?", (_stamp_now(), account_id, story_id))
        else:
            cur.execute("UPDATE group_stories SET pinned_at = NULL, pinned_account = NULL WHERE id = ?", (story_id,))
        record_monetization_event(cur, "profile", "pin" if body.pinned else "unpin", int(row["group_id"]))
    return {"ok": True, "pinned": body.pinned}


@router.delete("/api/profile/stories/{story_id}")
def delete_own_story(story_id: int, request: Request):
    account_id = _login(request)
    with db_cursor() as cur:
        routes_stories.ensure_tables(cur)
        row = _own_story(cur, account_id, story_id)
        cur.execute("DELETE FROM group_stories WHERE id = ?", (story_id,))
    routes_stories._remove_file(int(row["group_id"]), row["photo"])
    return {"ok": True}
