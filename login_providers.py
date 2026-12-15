"""Đăng nhập nhanh (Đợt 7): Zalo, Facebook, Google over plain OAuth 2.0.

Standard library only (no new package). The owner registers an app with each provider and
puts its id + secret in the server environment; a provider missing either one is simply not
offered, so nothing shows until the owner has done that. Secrets never reach the browser.

Endpoints follow each provider's public docs as of 12/2026 — check them against the
provider's dashboard when registering (see docs/handoff-2026-12.md, Đợt 7).
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

PROVIDERS = ("zalo", "facebook", "google")  # default button order
LABELS = {"zalo": "Zalo", "facebook": "Facebook", "google": "Google"}
ENV_KEYS = {
    "zalo": ("SMASHPAY_ZALO_APP_ID", "SMASHPAY_ZALO_APP_SECRET"),
    "facebook": ("SMASHPAY_FACEBOOK_APP_ID", "SMASHPAY_FACEBOOK_APP_SECRET"),
    "google": ("SMASHPAY_GOOGLE_CLIENT_ID", "SMASHPAY_GOOGLE_CLIENT_SECRET"),
}
FACEBOOK_VERSION = "v21.0"
DEFAULT_PUBLIC_URL = "https://smashpay.bot-keep.xyz"
TIMEOUT_SECONDS = 10
NAME_MAX = 60


class LoginError(Exception):
    """The provider refused the code or answered with something unexpected."""


def credentials(provider: str) -> Optional[Tuple[str, str]]:
    keys = ENV_KEYS.get(provider)
    if not keys:
        return None
    app_id = os.environ.get(keys[0], "").strip()
    secret = os.environ.get(keys[1], "").strip()
    return (app_id, secret) if app_id and secret else None


def configured() -> List[str]:
    return [p for p in PROVIDERS if credentials(p)]


def public_url() -> str:
    """Where the provider sends people back. https only, except a local dev server."""
    url = os.environ.get("SMASHPAY_PUBLIC_URL", "").strip().rstrip("/")
    if url.startswith("https://") or url.startswith(("http://localhost:", "http://127.0.0.1:")):
        return url
    return DEFAULT_PUBLIC_URL


def redirect_uri(provider: str) -> str:
    return f"{public_url()}/api/auth/{provider}/callback"


def new_verifier() -> str:
    return secrets.token_urlsafe(48)


def code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def authorize_url(provider: str, state: str, verifier: str) -> str:
    creds = credentials(provider)
    if not creds:
        raise LoginError("not configured")
    app_id = creds[0]
    uri = redirect_uri(provider)
    if provider == "zalo":
        query = {"app_id": app_id, "redirect_uri": uri, "code_challenge": code_challenge(verifier), "state": state}
        return "https://oauth.zaloapp.com/v4/permission?" + urllib.parse.urlencode(query)
    if provider == "facebook":
        query = {"client_id": app_id, "redirect_uri": uri, "state": state, "response_type": "code", "scope": "public_profile"}
        return f"https://www.facebook.com/{FACEBOOK_VERSION}/dialog/oauth?" + urllib.parse.urlencode(query)
    if provider == "google":
        query = {
            "client_id": app_id,
            "redirect_uri": uri,
            "response_type": "code",
            "scope": "openid profile email",
            "state": state,
            "code_challenge": code_challenge(verifier),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(query)
    raise LoginError("unknown provider")


def _http_json(url: str, data: Optional[Dict[str, str]] = None, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
    if body is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("Accept", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            parsed = json.loads(res.read().decode("utf-8") or "{}")
    except (urllib.error.URLError, ValueError, OSError) as exc:  # HTTPError is a URLError
        raise LoginError(type(exc).__name__) from None
    if not isinstance(parsed, dict):
        raise LoginError("bad answer")
    return parsed


def _clean_name(value: Any) -> str:
    return " ".join(str(value or "").split())[:NAME_MAX]


def mask_email(value: Any) -> str:
    """h•••g@gmail.com: enough for a host to ask "is this you?", too little to write to.
    Only this form is ever stored."""
    text = str(value or "").strip().lower()
    local, _, domain = text.partition("@")
    if not local or "." not in domain or len(text) > 254 or any(ch.isspace() for ch in text):
        return ""
    tail = local[-1] if len(local) >= 3 else ""
    return f"{local[0]}•••{tail}@{domain}"[:80]


def fetch_profile(provider: str, code: str, verifier: str) -> Dict[str, str]:
    """Trade the one-time code for the person's id at that provider and display name
    (and, from Google, the masked e-mail a host sees when confirming a name)."""
    creds = credentials(provider)
    if not creds or not code:
        raise LoginError("not configured")
    app_id, secret = creds
    if provider == "zalo":
        token = _http_json(
            "https://oauth.zaloapp.com/v4/access_token",
            {"code": code, "app_id": app_id, "grant_type": "authorization_code", "code_verifier": verifier},
            {"secret_key": secret},
        ).get("access_token")
        if not token:
            raise LoginError("no token")
        me = _http_json("https://graph.zalo.me/v2.0/me?fields=id,name", headers={"access_token": str(token)})
        subject = str(me.get("id") or "")
    elif provider == "facebook":
        token = _http_json(
            f"https://graph.facebook.com/{FACEBOOK_VERSION}/oauth/access_token?"
            + urllib.parse.urlencode(
                {"client_id": app_id, "client_secret": secret, "redirect_uri": redirect_uri(provider), "code": code}
            )
        ).get("access_token")
        if not token:
            raise LoginError("no token")
        proof = hmac.new(secret.encode(), str(token).encode(), hashlib.sha256).hexdigest()
        me = _http_json(
            f"https://graph.facebook.com/{FACEBOOK_VERSION}/me?"
            + urllib.parse.urlencode({"fields": "id,name", "access_token": token, "appsecret_proof": proof})
        )
        subject = str(me.get("id") or "")
    elif provider == "google":
        token = _http_json(
            "https://oauth2.googleapis.com/token",
            {
                "code": code,
                "client_id": app_id,
                "client_secret": secret,
                "redirect_uri": redirect_uri(provider),
                "grant_type": "authorization_code",
                "code_verifier": verifier,
            },
        ).get("access_token")
        if not token:
            raise LoginError("no token")
        me = _http_json("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {token}"})
        subject = str(me.get("sub") or "")
    else:
        raise LoginError("unknown provider")
    if not subject or len(subject) > 128:
        raise LoginError("no id")
    return {"subject": subject, "name": _clean_name(me.get("name")), "hint": mask_email(me.get("email"))}
