"""Phiên trang quản trị (Đợt 6.1): unlock with the key once, then an httpOnly cookie.

The browser never stores the key. Sessions end after 30 minutes without use, or after
30 days when "Nhớ máy này" was ticked; "Khóa" ends this one, "Đăng xuất mọi máy" ends all,
and a new key on the server ends every old one.
"""

import hmac
import secrets
import time
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.deps import (
    ADMIN_COOKIE,
    ADMIN_COOKIE_PATH,
    ADMIN_IDLE_SECONDS,
    ADMIN_REMEMBER_SECONDS,
    MIN_ADMIN_KEY_LEN_FOR_WRITE,
    _client_ip,
    admin_lockout,
    admin_session,
    admin_session_id,
    record_admin_failure,
    require_admin,
)
from database import db_cursor
from monetization import get_admin_key

router = APIRouter()


class AdminUnlockIn(BaseModel):
    key: str = Field(default="", max_length=400)
    remember: bool = False


def _secure(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "") or request.url.scheme
    return proto.split(",")[0].strip() == "https"


def _set_cookie(response, request: Request, token: str, remember: bool) -> None:
    response.set_cookie(
        ADMIN_COOKIE,
        token,
        max_age=ADMIN_REMEMBER_SECONDS if remember else None,
        path=ADMIN_COOKIE_PATH,
        httponly=True,
        secure=_secure(request),
        samesite="strict",
    )


def _clear_cookie(response, request: Request) -> None:
    response.delete_cookie(ADMIN_COOKIE, path=ADMIN_COOKIE_PATH, httponly=True, secure=_secure(request), samesite="strict")


def _status(row: Dict[str, Any], key: str) -> Dict[str, Any]:
    return {
        "active": True,
        "remember": bool(row["remember"]),
        "idle_seconds": ADMIN_IDLE_SECONDS,
        "expires_at": int(float(row["expires_at"])),
        "can_write": len(key) >= MIN_ADMIN_KEY_LEN_FOR_WRITE,
    }


@router.get("/api/admin/session")
def admin_session_status(request: Request):
    key = get_admin_key()
    token = request.cookies.get(ADMIN_COOKIE)
    row = admin_session(token, key) if key else None
    if row:
        return _status(row, key)
    response = JSONResponse({"active": False, "configured": bool(key)})
    if token:
        _clear_cookie(response, request)
    return response


@router.post("/api/admin/session")
def admin_unlock(payload: AdminUnlockIn, request: Request):
    key = get_admin_key()
    if not key:
        return JSONResponse({"detail": "Chưa cấu hình biến môi trường SMASHPAY_ADMIN_KEY trên máy chủ."}, status_code=503)
    ip = _client_ip(request)
    locked = admin_lockout(ip)
    if locked:
        return JSONResponse(locked, status_code=429, headers={"Retry-After": str(locked["retry_after"])})
    typed = (payload.key or "").strip()
    if not typed:
        return JSONResponse({"detail": "Chưa dán khóa quản trị."}, status_code=400)
    if not hmac.compare_digest(typed.encode(), key.encode()):
        left = record_admin_failure(ip)
        detail = (
            f"Khóa không đúng. Còn {left} lần thử."
            if left
            else "Khóa không đúng. Sai 5 lần rồi, chờ 1 phút rồi thử lại."
        )
        return JSONResponse({"detail": detail, "attempts_left": left}, status_code=403)
    token = secrets.token_urlsafe(32)
    now = time.time()
    # Without "Nhớ máy này" the 30-minute idle rule ends it; 12 hours is only a ceiling.
    expires = now + (ADMIN_REMEMBER_SECONDS if payload.remember else 12 * 3600)
    with db_cursor() as cur:
        # Tidy: drop rows past their end or idle too long.
        cur.execute(
            "DELETE FROM admin_sessions WHERE expires_at < ? OR (remember = 0 AND last_seen < ?)",
            (now, now - ADMIN_IDLE_SECONDS),
        )
        cur.execute(
            "INSERT INTO admin_sessions (id, created_at, last_seen, expires_at, remember) VALUES (?, ?, ?, ?, ?)",
            (admin_session_id(key, token), now, now, expires, 1 if payload.remember else 0),
        )
    response = JSONResponse(_status({"remember": payload.remember, "expires_at": expires}, key))
    _set_cookie(response, request, token, payload.remember)
    return response


@router.delete("/api/admin/session")
def admin_lock(request: Request):
    """Khóa: end this browser's session (always succeeds, even when it had already ended)."""
    key = get_admin_key()
    token = request.cookies.get(ADMIN_COOKIE)
    if key and token:
        with db_cursor() as cur:
            cur.execute("DELETE FROM admin_sessions WHERE id = ?", (admin_session_id(key, token),))
    response = JSONResponse({"ok": True})
    _clear_cookie(response, request)
    return response


@router.post("/api/admin/sessions/revoke-all")
def admin_lock_everywhere(request: Request, _: str = Depends(require_admin)):
    """Đăng xuất mọi máy: every session, this one included."""
    with db_cursor() as cur:
        cur.execute("DELETE FROM admin_sessions")
        n = cur.rowcount
    response = JSONResponse({"ok": True, "ended": n})
    _clear_cookie(response, request)
    return response
