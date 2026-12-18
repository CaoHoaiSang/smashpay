"""Badminton advisor (/#tu-van): racket + string picks from a few answers. Public, no group needed."""

from fastapi import APIRouter, HTTPException, Request

from advisor import load_catalog, recommend, recommend_gear
from api.deps import _advisor_limiter, _client_ip
from api.schemas import AdvisorGearIn, AdvisorRacketIn
from monetization import advisor_settings, training_settings
from training import catalog

router = APIRouter()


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
    return recommend(payload.model_dump(), load_catalog(), link_template=settings["link_template"])


@router.post("/api/advisor/gear")
def advise_gear(payload: AdvisorGearIn, request: Request):
    settings = _advisor_gate(request)
    answers = payload.model_dump()
    kind = answers.pop("kind")
    return recommend_gear(kind, answers, load_catalog(), link_template=settings["link_template"])


@router.get("/api/training")
def training_catalog():
    """Góc tập luyện: focus areas and drills with short video links (TikTok first)."""
    settings = training_settings()
    social = settings.get("social") or {}
    return {
        "enabled": settings["enabled"],
        "focus": catalog(settings["videos"]) if settings["enabled"] else [],
        "channel": social.get("tiktok_url") or social.get("youtube_url") or "",
    }
