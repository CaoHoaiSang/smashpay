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
        self.assertLess(index.index("/static/treats.js"), index.index('<script src="/static/app.js'))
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


def _snack(ids, bao="Dũng"):
    return [
        {"payer_id": ids["Lan"], "items": [{"item_name": "Bánh mì", "amount": 20000, "participant_ids": [ids[n] for n in ("Hoàng", "Lan", "Tú")]}]},
        {"payer_id": ids[bao], "items": [{"item_name": "Bánh bao", "amount": 15000, "participant_ids": [ids["Dũng"], ids["Phúc"]]}]},
    ]


def _write(client, token, sid, payers, **extra):
    return client.post(f"/api/sessions/{sid}/treats", headers=_auth(token), json={"kind": "snack", "title": "Bánh", "payers": payers, **extra})


def test_two_friends_went_to_buy():
    """BM1-BM5: one expense per payer, written, edited and deleted in one go."""
    init_db()
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Hai người mua")
        sid = _session(client, token, ids, "2026-12-20")
        client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json={
            "category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Hoàng"], "total_amount": 320000, "participant_ids": list(ids.values())})
        res = _write(client, token, sid, _snack(ids))
        assert res.status_code == 200, res.text
        full = res.json()
        share = {m["member_id"]: m for m in full["summary"]["member_summaries"]}
        assert share[ids["Lan"]]["paid"] == 60000 and share[ids["Dũng"]]["paid"] == 30000
        assert share[ids["Dũng"]]["consumed"] == 55000 and share[ids["Phúc"]]["consumed"] == 55000
        assert full["summary"]["total_spent"] == 410000
        snacks = lambda f: [e for e in f["expenses"] if e["category"] == "snack"]
        first = {e["payer_id"]: e["id"] for e in snacks(full)}
        assert len(first) == 2

        # Trang has paid: naming another buyer for the bánh bao keeps the mark (the money she sends is the same)
        trang = next(s for s in full["settlements"] if s["from_member_id"] == ids["Trang"])
        assert client.patch(f"/api/settlements/{trang['id']}", headers=_auth(token), json={"is_paid": True}).status_code == 200
        full = _write(client, token, sid, _snack(ids, "Phúc"), expense_ids=list(first.values())).json()
        now = {e["payer_id"]: e["id"] for e in snacks(full)}
        assert now == {ids["Lan"]: first[ids["Lan"]], ids["Phúc"]: first[ids["Dũng"]]}  # the row was taken over, not added
        assert [bool(s["is_paid"]) for s in full["settlements"] if s["from_member_id"] == ids["Trang"]] == [True]

        # Lan paid for everything after all: one expense left
        both = _snack(ids)
        full = _write(client, token, sid, [{"payer_id": ids["Lan"], "items": both[0]["items"] + both[1]["items"]}], expense_ids=list(now.values())).json()
        assert [(e["payer_id"], e["computed_total"]) for e in snacks(full)] == [(ids["Lan"], 90000)]
        # and nothing at all
        full = _write(client, token, sid, [], expense_ids=[e["id"] for e in snacks(full)]).json()
        assert snacks(full) == [] and full["summary"]["total_spent"] == 320000


def test_treats_refuse_what_the_other_routes_refuse():
    init_db()
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Chặn")
        other, other_ids = _group(client, "CLB Khác nữa")
        sid = _session(client, token, ids, "2026-12-20")
        two = _snack(ids)
        assert _write(client, other, sid, _snack(other_ids)).status_code == 404
        assert client.post(f"/api/sessions/{sid}/treats", json={"kind": "snack", "title": "Bánh", "payers": two}).status_code == 401
        assert _write(client, token, sid, [two[0], {**two[1], "payer_id": two[0]["payer_id"]}]).status_code == 400
        assert _write(client, token, sid, []).status_code == 400
        assert _write(client, token, sid, [{**two[0], "payer_id": other_ids["Lan"]}]).status_code in (400, 404)
        assert _write(client, token, sid, two, base_updated_at="2020-01-01 00:00:00").status_code == 409
        # only this evening's own Bánh can be replaced: not the drinks, not the court, not another evening
        drink = _treat(client, token, sid, "drink", ids["Tú"], [("Trà đá", 5000, "per_person", [ids["Hà"]])])["expenses"][0]["id"]
        assert _write(client, token, sid, two, expense_ids=[drink]).status_code == 404
        away = _session(client, token, ids, "2026-12-19")
        theirs = _treat(client, token, away, "snack", ids["Tú"], [("Xôi", 10000, "per_person", [ids["Hà"]])])["expenses"][0]["id"]
        assert _write(client, token, sid, two, expense_ids=[theirs]).status_code == 404
        # nothing was written by the refused calls
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert [e["id"] for e in full["expenses"]] == [drink]


if __name__ == "__main__":
    unittest.main()
