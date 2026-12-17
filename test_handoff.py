"""17/12/2026: the home-screen app (and a browser opened from Zalo) starts in the player's
group: the page parks its storage under a one-time code (api/routes_handoff.py)."""

import json
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-handoff-")

from fastapi.testclient import TestClient

from api.deps import reset_limiters
from main import app

APP = {"X-SmashPay-App": "1"}
DATA = {
    "smashpay.groupToken": "tok-abc",
    "smashpay.savedGroups": json.dumps([{"id": 1, "token": "tok-abc"}]),
    "smashpay.signupDevice": "phone-key-1234567890",
    "smashpay.taste": "{\"style\": \"attack\"}",
    "evil.key": "x",
}


def setup_function():
    reset_limiters()


def test_app_handoff_is_taken_once_and_keeps_only_allowed_keys():
    with TestClient(app) as client:
        res = client.post("/api/handoff", json={"kind": "app", "data": DATA, "url": "/?giai=abc"}, headers=APP)
        assert res.status_code == 200, res.text
        code = res.json()["code"]
        assert len(code) >= 20

        assert client.post("/api/handoff/status", json={"code": code}).json() == {"used": False, "expired": False}
        taken = client.post("/api/handoff/take", json={"code": code}, headers=APP)
        assert taken.status_code == 200
        body = taken.json()
        assert body["kind"] == "app" and body["url"] == "/?giai=abc"
        # the phone key travels to the same phone's app; the on-phone profile never leaves
        assert set(body["data"]) == {"smashpay.groupToken", "smashpay.savedGroups", "smashpay.signupDevice"}

        assert client.post("/api/handoff/take", json={"code": code}, headers=APP).status_code == 404
        assert client.post("/api/handoff/status", json={"code": code}).json()["used"] is True


def test_browser_handoff_never_carries_the_phone_key():
    with TestClient(app) as client:
        code = client.post("/api/handoff", json={"kind": "browser", "data": DATA}, headers=APP).json()["code"]
        body = client.post("/api/handoff/take", json={"code": code}, headers=APP).json()
        assert body["kind"] == "browser"
        assert "smashpay.signupDevice" not in body["data"]
        assert body["data"]["smashpay.groupToken"] == "tok-abc"


def test_handoff_guards():
    with TestClient(app) as client:
        assert client.post("/api/handoff", json={"data": DATA}).status_code == 403  # no app header
        assert client.post("/api/handoff", json={"data": {"evil": "x"}}, headers=APP).status_code == 400
        assert client.post("/api/handoff/take", json={"code": "nope"}, headers=APP).status_code == 404
        assert client.post("/api/handoff/take", json={"code": "A" * 30}, headers=APP).status_code == 404
        # only a path on this site goes back to the phone
        code = client.post("/api/handoff", json={"data": DATA, "url": "//evil.example/x"}, headers=APP).json()["code"]
        assert client.post("/api/handoff/take", json={"code": code}, headers=APP).json()["url"] == "/"
        for _ in range(12):
            client.post("/api/handoff", json={"data": DATA}, headers=APP)
        assert client.post("/api/handoff", json={"data": DATA}, headers=APP).status_code == 429


def test_manifest_start_url_carries_a_valid_code_only():
    with TestClient(app) as client:
        good = "A" * 22
        data = client.get(f"/manifest.webmanifest?h={good}").json()
        assert data["start_url"] == f"/?mo={good}" and data["id"] == "/"
        assert client.get('/manifest.webmanifest?h=x"y').json()["start_url"] == "/"
