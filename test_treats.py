"""Bánh, Nước: ai dùng món gì (21/12/2026). Each person pays for what they had, a second cup is a
second line, a shared plate is split, Bánh and Nước keep their own payer, and "Giống buổi trước"
reads the group's own latest earlier evening."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-treats-")

from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app

ROOT = Path(__file__).resolve().parent
NAMES = ["Hoàng", "Lan", "Minh", "Tú", "Trang", "Dũng", "Hà", "Phúc"]


class TreatsFileTest(unittest.TestCase):
    def test_rules_pass_under_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        run = subprocess.run([node, "test_treats.js"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("treats ok", run.stdout)

    def test_the_file_is_pure_and_loaded_first(self):
        text = (ROOT / "static" / "treats.js").read_text(encoding="utf-8")
        for word in ("fetch(", "XMLHttpRequest", "localStorage", "sendBeacon"):
            self.assertNotIn(word, text, word)
        index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertLess(index.index("/static/treats.js"), index.index("/static/app.js"))
        self.assertEqual(len(set(re.findall(r"/static/(?:treats|app)\.js\?v=([\d.]+)", index))), 1)


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name):
    reset_limiters()
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n, "is_regular": 1}).json()["id"] for n in NAMES}
    return token, ids


def _session(client, token, ids, day, **extra):
    body = {"title": "Cầu sáng", "played_at": day, "participant_ids": list(ids.values()), **extra}
    return client.post("/api/sessions", headers=_auth(token), json=body).json()["session"]["id"]


def _treat(client, token, sid, kind, payer, items):
    body = {
        "category": kind,
        "title": "Bánh" if kind == "snack" else "Nước",
        "split_type": "itemized",
        "payer_id": payer,
        "items": [{"item_name": n, "amount": a, "pricing_mode": m, "participant_ids": p} for n, a, m, p in items],
    }
    res = client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def test_everyone_pays_for_what_they_had():
    init_db()
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Bánh nước")
        sid = _session(client, token, ids, "2026-12-20")
        who = lambda *names: [ids[n] for n in names]
        _treat(client, token, sid, "drink", ids["Tú"], [
            ("Cà phê", 25000, "per_person", who("Tú", "Phúc")),
            ("Cà phê (ly thứ 2)", 25000, "per_person", who("Tú")),
            ("Trà đá", 5000, "per_person", who("Hoàng", "Minh", "Trang", "Dũng")),
            ("Nước mía", 15000, "per_person", who("Lan", "Hà")),
        ])
        full = _treat(client, token, sid, "snack", ids["Lan"], [
            ("Bánh mì", 20000, "per_person", who("Hoàng", "Lan", "Tú")),
            ("Đĩa trái cây", 80000, "split_total", list(ids.values())),
        ])
        share = {m["member_id"]: m for m in full["summary"]["member_summaries"]}
        want = {"Hoàng": 35000, "Lan": 45000, "Minh": 15000, "Tú": 80000, "Trang": 15000, "Dũng": 15000, "Hà": 25000, "Phúc": 35000}
        assert {n: share[ids[n]]["consumed"] for n in NAMES} == want
        assert full["summary"]["total_spent"] == 265000 == sum(want.values())
        # two people fronted the money, each gets back their own
        assert share[ids["Tú"]]["paid"] == 125000 and share[ids["Lan"]]["paid"] == 140000


def test_last_items_is_the_latest_earlier_evening_of_this_group():
    init_db()
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Giống buổi trước")
        other, other_ids = _group(client, "CLB Khác")
        old = _session(client, token, ids, "2026-12-10")
        _treat(client, token, old, "drink", ids["Minh"], [("Sting", 12000, "per_person", [ids["Minh"]])])
        last = _session(client, token, ids, "2026-12-17")
        _treat(client, token, last, "drink", ids["Tú"], [("Cà phê", 25000, "per_person", [ids["Tú"], ids["Phúc"]])])
        later = _session(client, token, ids, "2026-12-25")
        _treat(client, token, later, "drink", ids["Hà"], [("Trà", 5000, "per_person", [ids["Hà"]])])
        theirs = _session(client, other, other_ids, "2026-12-19")
        _treat(client, other, theirs, "drink", other_ids["Lan"], [("Bí mật", 9000, "per_person", [other_ids["Lan"]])])
        tonight = _session(client, token, ids, "2026-12-20")

        url = f"/api/sessions/{tonight}/last-items"
        got = client.get(url, headers=_auth(token), params={"kind": "drink"}).json()
        assert got["session_id"] == last and got["payer_id"] == ids["Tú"]
        assert got["items"] == [{"item_name": "Cà phê", "amount": 25000, "pricing_mode": "per_person", "participant_ids": sorted([ids["Tú"], ids["Phúc"]])}]
        assert client.get(url, headers=_auth(token), params={"kind": "snack"}).json()["items"] == []
        assert client.get(url, headers=_auth(token), params={"kind": "court"}).status_code == 422
        assert client.get(url, headers=_auth(other), params={"kind": "drink"}).status_code == 404
        assert client.get(url, params={"kind": "drink"}).status_code == 401


if __name__ == "__main__":
    unittest.main()
