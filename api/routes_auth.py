"""Đăng nhập nhanh tùy chọn (Đợt 7): Zalo, Facebook, Google.

Players never need it to pay, sign up or read a group: it only keeps their groups, their
name in each group (so points, Elo and history follow) when they change phones. Hosts need
it for owner actions only when the owner turns on `features.host_login`.

One person, two ways of logging in: when the phone already belongs to an account (its group
devices are linked) or someone is logged in, a new login method is never turned into a
second account silently: the app asks "gộp?" first.
"""

import hashlib
import secrets
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

import login_providers
from api import accounts, consents, gear, name_claims, profiles
from api.deps import (
    LOGIN_COOKIE,
    LOGIN_COOKIE_PATH,
    LOGIN_SECONDS,
    _client_ip,
    _login_start_limiter,
    login_account_id,
    login_session_id,
    require_access,
)
from api.routes_groups import _group_login
from database import db_cursor
from monetization import feature_on, record_monetization_event

router = APIRouter()

STATE_SECONDS = 600
MERGE_COOKIE = "smashpay_merge"
MERGE_COOKIE_PATH = "/api/auth"
APP_HEADER = "x-smashpay-app"  # a cross-site form cannot send a custom header
MAX_DEVICE_TOKENS = 30


class AuthStartIn(BaseModel):
    provider: str = Field(default="", max_length=20)
    next: str = Field(default="", max_length=200)
    tokens: List[str] = Field(default_factory=list, max_length=MAX_DEVICE_TOKENS)


class DeviceTokenIn(BaseModel):
    token: str = Field(default="", max_length=200)
    member_id: Optional[int] = None


class LinkDeviceIn(BaseModel):
    devices: List[DeviceTokenIn] = Field(default_factory=list, max_length=MAX_DEVICE_TOKENS)


class MergeAnswerIn(BaseModel):
    accept: bool = False


def _need_app_header(request: Request) -> None:
    if request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")


def _secure(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "") or request.url.scheme
    return proto.split(",")[0].strip() == "https"


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _safe_next(path: str) -> str:
    """Only a path on this site: no other host, no scheme, no backslash tricks."""
    path = str(path or "").strip()
    if not path.startswith("/") or path.startswith("//") or "\\" in path or "\n" in path or "\r" in path:
        return "/"
    return path[:200]


def _with_flag(path: str, value: str) -> str:
    base, _, frag = _safe_next(path).partition("#")
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}dang-nhap={value}" + (f"#{frag}" if frag else "")


def _start_session(cur, response, request: Request, account_id: int) -> None:
    token = secrets.token_urlsafe(32)
    now = time.time()
    cur.execute(
        "INSERT INTO account_sessions (id, account_id, created_at, last_seen, expires_at) VALUES (?, ?, ?, ?, ?)",
        (login_session_id(token), account_id, now, now, now + LOGIN_SECONDS),
    )
    cur.execute("UPDATE accounts SET last_login_at = datetime('now', 'localtime') WHERE id = ?", (account_id,))
    response.set_cookie(
        LOGIN_COOKIE,
        token,
        max_age=LOGIN_SECONDS,
        path=LOGIN_COOKIE_PATH,
        httponly=True,
        secure=_secure(request),
        samesite="lax",  # set on the way back from Zalo / Facebook / Google (a top-level visit)
    )


def _end_session(cur, request: Request) -> None:
    token = request.cookies.get(LOGIN_COOKIE, "")
    if token:
        cur.execute("DELETE FROM account_sessions WHERE id = ?", (login_session_id(token),))


def _clear_login_cookie(response, request: Request) -> None:
    response.delete_cookie(LOGIN_COOKIE, path=LOGIN_COOKIE_PATH, httponly=True, secure=_secure(request), samesite="lax")


def _clear_merge_cookie(response, request: Request) -> None:
    response.delete_cookie(MERGE_COOKIE, path=MERGE_COOKIE_PATH, httponly=True, secure=_secure(request), samesite="lax")


def _new_account(cur, provider: str, subject: str, name: str) -> int:
    cur.execute("INSERT INTO accounts (name) VALUES (?)", (name,))
    account_id = int(cur.lastrowid)
    cur.execute(
        "INSERT INTO account_identities (provider, subject, account_id, name) VALUES (?, ?, ?, ?)",
        (provider, subject, account_id, name),
    )
    return account_id


def _attach(cur, account_id: int, provider: str, subject: str, name: str) -> None:
    cur.execute(
        """
        INSERT INTO account_identities (provider, subject, account_id, name) VALUES (?, ?, ?, ?)
        ON CONFLICT(provider, subject) DO UPDATE SET account_id = excluded.account_id, name = excluded.name
        """,
        (provider, subject, account_id, name),
    )
    cur.execute("UPDATE accounts SET name = ? WHERE id = ? AND name = ''", (name, account_id))


def _device_account(cur, tokens: List[str]) -> Optional[int]:
    """The account this phone already belongs to (via its group devices), if exactly one."""
    clean = [t.strip() for t in tokens if t and len(t.strip()) <= 200][:MAX_DEVICE_TOKENS]
    if not clean:
        return None
    marks = ",".join("?" for _ in clean)
    cur.execute(
        f"""
        SELECT t.account_id, MAX(a.last_login_at) AS seen FROM access_tokens t
        JOIN accounts a ON a.id = t.account_id
        WHERE t.token IN ({marks}) AND t.status = 'active'
        GROUP BY t.account_id ORDER BY seen DESC
        """,
        clean,
    )
    rows = cur.fetchall()
    return int(rows[0]["account_id"]) if rows else None


@router.get("/api/auth/providers")
def auth_providers():
    """Which login buttons to show (only providers the owner has registered)."""
    return {
        "providers": [{"id": p, "label": login_providers.LABELS[p]} for p in login_providers.configured()],
        "host_login": feature_on("host_login"),
    }


@router.post("/api/auth/start")
def auth_start(payload: AuthStartIn, request: Request):
    _need_app_header(request)
    provider = payload.provider.strip().lower()
    if provider not in login_providers.configured():
        raise HTTPException(status_code=404, detail="Cách đăng nhập này chưa mở.")
    if not _login_start_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử đăng nhập nhiều quá. Đợi vài phút nhé.")
    state = secrets.token_urlsafe(24)
    verifier = login_providers.new_verifier()
    now = time.time()
    current = login_account_id(request)
    with db_cursor() as cur:
        consents.ensure_adult(cur, request)
        cur.execute("DELETE FROM auth_states WHERE created_at < ?", (now - STATE_SECONDS,))
        cur.execute("DELETE FROM auth_merges WHERE created_at < ?", (now - STATE_SECONDS,))
        hint = None if current else _device_account(cur, payload.tokens)
        cur.execute(
            """
            INSERT INTO auth_states (id, provider, verifier, current_account_id, hint_account_id, next, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (_sha(state), provider, verifier, current, hint, _safe_next(payload.next), now),
        )
    return {"url": login_providers.authorize_url(provider, state, verifier)}


def _ask_merge(cur, request: Request, merge: Dict[str, Any], next_path: str) -> RedirectResponse:
    token = secrets.token_urlsafe(24)
    cur.execute(
        """
        INSERT INTO auth_merges (id, provider, subject, name, into_account_id, from_account_id, started_logged_in, next, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            _sha(token),
            merge["provider"],
            merge["subject"],
            merge["name"],
            merge["into"],
            merge.get("from"),
            1 if merge.get("logged_in") else 0,
            next_path,
            time.time(),
        ),
    )
    response = RedirectResponse(_with_flag(next_path, "gop"), status_code=303)
    response.set_cookie(
        MERGE_COOKIE, token, max_age=STATE_SECONDS, path=MERGE_COOKIE_PATH, httponly=True, secure=_secure(request), samesite="lax"
    )
    return response


@router.get("/api/auth/{provider}/callback")
def auth_callback(provider: str, request: Request, code: str = "", state: str = "", error: str = ""):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM auth_states WHERE id = ?", (_sha(state or "-"),))
        row = cur.fetchone()
        if row:
            cur.execute("DELETE FROM auth_states WHERE id = ?", (row["id"],))
    if not row or row["provider"] != provider or time.time() - float(row["created_at"]) > STATE_SECONDS:
        return RedirectResponse(_with_flag("/", "het-han"), status_code=303)
    next_path = row["next"] or "/"
    if error or not code:
        return RedirectResponse(_with_flag(next_path, "huy"), status_code=303)
    try:
        profile = login_providers.fetch_profile(provider, code[:2000], row["verifier"])
    except login_providers.LoginError:
        return RedirectResponse(_with_flag(next_path, "loi"), status_code=303)
    subject, name = profile["subject"], profile["name"]
    current = row["current_account_id"]
    hint = row["hint_account_id"]
    with db_cursor() as cur:
        if current and not accounts.account_brief(cur, current):
            current = None
        if hint and not accounts.account_brief(cur, hint):
            hint = None
        cur.execute("SELECT account_id FROM account_identities WHERE provider = ? AND subject = ?", (provider, subject))
        known = cur.fetchone()
        owner_of_identity = int(known["account_id"]) if known else None
        base = {"provider": provider, "subject": subject, "name": name}
        if owner_of_identity:
            if current and current != owner_of_identity:
                # Logged in as A, added a method that already is account B: ask before merging.
                return _ask_merge(cur, request, {**base, "into": current, "from": owner_of_identity, "logged_in": True}, next_path)
            if not current and hint and hint != owner_of_identity:
                return _ask_merge(cur, request, {**base, "into": hint, "from": owner_of_identity}, next_path)
            cur.execute(
                "UPDATE account_identities SET name = ?, last_login_at = datetime('now', 'localtime') WHERE provider = ? AND subject = ?",
                (name, provider, subject),
            )
            account_id, flag = owner_of_identity, "ok"
        elif current:
            # Logged in and asked to add this method: that was the question already.
            _attach(cur, current, provider, subject, name)
            account_id, flag = current, "them"
        elif hint:
            # This phone already belongs to an account: one person, a second way in? Ask.
            return _ask_merge(cur, request, {**base, "into": hint, "from": None}, next_path)
        else:
            account_id, flag = _new_account(cur, provider, subject, name), "ok"
        mail_hint = str(profile.get("hint") or "")[:80]
        if mail_hint:
            cur.execute(
                "UPDATE account_identities SET hint = ? WHERE provider = ? AND subject = ?",
                (mail_hint, provider, subject),
            )
        record_monetization_event(cur, "login", provider)
        response = RedirectResponse(_with_flag(next_path, flag), status_code=303)
        if account_id != current:
            _end_session(cur, request)
            _start_session(cur, response, request, account_id)
        return response


def _pending_merge(cur, request: Request) -> Optional[Dict[str, Any]]:
    token = request.cookies.get(MERGE_COOKIE, "")
    if not token:
        return None
    cur.execute("SELECT * FROM auth_merges WHERE id = ?", (_sha(token),))
    row = cur.fetchone()
    if not row or time.time() - float(row["created_at"]) > STATE_SECONDS:
        return None
    return dict(row)


@router.get("/api/auth/merge")
def merge_question(request: Request):
    with db_cursor() as cur:
        merge = _pending_merge(cur, request)
        if not merge:
            raise HTTPException(status_code=404, detail="Hết hạn. Đăng nhập lại nhé.")
        return {
            "provider": merge["provider"],
            "provider_label": login_providers.LABELS.get(merge["provider"], merge["provider"]),
            "name": merge["name"],
            "into": accounts.account_brief(cur, merge["into_account_id"]),
            "other": accounts.account_brief(cur, merge["from_account_id"]),
        }


@router.post("/api/auth/merge")
def merge_answer(payload: MergeAnswerIn, request: Request):
    _need_app_header(request)
    with db_cursor() as cur:
        merge = _pending_merge(cur, request)
        if not merge:
            raise HTTPException(status_code=404, detail="Hết hạn. Đăng nhập lại nhé.")
        cur.execute("DELETE FROM auth_merges WHERE id = ?", (merge["id"],))
        into = int(merge["into_account_id"])
        other = merge["from_account_id"]
        provider, subject, name = merge["provider"], merge["subject"], merge["name"]
        if payload.accept:
            if other:
                accounts.absorb(cur, into, int(other))
            _attach(cur, into, provider, subject, name)
            account_id = into
            record_monetization_event(cur, "login", "merge")
        elif other:
            # Not the same person: keep the two accounts apart. Logged in → stay as you were.
            account_id = into if merge["started_logged_in"] else int(other)
        else:
            account_id = _new_account(cur, provider, subject, name)
        view = accounts.account_view(cur, account_id)
        response = JSONResponse({"ok": True, "merged": payload.accept, **view})
        if login_account_id(request) != account_id:
            _end_session(cur, request)
            _start_session(cur, response, request, account_id)
        _clear_merge_cookie(response, request)
        return response


@router.get("/api/account")
def my_account(request: Request):
    account_id = login_account_id(request)
    with db_cursor() as cur:
        if not account_id:
            return {"account": None, "groups": []}
        return accounts.account_view(cur, account_id)


@router.post("/api/auth/logout")
def auth_logout(request: Request):
    _need_app_header(request)
    response = JSONResponse({"ok": True})
    with db_cursor() as cur:
        _end_session(cur, request)
    _clear_login_cookie(response, request)
    return response


@router.delete("/api/account")
def delete_account(request: Request):
    """Xóa tài khoản đăng nhập: logins, sessions and links go. Groups, names, money and
    matches stay with the group; this phone stays in its groups as before."""
    _need_app_header(request)
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập.")
    response = JSONResponse({"ok": True})
    with db_cursor() as cur:
        name_claims.account_deleted(cur, account_id)
        profiles.account_deleted(cur, account_id)
        gear.account_deleted(cur, account_id)
        cur.execute("UPDATE access_tokens SET account_id = NULL WHERE account_id = ?", (account_id,))
        cur.execute("DELETE FROM auth_merges WHERE into_account_id = ? OR from_account_id = ?", (account_id, account_id))
        cur.execute("DELETE FROM account_links WHERE account_id = ?", (account_id,))
        cur.execute("DELETE FROM account_sessions WHERE account_id = ?", (account_id,))
        cur.execute("DELETE FROM account_identities WHERE account_id = ?", (account_id,))
        cur.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    _clear_login_cookie(response, request)
    return response


@router.post("/api/account/link-device")
def link_device(payload: LinkDeviceIn, request: Request):
    """Right after logging in (and when this phone joins a group while logged in): tie the
    phone's group devices and its "bạn là ai" names to the account."""
    _need_app_header(request)
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập.")
    linked = 0
    changed = 0
    with db_cursor() as cur:
        for item in payload.devices:
            cur.execute(
                "SELECT token, group_id, role, account_id FROM access_tokens WHERE token = ? AND status = 'active'",
                (item.token.strip(),),
            )
            row = cur.fetchone()
            if not row:
                continue
            if row["account_id"] != account_id:
                changed += 1  # newly tied to this login: rights that follow the login may change
            accounts.link_token(cur, account_id, dict(row), item.member_id)
            linked += 1
        return {"linked": linked, "changed": changed, **accounts.account_view(cur, account_id)}


@router.post("/api/account/groups/{group_id}/enter")
def enter_group(group_id: int, request: Request):
    """Open one of the account's groups on this phone (a new device, same rights as before)."""
    _need_app_header(request)
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập.")
    with db_cursor() as cur:
        cur.execute("SELECT role, member_id FROM account_links WHERE account_id = ? AND group_id = ?", (account_id, group_id))
        link = cur.fetchone()
        if not link:
            raise HTTPException(status_code=404, detail="Tài khoản này chưa ở nhóm đó.")
        cur.execute("SELECT * FROM groups WHERE id = ?", (group_id,))
        group_row = cur.fetchone()
        if not group_row:
            raise HTTPException(status_code=404, detail="Nhóm không còn.")
        # A host coming back on a new phone is not a new co-host, so the 6-device cap of
        # "Cho làm đồng host" does not apply here.
        body = _group_login(cur, group_row, link["role"])
        cur.execute("SELECT name FROM accounts WHERE id = ?", (account_id,))
        name = (cur.fetchone() or {"name": ""})["name"]
        cur.execute(
            "UPDATE access_tokens SET account_id = ?, label = ? WHERE token = ?",
            (account_id, (f"{name} · đăng nhập" if name else "Đăng nhập")[:40], body["token"]),
        )
        record_monetization_event(cur, "login", "restore_group", group_id=group_id)
        return {**body, "member_id": link["member_id"]}


@router.get("/api/account/group-status")
def group_login_status(request: Request, access: Dict[str, Any] = Depends(require_access)):
    """For the group screen: is this group's host login on, and is this phone logged in."""
    account_id = login_account_id(request)
    with db_cursor() as cur:
        cur.execute("SELECT 1 FROM account_links WHERE group_id = ? AND role = 'owner' LIMIT 1", (access["group_id"],))
        claimed = cur.fetchone() is not None
        cur.execute(
            "SELECT role FROM account_links WHERE account_id = ? AND group_id = ?",
            (account_id or 0, access["group_id"]),
        )
        mine = cur.fetchone()
    return {
        "enforced": feature_on("host_login"),
        "claimed": claimed,
        "logged_in": bool(account_id),
        "linked_role": mine["role"] if mine else None,
        "host_needs_login": bool(access.get("host_needs_login")),
    }
