"""SmashPay entrypoint: builds the FastAPI app. Keep `uvicorn main:app` working (Botkeep/Docker)."""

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
    routes_admin_session,
    routes_auth,
    routes_items,
    routes_board,
    routes_checkin,
    routes_money_log,
    routes_levels,
    routes_league,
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
    routes_pay_link,
    routes_pro,
    routes_pwa,
    routes_recap,
    routes_seo,
    routes_sessions,
    routes_shuttles,
    routes_signups,
    routes_tournaments,
    routes_voice,
)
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
    backup_db_daily()


@asynccontextmanager
async def lifespan(_: FastAPI):
    startup()
    yield


app = FastAPI(title="SmashPay - Chia Tiền Cầu Lông", version="1.1.0", lifespan=lifespan)

app.add_middleware(GZipMiddleware, minimum_size=800)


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
    routes_voice,
    routes_seo,
    routes_pwa,
    routes_guests,
    routes_admin_session,
    routes_passes,
    routes_keo,
    routes_auth,
    routes_items,
    routes_board,
    routes_checkin,
    routes_money_log,
    routes_levels,
    routes_league,
):
    app.include_router(module.router)


# ---------- Static frontend (must stay after the API routers) ----------

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


_index_cache: dict = {"key": None, "html": ""}


def _index_with_verification(index_file: Path, token: str) -> str:
    """index.html with Google Search Console's <meta> tag (token already validated)."""
    key = (index_file.stat().st_mtime_ns, token)
    if _index_cache["key"] != key:
        html = index_file.read_text(encoding="utf-8")
        tag = f'<meta name="google-site-verification" content="{token}" />'
        _index_cache["html"] = html.replace("<head>", f"<head>\n  {tag}", 1)
        _index_cache["key"] = key
    return _index_cache["html"]


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        headers = {"Cache-Control": "no-cache"}
        if full_path.strip("/") == "quan-tri":
            # Trang quản trị (Đợt 6.1): same app shell, never in search results.
            headers["X-Robots-Tag"] = "noindex, nofollow"
        token = site_settings().get("google_verification") or ""
        if token:
            return HTMLResponse(_index_with_verification(index_file, token), headers=headers)
        # Always revalidate the shell (cheap 304 via ETag) so a deploy's new ?v= asset links
        # reach phones immediately instead of after the browser's heuristic cache expires.
        return FileResponse(index_file, headers=headers)
    return {"message": "Frontend not found"}


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
