"""Tư vấn → Đồ tập (mẫu B1–B4) and Khám phá → Tái chế (mẫu T1–T2)."""

import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-practice-")

import advisor
import practice_gear as pg
import recycle
import training

ROOT = Path(__file__).resolve().parent
ICONS = ROOT / "static" / "img" / "icons"


def icon_file(name: str) -> Path:
    return ROOT / "static" / "img" / "aff" / "socks.svg" if name == "socks" else ICONS / f"{name}.svg"


class PracticeGearData(unittest.TestCase):
    def test_parts_are_the_parts_of_goc_tap_luyen(self):
        self.assertTrue(set(pg.FOCUS_WITH_GEAR) <= set(training.FOCUS_IDS))
        # No gear for serve, end of game and doubles.
        self.assertEqual(set(training.FOCUS_IDS) - set(pg.FOCUS_WITH_GEAR), {"serve", "endgame", "doubles"})

    def test_every_item_fits_somewhere_real_with_a_drawn_icon(self):
        drills = {f["id"]: f["drills"] for f in training.FOCUS}
        targets = set(pg.FOCUS_WITH_GEAR) | set(pg.PROBLEM_IDS)
        self.assertEqual(len(pg.GEAR_IDS), len(set(pg.GEAR_IDS)))
        self.assertEqual(len(pg.GEAR), 20)
        for item in pg.GEAR:
            self.assertTrue(item["fits"], item["id"])
            self.assertTrue(set(item["fits"]) <= targets, item["id"])
            for target, fit in item["fits"].items():
                self.assertTrue(fit["why"], item["id"])
                if fit["drill"] is not None:
                    self.assertIn(target, drills)
                    self.assertLess(fit["drill"], len(drills[target]))
            lo, hi = item["price"]
            self.assertTrue(0 < lo <= hi, item["id"])
            self.assertTrue(item["how"] and item["choose"] and item["note"])
            self.assertTrue(icon_file(item["icon"]).is_file(), item["icon"])
            self.assertNotIn("shopee", (item["name"] + item["search"]).lower())

    def test_every_part_and_problem_has_gear(self):
        for target in pg.FOCUS_WITH_GEAR + pg.PROBLEM_IDS:
            self.assertTrue(pg.items_for(target), target)

    def test_smash_rows_name_the_drill(self):
        smash = next(f for f in training.catalog() if f["id"] == "smash")
        rows = pg.items_for("smash", smash["drills"])
        self.assertEqual([r["id"] for r in rows], ["wrist-ball", "gripper", "band"])
        self.assertTrue(rows[0]["kicker"].startswith("Hợp với bài 1 · Vung tay đúng"))
        self.assertTrue(rows[2]["kicker"].startswith("Hợp với bài 2 · "))
        # Without drills (Góc tập luyện off) the row keeps the item's own label.
        self.assertEqual(pg.items_for("smash")[0]["kicker"], "Tập lực · cổ tay")

    def test_catalog_links_go_through_the_affiliate_template(self):
        template = "https://go.example.com/deep?url={url}"
        data = pg.catalog(training.catalog(), advisor.shop_search_url, lambda u: advisor.wrap_link(u, template))
        self.assertEqual([f["id"] for f in data["focus"]], pg.FOCUS_WITH_GEAR)
        for item in data["items"].values():
            self.assertTrue(item["buy_url"].startswith("https://go.example.com/deep?url=https%3A%2F%2Fshopee.vn%2Fsearch"))
        plain = pg.catalog(training.catalog(), advisor.shop_search_url, lambda u: u, drills=False)
        self.assertTrue(all(f["drills"] == [] for f in plain["focus"]))

    def test_names_by_focus(self):
        names = pg.names_by_focus()
        self.assertEqual(names["smash"]["names"], ["Bóng tập cổ tay", "Kìm bóp tay", "Dây kháng lực"])
        self.assertEqual(names["smash"]["icon"], "gear-wristball")
        self.assertNotIn("serve", names)


class RecycleData(unittest.TestCase):
    def test_ideas_have_steps_searches_and_icons(self):
        materials = {m["id"] for m in recycle.materials()}
        for idea in recycle.ideas(date(2026, 6, 1)):
            self.assertEqual(len(idea["steps"]), 3, idea["id"])
            self.assertTrue(idea["material"] == "" or idea["material"] in materials)
            self.assertTrue((ICONS / f"{idea['icon']}.svg").is_file(), idea["icon"])
            for s in idea["searches"]:
                self.assertTrue(s["tiktok"].startswith("https://www.tiktok.com/search/video?q="))
                self.assertTrue(s["youtube"].startswith("https://www.youtube.com/results?search_query="))
            # 25/12/2026, the owner: some videos had nothing from badminton in them. An idea without
            # a real video is not shown at all.
            self.assertTrue(idea["videos"] or idea["id"] == "give", idea["id"])
        # Every material chip has at least one idea.
        for m in materials - {"all"}:
            self.assertTrue(any(i["material"] == m for i in recycle.ideas(date(2026, 6, 1))), m)

    def test_carbon_and_fire_warnings(self):
        by_id = {i["id"]: i for i in recycle.ideas(date(2026, 6, 1))}
        self.assertIn("carbon", by_id["keychain"]["safety"])
        self.assertIn("carbon", by_id["frame"]["safety"])
        self.assertIn("LED", by_id["lights"]["safety"])

    def test_season_first_in_december_give_last(self):
        dec = recycle.ideas(date(2026, 12, 19))
        self.assertEqual(dec[0]["id"], "tree")
        self.assertTrue(dec[0]["season"])
        self.assertTrue(dec[0]["kicker"].startswith("Mùa này · Quả cầu cũ"))
        self.assertEqual(dec[-1]["id"], "give")
        june = recycle.ideas(date(2026, 6, 1))
        self.assertNotEqual(june[0]["id"], "tree")
        self.assertFalse(any(i["season"] for i in june))


def test_practice_api(monkeypatch):
    from fastapi.testclient import TestClient

    from api import routes_advisor
    from api.deps import reset_limiters
    from database import init_db
    from main import app

    init_db()
    reset_limiters()
    client = TestClient(app)
    res = client.get("/api/advisor/practice")
    assert res.status_code == 200
    data = res.json()
    assert [f["id"] for f in data["focus"]] == pg.FOCUS_WITH_GEAR
    smash = next(f for f in data["focus"] if f["id"] == "smash")
    assert len(smash["drills"]) == 2 and smash["drills"][0]["searches"][0]["label"] == "Cách làm"
    assert data["items"]["wrist-ball"]["buy_url"].startswith("https://shopee.vn/search?keyword=")
    assert [p["id"] for p in data["problems"]] == pg.PROBLEM_IDS

    training_data = client.get("/api/training").json()
    assert training_data["gear"]["smash"]["names"][0] == "Bóng tập cổ tay"

    monkeypatch.setattr(routes_advisor, "advisor_settings", lambda: {"enabled": True, "link_template": "https://go.example.com/d?url={url}"})
    data = client.get("/api/advisor/practice").json()
    assert data["items"]["rope"]["buy_url"].startswith("https://go.example.com/d?url=https%3A%2F%2Fshopee.vn")

    monkeypatch.setattr(routes_advisor, "advisor_settings", lambda: {"enabled": False, "link_template": ""})
    assert client.get("/api/advisor/practice").status_code == 403
    assert client.get("/api/training").json()["gear"] == {}


def test_recycle_api():
    from fastapi.testclient import TestClient

    from main import app

    data = TestClient(app).get("/api/recycle").json()
    assert data["materials"][0] == {"id": "all", "name": "Tất cả"}
    assert {i["id"] for i in data["ideas"]} == set(recycle.IDEA_IDS)
    # Nothing is sold here: the only outside links are TikTok / YouTube searches.
    text = str(data)
    assert "shopee" not in text.lower() and "accesstrade" not in text.lower()


def test_page_has_the_new_tabs():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert 'data-discover="taiche"' in html and 'id="discover-pane-taiche"' in html
    js = (ROOT / "static" / "advisor.js").read_text(encoding="utf-8")
    assert '{ id: "practice", label: "Đồ tập"' in js
    app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert '"#do-tap": "practice"' in app_js
