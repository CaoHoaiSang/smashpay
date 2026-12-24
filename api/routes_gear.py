"""GET / PUT /api/profile/gear — the logged-in person's own Tủ đồ (helpers: api/gear.py).

No login → GET says so, PUT 403. PUT carries the `rev` the phone last saw: another phone saved in
between → 409 with the newer list, nothing is overwritten.
"""

from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api import gear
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


@router.get("/api/profile/gear")
def get_gear(request: Request) -> Dict[str, Any]:
    account_id = login_account_id(request)
    if not account_id:
        return {"logged_in": False}
    with db_cursor() as cur:
        return {"logged_in": True, **gear.read(cur, int(account_id))}


@router.put("/api/profile/gear")
def put_gear(body: GearIn, request: Request):
    if request.headers.get("x-smashpay-app") != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới lưu tủ đồ vào tài khoản được.")
    if not _write_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thao tác nhiều quá, thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        cur.execute("BEGIN IMMEDIATE")
        now = gear.read(cur, int(account_id))
        if body.rev != now["rev"]:
            return JSONResponse(status_code=409, content={"detail": "Tủ đồ vừa đổi ở máy khác.", "gear": {"logged_in": True, **now}})
        gear.write(cur, int(account_id), [i.model_dump() for i in body.items], body.every, now_vn_text())
        return {"logged_in": True, **gear.read(cur, int(account_id))}
