"""Install SmashPay on a phone's home screen (PWA, Đợt 4.8).

The manifest and the service worker live at the root of the site: a service worker only
controls the pages under its own path, so /static/sw.js could not serve "/". Both are
registered before the SPA fallback in main.py. The worker never stores money: see
static/sw.js.
"""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

router = APIRouter()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
NO_CACHE = {"Cache-Control": "no-cache"}


@router.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return Response(
        (STATIC_DIR / "manifest.json").read_text(encoding="utf-8"),
        media_type="application/manifest+json",
        headers=NO_CACHE,
    )


@router.get("/sw.js", include_in_schema=False)
def service_worker():
    # no-cache: a new deploy's worker reaches phones on the next visit.
    return FileResponse(STATIC_DIR / "sw.js", media_type="text/javascript", headers={**NO_CACHE, "Service-Worker-Allowed": "/"})


@router.get("/apple-touch-icon.png", include_in_schema=False)
@router.get("/apple-touch-icon-precomposed.png", include_in_schema=False)
def apple_touch_icon():
    # iPhones ask for this path when a page has no <link rel="apple-touch-icon">.
    return FileResponse(STATIC_DIR / "apple-touch-icon-180.png", media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
