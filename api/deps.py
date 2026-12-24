"""Auth dependencies (group token, owner, admin key) and per-IP throttles."""

import hashlib
import hmac
import ipaddress
import time
from typing import Any, Dict, Optional

from fastapi import Depends, Header, HTTPException, Request

from database import db_cursor
from monetization import feature_on, get_admin_key, pro_is_active
from rate_limit import SlidingWindowLimiter

# One process serves every group, so throttle the anonymous endpoints per client IP.
_event_limiter = SlidingWindowLimiter(limit=120, window_seconds=60)
_admin_failures = SlidingWindowLimiter(limit=10, window_seconds=600)
# Trang quản trị (Đợt 6.1): a 6th wrong key inside one minute is refused, by the server.
ADMIN_BURST_LIMIT = 5
_admin_burst = SlidingWindowLimiter(limit=ADMIN_BURST_LIMIT, window_seconds=60)
_group_create_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_join_request_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_code_failures = SlidingWindowLimiter(limit=30, window_seconds=600)
_ad_request_limiter = SlidingWindowLimiter(limit=5, window_seconds=3600)
_pro_request_limiter = SlidingWindowLimiter(limit=10, window_seconds=3600)
# The advisor re-scores on every tap, so allow plenty, but stop scripted scraping.
_advisor_limiter = SlidingWindowLimiter(limit=240, window_seconds=600)
# Public sign-up links: a few names per phone is normal, a script filling a list is not.
_signup_entry_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
# Giải mở: a club may register several pairs from one phone.
_open_tour_entry_limiter = SlidingWindowLimiter(limit=30, window_seconds=3600)
# Giải mở referee link: calls and scores. Every court's referee may share the venue wifi.
_open_tour_ref_limiter = SlidingWindowLimiter(limit=600, window_seconds=600)
# Sổ quỹ link: picking a name and "Mình đã chuyển" reports, per IP.
_fund_link_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
# Trang trả tiền of one evening: "Mình đã chuyển" reports, per IP.
_pay_link_limiter = SlidingWindowLimiter(limit=30, window_seconds=3600)
# Personal drinks/snacks added from that same pay page, per IP.
_self_item_limiter = SlidingWindowLimiter(limit=30, window_seconds=3600)
# "Báo cáo trang này" on that pay page, per IP.
_pay_report_limiter = SlidingWindowLimiter(limit=10, window_seconds=3600)
# SePay webhook calls with a wrong token or key, per IP (stops guessing).
_autopay_failures = SlidingWindowLimiter(limit=20, window_seconds=600)
# Đăng nhập nhanh (Đợt 7): starting a login with Zalo / Facebook / Google, per IP.
_login_start_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)
# Điểm danh QR (Đợt 8.6): a whole court on one wifi scans within minutes.
_checkin_limiter = SlidingWindowLimiter(limit=120, window_seconds=600)
# Nhận tên sau đăng nhập (15/12/2026): asking a host to confirm a name, per IP.
_name_claim_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
MIN_ADMIN_KEY_LEN_FOR_WRITE = 12


def reset_limiters() -> None:
    """Forget all throttle state (tests)."""
    for limiter in (
        _event_limiter,
        _admin_failures,
        _admin_burst,
        _group_create_limiter,
        _join_request_limiter,
        _code_failures,
        _ad_request_limiter,
        _pro_request_limiter,
        _advisor_limiter,
        _signup_entry_limiter,
        _open_tour_entry_limiter,
        _open_tour_ref_limiter,
        _fund_link_limiter,
        _pay_link_limiter,
        _self_item_limiter,
        _pay_report_limiter,
        _checkin_limiter,
        _name_claim_limiter,
        _autopay_failures,
        _login_start_limiter,
    ):
        limiter.clear()
    from api import routes_company, routes_court_photos, routes_courts, routes_data, routes_handoff, routes_partner_pages, routes_profile, routes_shops, routes_stories  # their own limiters (imported late: they import this module)

    routes_courts.reset_limiters()
    routes_data.reset_limiters()
    routes_shops.reset_limiters()
    routes_partner_pages.reset_limiters()
    routes_company.reset_limiters()
    routes_court_photos.reset_limiters()
    routes_handoff.reset_limiters()
    routes_profile.reset_limiters()
    routes_stories.reset_limiters()


# ---------- Đăng nhập nhanh (Đợt 7) ----------
# An optional login, kept in an httpOnly cookie like the admin page (6.1). Paying, signing up
# and reading a group never need it. With `features.host_login` on, a group whose host has
# logged in once ("claimed") needs a logged-in host for owner actions: an owner device that
# is not logged in is served as a member, so every owner check in the app follows.
LOGIN_COOKIE = "smashpay_login"
LOGIN_COOKIE_PATH = "/api"
LOGIN_SECONDS = 180 * 86400
LOGIN_TOUCH_SECONDS = 3600  # refresh last_seen / expiry at most once an hour
LOGIN_HEADER = "X-SmashPay-Login"  # on a 403: "host" = log in to do this


def login_session_id(token: str) -> str:
    return hashlib.sha256(f"login\n{token}".encode()).hexdigest()


def login_account_id(request: Request) -> Optional[int]:
    """The logged-in account of this browser, or None. Rolls the 180-day expiry on use."""
    token = request.cookies.get(LOGIN_COOKIE, "")
    if not token or len(token) > 200:
        return None
    sid = login_session_id(token)
    now = time.time()
    with db_cursor() as cur:
        cur.execute("SELECT account_id, last_seen, expires_at FROM account_sessions WHERE id = ?", (sid,))
        row = cur.fetchone()
        if not row:
            return None
        if float(row["expires_at"]) <= now:
            cur.execute("DELETE FROM account_sessions WHERE id = ?", (sid,))
            return None
        if now - float(row["last_seen"]) > LOGIN_TOUCH_SECONDS:
            cur.execute(
                "UPDATE account_sessions SET last_seen = ?, expires_at = ? WHERE id = ?",
                (now, now + LOGIN_SECONDS, sid),
            )
            # Đợt 8.9: the phone's cookie must roll too, or it still expires 180 days after
            # the first login however often the app is used (refresh_login_cookie sends it).
            request.state.smashpay_login_refresh = token
        return int(row["account_id"])


def refresh_login_cookie(request: Request, response) -> None:
    """Send the login cookie again with a fresh 180 days when the session was just rolled."""
    token = getattr(request.state, "smashpay_login_refresh", None)
    if not token:
        return
    proto = request.headers.get("x-forwarded-proto", "") or request.url.scheme
    response.set_cookie(
        LOGIN_COOKIE,
        token,
        max_age=LOGIN_SECONDS,
        path=LOGIN_COOKIE_PATH,
        httponly=True,
        secure=proto.split(",")[0].strip() == "https",
        samesite="lax",
    )


def group_claimed(cur, group_id: int) -> bool:
    """A host of this group has logged in at least once."""
    cur.execute("SELECT 1 FROM account_links WHERE group_id = ? AND role = 'owner' LIMIT 1", (group_id,))
    return cur.fetchone() is not None


def is_group_host(cur, account_id: Optional[int], group_id: int) -> bool:
    if not account_id:
        return False
    cur.execute(
        "SELECT 1 FROM account_links WHERE account_id = ? AND group_id = ? AND role = 'owner'",
        (account_id, group_id),
    )
    return cur.fetchone() is not None


def login_required_error(detail: str = "Việc này cần host đăng nhập. Bấm Đăng nhập rồi làm lại nhé.") -> HTTPException:
    # 403, not 401: a 401 makes the app forget the group on this phone.
    return HTTPException(status_code=403, detail=detail, headers={LOGIN_HEADER: "host"})


def heal_leader(cur, group_id: int) -> None:
    """A group with host phones but no Trưởng nhóm gets one: the oldest active owner phone.

    One statement. A group that already has an active leader row is left alone.
    """
    cur.execute(
        """
        UPDATE access_tokens SET is_leader = 1
        WHERE group_id = ?
          AND status = 'active'
          AND role = 'owner'
          AND NOT EXISTS (
              SELECT 1 FROM access_tokens
              WHERE group_id = ? AND status = 'active' AND is_leader = 1
          )
          AND rowid = (
              SELECT rowid FROM access_tokens
              WHERE group_id = ? AND status = 'active' AND role = 'owner'
              ORDER BY created_at ASC, rowid ASC
              LIMIT 1
          )
        """,
        (group_id, group_id, group_id),
    )


def _account_leads(cur, group_id: int, account_id: Optional[int]) -> bool:
    """The leader follows the login: another active phone of the same account is Trưởng nhóm."""
    if not account_id:
        return False
    cur.execute(
        """
        SELECT 1 FROM access_tokens
        WHERE group_id = ? AND status = 'active' AND account_id = ? AND is_leader = 1
        LIMIT 1
        """,
        (group_id, account_id),
    )
    return cur.fetchone() is not None


def require_access(request: Request, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Hãy vào nhóm trước.")
    token = authorization.split(" ", 1)[1].strip()
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT t.token, t.role, t.group_id, t.label, t.device_key, t.status, t.account_id,
                   t.is_leader, g.name, g.invite_code, g.owner_code, g.plan, g.pro_until
            FROM access_tokens t
            JOIN groups g ON g.id = t.group_id
            WHERE t.token = ? AND t.status = 'active'
            """,
            (token,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Phiên nhóm không còn. Hãy vào lại bằng mã nhóm.")
    access = dict(row)
    access["host_needs_login"] = False
    group_id = int(access["group_id"])
    token_leads = int(access.get("is_leader") or 0) == 1
    if access["role"] == "owner":
        if not token_leads:
            # A Phó nhóm phone reads once; only a group left with no leader at all writes (heal).
            with db_cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM access_tokens WHERE group_id = ? AND status = 'active' AND is_leader = 1 LIMIT 1",
                    (group_id,),
                )
                if cur.fetchone() is None:
                    heal_leader(cur, group_id)
                    cur.execute("SELECT is_leader FROM access_tokens WHERE token = ?", (access["token"],))
                    fresh = cur.fetchone()
                    token_leads = bool(fresh and int(fresh["is_leader"] or 0) == 1)
        if feature_on("host_login"):
            account_id = login_account_id(request)
            with db_cursor() as cur:
                if group_claimed(cur, group_id) and not is_group_host(cur, account_id, group_id):
                    access["role"] = "member"
                    access["host_needs_login"] = True
    elif access.get("account_id") and request.cookies.get(LOGIN_COOKIE):
        # Đồng host follows the account: a logged-in host is host on any of their phones.
        account_id = login_account_id(request)
        if account_id and account_id == access["account_id"]:
            with db_cursor() as cur:
                if is_group_host(cur, account_id, group_id):
                    access["role"] = "owner"
    # False when host_login lowered this phone to a member. True when this phone's row is the
    # leader, or another active phone of the same login in this group is.
    access["is_leader"] = False
    if access["role"] == "owner":
        leads = token_leads
        if not leads and access.get("account_id"):
            with db_cursor() as cur:
                leads = _account_leads(cur, group_id, access["account_id"])
        access["is_leader"] = leads
    return access


def _optional_group_id(authorization: Optional[str]) -> Optional[int]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    with db_cursor() as cur:
        cur.execute(
            "SELECT group_id FROM access_tokens WHERE token = ? AND status = 'active'",
            (token,),
        )
        row = cur.fetchone()
    return int(row["group_id"]) if row else None


def require_owner(access: Dict[str, Any] = Depends(require_access)) -> Dict[str, Any]:
    if access["role"] != "owner":
        if access.get("host_needs_login"):
            raise login_required_error()
        raise HTTPException(status_code=403, detail="Chỉ chủ nhóm làm được việc này.")
    return access


def ensure_host(access: Dict[str, Any], detail: str = "Chỉ chủ nhóm làm được việc này.") -> None:
    """For a route any member may call where one part of it (changing who receives money)
    is the host's alone."""
    if access.get("role") != "owner":
        if access.get("host_needs_login"):
            raise login_required_error()
        raise HTTPException(status_code=403, detail=detail)


def ensure_leader(access: Dict[str, Any], detail: str = "Chỉ Trưởng nhóm làm được việc này.") -> None:
    """Trưởng nhóm only. A Phó nhóm (owner, not leader) is refused. A host phone that
    host_login lowered gets the same login error as ensure_host."""
    if not access.get("is_leader"):
        if access.get("host_needs_login"):
            raise login_required_error()
        raise HTTPException(status_code=403, detail=detail)


def require_leader(access: Dict[str, Any] = Depends(require_access)) -> Dict[str, Any]:
    ensure_leader(access)
    return access


def require_pro_owner(access: Dict[str, Any] = Depends(require_owner)) -> Dict[str, Any]:
    """Owner of a group whose PRO plan is running (402 for free / expired groups)."""
    if not pro_is_active(access.get("plan"), access.get("pro_until")):
        raise HTTPException(
            status_code=402,
            detail="Tính năng này dành cho nhóm PRO. Nâng cấp ở thẻ ⭐ PRO trong tab Thành viên.",
        )
    return access


def _ip_or_none(value: str) -> Optional[ipaddress._BaseAddress]:
    text = str(value or "").strip().strip('"')
    if text.startswith("[") and "]" in text:  # [2001:db8::1]:443
        text = text[1 : text.index("]")]
    elif text.count(":") == 1:  # 203.0.113.5:51234
        text = text.split(":", 1)[0]
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def _client_ip(request: Request) -> str:
    """The address the rate limits count, as the machine in front of the app saw it.

    X-Forwarded-For is a list each proxy appends to; only its right end was written by our
    own proxy (Botkeep's nginx), so that is the part to trust (16/12/2026). If the app is
    reached directly from a public address, that address is the caller and the header is
    ignored; behind a proxy (private or loopback peer), walk the list from the right past
    private hops and take the first public address. Nothing public in the list (local runs,
    tests): the right-most entry.
    """
    peer_text = request.client.host if request.client else ""
    peer = _ip_or_none(peer_text)
    if peer is not None and peer.is_global:
        return str(peer)
    hops = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    for hop in reversed(hops):
        ip = _ip_or_none(hop)
        if ip is not None and ip.is_global:
            return str(ip)
    if hops:
        return hops[-1][:64]
    return peer_text or "unknown"


# ---------- Phiên quản trị (Đợt 6.1) ----------
# The page trades the key for a short session in an httpOnly cookie, so the browser never
# keeps the key itself. A session row is stored under sha256(key, token): changing the key
# on the server ends every old session, and the table holds nothing that reveals the key.
ADMIN_COOKIE = "smashpay_admin"
ADMIN_COOKIE_PATH = "/api/admin"
ADMIN_IDLE_SECONDS = 30 * 60
ADMIN_REMEMBER_SECONDS = 30 * 86400
ADMIN_CSRF_HEADER = "x-smashpay-admin"  # a cross-site form cannot send a custom header


def admin_session_id(key: str, token: str) -> str:
    return hashlib.sha256(f"{key}\n{token}".encode()).hexdigest()


def admin_lockout(ip: str) -> Optional[Dict[str, Any]]:
    wait = _admin_burst.retry_after(ip)
    if wait:
        return {"detail": f"Sai khóa {ADMIN_BURST_LIMIT} lần liền. Chờ {wait} giây rồi thử lại.", "retry_after": wait}
    if _admin_failures.blocked(ip):
        wait = _admin_failures.retry_after(ip)
        return {"detail": "Sai khóa quá nhiều lần. Thử lại sau 10 phút.", "retry_after": wait}
    return None


def record_admin_failure(ip: str) -> int:
    """Count one wrong key; return how many tries are left this minute."""
    _admin_failures.record(ip)
    _admin_burst.record(ip)
    return max(0, ADMIN_BURST_LIMIT - _admin_burst.count(ip))


def admin_session(token: Optional[str], key: str, touch: bool = True) -> Optional[Dict[str, Any]]:
    """The live session for this cookie, or None (expired rows are removed)."""
    if not token or not key:
        return None
    sid = admin_session_id(key, token)
    now = time.time()
    with db_cursor() as cur:
        cur.execute("SELECT * FROM admin_sessions WHERE id = ?", (sid,))
        row = cur.fetchone()
        if not row:
            return None
        idle = now - float(row["last_seen"])
        if now > float(row["expires_at"]) or (not row["remember"] and idle > ADMIN_IDLE_SECONDS):
            cur.execute("DELETE FROM admin_sessions WHERE id = ?", (sid,))
            return None
        if touch and idle > 15:
            cur.execute("UPDATE admin_sessions SET last_seen = ? WHERE id = ?", (now, sid))
        return {**dict(row), "last_seen": now if touch else float(row["last_seen"])}


def require_admin(
    request: Request,
    x_admin_key: Optional[str] = Header(default=None),
    x_smashpay_admin: Optional[str] = Header(default=None),
) -> str:
    expected = get_admin_key()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Chưa cấu hình biến môi trường SMASHPAY_ADMIN_KEY trên máy chủ.",
        )
    token = request.cookies.get(ADMIN_COOKIE)
    if not x_admin_key and token:
        if x_smashpay_admin != "1":
            raise HTTPException(status_code=403, detail="Yêu cầu quản trị không hợp lệ.")
        if admin_session(token, expected):
            return expected
        raise HTTPException(status_code=401, detail="Phiên quản trị đã hết. Mở khóa lại nhé.")
    ip = _client_ip(request)
    locked = admin_lockout(ip)
    if locked:
        raise HTTPException(status_code=429, detail=locked["detail"], headers={"Retry-After": str(locked["retry_after"])})
    if not x_admin_key:
        raise HTTPException(status_code=401, detail="Trang quản trị đang khóa.")
    if not hmac.compare_digest(x_admin_key.strip().encode(), expected.encode()):
        record_admin_failure(ip)
        raise HTTPException(status_code=403, detail="Mã quản trị không đúng.")
    return expected


def require_admin_write(expected: str = Depends(require_admin)) -> str:
    # Saving can redirect the coffee-tip bank account, so a guessable key must not unlock it.
    if len(expected) < MIN_ADMIN_KEY_LEN_FOR_WRITE:
        raise HTTPException(
            status_code=403,
            detail=(
                f"SMASHPAY_ADMIN_KEY trên máy chủ đang ngắn hơn {MIN_ADMIN_KEY_LEN_FOR_WRITE} ký tự. "
                "Hãy đặt mã dài hơn (tab Environment trên Botkeep) để mở khóa chức năng lưu cấu hình."
            ),
        )
    return expected
