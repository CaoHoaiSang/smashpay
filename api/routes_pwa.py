"""Install SmashPay on a phone's home screen (PWA, Đợt 4.8).

The manifest and the service worker live at the root of the site: a service worker only
controls the pages under its own path, so /static/sw.js could not serve "/". Both are
registered before the SPA fallback in main.py. The worker never stores money: see
static/sw.js.
"""

import json
import re
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

router = APIRouter()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
NO_CACHE = {"Cache-Control": "no-cache"}
HANDOFF_CODE = re.compile(r"^[A-Za-z0-9_-]{20,64}$")


@router.get("/manifest.webmanifest", include_in_schema=False)
def manifest(h: Optional[str] = None):
    text = (STATIC_DIR / "manifest.json").read_text(encoding="utf-8")
    if h and HANDOFF_CODE.match(h):
        # 17/12/2026: the iPhone page that is about to be added to the home screen points its
        # manifest here with a one-time code (api/routes_handoff.py), so the new icon opens
        # the app already in the player's group. Same `id`: still the same app.
        data = json.loads(text)
        data["start_url"] = f"/?mo={h}"
        text = json.dumps(data, ensure_ascii=False, indent=2)
    return Response(text, media_type="application/manifest+json", headers=NO_CACHE)


# /quan-tri as its own installed app: opens the admin page, not the player page, and shows a
# violet icon so the owner can tell the two apart on the home screen.
ADMIN_APP = {
    "id": "/quan-tri",
    "name": "SmashPay · Quản trị",
    "short_name": "Quản trị SP",
    "description": "Trang quản trị SmashPay — chỉ chủ web dùng",
    "start_url": "/quan-tri",
    "scope": "/quan-tri",
    "background_color": "#4c1d95",
    "theme_color": "#5b21b6",
    "icons": [
        {"src": "/static/icon-admin-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/static/icon-admin-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "/static/icon-admin-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}


@router.get("/quan-tri.webmanifest", include_in_schema=False)
def admin_manifest():
    data = json.loads((STATIC_DIR / "manifest.json").read_text(encoding="utf-8"))
    data.update(ADMIN_APP)
    return Response(
        json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/manifest+json",
        headers={**NO_CACHE, "X-Robots-Tag": "noindex, nofollow"},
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
