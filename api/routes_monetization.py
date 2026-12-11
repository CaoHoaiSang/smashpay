"""Public monetization config + event tracking, and the /#admin-stats admin API."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from api.deps import _client_ip, _event_limiter, _optional_group_id, require_admin, require_admin_write
from api.schemas import MonetizationConfigIn, MonetizationEventIn
from database import db_cursor
from monetization import (
    ALLOWED_EVENT_TYPES,
    admin_monetization_view,
    collect_admin_stats,
    load_monetization_config,
    record_monetization_event,
    reset_monetization_config,
    save_monetization_config,
)

router = APIRouter()


@router.get("/api/monetization/config")
def get_monetization_config():
    return load_monetization_config()


@router.post("/api/monetization/events")
def track_monetization_event(
    payload: MonetizationEventIn,
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    event_type = payload.event_type.strip()
    if event_type not in ALLOWED_EVENT_TYPES:
        raise HTTPException(status_code=400, detail="Loại sự kiện không hợp lệ.")
    if not _event_limiter.hit(_client_ip(request)):
        # Silently drop floods so stats stay meaningful; the UI never waits on this call.
        return {"ok": True, "throttled": True}
    group_id = _optional_group_id(authorization)
    with db_cursor() as cur:
        record_monetization_event(cur, event_type, payload.target_id, group_id=group_id)
    return {"ok": True}


@router.get("/api/admin/stats")
def get_admin_stats(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return collect_admin_stats(cur)


@router.get("/api/admin/monetization")
def get_admin_monetization(_: str = Depends(require_admin)):
    return admin_monetization_view()


@router.put("/api/admin/monetization")
def put_admin_monetization(payload: MonetizationConfigIn, _: str = Depends(require_admin_write)):
    try:
        save_monetization_config(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**admin_monetization_view(), "public": load_monetization_config()}


@router.delete("/api/admin/monetization")
def delete_admin_monetization(_: str = Depends(require_admin_write)):
    reset_monetization_config()
    return {**admin_monetization_view(), "public": load_monetization_config()}
