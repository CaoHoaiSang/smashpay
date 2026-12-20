"""Đợt 3 — Pickleball (mẫu PB1–PB5): the second sport stays off until the multi_sport switch is
on and the group plays it; pickleball scores follow its own rules (to 11 / 15 / 21, win by 2,
no cap); Elo is per sport; the ball stock only charges balls lost or cracked that evening."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-pickleball-")

import pytest
from fastapi.testclient import TestClient

import sports
from api import routes_matches, routes_sports
from api.deps import reset_limiters
from database import init_db
from main import app
from rating import summarize_sets


ROOT = Path(__file__).resolve().parent


class ScoreboardRulesTest(unittest.TestCase):
    def test_rules_pass_under_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        run = subprocess.run([node, "test_pickleball_rules.js"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertRegex(run.stdout, r"(\d+)/\1 passed")

    def test_the_rules_file_is_pure(self):
        text = (ROOT / "static" / "pickleball.js").read_text(encoding="utf-8")
        for word in ("fetch(", "XMLHttpRequest", "localStorage", "sendBeacon"):
            self.assertNotIn(word, text, word)
        index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertLess(index.index("pickleball.js"), index.index("/static/app.js"))


class PureRulesTest(unittest.TestCase):
    def test_pickleball_scores(self):
        ok = sports.pickleball_game_valid
        self.assertTrue(ok(11, 9, 11))
        self.assertTrue(ok(13, 11, 11))
        self.assertTrue(ok(25, 23, 11))  # no cap
        self.assertFalse(ok(11, 10, 11))
        self.assertFalse(ok(12, 9, 11))
        self.assertFalse(ok(9, 7, 11))
        self.assertTrue(ok(15, 3, 0))
        self.assertFalse(ok(30, 29, 0))

    def test_summarize_by_sport(self):
        self.assertEqual(summarize_sets([[13, 11]], 11, "pickleball")["winner"], "A")
        with self.assertRaises(ValueError):
            summarize_sets([[11, 10]], 11, "pickleball")
        with self.assertRaises(ValueError):
            summarize_sets([[32, 30]], 21)  # badminton stops at 30, pickleball does not
        self.assertEqual(summarize_sets([[32, 30]], 21, "pickleball")["winner"], "A")

    def test_clean_sports(self):
        self.assertEqual(sports.clean_sports(""), ["badminton"])
        self.assertEqual(sports.clean_sports("pickleball,badminton,x"), ["badminton", "pickleball"])
        self.assertEqual(sports.stored(["badminton"]), "")
        self.assertEqual(sports.stored(["pickleball"]), "pickleball")


@pytest.fixture
def switch(monkeypatch):
    init_db()
    reset_limiters()
    state = {"on": True}
    flag = lambda name: state["on"] and name == "multi_sport"  # noqa: E731
    monkeypatch.setattr(routes_sports, "feature_on", flag)
    monkeypatch.setattr(routes_matches, "feature_on", lambda name: flag(name) or name == "passport")
    yield state
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}", "X-SmashPay-App": "1"}


def _group(client, sport="badminton"):
    made = client.post("/api/groups", json={"name": "Pickleball Cầu Giấy", "sport": sport}).json()
    tok = made["token"]
    ids = [client.post("/api/members", headers=_auth(tok), json={"name": n}).json()["id"] for n in ["Lan", "Minh", "Hà", "Tú"]]
    return tok, ids


def test_switch_off_keeps_badminton_only(switch):
    switch["on"] = False
    with TestClient(app) as client:
        tok, ids = _group(client, "pickleball")
        assert client.get("/api/group", headers=_auth(tok)).json()["sports"] == ["badminton"]
        assert client.put("/api/group/sports", headers=_auth(tok), json={"sports": ["pickleball"]}).status_code == 403
        res = client.post("/api/matches", headers=_auth(tok), json={"side_a": [ids[0]], "side_b": [ids[1]], "set_scores": [[11, 7]], "points": 11, "sport": "pickleball"})
        assert res.status_code == 403
        assert client.get("/api/balls", headers=_auth(tok)).json()["enabled"] is False


def test_pickleball_group_elo_per_sport_and_balls(switch):
    with TestClient(app) as client:
        tok, ids = _group(client, "pickleball")
        assert client.get("/api/group", headers=_auth(tok)).json()["sports"] == ["pickleball"]
        # PB2: add badminton too
        both = client.put("/api/group/sports", headers=_auth(tok), json={"sports": ["pickleball", "badminton"]}).json()
        assert both["sports"] == ["badminton", "pickleball"]

        pb = {"side_a": ids[:2], "side_b": ids[2:], "set_scores": [[13, 11]], "points": 11, "sport": "pickleball"}
        saved = client.post("/api/matches", headers=_auth(tok), json=pb).json()
        assert saved["duplicate"] is False and saved["moments"] == []
        bad = client.post("/api/matches", headers=_auth(tok), json={**pb, "set_scores": [[11, 10]]})
        assert bad.status_code == 400 and "pickleball" in bad.json()["detail"]
        # The pickleball match moves nobody's badminton rating.
        badminton = client.get("/api/matches", headers=_auth(tok)).json()
        assert badminton["sport"] == "badminton" and badminton["total_matches"] == 0
        pickle = client.get("/api/matches?sport=pickleball", headers=_auth(tok)).json()
        assert pickle["total_matches"] == 1 and {r["rating"] for r in pickle["ratings"]} != {1000}
        prof = client.get(f"/api/matches/players/{ids[0]}?sport=pickleball", headers=_auth(tok))
        assert prof.status_code == 200

        # PB5: a box of 6 at 270.000đ, one ball cracked tonight → 45.000đ to the buyer.
        box = client.post("/api/balls/batches", headers=_auth(tok), json={"brand": "Joola Gen 2", "boxes": 1, "per_box": 6, "price_per_box": 270000, "payer_id": ids[0]}).json()
        batch = box["batches"][0]
        assert batch["unit_price"] == 45000 and box["available"] == 6
        made = client.post("/api/sessions", headers=_auth(tok), json={"title": "Pickleball tối", "played_at": "2026-12-20", "participant_ids": ids}).json()
        sid = made["session"]["id"]
        used = client.put(f"/api/sessions/{sid}/balls", headers=_auth(tok), json={"picks": [{"batch_id": batch["id"], "count": 1}]}).json()
        lost = [e for e in used["session"]["expenses"] if e["title"].startswith("Bóng nứt, mất")]
        assert len(lost) == 1 and lost[0]["total_amount"] == 45000 and lost[0]["payer_id"] == ids[0]
        assert client.get("/api/balls", headers=_auth(tok)).json()["available"] == 5
        # Saving again replaces, never adds up; 0 puts the ball back.
        again = client.put(f"/api/sessions/{sid}/balls", headers=_auth(tok), json={"picks": [{"batch_id": batch["id"], "count": 0}]}).json()
        assert not [e for e in again["session"]["expenses"] if e["title"].startswith("Bóng")]
        assert client.get("/api/balls", headers=_auth(tok)).json()["available"] == 6
        too_many = client.put(f"/api/sessions/{sid}/balls", headers=_auth(tok), json={"picks": [{"batch_id": batch["id"], "count": 7}]})
        assert too_many.status_code == 400


def test_badminton_group_cannot_save_pickleball(switch):
    with TestClient(app) as client:
        tok, ids = _group(client)
        res = client.post("/api/matches", headers=_auth(tok), json={"side_a": [ids[0]], "side_b": [ids[1]], "set_scores": [[11, 7]], "points": 11, "sport": "pickleball"})
        assert res.status_code == 403
        assert client.post("/api/balls/batches", headers=_auth(tok), json={"boxes": 1, "per_box": 3, "price_per_box": 0}).status_code == 403
