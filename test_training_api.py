"""Góc tập luyện over HTTP: progress board, coach notes in the profile, drill catalog."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-training-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app
from monetization import normalize_editable_config


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_progress_board_and_coach_notes():
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Tập"}).json()["token"]
        ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình")}
        for sets in ([[19, 21]], [[20, 22]], [[21, 23]]):
            res = client.post("/api/matches", headers=_auth(token), json={"side_a": [ids["An"]], "side_b": [ids["Bình"]], "set_scores": sets})
            assert res.status_code in (200, 201), res.text
        data = client.get("/api/matches", headers=_auth(token)).json()
        assert data["progress_days"] == 30
        assert [(r["name"], r["matches"], r["wins"]) for r in data["progress"]] == [("Bình", 3, 3), ("An", 3, 0)]

        coach = client.get(f"/api/matches/players/{ids['An']}", headers=_auth(token)).json()["coach"]
        assert any("3 ván thua gần đây chỉ cách 2–3 điểm" in n["text"] for n in coach["notes"])
        assert "endgame" in coach["suggested"]
        assert coach["progress"]["matches"] == 3


def test_training_catalog_and_owner_videos():
    with TestClient(app) as client:
        res = client.get("/api/training")
        assert res.status_code == 200
        body = res.json()
        assert body["enabled"] is True and len(body["focus"]) == 9
        assert all(d["tiktok"].startswith("https://") for f in body["focus"] for d in f["drills"])

    cfg = normalize_editable_config({"training": {"videos": {"serve-short": {"tiktok": "https://vt.tiktok.com/abc/"}, "made-up": {"tiktok": "https://x.y"}}}})
    assert cfg["training"]["videos"] == {"serve-short": {"tiktok": "https://vt.tiktok.com/abc/", "youtube": ""}}
    with pytest.raises(ValueError):
        normalize_editable_config({"training": {"videos": {"serve-short": {"tiktok": "javascript:alert(1)"}}}}, strict=True)


def test_owner_saves_chosen_videos_from_the_admin_page(monkeypatch):
    key = "training-admin-key-1234"
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", key)
    admin = {"X-Admin-Key": key}
    with TestClient(app) as client:
        try:
            cfg = client.get("/api/admin/monetization", headers=admin).json()["config"]
            body = {**cfg, "training": {"enabled": True, "videos": {"net-early": {"tiktok": "https://vt.tiktok.com/ZSnet01/", "youtube": ""}}}}
            assert client.put("/api/admin/monetization", headers=admin, json=body).status_code == 200
            drill = next(d for f in client.get("/api/training").json()["focus"] for d in f["drills"] if d["id"] == "net-early")
            assert drill["tiktok"] == "https://vt.tiktok.com/ZSnet01/" and drill["tiktok_chosen"] is True
            assert drill["youtube_chosen"] is False and drill["youtube"].startswith("https://www.youtube.com/results?")

            # An older admin page that does not send "training" keeps the saved videos.
            older = {k: v for k, v in body.items() if k != "training"}
            assert client.put("/api/admin/monetization", headers=admin, json=older).status_code == 200
            assert client.get("/api/admin/monetization", headers=admin).json()["config"]["training"]["videos"]["net-early"]["tiktok"]

            bad = {**cfg, "training": {"enabled": True, "videos": {"net-early": {"tiktok": "javascript:alert(1)", "youtube": ""}}}}
            assert client.put("/api/admin/monetization", headers=admin, json=bad).status_code == 400

            off = {**cfg, "training": {"enabled": False, "videos": {}}}
            assert client.put("/api/admin/monetization", headers=admin, json=off).status_code == 200
            assert client.get("/api/training").json()["enabled"] is False
        finally:
            client.delete("/api/admin/monetization", headers=admin)


def test_google_verification_tag_on_the_home_page(monkeypatch):
    key = "site-admin-key-123456"
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", key)
    admin = {"X-Admin-Key": key}
    token = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-XyZ"
    with TestClient(app) as client:
        try:
            assert "google-site-verification" not in client.get("/").text
            cfg = client.get("/api/admin/monetization", headers=admin).json()["config"]
            assert cfg["site"] == {"google_verification": ""}

            pasted = f'<meta name="google-site-verification" content="{token}" />'
            res = client.put("/api/admin/monetization", headers=admin, json={**cfg, "site": {"google_verification": pasted}})
            assert res.status_code == 200 and res.json()["config"]["site"]["google_verification"] == token
            home = client.get("/")
            assert home.headers["cache-control"] == "no-cache"
            assert f'<meta name="google-site-verification" content="{token}" />' in home.text
            assert home.text.count("google-site-verification") == 1

            for bad in ('<meta name="msvalidate.01" content="ABCDEFGHIJKLMNOPQRSTUVWXYZ" />', '"><script>alert(1)</script>', "short"):
                assert client.put("/api/admin/monetization", headers=admin, json={**cfg, "site": {"google_verification": bad}}).status_code == 400
        finally:
            client.delete("/api/admin/monetization", headers=admin)
        assert "google-site-verification" not in client.get("/").text
