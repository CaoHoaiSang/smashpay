"""Search-engine pages, robots.txt and sitemap.xml (see seo_pages.py). Registered before the
SPA fallback in main.py, so these paths are not answered with index.html."""

import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from advisor import load_catalog
from monetization import advisor_settings, feature_on, pro_settings, today_vn
from seo_pages import privacy_page, racket_guide, robots_txt, rules_3x15, sitemap_xml, terms_page

router = APIRouter()

CACHE = {"Cache-Control": "public, max-age=3600"}


DEFAULT_PUBLIC_URL = "https://smashpay.bot-keep.xyz"


def _base(_: Request) -> str:
    # Canonical links and the sitemap use the configured public address, never request
    # headers (a forged Host header must not end up in a cached page).
    url = os.environ.get("SMASHPAY_PUBLIC_URL", "").strip()
    return url if url.startswith("https://") else DEFAULT_PUBLIC_URL


@router.get("/vot-cau-long", response_class=HTMLResponse, include_in_schema=False)
def racket_page(request: Request):
    settings = advisor_settings()
    # Rà 20/12/2026 (E3): Tư vấn turned off on /quan-tri takes the shop links off this page too.
    html = racket_guide(load_catalog(), _base(request), settings["link_template"], shop=bool(settings.get("enabled")))
    return HTMLResponse(html, headers=CACHE)


@router.get("/luat-cau-long-3x15", response_class=HTMLResponse, include_in_schema=False)
def rules_page(request: Request):
    return HTMLResponse(rules_3x15(_base(request)), headers=CACHE)


def _contact() -> str:
    return os.environ.get("SMASHPAY_CONTACT_EMAIL", "").strip()


@router.get("/quyen-rieng-tu", response_class=HTMLResponse, include_in_schema=False)
def privacy(request: Request):
    on = {"voice_server"} if feature_on("voice_server") else set()
    return HTMLResponse(privacy_page(_base(request), _contact(), on=on), headers=CACHE)


@router.get("/dieu-khoan", response_class=HTMLResponse, include_in_schema=False)
def terms(request: Request):
    on = {name for name in ("challenge", "group_buy", "court_partners", "shop_partners") if feature_on(name)}
    if pro_settings().get("enabled"):
        on.add("pro")
    return HTMLResponse(terms_page(_base(request), _contact(), on=on), headers=CACHE)


@router.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots(request: Request):
    return PlainTextResponse(robots_txt(_base(request)), headers=CACHE)


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request):
    return Response(sitemap_xml(_base(request), today_vn().isoformat()), media_type="application/xml", headers=CACHE)
