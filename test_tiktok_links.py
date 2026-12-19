"""TikTok Shop links in Tư vấn (19/12/2026): one link per product pasted in /quan-tri, shown
next to the Shopee button only while the switch is on and the link is inside its 100 days."""

import os
import tempfile
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-tiktok-")

import pytest
from fastapi.testclient import TestClient

import monetization
from api import advisor_products as products
from api import tiktok_links as tt
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN = {"X-Admin-Key": "tiktok-links-test-only-2026"}
LINK = "https://go.isclix.com/deep_link/123456?url=https%3A%2F%2Fshop.tiktok.com%2Fview%2Fproduct%2F1"
RACKET = {"level": "intermediate", "style": "all_round", "play": "doubles", "strength": "medium", "budget": "mid"}


def _first_racket(client):
    res = client.post("/api/advisor/racket", json=RACKET)
    assert res.status_code == 200, res.text
    return res.json()["rackets"][0]


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN["X-Admin-Key"])
    monkeypatch.delenv("SMASHPAY_MONETIZATION_FILE", raising=False)
    init_db()
    reset_limiters()
    monetization.reset_monetization_config()
    with db_cursor() as cur:
        tt.ensure_table(cur)
        cur.execute("DELETE FROM advisor_tiktok_links")
    products._bump()
    with TestClient(app) as c:
        yield c
    monetization.reset_monetization_config()


def _switch(monkeypatch, on):
    monkeypatch.setattr(tt, "feature_on", lambda name: on and name == "tiktok_shop")


# ---------- the 100 days ----------

def test_a_link_is_shown_for_97_days_and_warned_10_days_before():
    made = date(2026, 12, 1)
    assert tt.days_left(made.isoformat(), made) == 97
    assert tt.state_of(made.isoformat(), made) == "ok"
    assert tt.state_of(made.isoformat(), made + timedelta(days=87)) == "soon"  # 10 days left
    assert tt.state_of(made.isoformat(), made + timedelta(days=96)) == "soon"  # last day shown
    assert tt.state_of(made.isoformat(), made + timedelta(days=97)) == "expired"  # 3 days before ACCESSTRADE kills it
    assert tt.days_left("not a date") == 0


def test_only_https_links_and_a_made_on_day_inside_the_100_days():
    assert tt.clean_url("  " + LINK + " ") == LINK
    assert tt.clean_url("") == ""
    for bad in ("http://go.isclix.com/x", "javascript:alert(1)", "data:text/html,x", "https://", "x" * 700):
        with pytest.raises(tt.LinkError):
            tt.clean_url(bad)
    today = date(2026, 12, 19)
    assert tt.clean_made_on(None, today) == "2026-12-19"
    assert tt.clean_made_on("2026-12-01", today) == "2026-12-01"
    for bad in ("2026-12-20", "2026-09-01", "19/12/2026"):
        with pytest.raises(tt.LinkError):
            tt.clean_made_on(bad, today)


def test_admin_page_says_when_a_link_pays_nothing():
    assert tt.link_note(LINK) == ""
    assert tt.link_note("https://shorten.asia/abc") == ""
    assert "không có hoa hồng" in tt.link_note("https://vt.tiktok.com/ZSabc/")
    assert "ACCESSTRADE" in tt.link_note("https://example.com/p")


def test_every_advisor_product_and_every_training_item_can_take_a_link():
    items = tt.products(products.catalog())
    kinds = {i["kind"] for i in items}
    assert kinds == {"rackets", "strings", "shoes", "shuttles", "gear"}
    keys = [i["pkey"] for i in items]
    assert len(keys) == len(set(keys))
    assert sum(k.startswith("gear:") for k in keys) == len(__import__("practice_gear").GEAR)


# ---------- admin + what players see ----------

def test_admin_saves_a_link_players_see_it_only_with_the_switch_on(client, monkeypatch):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    assert client.get("/api/admin/advisor-tiktok").status_code in (401, 403)
    assert client.put("/api/admin/advisor-tiktok", json={"pkey": key, "url": LINK}).status_code in (401, 403)

    listing = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()
    assert listing["enabled"] is False and listing["link_days"] == 100
    out = client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK})
    assert out.status_code == 200, out.text
    row = next(i for i in out.json()["items"] if i["pkey"] == key)
    assert row["url"] == LINK and row["state"] == "ok" and row["days_left"] == 97

    # Switch off (the default): nothing reaches players.
    assert "tiktok_url" not in _first_racket(client)
    _switch(monkeypatch, True)
    assert _first_racket(client)["tiktok_url"] == LINK
    # The Shopee button is still there, unchanged.
    assert _first_racket(client)["buy_url"].startswith("https://")

    # Remove = empty url.
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": ""})
    assert "tiktok_url" not in _first_racket(client)


def test_an_expired_link_is_not_shown_and_counts_as_due(client, monkeypatch):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    old = (tt.today_vn() - timedelta(days=60)).isoformat()
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK, "made_on": old})
    with db_cursor() as cur:  # 98 days old: past the 97 days it is shown
        cur.execute("UPDATE advisor_tiktok_links SET made_on = ? WHERE pkey = ?", ((tt.today_vn() - timedelta(days=98)).isoformat(), key))
    _switch(monkeypatch, True)
    assert "tiktok_url" not in _first_racket(client)
    listing = client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()
    assert listing["counts"]["expired"] == 1
    assert listing["items"][0]["pkey"] == key  # due rows first
    stats = client.get("/api/admin/stats", headers=ADMIN).json()
    assert stats["config_status"]["tiktok_links"]["expired"] == 1


def test_bad_links_and_unknown_products_are_refused(client):
    racket = _first_racket(client)
    key = tt.catalog_key(racket)
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": "javascript:alert(1)"}).status_code == 400
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": "nope:nothing", "url": LINK}).status_code == 400
    future = (tt.today_vn() + timedelta(days=1)).isoformat()
    assert client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": key, "url": LINK, "made_on": future}).status_code == 400


def test_training_gear_gets_its_tiktok_link_too(client, monkeypatch):
    gid = __import__("practice_gear").GEAR[0]["id"]
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": tt.gear_key(gid), "url": LINK})
    data = client.get("/api/advisor/practice").json()
    assert "tiktok_url" not in data["items"][gid]
    _switch(monkeypatch, True)
    data = client.get("/api/advisor/practice").json()
    assert data["items"][gid]["tiktok_url"] == LINK
    assert data["items"][gid]["buy_url"].startswith("https://")


def test_a_tiktok_card_in_uu_dai_waits_for_the_same_switch():
    cfg = monetization.normalize_editable_config({
        "affiliates": [
            {"id": "a", "title": "Ống cầu", "url": "https://s.shopee.vn/abc"},
            {"id": "b", "title": "Ống cầu TikTok", "url": "https://vt.tiktok.com/ZSabc/"},
        ],
    })
    off = monetization._public_from_editable(cfg)
    assert [a["id"] for a in off["affiliates"]] == ["a"]
    cfg["features"]["tiktok_shop"] = True
    on = monetization._public_from_editable(cfg)
    assert [a["id"] for a in on["affiliates"]] == ["a", "b"]


def test_no_tiktok_link_in_backups_pushes_or_zalo_text():
    """The table is not tied to a group, and nothing outside Tư vấn reads it."""
    import pathlib

    root = pathlib.Path(__file__).parent
    for name in ("push_notify.py", "shuttle_habits.py", "api/fund_confirm.py", "api/routes_open_tour_push.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "tiktok_links" not in text and "tiktok_url" not in text


def test_the_admin_switch_saves_and_turns_the_buttons_on(client):
    """End to end: the switch in /quan-tri → Tính năng chờ kiểm tra really reaches players."""
    racket = _first_racket(client)
    client.put("/api/admin/advisor-tiktok", headers=ADMIN, json={"pkey": tt.catalog_key(racket), "url": LINK})
    assert "tiktok_url" not in _first_racket(client)
    saved = client.put("/api/admin/monetization", headers=ADMIN, json={"features": {"tiktok_shop": True}})
    assert saved.status_code == 200, saved.text
    assert client.get("/api/monetization/config").json()["features"]["tiktok_shop"] is True
    assert _first_racket(client)["tiktok_url"] == LINK
    assert client.get("/api/admin/advisor-tiktok", headers=ADMIN).json()["enabled"] is True
    client.put("/api/admin/monetization", headers=ADMIN, json={"features": {"tiktok_shop": False}})
    assert "tiktok_url" not in _first_racket(client)
