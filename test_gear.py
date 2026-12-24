"""Tủ đồ của tôi kept with the login (25/12/2026): two phones of one person see the same list, a
late phone never overwrites, nobody else ever reads it, and it goes when the account goes."""

import os
import tempfile
from datetime import date
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-gear-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from api import accounts, gear, routes_gear
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

APP = {"X-SmashPay-App": "1"}
RACKET = {"id": "a1", "kind": "racket", "name": "Yonex Astrox 88D", "strings": "BG65", "tension": 11, "since": "2026-12-01"}


@pytest.fixture(autouse=True)
def fake_google(monkeypatch):
    init_db()
    reset_limiters()
    routes_gear.reset_limiters()
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_ID", "google_client-id")
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_SECRET", "google_client-secret-value")
    monkeypatch.setattr(login_providers, "fetch_profile", lambda p, code, v: {"subject": f"gear-{code}", "name": code, "hint": "x•••@gmail.com"})
    yield
    reset_limiters()


def _phone(who=""):
    client = TestClient(app)
    if who:
        started = client.post("/api/auth/start", headers=APP, json={"provider": "google", "next": "/", "tokens": []})
        state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
        assert client.get("/api/auth/google/callback", params={"code": who, "state": state}, follow_redirects=False).status_code == 303
    return client


def _save(client, items, rev, every=None):
    return client.put("/api/profile/gear", headers=APP, json={"items": items, "every": every or {}, "rev": rev})


def test_two_phones_of_one_person_and_the_late_one_does_not_overwrite():
    first, second = _phone("Lan"), _phone("Lan")
    empty = first.get("/api/profile/gear").json()
    assert empty["items"] == [] and empty["rev"] == 0
    saved = _save(first, [RACKET], 0, {"racket": 25}).json()
    seen = second.get("/api/profile/gear").json()
    assert seen["items"][0]["name"] == "Yonex Astrox 88D" and seen["every"] == {"racket": 25} and seen["key"] == saved["key"]
    grip = {"id": "b2", "kind": "grip", "since": "2026-12-20"}
    assert _save(second, [RACKET, grip], seen["rev"]).status_code == 200
    late = _save(first, [], saved["rev"])  # the first phone has not seen the grip
    assert late.status_code == 409 and [i["id"] for i in late.json()["gear"]["items"]] == ["a1", "b2"]
    assert len(first.get("/api/profile/gear").json()["items"]) == 2


def test_only_the_person():
    _save(_phone("Minh"), [RACKET], 0)
    assert _phone().get("/api/profile/gear").json() == {"logged_in": False}
    assert _save(_phone(), [RACKET], 0).status_code == 403
    assert _phone("Trang").get("/api/profile/gear").json()["items"] == []
    assert _phone("Minh").put("/api/profile/gear", json={"items": [], "rev": 1}).status_code == 403  # not from the app
    shown = _phone("Minh").get("/api/profile").text
    assert "Astrox" not in shown  # what a host can be sent is built from this
    from api.routes_groups import _BACKUP_EMPTY_TABLES

    assert "account_gear" in _BACKUP_EMPTY_TABLES


def test_what_is_kept_is_cleaned():
    messy = [
        {**RACKET, "name": "  Vợt \n mới  ", "tension": 99, "since": "2099-01-01", "snooze": -4},
        {"id": "a1", "kind": "grip"},
        {"id": "<x>", "kind": "shoe", "strings": "BG65", "tension": 11},
        {"id": "z", "kind": "tủ lạnh"},
    ]
    got = gear.clean_items(messy, date(2026, 12, 25))
    assert [(i["id"], i["kind"]) for i in got] == [("a1", "racket"), ("x", "shoe")]
    assert got[0]["name"] == "Vợt mới" and got[0]["tension"] == 0 and got[0]["since"] == "2026-12-25" and got[0]["snooze"] == 0
    assert got[1]["strings"] == "" and got[1]["name"] == "Giày"
    assert gear.clean_every({"racket": 25, "grip": 0, "shoe": "x", "other": 3}) == {"racket": 25}
    assert _save(_phone("Phúc"), [{**RACKET, "id": f"i{n}"} for n in range(13)], 0).status_code == 422


def test_it_goes_with_the_account_and_joins_when_two_logins_are_one_person():
    gone = _phone("Dũng")
    _save(gone, [RACKET], 0)
    assert gone.delete("/api/account", headers=APP).status_code == 200
    assert _phone("Dũng").get("/api/profile/gear").json()["items"] == []
    _save(_phone("Hoàng"), [RACKET], 0)
    _save(_phone("Hoàng2"), [{"id": "b2", "kind": "grip", "since": "2026-12-20"}, {**RACKET, "name": "Bản cũ"}], 0)
    with db_cursor() as cur:
        cur.execute("SELECT account_id, subject FROM account_identities WHERE subject IN ('gear-Hoàng', 'gear-Hoàng2')")
        ids = {r["subject"]: r["account_id"] for r in cur.fetchall()}
        accounts.absorb(cur, ids["gear-Hoàng"], ids["gear-Hoàng2"])
        cur.execute("SELECT COUNT(*) AS n FROM account_gear WHERE account_id = ?", (ids["gear-Hoàng2"],))
        assert cur.fetchone()["n"] == 0
    assert [i["name"] for i in _phone("Hoàng").get("/api/profile/gear").json()["items"]] == ["Yonex Astrox 88D", "Quấn cán"]


def test_the_copy_of_my_data_has_it_only_for_my_login():
    host = _phone("Vy")
    made = host.post("/api/groups", json={"name": "Nhóm tủ đồ"}).json()
    auth = {"Authorization": f"Bearer {made['token']}", "X-Device-Key": "may-cua-vy-0123456789"}
    mid = host.post("/api/members", headers=auth, json={"name": "Vy", "is_regular": True}).json()["id"]
    _save(host, [RACKET], 0)
    assert "Yonex Astrox 88D" in host.get(f"/api/my-data/export.csv?member_id={mid}", headers=auth).text
    other = _phone().get(f"/api/my-data/export.csv?member_id={mid}", headers={**auth, "X-Device-Key": "may-khac-0123456789abc"})
    assert other.status_code == 200 and "Astrox" not in other.text


def test_the_diary_of_aches_never_leaves_the_phone():
    app_js = open(os.path.join(os.path.dirname(__file__), "static", "app.js"), encoding="utf-8").read().replace("\r\n", "\n")
    cloud = app_js[app_js.index("// ----- the account's copy -----") : app_js.index("function gearEvery(kind)")]
    assert "BODY_KEY" not in cloud and "bodyData" not in cloud
    assert "BODY_KEY" in app_js


KEY = {**APP, "X-Device-Key": "phone-of-lan-000001"}
STYLE = {"values": {"style": "attack", "level": "intermediate", "brand": "yonex"}, "at": "2026-12-25", "via": "ask"}


def test_the_play_style_goes_with_the_account_and_only_the_saved_answers():
    first, second, other = _phone("Mai"), _phone("Mai"), _phone("Tuấn")
    assert first.get("/api/profile/taste").json()["profile"] is None
    extra = {**STYLE, "values": {**STYLE["values"], "visits": "12", "foot": "<b>", "pain": "1"}}
    kept = first.put("/api/profile/taste", headers=KEY, json=extra).json()
    assert kept["profile"] == STYLE  # unknown keys, strange values and anything about health are not kept
    assert gear.taste_rows(kept["profile"])[:2] == [["Lối đánh", "Tấn công"], ["Trình độ", "Khá"]]
    assert second.get("/api/profile/taste").json() == kept and other.get("/api/profile/taste").json()["profile"] is None
    second.put("/api/profile/taste", headers=KEY, json={**STYLE, "values": {"style": "defense"}})
    assert first.get("/api/profile/taste").json()["profile"]["values"] == {"style": "defense"}
    assert first.delete("/api/profile/taste", headers=KEY).json()["profile"] is None
    assert second.get("/api/profile/taste").json()["profile"] is None


def test_a_guest_keeps_nothing_and_a_foreign_page_cannot_write():
    guest, mai = _phone(), _phone("Mai")
    assert guest.get("/api/profile/taste").json() == {"logged_in": False}
    for method, body in (("PUT", STYLE), ("DELETE", None)):
        assert guest.request(method, "/api/profile/taste", headers=KEY, json=body).status_code == 403
        assert mai.request(method, "/api/profile/taste", json=body).status_code == 403  # no app header
    assert mai.delete("/api/profile/gear").status_code == 403


def test_switching_a_thing_off_deletes_it_and_the_book_says_when():
    phone = {**APP, "X-Device-Key": "phone-of-quan-00001"}
    quan = _phone("Quân")
    _save(quan, [RACKET], 0)
    quan.put("/api/profile/gear", headers=phone, json={"items": [RACKET], "every": {}, "rev": 1})
    quan.put("/api/profile/gear", headers=phone, json={"items": [RACKET], "every": {}, "rev": 2})
    gone = quan.delete("/api/profile/gear", headers=phone).json()
    assert gone["items"] == [] and gone["rev"] == 0
    quan.delete("/api/profile/gear", headers=phone)
    from api import consents

    with db_cursor() as cur:
        cur.execute("SELECT purpose, action FROM consents WHERE device_hash = ? ORDER BY id", (consents.device_hash("phone-of-quan-00001"),))
        assert [tuple(r) for r in cur.fetchall()] == [("gear", "give"), ("gear", "withdraw")]  # said once, not at every save


def test_the_style_goes_with_a_deleted_account_and_joins_a_merged_one():
    with db_cursor() as cur:
        ids = []
        for name in ("a", "b"):
            cur.execute("INSERT INTO accounts (created_at) VALUES ('2026-12-25')")
            ids.append(cur.lastrowid)
        keep, gone = ids
        gear.write_taste(cur, gone, STYLE, "2026-12-25")
        gear.account_merged(cur, keep, gone, "2026-12-25")
        assert gear.read_taste(cur, keep)["profile"] == STYLE
        gear.account_deleted(cur, keep)
        assert gear.read_taste(cur, keep)["profile"] is None
