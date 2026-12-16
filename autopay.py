"""Tự đánh dấu khi tiền về (SePay). Pure functions, no database.

A receiving member links their bank account to SePay (my.sepay.vn, free for 50 incoming
transfers a month) and adds a webhook to SmashPay. Every transfer note the app makes for
that member starts with a payment code "SP" + 8 digits (SePay's payment-code format:
a 2–5 letter prefix directly followed by the suffix, no space), so SePay can forward only
transfers that carry a code, and the app can tell which debt, fund deposit or sign-up
deposit the money was for.
"""

import hashlib
import hmac
import re
import secrets
from typing import Any, List, Optional, Sequence, Tuple

CODE_PREFIX = "SP"
CODE_DIGITS = 8
SIGNATURE_WINDOW = 300  # seconds either side of the webhook's X-SePay-Timestamp
_CODE_RE = re.compile(r"SP(\d{8})(?!\d)", re.I)


def new_code() -> str:
    return CODE_PREFIX + "".join(secrets.choice("0123456789") for _ in range(CODE_DIGITS))


def find_codes(*texts: Any) -> List[str]:
    """Our payment codes in the order they appear (SePay's own `code` field first).
    Banks may upper-case the note or glue words together, so "sp12345678minh" counts."""
    out: List[str] = []
    for text in texts:
        for match in _CODE_RE.finditer(str(text or "")):
            code = CODE_PREFIX + match.group(1)
            if code not in out:
                out.append(code)
    return out


def note_with_code(code: Optional[str], note: str, limit: int = 50) -> str:
    """Put the code first so a bank that cuts long notes still keeps it."""
    note = str(note or "").strip()
    if not code:
        return note[:limit]
    return f"{code} {note}".strip()[:limit]


def same_account(member_account: Any, *reported: Any) -> bool:
    """SePay names the account the money came into (`accountNumber`, and `subAccount` when
    the payer used a virtual account). One SePay login can link several bank accounts to the
    same webhook, so a code is only trusted when the money reached the member's own account.
    True when one of the reported numbers is the member's, or when SePay sent none."""

    def clean(value: Any) -> str:
        return re.sub(r"[^0-9A-Za-z]", "", str(value or "")).upper()

    seen = [clean(x) for x in reported if clean(x)]
    if not seen:
        return True
    mine = clean(member_account)
    return bool(mine) and mine in seen


def parse_amount(raw: Any) -> int:
    try:
        value = int(round(float(raw)))
    except (TypeError, ValueError):
        return 0
    return value if value > 0 else 0


def check_auth(
    api_key: str,
    authorization: Optional[str],
    signature: Optional[str],
    timestamp: Optional[str],
    raw_body: bytes,
    now: float,
) -> bool:
    """SePay sends either `Authorization: Apikey <key>` (auth type "API Key") or an
    HMAC-SHA256 of "<timestamp>.<raw body>" in `X-SePay-Signature: sha256=<hex>`."""
    if not api_key:
        return False
    auth = str(authorization or "").strip()
    if auth:
        scheme, _, value = auth.partition(" ")
        if scheme.lower() in ("apikey", "bearer") and hmac.compare_digest(value.strip(), api_key):
            return True
    sig = str(signature or "").strip()
    if sig:
        try:
            ts = int(str(timestamp or "").strip())
        except ValueError:
            return False
        if abs(now - ts) > SIGNATURE_WINDOW:
            return False
        digest = hmac.new(api_key.encode(), f"{ts}.".encode() + raw_body, hashlib.sha256).hexdigest()
        given = sig.split("=", 1)[1] if sig.lower().startswith("sha256=") else sig
        return hmac.compare_digest(given.strip().lower(), digest)
    return False


def cover_oldest(items: Sequence[Tuple[int, int]], received: int) -> Tuple[List[int], int]:
    """Debts paid with one transfer: (id, amount) oldest first. Mark whole items while the
    money covers them; returns (ids marked, amount used). Stops at the first item that no
    longer fits so an older debt is never skipped for a newer one."""
    ids: List[int] = []
    used = 0
    for item_id, amount in items:
        if used + int(amount) > received:
            break
        ids.append(int(item_id))
        used += int(amount)
    return ids, used

