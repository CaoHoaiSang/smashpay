"""Badminton advisor (/#tu-van): racket + string picks from a few answers. Public, no group needed."""

from fastapi import APIRouter, HTTPException, Request

from advisor import load_catalog, recommend
from api.deps import _advisor_limiter, _client_ip
from api.schemas import AdvisorRacketIn
from monetization import advisor_settings

router = APIRouter()


@router.post("/api/advisor/racket")
def advise_racket(payload: AdvisorRacketIn, request: Request):
    settings = advisor_settings()
    if not settings["enabled"]:
        raise HTTPException(status_code=403, detail="Mục tư vấn đang tạm tắt.")
    if not _advisor_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn thao tác hơi nhanh, thử lại sau ít phút nhé.")
    return recommend(payload.model_dump(), load_catalog(), link_template=settings["link_template"])
