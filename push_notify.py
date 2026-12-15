"""Đợt 8.5 Web Push: "Đến lượt bạn lên Sân N" even when the app is closed.

The private VAPID key lives ONLY in the server environment (SMASHPAY_VAPID_PRIVATE_KEY,
base64url of the raw 32-byte P-256 key, made by tools/make_vapid_keys.py). The public key
the browser needs is derived from it, so one variable is enough and the two cannot drift.
No key → push is simply off and the app behaves as before (the in-app toast still works).

Pure helpers here (no FastAPI): keys, which subscription endpoints we accept, who is
newly called to a court on a pairing board, and the text of the notification.
"""

import base64
import os
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlsplit

ENV_PRIVATE = "SMASHPAY_VAPID_PRIVATE_KEY"
ENV_SUBJECT = "SMASHPAY_VAPID_SUBJECT"
DEFAULT_SUBJECT = "https://smashpay.bot-keep.xyz"
TTL_SECONDS = 600  # a turn is stale after ~10 minutes: drop it rather than buzz late
STOCK_TTL_SECONDS = 12 * 3600  # "kho cầu sắp hết" is still useful when the phone wakes later
MAX_FAILS = 5  # temporary errors in a row before a subscription is dropped

# The browsers' push services. The server POSTs to the endpoint a browser gives, so only
# these hosts are accepted (no posting to an address a member typed in).
PUSH_HOSTS = ("fcm.googleapis.com", "android.googleapis.com", "updates.push.services.mozilla.com", "push.services.mozilla.com")
PUSH_HOST_SUFFIXES = (".push.apple.com", ".notify.windows.com", ".push.services.mozilla.com")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def private_key() -> str:
    """The key as pasted in the hosting panel. Accepts the whole line the key tool writes
    (`SMASHPAY_VAPID_PRIVATE_KEY=...`) and surrounding quotes, since a panel with separate
    name / value boxes makes that paste easy to get wrong."""
    value = os.environ.get(ENV_PRIVATE, "").strip()
    if value.startswith(ENV_PRIVATE + "="):
        value = value[len(ENV_PRIVATE) + 1:].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    return value


def subject() -> str:
    """VAPID contact: an https address (no e-mail needed). SMASHPAY_VAPID_SUBJECT wins, then
    SMASHPAY_PUBLIC_URL, then the live site."""
    for name in (ENV_SUBJECT, "SMASHPAY_PUBLIC_URL"):
        value = os.environ.get(name, "").strip().rstrip("/")
        if value.startswith("https://") or value.startswith("mailto:"):
            return value
    return DEFAULT_SUBJECT


def public_key() -> Optional[str]:
    """The applicationServerKey for the browser (uncompressed P-256 point, base64url), or None
    when push is off: no key set, a key that does not parse, or pywebpush not installed."""
    key = private_key()
    if not key:
        return None
    try:
        import pywebpush  # noqa: F401  (the sender: without it push stays off)
        from cryptography.hazmat.primitives import serialization
        from py_vapid import Vapid

        vapid = Vapid.from_string(private_key=key)
        point = vapid.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    except Exception:  # bad key text or library missing: push stays off, nothing else breaks
        return None
    return _b64url(point)


def enabled() -> bool:
    return public_key() is not None


def endpoint_ok(endpoint: str) -> bool:
    try:
        parts = urlsplit(str(endpoint or ""))
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host or parts.port not in (None, 443) or len(endpoint) > 1000:
        return False
    return host in PUSH_HOSTS or host.endswith(PUSH_HOST_SUFFIXES)


def _people(side: Iterable[Any]) -> List[Tuple[int, str]]:
    out = []
    for p in side or []:
        if isinstance(p, dict):
            try:
                out.append((int(p.get("id")), str(p.get("name") or "").strip()))
            except (TypeError, ValueError):
                continue
    return out


def turns(board: Optional[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """member id → {court, key, partners, opponents} for a locked round of the board.
    `key` (day:round:court) is what stops the same call being sent twice."""
    if not isinstance(board, dict) or not board.get("locked") or not isinstance(board.get("plan"), dict):
        return {}
    out: Dict[int, Dict[str, Any]] = {}
    for court in board["plan"].get("courts") or []:
        if not isinstance(court, dict):
            continue
        a, b = _people(court.get("side_a")), _people(court.get("side_b"))
        key = f"{board.get('day', '')}:{board.get('round', '')}:{court.get('court', '')}"
        for mine, theirs in ((a, b), (b, a)):
            for member_id, _ in mine:
                out[member_id] = {
                    "court": court.get("court"),
                    "key": key,
                    "partners": [name for mid, name in mine if mid != member_id and name],
                    "opponents": [name for _, name in theirs if name],
                }
    return out


def new_turns(before: Optional[Dict[str, Any]], after: Optional[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """Calls on the new board that the old board did not already make (same member, same key)."""
    old = turns(before)
    return {mid: t for mid, t in turns(after).items() if old.get(mid, {}).get("key") != t["key"]}


def turn_message(turn: Dict[str, Any], group_name: str = "") -> Dict[str, Any]:
    court = turn.get("court")
    bits = []
    if turn.get("partners"):
        bits.append("cùng " + ", ".join(turn["partners"]))
    if turn.get("opponents"):
        bits.append("gặp " + " & ".join(turn["opponents"]))
    body = f"Lên Sân {court} ngay nhé" + (" · " + " · ".join(bits) if bits else "") + "."
    return {
        "title": "🏸 Đến lượt bạn!" + (f" · {group_name}" if group_name else ""),
        "body": body[:180],
        "tag": "turn-" + str(turn.get("key", "")),
        "url": "/?luot=1",
    }


def send(subscription: Dict[str, Any], message: Dict[str, Any], ttl: int = TTL_SECONDS, urgency: str = "high") -> str:
    """Send one notification. Returns "ok", "gone" (the browser dropped it: delete the row)
    or "error" (try again next time)."""
    import json

    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        return "error"

    info = {"endpoint": subscription["endpoint"], "keys": {"p256dh": subscription["p256dh"], "auth": subscription["auth"]}}
    try:
        webpush(
            info,
            data=json.dumps(message, ensure_ascii=False),
            vapid_private_key=private_key(),
            vapid_claims={"sub": subject()},
            ttl=ttl,
            timeout=10,
            headers={"Urgency": urgency},
        )
    except WebPushException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        return "gone" if status in (404, 410) else "error"
    except Exception:
        return "error"
    return "ok"
