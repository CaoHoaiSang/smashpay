"""Which address the per-IP limits count (api/deps.py _client_ip), 16/12/2026.

X-Forwarded-For is appended to by each proxy; only its right end is written by our own
proxy, so that is the address the limits (wrong group codes, admin key tries, sign-ups)
count.
"""

import os
import tempfile

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="smashpay-ip-"))

from fastapi.testclient import TestClient  # noqa: E402
from starlette.requests import Request  # noqa: E402

from api.deps import _client_ip, reset_limiters  # noqa: E402
from database import init_db  # noqa: E402
from main import app  # noqa: E402


def _req(peer, forwarded=None):
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 5555) if peer else None})


def test_behind_our_proxy_the_right_end_wins():
    # nginx on a private address appended the real caller after whatever was sent.
    assert _client_ip(_req("172.18.0.3", "1.2.3.4, 8.8.8.8")) == "8.8.8.8"
    assert _client_ip(_req("172.18.0.3", "5.6.7.8, 8.8.8.8")) == "8.8.8.8"
    assert _client_ip(_req("127.0.0.1", "8.8.8.8")) == "8.8.8.8"


def test_private_hops_on_the_right_are_skipped():
    assert _client_ip(_req("10.0.0.7", "1.1.1.1, 9.9.9.9, 10.0.0.2, 172.17.0.1")) == "9.9.9.9"


def test_a_direct_public_caller_cannot_claim_another_address():
    assert _client_ip(_req("8.8.4.4", "1.1.1.1")) == "8.8.4.4"
    assert _client_ip(_req("8.8.4.4")) == "8.8.4.4"


def test_ports_and_ipv6():
    assert _client_ip(_req("10.0.0.1", "8.8.8.8:51234")) == "8.8.8.8"
    assert _client_ip(_req("10.0.0.1", "[2001:4860:4860::8888]:443")) == "2001:4860:4860::8888"
    assert _client_ip(_req("::1", "2001:4860:4860::8844")) == "2001:4860:4860::8844"


def test_nothing_public_falls_back_to_the_right_end_then_the_peer():
    assert _client_ip(_req("testclient", "192.0.2.50")) == "192.0.2.50"
    assert _client_ip(_req("127.0.0.1")) == "127.0.0.1"
    assert _client_ip(_req(None)) == "unknown"


def test_rotating_the_front_of_the_header_does_not_reset_the_wrong_code_limit():
    init_db()
    reset_limiters()
    try:
        with TestClient(app) as client:
            for i in range(30):
                spoof = {"X-Forwarded-For": f"203.0.{i}.9, 8.8.8.8"}
                assert client.get("/api/groups/lookup", params={"code": f"QQQQ{i:02d}"}, headers=spoof).status_code == 404
            fresh = {"X-Forwarded-For": "198.18.7.7, 8.8.8.8"}
            assert client.get("/api/groups/lookup", params={"code": "QQQQ99"}, headers=fresh).status_code == 429
            # Someone else (another real address) is not locked out.
            other = {"X-Forwarded-For": "8.8.4.4"}
            assert client.get("/api/groups/lookup", params={"code": "QQQQ98"}, headers=other).status_code == 404
    finally:
        reset_limiters()
