"""Đợt 6.1: the admin page unlocks with the key once and then lives on an httpOnly cookie."""

import os
import tempfile
import time

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-admin-session-")

import pytest
from fastapi.testclient import TestClient

from api.deps import ADMIN_COOKIE, reset_limiters
from database import db_cursor, init_db
from main import app

KEY = "admin-session-test-key-0001"
PAGE = {"X-SmashPay-Admin": "1"}


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", KEY)
    init_db()
    reset_limiters()
    with db_cursor() as cur:
        cur.execute("DELETE FROM admin_sessions")
    yield
    reset_limiters()


def _unlock(client, remember=False, ip="198.51.100.7"):
    return client.post("/api/admin/session", json={"key": KEY, "remember": remember}, headers={"X-Forwarded-For": ip})


def test_unlock_sets_an_httponly_cookie_and_never_returns_the_key():
    with TestClient(app) as client:
        assert client.get("/api/admin/session").json() == {"active": False, "configured": True}
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 401  # locked, no guess counted
        res = _unlock(client)
        assert res.status_code == 200 and res.json()["active"] is True and res.json()["remember"] is False
        cookie = res.headers["set-cookie"]
        assert "HttpOnly" in cookie and "samesite=strict" in cookie.lower() and "Path=/api/admin" in cookie
        assert "Max-Age" not in cookie  # without "Nhớ máy này" it dies with the browser
        assert KEY not in res.text and KEY not in cookie
        # Works with the page header; a request without it (a cross-site form) is refused.
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 200
        assert client.get("/api/admin/stats").status_code == 403
        assert client.get("/api/admin/session").json()["active"] is True
        # The table never holds the key or the raw token.
        token = client.cookies.get(ADMIN_COOKIE)
        with db_cursor() as cur:
            cur.execute("SELECT id FROM admin_sessions")
            ids = [r["id"] for r in cur.fetchall()]
        assert len(ids) == 1 and token not in ids[0] and KEY not in ids[0]


def test_empty_and_wrong_keys_and_the_one_minute_wait():
    with TestClient(app) as client:
        ip = {"X-Forwarded-For": "198.51.100.20"}
        res = client.post("/api/admin/session", json={"key": "  "}, headers=ip)
        assert res.status_code == 400 and "Chưa dán" in res.json()["detail"]
        for left in (4, 3, 2, 1, 0):
            res = client.post("/api/admin/session", json={"key": "wrong"}, headers=ip)
            assert res.status_code == 403 and res.json()["attempts_left"] == left
        # 6th try inside the minute: refused by the server, right key or not, page or direct API.
        res = client.post("/api/admin/session", json={"key": KEY}, headers=ip)
        assert res.status_code == 429 and 0 < res.json()["retry_after"] <= 60
        assert client.get("/api/admin/stats", headers={**ip, "X-Admin-Key": KEY}).status_code == 429
        # Another address is not affected.
        assert _unlock(client, ip="198.51.100.21").status_code == 200


def test_idle_half_hour_locks_unless_remembered():
    with TestClient(app) as client:
        assert _unlock(client).status_code == 200
        with db_cursor() as cur:
            cur.execute("UPDATE admin_sessions SET last_seen = ?", (time.time() - 29 * 60,))
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 200  # still inside 30 minutes
        with db_cursor() as cur:
            cur.execute("UPDATE admin_sessions SET last_seen = ?", (time.time() - 31 * 60,))
        res = client.get("/api/admin/stats", headers=PAGE)
        assert res.status_code == 401 and "hết" in res.json()["detail"]
        assert client.get("/api/admin/session").json()["active"] is False

    with TestClient(app) as client:
        res = _unlock(client, remember=True)
        assert "Max-Age=2592000" in res.headers["set-cookie"]
        with db_cursor() as cur:
            cur.execute("UPDATE admin_sessions SET last_seen = ?", (time.time() - 3 * 86400,))
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 200


def test_lock_lock_everywhere_and_a_new_key_end_sessions(monkeypatch):
    with TestClient(app) as client:
        _unlock(client)
        token = client.cookies.get(ADMIN_COOKIE)
        assert client.delete("/api/admin/session").status_code == 200
        client.cookies.set(ADMIN_COOKIE, token, path="/api/admin")  # replaying the old cookie
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 401

    with TestClient(app) as a, TestClient(app) as b:
        _unlock(a)
        _unlock(b)
        assert a.post("/api/admin/sessions/revoke-all", headers=PAGE).json()["ended"] == 2
        assert b.get("/api/admin/stats", headers=PAGE).status_code == 401

    with TestClient(app) as client:
        _unlock(client)
        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", KEY + "-rotated")
        assert client.get("/api/admin/stats", headers=PAGE).status_code == 401


def test_admin_page_address_is_not_indexed():
    with TestClient(app) as client:
        res = client.get("/quan-tri")
        assert res.status_code == 200 and "admin-lock" in res.text
        assert res.headers.get("x-robots-tag") == "noindex, nofollow"
        assert "x-robots-tag" not in client.get("/").headers
