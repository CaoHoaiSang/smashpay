"""Mang nhóm sang app trên màn hình chính (17/12/2026).

An iPhone keeps a home-screen app's storage apart from Safari's (and Zalo's / Facebook's
in-app browser keeps its own too), so a player who installed SmashPay used to open an empty
app and type the group code again. Now, before the player taps "Thêm vào MH chính" (or
"Mở bằng Safari / Chrome" inside Zalo), the page parks what this phone needs under a one-time
code and puts the code in the address the new icon / browser opens. That page takes it once.

- The code is 128-bit random; only sha256(code) is stored.
- Only keys from ALLOWED_KEYS are kept (group tokens, "bạn là ai", theme…), never the
  on-phone badminton profile (taste.js promises it never leaves the phone).
- `kind` "app": for the home-screen app, valid APP_DAYS, carries the phone's key (same phone).
  `kind` "browser": for another browser on the same phone, valid BROWSER_MINUTES, without the
  phone's key (a link anyone could send must not hand out a known phone key).
- Taking it clears the data at once; `used_at` stays so the Safari page stops offering to
  install. Rows are deleted a day after they expire.
"""

import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from api.deps import _client_ip
from database import db_cursor
from rate_limit import SlidingWindowLimiter

router = APIRouter()

APP_DAYS = 7
BROWSER_MINUTES = 15
MAX_VALUE = 20000
MAX_TOTAL = 64000
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
ALLOWED_KEYS = {
    "smashpay.groupToken",
    "smashpay.savedGroups",
    "smashpay.me",
    "smashpay.signupDevice",
    "smashpay.consent",
    "smashpay.aboutSeen",
    "smashpay.signupMine",
    "smashpay.signupProfile",
    "smashpay.openTourMine",
    "smashpay.openTourClub",
    "smashpay.theme",
    "smashpay.payMe",
    "smashpay.bankApp",
    "smashpay.ownerCodeSaved",
    "smashpay.ringSeen",
    "smashpay.streakSeen",
    "smashpay.matchLineup",
    "smashpay.rankView",
    "smashpay.quickSplit",
    "smashpay.refName",
    "smashpay.lastOpen",
}
PHONE_KEY = "smashpay.signupDevice"

_handoff_create_limiter = SlidingWindowLimiter(limit=12, window_seconds=3600)
_handoff_take_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)


class HandoffIn(BaseModel):
    kind: str = Field("app", max_length=10)
    data: Dict[str, str] = Field(default_factory=dict)
    url: str = Field("/", max_length=600)


class HandoffCodeIn(BaseModel):
    code: str = Field(..., max_length=80)


def ensure_table(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS app_handoffs (
            code_hash TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            payload TEXT,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT
        )
        """
    )


def _now() -> datetime:
    return datetime.now()


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _clean_url(url: str) -> str:
    # Only a path on this site: "/…", never "//host" or a scheme.
    url = str(url or "/").strip()
    if not url.startswith("/") or url.startswith("//") or "\\" in url or any(c in url for c in "\r\n\t"):
        return "/"
    return url


def _code_ok(code: str) -> bool:
    return bool(CODE_RE.match(str(code or "")))


@router.post("/api/handoff")
def create_handoff(
    body: HandoffIn,
    request: Request,
    x_smashpay_app: Optional[str] = Header(default=None),
):
    if x_smashpay_app != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không hợp lệ.")
    ip = _client_ip(request)
    if not _handoff_create_limiter.hit(ip):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    kind = "browser" if body.kind == "browser" else "app"
    data: Dict[str, str] = {}
    total = 0
    for key, value in body.data.items():
        if key not in ALLOWED_KEYS or not isinstance(value, str) or len(value) > MAX_VALUE:
            continue
        # The yes belongs to the phone key: without the key the other browser is asked itself.
        if kind == "browser" and key in (PHONE_KEY, "smashpay.consent"):
            continue
        total += len(key) + len(value)
        if total > MAX_TOTAL:
            raise HTTPException(status_code=413, detail="Dữ liệu quá lớn.")
        data[key] = value
    if not data:
        raise HTTPException(status_code=400, detail="Máy này chưa có gì để mang sang.")
    code = secrets.token_urlsafe(16)
    now = _now()
    expires = now + (timedelta(days=APP_DAYS) if kind == "app" else timedelta(minutes=BROWSER_MINUTES))
    payload = json.dumps({"data": data, "url": _clean_url(body.url)}, ensure_ascii=False)
    with db_cursor() as cur:
        ensure_table(cur)
        cur.execute("DELETE FROM app_handoffs WHERE expires_at < ?", ((now - timedelta(days=1)).isoformat(timespec="seconds"),))
        cur.execute(
            "INSERT INTO app_handoffs (code_hash, kind, payload, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
            (_hash(code), kind, payload, now.isoformat(timespec="seconds"), expires.isoformat(timespec="seconds")),
        )
    return {"code": code, "kind": kind, "expires_at": expires.isoformat(timespec="seconds")}


@router.post("/api/handoff/take")
def take_handoff(body: HandoffCodeIn, request: Request, x_smashpay_app: Optional[str] = Header(default=None)):
    if x_smashpay_app != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không hợp lệ.")
    ip = _client_ip(request)
    if not _handoff_take_limiter.hit(ip):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    gone = HTTPException(status_code=404, detail="Mã này đã dùng hoặc đã hết hạn.")
    if not _code_ok(body.code):
        raise gone
    now = _now().isoformat(timespec="seconds")
    with db_cursor() as cur:
        ensure_table(cur)
        cur.execute("SELECT * FROM app_handoffs WHERE code_hash = ?", (_hash(body.code),))
        row = cur.fetchone()
        if not row or row["used_at"] or not row["payload"] or row["expires_at"] < now:
            raise gone
        # spent at once, whatever the phone does with it
        cur.execute(
            "UPDATE app_handoffs SET payload = NULL, used_at = ? WHERE code_hash = ? AND used_at IS NULL",
            (now, row["code_hash"]),
        )
        if cur.rowcount != 1:
            raise gone
    out: Dict[str, Any] = json.loads(row["payload"])
    out["kind"] = row["kind"]
    return out


@router.post("/api/handoff/status")
def handoff_status(body: HandoffCodeIn):
    """For the Safari page that made the code: has the home-screen app opened with it yet?"""
    if not _code_ok(body.code):
        return {"used": False, "expired": True}
    with db_cursor() as cur:
        ensure_table(cur)
        cur.execute("SELECT used_at, expires_at FROM app_handoffs WHERE code_hash = ?", (_hash(body.code),))
        row = cur.fetchone()
    if not row:
        return {"used": False, "expired": True}
    return {"used": bool(row["used_at"]), "expired": row["expires_at"] < _now().isoformat(timespec="seconds")}


def reset_limiters() -> None:
    _handoff_create_limiter.clear()
    _handoff_take_limiter.clear()
