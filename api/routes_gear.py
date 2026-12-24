"""What a logged-in person keeps with the account and only they see (helpers: api/gear.py).

GET / PUT / DELETE /api/profile/gear  — Tủ đồ. PUT carries the `rev` the phone last saw: another
    phone saved in between → 409 with the newer list, nothing is overwritten.
GET / PUT / DELETE /api/profile/taste — the play style saved in Tư vấn; the last save wins.
DELETE = "không lưu theo tài khoản nữa": the phone keeps its own copy. No login → GET says so,
writes 403. Turning one on or off is written in the consent book for this phone (GD4).
"""

from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api import consents, gear
from api.deps import _client_ip, login_account_id
from api.money_log import now_vn_text
from database import db_cursor
from rate_limit import SlidingWindowLimiter

router = APIRouter()
_write_limiter = SlidingWindowLimiter(limit=120, window_seconds=3600)


def reset_limiters() -> None:
    _write_limiter.clear()


class GearItemIn(BaseModel):
    id: str = Field(..., max_length=40)
    kind: str = Field(..., max_length=10)
    name: str = Field("", max_length=200)
    strings: str = Field("", max_length=200)
    tension: float = 0
    since: str = Field("", max_length=20)
    snooze: float = 0
    broken: bool = False


class GearIn(BaseModel):
    items: List[GearItemIn] = Field(default_factory=list, max_length=gear.MAX_ITEMS)
    every: Dict[str, int] = Field(default_factory=dict, max_length=6)
    rev: int = 0


class TasteIn(BaseModel):
    values: Dict[str, str] = Field(default_factory=dict, max_length=20)
    at: str = Field("", max_length=10)
    via: str = Field("", max_length=8)


def _writer(request: Request) -> int:
    if request.headers.get("x-smashpay-app") != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới lưu vào tài khoản được.")
    if not _write_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thao tác nhiều quá, thử lại sau ít phút nhé.")
    return int(account_id)


@router.get("/api/profile/gear")
def get_gear(request: Request) -> Dict[str, Any]:
    account_id = login_account_id(request)
    if not account_id:
        return {"logged_in": False}
    with db_cursor() as cur:
        return {"logged_in": True, **gear.read(cur, int(account_id))}


@router.put("/api/profile/gear")
def put_gear(body: GearIn, request: Request):
    account_id = _writer(request)
    with db_cursor() as cur:
        cur.execute("BEGIN IMMEDIATE")
        now = gear.read(cur, account_id)
        if body.rev != now["rev"]:
            return JSONResponse(status_code=409, content={"detail": "Tủ đồ vừa đổi ở máy khác.", "gear": {"logged_in": True, **now}})
        gear.write(cur, account_id, [i.model_dump() for i in body.items], body.every, now_vn_text())
        consents.note_switch(cur, request, "gear", True)
        return {"logged_in": True, **gear.read(cur, account_id)}


@router.delete("/api/profile/gear")
def drop_gear(request: Request) -> Dict[str, Any]:
    account_id = _writer(request)
    with db_cursor() as cur:
        gear.drop(cur, account_id)
        consents.note_switch(cur, request, "gear", False)
        return {"logged_in": True, **gear.read(cur, account_id)}


@router.get("/api/profile/taste")
def get_taste(request: Request) -> Dict[str, Any]:
    account_id = login_account_id(request)
    if not account_id:
        return {"logged_in": False}
    with db_cursor() as cur:
        return {"logged_in": True, **gear.read_taste(cur, int(account_id))}


@router.put("/api/profile/taste")
def put_taste(body: TasteIn, request: Request) -> Dict[str, Any]:
    account_id = _writer(request)
    with db_cursor() as cur:
        gear.write_taste(cur, account_id, body.model_dump(), now_vn_text())
        consents.note_switch(cur, request, "taste", True)
        return {"logged_in": True, **gear.read_taste(cur, account_id)}


@router.delete("/api/profile/taste")
def drop_taste(request: Request) -> Dict[str, Any]:
    account_id = _writer(request)
    with db_cursor() as cur:
        gear.drop_taste(cur, account_id)
        consents.note_switch(cur, request, "taste", False)
        return {"logged_in": True, **gear.read_taste(cur, account_id)}
