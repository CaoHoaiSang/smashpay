"""Voice score fallback (speech-to-text) and health check."""

import json
import urllib.request
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from api.deps import require_access
from monetization import feature_on

router = APIRouter()


def _recognize_vi_pcm(pcm: bytes) -> str:
    if len(pcm) < 3200:
        raise HTTPException(status_code=400, detail="Đoạn nói quá ngắn.")
    url = (
        "https://www.google.com/speech-api/v2/recognize"
        "?client=chromium&lang=vi-VN&key=AIzaSyBOti4mM-6x9WDnZIjIeyEU21OpBXqWBgw"
    )
    req = urllib.request.Request(
        url,
        data=pcm,
        headers={"Content-Type": "audio/l16; rate=16000"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            body = res.read().decode("utf-8", "ignore")
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Không chuyển được giọng nói thành chữ. Hãy nói lại.") from exc

    text = ""
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        for item in data.get("result") or []:
            alternatives = item.get("alternative") or []
            if alternatives and alternatives[0].get("transcript"):
                text = alternatives[0]["transcript"]
    if not text:
        raise HTTPException(status_code=422, detail="Chưa nghe rõ điểm. Nói lại tỷ số.")
    return text


@router.post("/api/voice/transcribe")
async def transcribe_voice(request: Request, access: Dict[str, Any] = Depends(require_access)):
    """Used when the installed home-screen app cannot run the browser speech engine."""
    del access
    if not feature_on("voice_server"):
        raise HTTPException(status_code=403, detail="App ngoài màn hình chính chưa nghe được điểm. Mở SmashPay bằng Safari hoặc Chrome để đọc điểm.")
    pcm = await request.body()
    return {"text": _recognize_vi_pcm(pcm)}


@router.get("/api/health")
def health():
    return {"status": "ok"}
