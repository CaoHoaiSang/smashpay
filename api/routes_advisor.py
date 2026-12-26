"""Badminton advisor (/#tu-van): racket + string picks from a few answers. Public, no group needed."""

import threading

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse

import practice_gear
from advisor import recommend, recommend_gear, shop_search_url, wrap_link
from api import advisor_images as images
from api import advisor_products as products
from api import tiktok_feed
from api import tiktok_links as tiktok
from api.deps import _advisor_limiter, _client_ip, require_admin, require_admin_write
from api.schemas import (
    AdvisorFeedSettingsIn,
    AdvisorGearIn,
    AdvisorImageBrandIn,
    AdvisorImageRemoveIn,
    AdvisorProductReviewIn,
    AdvisorRacketIn,
    AdvisorTikTokDecisionIn,
    AdvisorTikTokShopIn,
    AdvisorTikTokLinkIn,
    AdvisorTikTokSettingsIn,
)
from database import db_cursor
from monetization import advisor_settings, feature_on, training_settings
from training import catalog

router = APIRouter()


def _switch_on(key: str, label: str) -> None:
    """Admin "run now" buttons of parts that have never run for real (rà 20/12/2026)."""
    if not feature_on(key):
        raise HTTPException(status_code=409, detail=f"Công tắc “{label}” đang tắt — bật ở Cài đặt → Công tắc trước.")


def _advisor_gate(request: Request) -> dict:
    settings = advisor_settings()
    if not settings["enabled"]:
        raise HTTPException(status_code=403, detail="Mục tư vấn đang tạm tắt.")
    if not _advisor_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn thao tác hơi nhanh, thử lại sau ít phút nhé.")
    return settings


@router.post("/api/advisor/racket")
def advise_racket(payload: AdvisorRacketIn, request: Request):
    settings = _advisor_gate(request)
    result = images.attach(recommend(payload.model_dump(), products.catalog(), link_template=settings["link_template"]))
    with db_cursor() as cur:
        return tiktok.attach(cur, result)


@router.post("/api/advisor/gear")
def advise_gear(payload: AdvisorGearIn, request: Request):
    settings = _advisor_gate(request)
    answers = payload.model_dump()
    kind = answers.pop("kind")
    result = images.attach(recommend_gear(kind, answers, products.catalog(), link_template=settings["link_template"]))
    with db_cursor() as cur:
        return tiktok.attach(cur, result)


@router.get("/api/advisor/images/{name}")
def advisor_image(name: str):
    """The brand's photo of a product, a copy kept on this server (players' phones never call
    the brand's site). Only files the daily job wrote: <20 hex>.jpg|png|webp."""
    path = images.file_path(name)
    if path is None:
        raise HTTPException(status_code=404, detail="Không có ảnh này.")
    return FileResponse(
        path,
        media_type=images.MIME[name.rsplit(".", 1)[1]],
        headers={
            "Cache-Control": "public, max-age=604800",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@router.get("/api/advisor/info")
def advisor_info(request: Request):
    """Brands per kind (for the brand chips) and the newest approved products ("Mới ra")."""
    _advisor_gate(request)
    return products.public_info()


# ---------- /quan-tri → Tư vấn: products proposed after the catalog ----------

@router.get("/api/admin/advisor-products")
def admin_advisor_products(
    status: str = Query(default="candidate", pattern="^(candidate|approved|rejected|retired|all)$"),
    kind: str = Query(default="", pattern="^(|racket|string|shoe|shuttle)$"),
    _: str = Depends(require_admin),
):
    with db_cursor() as cur:
        sql = "SELECT * FROM advisor_products WHERE 1 = 1"
        args = []
        if status != "all":
            sql += " AND status = ?"
            args.append(status)
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        sql += " ORDER BY score DESC, id DESC LIMIT 300"
        cur.execute(sql, args)
        rows = [products.row_view(r) for r in cur.fetchall()]
        return {"items": rows, **products.overview(cur)}


@router.post("/api/admin/advisor-products/{product_id}")
def admin_review_product(product_id: int, payload: AdvisorProductReviewIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        try:
            return products.review(cur, product_id, payload.action, payload.edits, "admin")
        except products.FeedError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/admin/advisor-products/{product_id}/check")
def admin_check_product(product_id: int, _: str = Depends(require_admin_write)):
    """Read the brand page again now (and ask Gemini for missing specs when a key is set)."""
    _switch_on(products.SWITCH, "Tư vấn tự cập nhật")
    with db_cursor() as cur:
        row = products._row(cur, product_id)
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm.")
        products.check_one(cur, row, use_gemini=bool(products.api_key()))
        return products.row_view(products._row(cur, product_id))


@router.post("/api/admin/advisor-feed/run")
def admin_run_feed(_: str = Depends(require_admin_write)):
    """Run the weekly job now, in the background (it reads pages and may take a few minutes)."""
    _switch_on(products.SWITCH, "Tư vấn tự cập nhật")
    with db_cursor() as cur:
        running = bool(products.state(cur).get("running")) and products._lock.locked()
    if not running:
        threading.Thread(target=products.run_once, kwargs={"reason": "admin"}, daemon=True).start()
    return {"started": not running}


@router.put("/api/admin/advisor-feed/settings")
def admin_feed_settings(payload: AdvisorFeedSettingsIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        products.save_settings(cur, payload.auto, payload.pages, payload.trusted)
        return products.overview(cur)


# ---------- /quan-tri → Tư vấn → Link TikTok Shop (api/tiktok_links.py) ----------

def _tiktok_view(catalog_now) -> dict:
    with db_cursor() as cur:
        tiktok_feed.ensure_tables(cur)
        out = tiktok.overview(cur, catalog_now)
        names = {p["pkey"]: p for p in tiktok.products(catalog_now)}
        q = []
        for c in tiktok_feed.queue(cur):
            p = names.get(c["pkey"])
            if p:
                q.append({**c, "kind_label": p["kind_label"], "name": f"{p['brand']} {p['name']}".strip()})
        out["queue"] = q
        out.update(tiktok_feed.queue_view(cur, catalog_now))
        out["auto"] = tiktok_feed.overview(cur)
        return out


@router.get("/api/admin/advisor-tiktok")
def admin_advisor_tiktok(_: str = Depends(require_admin)):
    return _tiktok_view(products.catalog())


@router.put("/api/admin/advisor-tiktok")
def admin_save_tiktok(payload: AdvisorTikTokLinkIn, _: str = Depends(require_admin_write)):
    """A link pasted by hand. A TikTok product page (not an affiliate link) with an ACCESSTRADE
    key: the app makes the affiliate link itself and renews it every 90 days."""
    catalog_now = products.catalog()
    try:
        url = tiktok.clean_url(payload.url)
        if not any(p["pkey"] == payload.pkey for p in tiktok.products(catalog_now)):
            raise tiktok.LinkError("Không tìm thấy sản phẩm này trong Tư vấn.")
        if not (url and tiktok.is_product_page(url) and tiktok_feed.from_product_link(payload.pkey, url)):
            with db_cursor() as cur:
                tiktok.save(cur, catalog_now, payload.pkey, payload.url, payload.made_on)
    except tiktok.LinkError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _tiktok_view(catalog_now)


@router.post("/api/admin/advisor-tiktok/candidates/{cand_id}")
def admin_decide_tiktok(cand_id: int, payload: AdvisorTikTokDecisionIn, _: str = Depends(require_admin_write)):
    try:
        more = tiktok_feed.decide(cand_id, payload.action, payload.trust_shop)
    except tiktok_feed.FeedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**_tiktok_view(products.catalog()), "trusted_added": more}


@router.post("/api/admin/advisor-tiktok/shops")
def admin_answer_tiktok_shop(payload: AdvisorTikTokShopIn, _: str = Depends(require_admin_write)):
    try:
        answer = tiktok_feed.answer_shop(payload.shop, payload.action)
    except tiktok_feed.FeedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**_tiktok_view(products.catalog()), "answer": answer}


@router.put("/api/admin/advisor-tiktok/settings")
def admin_tiktok_settings(payload: AdvisorTikTokSettingsIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        tiktok_feed.save_settings(cur, payload.search, payload.trusted_shops)
    return _tiktok_view(products.catalog())


@router.post("/api/admin/advisor-tiktok/run")
def admin_run_tiktok(_: str = Depends(require_admin_write)):
    """Look for TikTok Shop products / renew links now, in the background."""
    _switch_on("tiktok_shop", "Nút TikTok Shop")
    if not tiktok_feed.api_key():
        raise HTTPException(status_code=400, detail="Chưa có khoá API ACCESSTRADE (SMASHPAY_ACCESSTRADE_API_KEY).")
    started = not tiktok_feed._lock.locked()
    if started:
        threading.Thread(target=tiktok_feed.run_once, daemon=True).start()
    return {"started": started}


# ---------- /quan-tri → Tư vấn → Ảnh sản phẩm ----------

@router.get("/api/admin/advisor-images")
def admin_advisor_images(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return images.overview(cur)


@router.post("/api/admin/advisor-images/remove")
def admin_remove_image(payload: AdvisorImageRemoveIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        try:
            images.remove(cur, payload.pkey, back=payload.back)
        except products.FeedError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return images.overview(cur)


@router.put("/api/admin/advisor-images/brands")
def admin_image_brand(payload: AdvisorImageBrandIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        try:
            images.set_brand(cur, payload.brand, payload.off)
        except products.FeedError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return images.overview(cur)


@router.post("/api/admin/advisor-images/run")
def admin_run_images(_: str = Depends(require_admin_write)):
    """Look for photos now, in the background (only when the daily job is not running)."""
    _switch_on(images.SWITCH, "Ảnh sản phẩm của hãng")

    def go():
        if not products._lock.acquire(blocking=False):
            return
        try:
            images.run_once()
        except Exception:
            pass
        finally:
            products._lock.release()

    started = not products._lock.locked()
    if started:
        threading.Thread(target=go, daemon=True).start()
    return {"started": started}


@router.get("/api/training")
def training_catalog():
    """Góc tập luyện: focus areas and drills with short video links (TikTok first).
    gear: the names of the training gear for each focus (row "Đồ tập hỗ trợ phần này", which
    opens Tư vấn → Đồ tập; no shop link here), only while Tư vấn is on."""
    settings = training_settings()
    social = settings.get("social") or {}
    return {
        "enabled": settings["enabled"],
        "focus": catalog(settings["videos"]) if settings["enabled"] else [],
        "channel": social.get("tiktok_url") or social.get("youtube_url") or "",
        "gear": practice_gear.names_by_focus() if advisor_settings()["enabled"] else {},
    }


@router.get("/api/advisor/practice")
def advise_practice(request: Request):
    """Tư vấn → Đồ tập: gear for the parts of Góc tập luyện, with the same drills, and for a
    few problems with the gear itself. Shop links go through the owner's affiliate template."""
    settings = _advisor_gate(request)
    training = training_settings()
    data = practice_gear.catalog(
        catalog(training["videos"]),
        shop_search_url,
        lambda url: wrap_link(url, settings["link_template"]),
        drills=bool(training["enabled"]),
    )
    with db_cursor() as cur:
        return tiktok.attach_gear(cur, data)
