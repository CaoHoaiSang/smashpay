"""Khám phá → Bản tin: GET /api/news (public, no group needed).

News lines live in news.json at the repo root, one line per item; an item shows from
its date (Vietnam time) on. Only internal actions are allowed so a news card can never
carry an outside link or an ad (ads stay in Ưu đãi with a "Tài trợ" label).
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter

import notices
import recycle

router = APIRouter()

NEWS_FILE = Path(__file__).resolve().parent.parent / "news.json"
MAX_ITEMS = 20
KINDS = {"feature", "tip", "rules"}
ACTIONS = {
    "advisor": {"racket", "gear", "rules"},
    "recap": {"month", "year"},
    "tab": {
        "session", "scoreboard", "scoreboard:match", "scoreboard:tour", "stats",
        "members", "members:people", "members:money", "members:setup",
        "discover", "discover:giai", "discover:tin", "discover:uu", "discover:tuvan",
    },
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _clean_cta(cta: Any) -> Optional[Dict[str, str]]:
    if not isinstance(cta, dict):
        return None
    action = str(cta.get("action") or "")
    arg = str(cta.get("arg") or "")
    label = str(cta.get("label") or "").strip()[:40]
    if action not in ACTIONS or arg not in ACTIONS[action] or not label:
        return None
    return {"label": label, "action": action, "arg": arg}


def load_news(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    try:
        data = json.loads((path or NEWS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("items") if isinstance(data, dict) else None
    return rows if isinstance(rows, list) else []


def news_for(today: str, rows: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Items dated today or earlier, newest first; malformed lines are skipped."""
    out = []
    for row in load_news() if rows is None else rows:
        if not isinstance(row, dict):
            continue
        date = str(row.get("date") or "")
        title = str(row.get("title") or "").strip()
        if not DATE_RE.match(date) or date > today or not title or row.get("kind") not in KINDS:
            continue
        out.append(
            {
                "id": str(row.get("id") or title)[:40],
                "date": date,
                "kind": row["kind"],
                "title": title[:120],
                "body": str(row.get("body") or "").strip()[:400],
                "cta": _clean_cta(row.get("cta")),
            }
        )
    out.sort(key=lambda r: r["date"], reverse=True)
    return out[:MAX_ITEMS]


@router.get("/api/news")
def get_news() -> Dict[str, Any]:
    return {"items": news_for(notices.vn_today().isoformat())}


@router.get("/api/recycle")
def recycle_ideas():
    """Khám phá → Tái chế: ideas for broken rackets, old shuttles, tubes and strings, with
    ready TikTok / YouTube searches. Public; nothing is sold here."""
    return {"materials": recycle.materials(), "ideas": recycle.ideas(notices.vn_today())}
