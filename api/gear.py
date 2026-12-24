"""Tủ đồ của tôi kept with the login (25/12/2026, the owner: "sao không lưu vào tài khoản luôn").

One JSON per account: rackets, grips, shoes and after how many sessions to be reminded. Only the
person reads it — it is in no profile card, no group screen, no "Host thấy gì", no backup. The
diary of aches (Theo dõi cơ thể) is NOT here and never comes to the server.
"""

import hashlib
import json
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

KINDS = ("racket", "grip", "shoe")
KIND_NAMES = {"racket": "Vợt", "grip": "Quấn cán", "shoe": "Giày"}
MAX_ITEMS = 12


def _line(value: Any, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def _day(value: Any, today: date) -> str:
    try:
        day = date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return today.isoformat()
    return min(max(day, date(2000, 1, 1)), today).isoformat()


def _number(value: Any, low: float, high: float) -> float:
    try:
        n = float(value or 0)
    except (TypeError, ValueError):
        return 0
    return n if low <= n <= high else 0


def clean_items(items: Any, today: Optional[date] = None) -> List[Dict[str, Any]]:
    today = today or date.today() + timedelta(days=1)  # the phone's day may be ahead of the server's
    out: List[Dict[str, Any]] = []
    seen = set()
    for raw in items if isinstance(items, list) else []:
        if not isinstance(raw, dict) or raw.get("kind") not in KINDS:
            continue
        key = "".join(c for c in str(raw.get("id") or "") if c.isalnum())[:24]
        if not key or key in seen:
            continue
        seen.add(key)
        racket = raw["kind"] == "racket"
        out.append(
            {
                "id": key,
                "kind": raw["kind"],
                "name": _line(raw.get("name"), 60) or KIND_NAMES[raw["kind"]],
                "strings": _line(raw.get("strings"), 40) if racket else "",
                "tension": round(_number(raw.get("tension"), 6, 16), 1) if racket else 0,
                "since": _day(raw.get("since"), today),
                "snooze": int(_number(raw.get("snooze"), 0, 1000)),
                "broken": raw.get("broken") is True,
            }
        )
    return out[:MAX_ITEMS]


def clean_every(every: Any) -> Dict[str, int]:
    got = every if isinstance(every, dict) else {}
    return {k: int(_number(got.get(k), 1, 1000)) for k in KINDS if _number(got.get(k), 1, 1000)}


def owner_key(account_id: int) -> str:
    """Lets a phone tell whose copy it holds, without showing the account's number."""
    return hashlib.sha256(f"smashpay-gear:{int(account_id)}".encode()).hexdigest()[:16]


def read(cur, account_id: int) -> Dict[str, Any]:
    cur.execute("SELECT data, rev FROM account_gear WHERE account_id = ?", (int(account_id),))
    row = cur.fetchone()
    try:
        data = json.loads(row["data"]) if row else {}
    except ValueError:
        data = {}
    return {
        "key": owner_key(account_id),
        "rev": int(row["rev"]) if row else 0,
        "items": clean_items(data.get("items")),
        "every": clean_every(data.get("every")),
    }


def write(cur, account_id: int, items: Any, every: Any, at: str) -> None:
    data = json.dumps({"items": clean_items(items), "every": clean_every(every)}, ensure_ascii=False)
    cur.execute(
        """INSERT INTO account_gear (account_id, data, rev, updated_at) VALUES (?, ?, 1, ?)
           ON CONFLICT(account_id) DO UPDATE SET data = excluded.data, rev = rev + 1, updated_at = excluded.updated_at""",
        (int(account_id), data, at),
    )


def account_deleted(cur, account_id: int) -> None:
    cur.execute("DELETE FROM account_gear WHERE account_id = ?", (int(account_id),))


def account_merged(cur, keep: int, gone: int, at: str) -> None:
    """Two logins are one person: one wardrobe with the things of both."""
    theirs = read(cur, gone)
    if theirs["items"] or theirs["every"]:
        mine = read(cur, keep)
        have = {i["id"] for i in mine["items"]}
        write(cur, keep, mine["items"] + [i for i in theirs["items"] if i["id"] not in have], {**theirs["every"], **mine["every"]}, at)
    account_deleted(cur, gone)
