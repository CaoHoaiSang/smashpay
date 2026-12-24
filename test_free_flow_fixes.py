"""Lỗi sân, giải đấu, Khám phá tìm ra khi chạy thử từng tình huống (21/12/2026)."""

import os
import re
import tempfile
from datetime import timedelta
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-free-flow-")

import pytest
from fastapi.testclient import TestClient

from advisor import load_catalog, recommend_gear
from api import routes_open_tours
from api.deps import reset_limiters
from database import init_db
from main import app
from monetization import today_vn
from pairing import plan_round
from seo_pages import terms_page
from tournament import build_knockout, knockout_placements, sync_knockout

DAY = (today_vn() + timedelta(days=20)).isoformat()
STATIC = Path(__file__).resolve().parent / "static"
APP = (STATIC / "app.js").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _tour(client, points=21):
    token = client.post("/api/groups", json={"name": "CLB Giải Mở"}).json()["token"]
    res = client.post(
        "/api/open-tours",
        headers=_auth(token),
        json={"title": "Giải Tết", "date": DAY, "points": points, "events": [{"name": "Đơn nam", "kind": "singles", "fee": 0, "max_entries": 0}]},
    )
    assert res.status_code == 201, res.text
    return token, res.json()


# ---------- Giải mở: không bán mở khóa khi chưa bán PRO ----------


def test_no_entry_cap_while_nothing_is_sold(monkeypatch):
    settings = {"enabled": False, "tour_free_entries": 2, "tour_price": 199000}
    monkeypatch.setattr(routes_open_tours, "pro_settings", lambda: settings)
    with TestClient(app) as client:
        token, tour = _tour(client)
        ev = tour["events"][0]["id"]
        for i in range(4):
            res = client.post(f"/api/public/open-tours/{tour['token']}/entries", json={"event_id": ev, "player1": f"Người {i}", "device_key": f"may-so-{i}-abcdef"})
            assert res.status_code in (200, 201), res.text
        seen = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        assert seen["cap"]["selling"] is False and seen["cap"]["blocked"] is False and seen["cap"]["price"] == 0
        assert client.post(f"/api/open-tours/{tour['id']}/unlock-request", headers=_auth(token)).status_code == 409

        settings["enabled"] = True  # selling: the cap is back
        assert client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()["cap"]["blocked"] is True


@pytest.mark.parametrize("points,bad,good", [(21, [(30, 2), (60, 0), (22, 19), (5, 3)], (30, 29)), (15, [(21, 5), (16, 15)], (21, 20)), (11, [(12, 5)], (11, 9))])
def test_open_tour_scores_follow_the_game_rules(points, bad, good):
    with TestClient(app) as client:
        token, tour = _tour(client, points)
        ev = tour["events"][0]["id"]
        for name in ("An", "Bình"):
            assert client.post(f"/api/open-tours/{tour['id']}/entries", headers=_auth(token), json={"event_id": ev, "player1": name}).status_code in (200, 201)
        drawn = client.post(f"/api/open-tours/{tour['id']}/events/{ev}/draw", headers=_auth(token), json={"format": "knockout"})
        assert drawn.status_code in (200, 201), drawn.text
        url = f"/api/open-tours/{tour['id']}/events/{ev}/matches/1"
        for a, b in bad:
            res = client.put(url, headers=_auth(token), json={"score_a": a, "score_b": b})
            assert res.status_code == 400 and f"{points}–0" in res.json()["detail"], (a, b, res.text)
        assert client.put(url, headers=_auth(token), json={"score_a": good[0], "score_b": good[1]}).status_code == 200
        assert client.put(url, headers=_auth(token), json={"score_a": points, "score_b": 0}).status_code == 200, "a side that retired"


# ---------- Loại trực tiếp: chưa đánh tranh hạng ba thì chưa ai hạng ba ----------


def _semis_done(third):
    teams = [{"id": i, "members": [], "rating": 1000 - i} for i in range(1, 5)]
    matches = build_knockout(teams, third_place=third)
    for m in matches:
        if m["stage"] == "ko":
            m["score_a"], m["score_b"] = 21, 10
            sync_knockout(matches)
    return teams, matches


def test_semi_final_losers_wait_for_the_third_place_match():
    teams, matches = _semis_done(True)
    assert {p["label"] for p in knockout_placements(teams, matches)} == {"Chờ tranh hạng ba"}
    third = next(m for m in matches if m["stage"] == "third")
    third["score_a"], third["score_b"] = 21, 12
    assert {p["label"] for p in knockout_placements(teams, matches)} == {"Hạng ba", "Hạng tư"}
    teams, matches = _semis_done(False)
    assert {p["label"] for p in knockout_placements(teams, matches)} == {"Đồng hạng ba"}


# ---------- Chia cặp: hai người gặp cặp ghim không bị ghép với nhau mãi ----------


def test_a_pinned_pair_does_not_tie_the_two_across_the_net_together():
    people = [{"id": i, "name": f"P{i}", "rating": 1000 + 5 * i} for i in range(1, 10)]
    sat, played, partners, seen = {}, {}, [], {}
    for turn in range(6):
        plan = plan_round(people, 2, sat_out=sat, played=played, partners=partners, seed=turn, together=[(1, 2)])
        for court in plan["courts"]:
            for side in (court["side_a"], court["side_b"]):
                pair = tuple(sorted(p["id"] for p in side))
                partners.append(pair)
                seen[pair] = seen.get(pair, 0) + 1
                for p in side:
                    played[p["id"]] = played.get(p["id"], 0) + 1
        for p in plan["bench"]:
            sat[p["id"]] = sat.get(p["id"], 0) + 1
        assert not plan["note"]
    pinned = seen.pop((1, 2))
    assert pinned >= 4, "the pinned pair always plays together"
    assert max(seen.values()) <= 2, seen


# ---------- Tư vấn: chọn hãng không có mẫu trong tầm giá thì nói rõ ----------


def test_gear_says_when_the_brand_has_nothing_in_budget():
    catalog = load_catalog()
    out = recommend_gear("shoes", {"budget": "u700", "brand": "yonex"}, catalog)
    brands = {p.get("brand") for p in out["picks"]}
    assert ("Yonex" in brands) == (out["brand_note"] == "")
    assert recommend_gear("shoes", {"brand": "any"}, catalog)["brand_note"] == ""
    lone = {**catalog, "shoes": [s for s in catalog["shoes"] if s["brand"] != "Yonex"]}
    assert "Yonex" in recommend_gear("shoes", {"brand": "yonex"}, lone)["brand_note"]


# ---------- Điều khoản chỉ nói về dịch vụ đang mở ----------


def test_terms_only_mention_what_is_switched_on():
    plain = terms_page("https://example.com")
    assert "Gói PRO" not in plain and "Đặt sân." not in plain and "Giữ cầu ở shop." not in plain and "Mua chung" not in plain
    full = terms_page("https://example.com", on={"pro", "court_partners", "shop_partners", "group_buy"})
    assert "Gói PRO" in full and "Đặt sân." in full and "Giữ cầu ở shop." in full and "mua chung" in full
    assert plain.count("<li>") + 3 == full.count("<li>")


# ---------- Giao diện ----------


def test_the_board_keeps_its_score_on_this_phone_and_no_object_text():
    assert "money.favourite_weekday}" not in APP
    body = APP[APP.index("function renderScoreboard()") : APP.index("// Hard cap per game length")]
    assert "keepLiveScore();" in body
    start = APP[APP.index("function initScoreboard()") : APP.index("const LIVE_SCORE_KEY")]
    assert start.index("restoreLiveScore();") < start.index("  renderScoreboard();\n  bindRankingEvents();"), "read before the first paint writes 0–0"


def test_fee_words_are_marked_so_they_hide_while_fees_are_off():
    index = (STATIC / "index.html").read_text(encoding="utf-8")
    for line in index.splitlines():
        for hit in re.finditer("lệ phí", line, re.I):
            before = line[: hit.start()]
            assert "data-fees=" in before or "Người nhận" in line, line.strip()[:160]
    assert "đang hỏi luật sư" not in APP


def test_the_first_names_of_a_new_group_are_members_not_guests():
    """25/12/2026: a new group was told to press "+ Khách", so everybody in it became a drop-in."""
    js = open("static/app.js", encoding="utf-8").read()
    assert "is_regular: sessionAddsRegulars" in js
    assert "Bấm + Khách để thêm tên người đi" not in js


def test_an_advice_link_is_not_covered_by_the_group_gate():
    """25/12/2026: /#tu-van-vot (Google pages, shared links) showed "Tạo nhóm" to anyone without a group."""
    js = open("static/app.js", encoding="utf-8").read()
    start = js[js.index("async function initApp()"):]
    start = start[: start.index("async function loadMembers()")]
    assert "if (!NO_GROUP_TABS.has(currentActiveTab)) await openGroupGate();" in start
    assert start.index("checkAdvisorHash();") < start.index("NO_GROUP_TABS.has(currentActiveTab)")


def test_back_after_an_advice_link_closes_the_page_it_opened():
    js = open("static/app.js", encoding="utf-8").read()
    entry = js[js.index("function pushEntry("):]
    assert "backNav.hash = location.hash;" in entry[: entry.index("function pushLayer(")]
