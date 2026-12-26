"""Public monetization config, event tracking, ad-slot requests, and the /#admin-stats admin API."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from api.deps import (
    _ad_request_limiter,
    _client_ip,
    _event_limiter,
    _optional_group_id,
    require_admin,
    require_admin_write,
)
from api import advisor_products, tiktok_feed, tiktok_links
from api.schemas import AdRequestIn, AdRequestStatusIn, MonetizationConfigIn, MonetizationEventIn
from database import db_cursor
from monetization import (
    ALLOWED_EVENT_TYPES,
    admin_monetization_view,
    collect_admin_stats,
    create_ad_request,
    list_ad_requests,
    load_monetization_config,
    record_monetization_event,
    reset_monetization_config,
    save_monetization_config,
    update_ad_request_status,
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


@router.post("/api/monetization/ad-requests")
def submit_ad_request(
    payload: AdRequestIn,
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    advertise = load_monetization_config().get("advertise")
    if not advertise:
        raise HTTPException(status_code=403, detail="Hiện chưa nhận đặt quảng cáo.")
    if payload.website.strip():
        # Honeypot filled in: a bot. Pretend it worked so it does not retry.
        return {"ok": True, "id": 0, "package": None, "transfer_note": ""}
    if not _ad_request_limiter.hit(_client_ip(request)):
        raise HTTPException(
            status_code=429,
            detail="Bạn đã gửi nhiều yêu cầu trong 1 giờ. Vui lòng thử lại sau hoặc liên hệ trực tiếp.",
        )
    group_id = _optional_group_id(authorization)
    with db_cursor() as cur:
        created = create_ad_request(
            cur,
            payload.shop_name,
            payload.contact,
            payload.package_id.strip(),
            payload.message,
            advertise,
        )
        record_monetization_event(cur, "ads_request", payload.package_id, group_id=group_id)
    return {"ok": True, **created}


@router.get("/api/admin/stats")
def get_admin_stats(request: Request, _: str = Depends(require_admin)):
    advised = {p["pkey"] for p in tiktok_links.products(advisor_products.catalog())}
    with db_cursor() as cur:
        stats = collect_admin_stats(cur)
        # Hôm nay → "Cần xử lý": TikTok Shop links in Tư vấn that are about to stop working.
        stats["config_status"]["tiktok_links"] = tiktok_links.counts(cur)
        stats["config_status"]["tiktok_links"]["queue"] = tiktok_feed.shops_waiting(cur, advised)  # shops, not listings
    # So the owner can check, after a deploy, that the per-IP limits see real addresses.
    stats["client_ip"] = _client_ip(request)
    return stats


@router.get("/api/admin/monetization")
def get_admin_monetization(_: str = Depends(require_admin)):
    return admin_monetization_view()


@router.put("/api/admin/monetization")
def put_admin_monetization(payload: MonetizationConfigIn, _: str = Depends(require_admin_write)):
    data = payload.model_dump()
    current = admin_monetization_view()["config"]
    sections = ("tip", "sponsor", "affiliates", "advertise", "social", "bank_offer", "pro", "advisor", "training", "site", "features", "partners")
    for section in sections:
        if data.get(section) is None:
            data[section] = current[section]
    try:
        save_monetization_config(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**admin_monetization_view(), "public": load_monetization_config()}


@router.delete("/api/admin/monetization")
def delete_admin_monetization(_: str = Depends(require_admin_write)):
    reset_monetization_config()
    return {**admin_monetization_view(), "public": load_monetization_config()}


@router.get("/api/admin/ad-requests")
def get_ad_requests(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return list_ad_requests(cur)


@router.patch("/api/admin/ad-requests/{request_id}")
def patch_ad_request(request_id: int, payload: AdRequestStatusIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        updated = update_ad_request_status(cur, request_id, payload.status, payload.sponsor_until)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu quảng cáo.")
    return updated
