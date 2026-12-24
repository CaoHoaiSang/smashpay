"""Badminton advisor: pure scoring (advisor.py) and the public /api/advisor endpoints."""

import itertools
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-advisor-")

import pytest
from fastapi.testclient import TestClient

import advisor
from advisor import (
    load_catalog,
    normalize_answers,
    player_profile,
    recommend,
    recommend_gear,
    validate_catalog,
    wrap_link,
)
from api.deps import reset_limiters
from database import init_db
from main import app
from monetization import load_monetization_config, reset_monetization_config, save_monetization_config

ADMIN_KEY = "strong-admin-key-2026"


def _racket(rid, brand, price, balance, flex, levels, styles, weights=("4U",), arm=False, formats=("doubles", "singles")):
    return {
        "id": rid,
        "brand": brand,
        "model": rid.upper(),
        "price_vnd": list(price),
        "weights": list(weights),
        "balance": balance,
        "flex": flex,
        "max_tension_lbs": 28,
        "levels": list(levels),
        "styles": list(styles),
        "formats": list(formats),
        "arm_friendly": arm,
        "note_vi": "",
    }


CATALOG = {
    "rackets": [
        _racket("cheap-easy", "Kumpoo", (350_000, 550_000), "even", "flexible", ["new", "casual"], ["allround"], arm=True),
        _racket("light-defender", "Yonex", (900_000, 1_200_000), "head_light", "medium", ["new", "casual"], ["defense", "allround"], weights=("5U",), arm=True),
        _racket("mid-smasher", "Yonex", (1_200_000, 1_600_000), "head_heavy", "medium", ["casual", "intermediate"], ["attack"]),
        _racket("pro-smasher", "Li-Ning", (3_300_000, 4_000_000), "head_heavy", "extra_stiff", ["advanced"], ["attack"], weights=("3U", "4U")),
        _racket("pro-speed", "Victor", (3_300_000, 4_000_000), "head_light", "stiff", ["advanced"], ["defense"], formats=("doubles",)),
        _racket("pro-control", "Yonex", (3_600_000, 4_400_000), "even", "stiff", ["advanced"], ["control", "allround"]),
        _racket("pricey-dream", "Yonex", (6_000_000, 7_000_000), "head_heavy", "stiff", ["advanced"], ["attack"]),
    ],
    "strings": [
        {"id": "durable", "brand": "Yonex", "model": "BG65", "gauge_mm": 0.70, "price_vnd_per_set": [80_000, 130_000], "traits": ["durable", "hold"]},
        {"id": "boom", "brand": "Yonex", "model": "BG80", "gauge_mm": 0.68, "price_vnd_per_set": [150_000, 210_000], "traits": ["repulsion", "sound"]},
        {"id": "luxury", "brand": "Yonex", "model": "Exbolt", "gauge_mm": 0.63, "price_vnd_per_set": [300_000, 350_000], "traits": ["repulsion", "control"]},
    ],
}


def _ids(result):
    return [r["id"] for r in result["rackets"]]


# ---------- answers & profile ----------

def test_unknown_answers_fall_back_to_sensible_defaults():
    answers = normalize_answers({"level": "god", "style": "<script>", "budget": 5, "pain": "yes", "brand": "YONEX"})
    assert answers["level"] == "casual"
    assert answers["style"] == "allround"
    assert answers["budget"] == "700_1500"
    assert answers["brand"] == "yonex"
    assert answers["pain"] is True
    assert normalize_answers(None)["format"] == "doubles"


def test_beginner_with_weak_arm_gets_light_flexible_low_tension_profile():
    profile = player_profile(normalize_answers({"level": "new", "strength": "weak", "style": "attack"}))
    assert profile["flex"] == "flexible"
    assert profile["weight"] in ("5U", "6U")
    # Even an attacker with a weak arm should not get a full head-heavy frame.
    assert profile["balance"] != "head_heavy"
    assert profile["tension"][1] <= 22


def test_advanced_strong_attacker_gets_head_heavy_stiff_high_tension():
    profile = player_profile(normalize_answers({"level": "advanced", "strength": "strong", "style": "attack"}))
    assert profile["balance"] == "head_heavy"
    assert profile["flex"] in ("stiff", "extra_stiff")
    assert profile["tension"][0] >= 26
    assert profile["why"], "the profile must explain itself"


def test_arm_pain_caps_tension_and_softens_the_shaft():
    calm = player_profile(normalize_answers({"level": "intermediate"}))
    sore = player_profile(normalize_answers({"level": "intermediate", "pain": True}))
    assert sore["tension"][1] <= 24 < calm["tension"][1] + 1
    assert ["flexible", "medium", "stiff", "extra_stiff"].index(sore["flex"]) < ["flexible", "medium", "stiff", "extra_stiff"].index(calm["flex"])


# ---------- ranking ----------

def test_defender_gets_the_head_light_racket_first():
    result = recommend({"level": "advanced", "style": "defense", "budget": "3000p"}, CATALOG)
    assert _ids(result)[0] == "pro-speed"


def test_attacker_gets_a_head_heavy_racket_first_with_reasons():
    result = recommend({"level": "casual", "style": "attack", "budget": "700_1500"}, CATALOG)
    top = result["rackets"][0]
    assert top["id"] == "mid-smasher"
    assert top["reasons"]
    assert 0 <= top["score"] <= 100


def test_budget_drops_far_over_budget_rackets_and_flags_one_stretch_pick():
    result = recommend({"level": "advanced", "style": "attack", "budget": "1500_3000"}, CATALOG)
    ids = _ids(result)
    assert "pricey-dream" not in ids
    upgrades = [r for r in result["rackets"] if r["upgrade"]]
    assert len(upgrades) <= 1
    for racket in result["rackets"]:
        if not racket["upgrade"]:
            assert racket["price_vnd"][0] <= 3_000_000


def test_arm_pain_pushes_stiff_frames_down_and_warns():
    result = recommend({"level": "advanced", "style": "attack", "budget": "3000p", "pain": True}, CATALOG)
    stiff = next(r for r in result["rackets"] if r["id"] == "pro-smasher")
    assert stiff["cautions"]
    assert any("đau tay" in tip for tip in result["tips"])


def test_cheaper_than_budget_is_labelled_not_hidden():
    result = recommend({"level": "casual", "style": "defense", "budget": "1500_3000"}, CATALOG)
    light = next(r for r in result["rackets"] if r["id"] == "light-defender")
    assert light["cheaper"] is True


def test_low_budget_skips_premium_strings():
    result = recommend({"level": "intermediate", "style": "attack", "budget": "u700"}, CATALOG)
    assert result["strings"]
    assert "luxury" not in [s["id"] for s in result["strings"]]
    assert all(s["tension"] == result["profile"]["tension"] for s in result["strings"])


def test_profile_internals_are_not_returned():
    result = recommend({}, CATALOG)
    assert not any(key.startswith("_") for key in result["profile"])


# ---------- links ----------

def test_buy_links_are_shop_searches_wrapped_by_a_safe_template_only():
    plain = recommend({"level": "casual", "style": "attack"}, CATALOG)
    assert plain["rackets"][0]["buy_url"].startswith("https://shopee.vn/search?keyword=")

    wrapped = recommend({"level": "casual", "style": "attack"}, CATALOG, link_template="https://go.example.com/deep?url={url}")
    url = wrapped["rackets"][0]["buy_url"]
    assert url.startswith("https://go.example.com/deep?url=https%3A%2F%2Fshopee.vn%2Fsearch")

    assert wrap_link("https://shopee.vn/x", "javascript:alert(1)?{url}") == "https://shopee.vn/x"
    assert wrap_link("https://shopee.vn/x", "https://no-placeholder.example.com") == "https://shopee.vn/x"


# ---------- the shipped catalog ----------

def test_shipped_catalog_is_valid_and_covers_every_budget():
    catalog = load_catalog()
    assert validate_catalog(catalog) == []
    for budget in ("u700", "700_1500", "1500_3000", "3000p"):
        for level in ("new", "casual", "intermediate", "advanced"):
            result = recommend({"level": level, "budget": budget}, catalog)
            assert result["rackets"], (budget, level)
            assert result["strings"], (budget, level)


def test_validate_catalog_reports_bad_rows():
    bad = {"rackets": [{"id": "x", "price_vnd": [5, 1], "balance": "wobbly", "flex": "soft", "levels": ["pro"], "styles": []}]}
    problems = validate_catalog(bad)
    assert len(problems) >= 4


# ---------- API ----------

@pytest.fixture()
def client(monkeypatch):
    init_db()
    reset_monetization_config()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    with TestClient(app) as c:
        yield c
    reset_monetization_config()
    reset_limiters()


def test_racket_endpoint_is_public_and_returns_picks(client):
    res = client.post("/api/advisor/racket", json={"level": "new", "style": "allround", "budget": "u700"})
    assert res.status_code == 200
    body = res.json()
    assert body["answers"]["level"] == "new"
    assert body["rackets"] and body["strings"]
    assert body["profile"]["tension"][0] < body["profile"]["tension"][1]


def test_racket_endpoint_tolerates_junk_and_rejects_huge_fields(client):
    assert client.post("/api/advisor/racket", json={"level": "??"}).status_code == 200
    assert client.post("/api/advisor/racket", json={"level": "x" * 200}).status_code == 422


def test_owner_can_switch_the_advisor_off_and_set_a_link_template(client):
    cfg = load_monetization_config()
    assert cfg["advisor"] == {"enabled": True}

    saved = client.get("/api/admin/monetization", headers={"X-Admin-Key": ADMIN_KEY}).json()["config"]
    saved["advisor"] = {"enabled": True, "link_template": "https://go.example.com/deep?url={url}"}
    res = client.put("/api/admin/monetization", json=saved, headers={"X-Admin-Key": ADMIN_KEY})
    assert res.status_code == 200, res.text
    # The template is not published; the API applies it server-side.
    assert "link_template" not in client.get("/api/monetization/config").json()["advisor"]
    body = client.post("/api/advisor/racket", json={}).json()
    assert body["rackets"][0]["buy_url"].startswith("https://go.example.com/deep?url=")

    saved["advisor"] = {"enabled": True, "link_template": "javascript:{url}"}
    assert client.put("/api/admin/monetization", json=saved, headers={"X-Admin-Key": ADMIN_KEY}).status_code == 400

    saved["advisor"] = {"enabled": False, "link_template": ""}
    assert client.put("/api/admin/monetization", json=saved, headers={"X-Admin-Key": ADMIN_KEY}).status_code == 200
    assert client.get("/api/monetization/config").json()["advisor"] == {"enabled": False}
    assert client.post("/api/advisor/racket", json={}).status_code == 403


def test_config_saved_before_the_advisor_existed_keeps_it_on(client):
    cfg = client.get("/api/admin/monetization", headers={"X-Admin-Key": ADMIN_KEY}).json()["config"]
    cfg.pop("advisor", None)
    save_monetization_config(cfg)
    assert load_monetization_config()["advisor"] == {"enabled": True}


def test_racket_endpoint_is_rate_limited(client):
    for _ in range(240):
        client.post("/api/advisor/racket", json={})
    assert client.post("/api/advisor/racket", json={}).status_code == 429


def test_advisor_events_are_accepted(client):
    for event in ("advisor_open", "advisor_click"):
        res = client.post("/api/monetization/events", json={"event_type": event, "target_id": "racket"})
        assert res.status_code == 200


def test_the_chosen_brand_always_leads():
    """25/12/2026, the owner: picked Yonex, Li-Ning came first. Every question, every brand."""
    catalog = load_catalog()

    def check(picks, brand, label):
        own = [advisor._brand_matches(p["brand"], brand) for p in picks]
        assert own == sorted(own, reverse=True), (label, brand, [(p["brand"], p["score"]) for p in picks])
        assert all(bool(p.get("other_brand")) != mine for p, mine in zip(picks, own))

    for brand in ("yonex", "lining", "victor"):
        for level, style, budget in itertools.product(advisor.LEVELS, advisor.STYLES, advisor.BUDGETS):
            out = recommend({"level": level, "style": style, "budget": budget, "brand": brand}, catalog)
            check(out["rackets"], brand, (level, style, budget))
        for kind, price in (("shoes", ("u1000", "1000_2000", "2000p")), ("strings", ("",)), ("shuttles", ("260_320", "any"))):
            for budget in price:
                out = recommend_gear(kind, {"budget": budget, "brand": brand}, catalog)
                check(out["picks"], brand, (kind, budget))
                if out["picks"][0].get("other_brand"):
                    assert out["brand_note"], (kind, budget, brand)  # never another brand without saying why
    lining = recommend({"style": "attack", "brand": "lining"}, catalog)["strings"]
    assert advisor._brand_key(lining[0]["brand"]) == "lining"


def test_a_better_fit_of_another_brand_is_said_not_hidden():
    items = [
        {"id": "own", "brand": "Yonex", "model": "A", "score": 30},
        {"id": "other", "brand": "Victor", "model": "B", "score": 80},
    ]
    ranked = advisor._brand_first(sorted(items, key=lambda r: -r["score"]), "yonex")
    assert [r["id"] for r in ranked] == ["own", "other"]
    assert "Victor B hợp hơn" in advisor._brand_note(ranked, "yonex", items, "price_vnd", "vợt")


def test_chosen_brand_note_when_there_is_none():
    result = recommend({"level": "advanced", "style": "control", "budget": "3000p", "brand": "yonex"}, CATALOG)
    assert result["rackets"][0]["brand"] == "Yonex"
    assert "Đúng hãng bạn thích" in result["rackets"][0]["reasons"]

    none_here = recommend({"level": "new", "style": "allround", "budget": "u700", "brand": "victor"}, CATALOG)
    assert none_here["rackets"], "fall back to other brands rather than showing nothing"
    assert "Victor" in none_here["brand_note"]


# ---------- shoes / strings / shuttles ----------

GEAR = {
    "shoes": [
        {"id": "cheap", "brand": "Yonex", "model": "Cheap", "price_vnd": [900_000, 990_000], "traits": ["cushion"]},
        {"id": "wide", "brand": "Yonex", "model": "Wide", "price_vnd": [1_450_000, 1_700_000], "traits": ["cushion", "wide_fit"]},
        {"id": "light", "brand": "Victor", "model": "Light", "price_vnd": [1_500_000, 1_900_000], "traits": ["light"]},
        {"id": "luxury", "brand": "Yonex", "model": "Lux", "price_vnd": [5_000_000, 6_000_000], "traits": ["cushion", "light"]},
    ],
    "strings": [
        {"id": "thick", "brand": "Yonex", "model": "BG65", "gauge_mm": 0.70, "price_vnd_per_set": [100_000, 120_000], "traits": ["durable"]},
        {"id": "thin", "brand": "Yonex", "model": "Exbolt 63", "gauge_mm": 0.63, "price_vnd_per_set": [190_000, 230_000], "traits": ["repulsion", "sound"]},
        {"id": "mid", "brand": "Yonex", "model": "BG80", "gauge_mm": 0.68, "price_vnd_per_set": [180_000, 200_000], "traits": ["repulsion", "control"]},
    ],
    "shuttles": [
        {"id": "club", "brand": "Hải Yến", "model": "S90", "price_vnd_per_tube": [300_000, 310_000], "grade": "club"},
        {"id": "train", "brand": "Vina Star", "model": "Xanh", "price_vnd_per_tube": [250_000, 250_000], "grade": "training"},
        {"id": "pro", "brand": "Yonex", "model": "AS-40", "price_vnd_per_tube": [1_600_000, 1_700_000], "grade": "tournament"},
    ],
}


def test_wide_feet_get_wide_shoes_and_budget_is_respected():
    result = recommend_gear("shoes", {"foot": "wide", "priority": "cushion", "budget": "1000_2000"}, GEAR)
    ids = [p["id"] for p in result["picks"]]
    assert ids[0] == "wide"
    assert "luxury" not in ids
    assert result["tips"]


def test_players_who_break_strings_get_thick_strings_first():
    result = recommend_gear("strings", {"feel": "repulsion", "breaks": True, "level": "intermediate"}, GEAR)
    assert result["picks"][0]["id"] == "mid"
    assert result["picks"][-1]["id"] != "mid"
    assert result["tension"][0] < result["tension"][1]
    assert any("mm" in tag for tag in result["picks"][0]["tags"])


def test_shuttles_match_use_and_drop_weak_matches():
    club = recommend_gear("shuttles", {"use": "club", "budget": "any"}, GEAR)
    assert club["picks"][0]["id"] == "club"
    tournament = recommend_gear("shuttles", {"use": "tournament", "budget": "any"}, GEAR)
    assert tournament["picks"][0]["id"] == "pro"
    assert len(tournament["picks"]) >= 2  # never nearly empty


def test_gear_endpoint_validates_kind_and_returns_links(client):
    res = client.post("/api/advisor/gear", json={"kind": "shoes", "foot": "wide"})
    assert res.status_code == 200, res.text
    assert res.json()["picks"][0]["buy_url"].startswith("https://shopee.vn/search?keyword=")
    assert client.post("/api/advisor/gear", json={"kind": "rackets"}).status_code == 422
    for kind in ("strings", "shuttles"):
        assert client.post("/api/advisor/gear", json={"kind": kind}).json()["picks"]


def test_shipped_catalog_has_gear_for_every_question():
    catalog = load_catalog()
    for budget in ("u1000", "1000_2000", "2000p"):
        assert recommend_gear("shoes", {"budget": budget}, catalog)["picks"], budget
    for use in ("training", "club", "tournament"):
        assert recommend_gear("shuttles", {"use": use, "budget": "any"}, catalog)["picks"], use
    assert recommend_gear("strings", {}, catalog)["picks"]
