"""KiotViet (đợt 3, mẫu SH1): read a shop's items, prices and stock. Read only — SmashPay never
writes to the shop's KiotViet (no orders, no customers, no invoices).

The shop owner makes a connection in KiotViet (Thiết lập cửa hàng → Thiết lập kết nối API) and
pastes the Client ID and the secret on the shop page. The secret is sealed with the server key
SMASHPAY_PARTNER_SECRET_KEY (Fernet; `cryptography` already ships with pywebpush) and never
leaves the server again: not in an answer, a log, an error or a backup.

Endpoints as KiotViet's Public API guide describes them (read 20/12/2026, not yet tried with a
real shop): token from id.kiotviet.vn/connect/token (client credentials, scope PublicApi.Access),
then GET public.kiotapi.com/products?includeInventory=true with the headers Retailer and
Authorization: Bearer. GET calls are limited to 5000 an hour per shop; we read every 5 minutes.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

TOKEN_URL = "https://id.kiotviet.vn/connect/token"
API_BASE = "https://public.kiotapi.com"
PAGE_SIZE = 100
MAX_PAGES = 10
TIMEOUT = 12
KEY_ENV = "SMASHPAY_PARTNER_SECRET_KEY"

_tokens: Dict[str, Tuple[str, float]] = {}


class KiotVietError(Exception):
    """A message safe to show the shop owner (never the secret, never a raw response)."""


def _fernet():
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet  # noqa: WPS433 — optional, ships with pywebpush

        return Fernet(key.encode("ascii"))
    except Exception:  # noqa: BLE001 — a bad key behaves like no key
        return None


def can_seal() -> bool:
    return _fernet() is not None


def seal(text: str) -> str:
    f = _fernet()
    if not f:
        raise KiotVietError("Máy chủ chưa có khoá để cất mã bảo mật — báo chủ web.")
    return f.encrypt(text.encode("utf-8")).decode("ascii")


def unseal(blob: str) -> str:
    f = _fernet()
    if not f or not blob:
        raise KiotVietError("Không mở được mã bảo mật đã lưu — kết nối lại KiotViet.")
    try:
        return f.decrypt(blob.encode("ascii")).decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        raise KiotVietError("Không mở được mã bảo mật đã lưu — kết nối lại KiotViet.") from exc


def forget_token(client_id: str) -> None:
    _tokens.pop(client_id, None)


def _request(req: urllib.request.Request) -> Dict[str, Any]:
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:  # noqa: S310 — fixed https hosts
            raw = res.read(3_000_000)
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            raise KiotVietError("KiotViet không nhận Client ID / mã bảo mật / tên gian hàng này.") from exc
        if exc.code == 429:
            raise KiotVietError("KiotViet báo đọc quá nhiều — thử lại sau.") from exc
        raise KiotVietError(f"KiotViet trả lỗi {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise KiotVietError("Không gọi được KiotViet lúc này.") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise KiotVietError("KiotViet trả dữ liệu lạ.") from exc
    if not isinstance(data, dict):
        raise KiotVietError("KiotViet trả dữ liệu lạ.")
    return data


def token(client_id: str, secret: str) -> str:
    cached = _tokens.get(client_id)
    if cached and cached[1] > time.time() + 60:
        return cached[0]
    body = urllib.parse.urlencode(
        {"scopes": "PublicApi.Access", "scope": "PublicApi.Access", "grant_type": "client_credentials", "client_id": client_id, "client_secret": secret}
    ).encode("ascii")
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
    data = _request(req)
    access = str(data.get("access_token") or "")
    if not access:
        raise KiotVietError("KiotViet không trả mã truy cập.")
    try:
        life = float(data.get("expires_in") or 3600)
    except (TypeError, ValueError):
        life = 3600
    _tokens[client_id] = (access, time.time() + max(300.0, life))
    return access


def products(retailer: str, client_id: str, secret: str) -> List[Dict[str, Any]]:
    """Every product with its stock (up to MAX_PAGES pages), as KiotViet sends them."""
    access = token(client_id, secret)
    out: List[Dict[str, Any]] = []
    for page in range(MAX_PAGES):
        query = urllib.parse.urlencode({"pageSize": PAGE_SIZE, "currentItem": page * PAGE_SIZE, "includeInventory": "true"})
        req = urllib.request.Request(
            f"{API_BASE}/products?{query}",
            headers={"Retailer": retailer, "Authorization": f"Bearer {access}", "Accept": "application/json"},
        )
        data = _request(req)
        rows = data.get("data") or []
        if not isinstance(rows, list):
            break
        out.extend(r for r in rows if isinstance(r, dict))
        try:
            total = int(data.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        if len(rows) < PAGE_SIZE or len(out) >= total:
            break
    return out


def fetch(retailer: str, client_id: str, secret: str) -> Dict[str, Any]:
    """Wrapped for tests (monkeypatched) and for the routes: {"data": [...]}."""
    return {"data": products(retailer, client_id, secret)}


def describe(err: Optional[Exception]) -> str:
    return str(err) if isinstance(err, KiotVietError) else "Không đọc được KiotViet lúc này."
