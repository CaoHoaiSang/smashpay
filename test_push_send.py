"""Đợt 8.5 Web Push, the real sending path without the network: pywebpush encrypts the
message for the phone's keys and signs a VAPID token; we catch the HTTP call and decrypt it
the way a browser would. Keys here are made at run time for the test only."""

import base64
import importlib.util
import json
import os
from pathlib import Path

import http_ece
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

import push_notify

ROOT = Path(__file__).resolve().parent


def _make_pair():
    spec = importlib.util.spec_from_file_location("make_vapid_keys", ROOT / "tools" / "make_vapid_keys.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class _Answer:
    def __init__(self, status):
        self.status_code = status
        self.text = ""
        self.reason = "test"
        self.headers = {}


class _Catcher:
    """Stands in for requests.post inside pywebpush."""

    def __init__(self, status=201):
        self.status = status
        self.calls = []

    def post(self, url, data=None, headers=None, timeout=None, **_):
        self.calls.append({"url": url, "data": data, "headers": headers or {}})
        return _Answer(self.status)


@pytest.fixture()
def phone(monkeypatch):
    private, public = _make_pair().make_pair()
    monkeypatch.setenv(push_notify.ENV_PRIVATE, private)
    monkeypatch.setenv(push_notify.ENV_SUBJECT, "https://example.test")
    browser_key = ec.generate_private_key(ec.SECP256R1())
    auth = os.urandom(16)
    sub = {
        "id": 1,
        "endpoint": "https://fcm.googleapis.com/fcm/send/test-endpoint",
        "p256dh": _b64url(browser_key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)),
        "auth": _b64url(auth),
    }
    return {"public": public, "browser_key": browser_key, "auth": auth, "sub": sub}


def _patch_requests(monkeypatch, catcher):
    import pywebpush

    monkeypatch.setattr(pywebpush.requests, "post", catcher.post)


def test_the_public_key_comes_from_the_private_key(phone):
    assert push_notify.public_key() == phone["public"]
    assert push_notify.enabled()


def test_a_sent_turn_decrypts_on_the_phone_with_a_vapid_token(monkeypatch, phone):
    catcher = _Catcher(201)
    _patch_requests(monkeypatch, catcher)
    turn = {"court": 2, "key": "2026-12-14:3:2", "partners": ["Hà"], "opponents": ["Khoa", "Lan"]}
    message = push_notify.turn_message(turn, "CLB Tối Thứ 5")
    assert push_notify.send(phone["sub"], message) == "ok"

    call = catcher.calls[0]
    assert call["url"] == phone["sub"]["endpoint"]
    headers = {k.lower(): v for k, v in call["headers"].items()}
    assert headers["ttl"] == str(push_notify.TTL_SECONDS)
    assert headers["urgency"] == "high"
    assert headers["content-encoding"] == "aes128gcm"
    # VAPID: "vapid t=<jwt>, k=<our public key>", the JWT audience is the push service.
    assert phone["public"] in headers["authorization"]
    token = headers["authorization"].split("t=")[1].split(",")[0]
    claims = json.loads(_b64decode(token.split(".")[1]))
    assert claims["aud"] == "https://fcm.googleapis.com" and claims["sub"] == "https://example.test"

    plain = http_ece.decrypt(call["data"], private_key=phone["browser_key"], auth_secret=phone["auth"], version="aes128gcm")
    got = json.loads(plain)
    assert got["title"] == "🏸 Đến lượt bạn! · CLB Tối Thứ 5"
    assert "Sân 2" in got["body"] and "Hà" in got["body"] and "Khoa & Lan" in got["body"]
    assert got["url"] == "/?luot=1"


@pytest.mark.parametrize("status, result", [(410, "gone"), (404, "gone"), (500, "error"), (429, "error")])
def test_push_service_answers_map_to_gone_or_error(monkeypatch, phone, status, result):
    _patch_requests(monkeypatch, _Catcher(status))
    assert push_notify.send(phone["sub"], {"title": "x", "body": "y"}) == result


def test_no_key_means_push_is_off(monkeypatch):
    monkeypatch.delenv(push_notify.ENV_PRIVATE, raising=False)
    assert push_notify.public_key() is None and not push_notify.enabled()
    monkeypatch.setenv(push_notify.ENV_PRIVATE, "not-a-key")
    assert push_notify.public_key() is None
