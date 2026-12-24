"""SmashPay entrypoint: builds the FastAPI app. Keep `uvicorn main:app` working (Botkeep/Docker)."""

import asyncio
import contextlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from api import (
    routes_advisor,
    routes_autopay,
    routes_fund,
    routes_fund_link,
    routes_groups,
    routes_handoff,
    routes_leave,
    routes_profile,
    routes_gear,
    routes_stories,
    routes_usage,
    routes_passport,
    routes_challenge,
    routes_group_buy,
    routes_market,
    routes_courts,
    routes_sports,
    routes_shops,
    routes_partner_pages,
    routes_company,
    routes_court_photos,
    routes_court_schedule,
    routes_potential,
    routes_support,
    routes_data,
    routes_admin_session,
    routes_auth,
    routes_items,
    routes_gather,
    routes_prices,
    routes_features,
    routes_board,
    routes_checkin,
    routes_claims,
    routes_money_log,
    routes_levels,
    routes_league,
    routes_push,
    routes_guests,
    routes_matches,
    routes_passes,
    routes_keo,
    routes_members,
    routes_monetization,
    routes_notices,
    routes_discover,
    routes_host,
    routes_season,
    routes_open_tours,
    routes_open_tour_push,
    routes_admin_groups,
    routes_admin_leader,
    routes_pay_link,
    routes_self_items,
    routes_pro,
    routes_pwa,
    routes_recap,
    routes_seo,
    routes_sessions,
    routes_shuttles,
    routes_signups,
    routes_tournaments,
    routes_voice,
    tiktok_feed,
)
import push_notify
from api import advisor_products, shuttle_alerts
from api.deps import refresh_login_cookie
from api.ledger import _prune_all_orphaned_expense_participants
from database import backup_db_daily, db_cursor, init_db
from monetization import load_dotenv, site_settings

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def startup() -> None:
    load_dotenv()
    init_db()
    with db_cursor() as cur:
        _prune_all_orphaned_expense_participants(cur)
    # Made here, before anyone can ask: two phones opening at the first second after an update
    # used to add the same column twice, and one of them got a server error.
    with db_cursor() as cur:
        routes_stories.ensure_tables(cur)
        tiktok_feed.ensure_tables(cur)
    backup_db_daily()


@asynccontextmanager
async def lifespan(_: FastAPI):
    startup()
    # "Kho cầu sắp hết" reminders (api/shuttle_alerts.py): only when push is switched on.
    reminders = asyncio.create_task(shuttle_alerts.reminder_loop()) if push_notify.enabled() else None
    # Tư vấn: new products, checked against brand pages, weekly (api/advisor_products.py).
    feed = asyncio.create_task(advisor_products.feed_loop()) if advisor_products.loop_enabled() else None
    # Đợt 3: shops' KiotViet stock every 5 minutes — does nothing while shop_partners is off.
    shops = asyncio.create_task(routes_shops.sync_loop()) if os.environ.get("SMASHPAY_SHOP_SYNC", "on").lower() != "off" else None
    # Đợt 3 (ST7, ST8): courts' schedules every 5 minutes, posting — does nothing while court_partners is off.
    courts = asyncio.create_task(routes_court_schedule.schedule_loop()) if os.environ.get("SMASHPAY_COURT_SCHEDULE", "on").lower() != "off" else None
    # Hỏi Bông: finished messages and their pictures are deleted after 90 days, visitors or not.
    support = asyncio.create_task(routes_support.sweep_loop())
    try:
        yield
    finally:
        for task in (reminders, feed, shops, courts, support):
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task


app = FastAPI(title="SmashPay - Chia Tiền Cầu Lông", version="1.1.0", lifespan=lifespan)

app.add_middleware(GZipMiddleware, minimum_size=800)


@app.middleware("http")
async def cache_static(request, call_next):
    """19/12/2026: /static files carry ?v=<version> (bumped on every frontend change), so a phone
    may keep them a day without asking again; a file without ?v= (icons, fonts) an hour.
    index.html itself stays no-cache, so a new version is picked up on the next open. Not
    "immutable" / a year: a file cut off by an upload, or served old during a deploy, would stay
    on phones that long under that ?v= (review 19/12/2026) — bump ?v= to fix one at once."""
    response = await call_next(request)
    if request.url.path.startswith("/static/") and response.status_code in (200, 304) and "cache-control" not in response.headers:
        if request.query_params.get("v"):
            response.headers["Cache-Control"] = "public, max-age=86400"
        else:
            response.headers["Cache-Control"] = "public, max-age=3600"
    return response


@app.middleware("http")
async def roll_login_cookie(request, call_next):
    """Đợt 8.9: keep a phone that uses the app logged in (the cookie rolls with the session)."""
    response = await call_next(request)
    refresh_login_cookie(request, response)
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    routes_members,
    routes_sessions,
    routes_groups,
    routes_matches,
    routes_pro,
    routes_monetization,
    routes_advisor,
    routes_signups,
    routes_fund,
    routes_fund_link,
    routes_autopay,
    routes_tournaments,
    routes_open_tours,
    routes_shuttles,
    routes_recap,
    routes_notices,
    routes_discover,
    routes_host,
    routes_season,
    routes_pay_link,
    routes_self_items,
    routes_voice,
    routes_seo,
    routes_pwa,
    routes_guests,
    routes_admin_session,
    routes_passes,
    routes_keo,
    routes_auth,
    routes_items,
    routes_gather,
    routes_prices,
    routes_features,
    routes_board,
    routes_checkin,
    routes_claims,
    routes_money_log,
    routes_levels,
    routes_league,
    routes_push,
    routes_open_tour_push,
    routes_admin_groups,
    routes_admin_leader,
    routes_handoff,
    routes_profile,
    routes_gear,
    routes_stories,
    routes_leave,
    routes_usage,
    routes_passport,
    routes_challenge,
    routes_group_buy,
    routes_market,
    routes_courts,
    routes_sports,
    routes_shops,
    routes_partner_pages,
    routes_company,
    routes_court_photos,
    routes_court_schedule,
    routes_potential,
    routes_support,
    routes_data,
):
    app.include_router(module.router)


# ---------- Static frontend (must stay after the API routers) ----------

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


_index_cache: dict = {}

# /quan-tri installs as its own home-screen app (its own manifest, name and violet icon);
# with the player app's manifest, "Thêm vào màn hình chính" opened the player page.
ADMIN_HEAD = (
    ('<link rel="manifest" href="/manifest.webmanifest" />', '<link rel="manifest" href="/quan-tri.webmanifest" />'),
    ('href="/static/apple-touch-icon-180.png"', 'href="/static/apple-touch-icon-admin-180.png"'),
    ('<link rel="icon" type="image/png" sizes="192x192" href="/static/icon-192.png" />', '<link rel="icon" type="image/png" sizes="192x192" href="/static/icon-admin-192.png" />'),
    ('<meta name="apple-mobile-web-app-title" content="SmashPay" />', '<meta name="apple-mobile-web-app-title" content="Quản trị SP" />'),
    ('<meta name="theme-color" content="#059669" />', '<meta name="theme-color" content="#5b21b6" />'),
    ("<title>SmashPay · Chia Tiền Cầu Lông</title>", "<title>Quản trị · SmashPay</title>"),
)


def _index_with_verification(index_file: Path, token: str, admin: bool = False) -> str:
    """index.html with Google Search Console's <meta> tag (token already validated) and,
    for /quan-tri, the admin app's own manifest / icon / name."""
    key = (index_file.stat().st_mtime_ns, token, admin)
    if key not in _index_cache:
        html = index_file.read_text(encoding="utf-8")
        if token:
            tag = f'<meta name="google-site-verification" content="{token}" />'
            html = html.replace("<head>", f"<head>\n  {tag}", 1)
        if admin:
            for old, new in ADMIN_HEAD:
                html = html.replace(old, new, 1)
        if len(_index_cache) > 8:  # old mtimes / tokens
            _index_cache.clear()
        _index_cache[key] = html
    return _index_cache[key]


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        headers = {"Cache-Control": "no-cache"}
        admin = full_path.strip("/") == "quan-tri"
        if admin:
            # Trang quản trị (Đợt 6.1): same app shell, never in search results.
            headers["X-Robots-Tag"] = "noindex, nofollow"
        token = site_settings().get("google_verification") or ""
        if token or admin:
            return HTMLResponse(_index_with_verification(index_file, token, admin), headers=headers)
        # Always revalidate the shell (cheap 304 via ETag) so a deploy's new ?v= asset links
        # reach phones immediately instead of after the browser's heuristic cache expires.
        return FileResponse(index_file, headers=headers)
    return {"message": "Frontend not found"}


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
