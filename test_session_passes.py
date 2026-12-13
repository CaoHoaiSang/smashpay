"""Đợt 5.4: thẻ 10 buổi / gói tháng — pure allocation, the calculator step, and the API."""

import os
import tempfile
import unittest
from datetime import date

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-passes-")

from calculator import calculate_session_summary
from session_passes import allocate, month_end, pass_status


def _ev(day, *people, order=None):
    return {"day": day, "order": (day, order or 0), "people": set(people)}


class AllocateTest(unittest.TestCase):
    def test_count_pass_takes_the_first_evenings_both_attend(self):
        p = {"id": 1, "member_id": 5, "to_member_id": 1, "kind": "count", "uses": 2, "starts_on": "2027-03-01"}
        att = {
            10: _ev("2027-02-28", 5, 1),  # before the start
            11: _ev("2027-03-02", 5, 1),
            12: _ev("2027-03-05", 5),  # host away: not charged to the pass
            13: _ev("2027-03-09", 5, 1),
            14: _ev("2027-03-12", 5, 1),  # pass used up
        }
        self.assertEqual(allocate([p], att), {1: [11, 13]})
        self.assertEqual(allocate([p], att, skips=[(1, 11)]), {1: [13, 14]})

    def test_one_evening_one_pass_and_month_window_and_closing(self):
        old = {"id": 1, "member_id": 5, "to_member_id": 1, "kind": "count", "uses": 1, "starts_on": "2027-03-01"}
        new = {"id": 2, "member_id": 5, "to_member_id": 1, "kind": "count", "uses": 10, "starts_on": "2027-03-01"}
        att = {11: _ev("2027-03-02", 5, 1), 12: _ev("2027-03-04", 5, 1)}
        self.assertEqual(allocate([new, old], att), {1: [11], 2: [12]})
        month = {"id": 3, "member_id": 5, "to_member_id": 1, "kind": "month", "starts_on": "2027-03-03", "ends_on": "2027-04-02"}
        att[13] = _ev("2027-04-03", 5, 1)
        self.assertEqual(allocate([month], att), {3: [12]})
        closed = {**new, "closed_on": "2027-03-03"}
        self.assertEqual(allocate([closed], att), {2: [11]})

    def test_month_end_and_status(self):
        self.assertEqual(month_end(date(2027, 1, 15)), date(2027, 2, 14))
        self.assertEqual(month_end(date(2027, 1, 31)), date(2027, 2, 28))
        s = pass_status({"kind": "count", "uses": 10}, 8, date(2027, 3, 1))
        self.assertEqual((s["left"], s["active"], s["renew"]), (2, True, True))
        s = pass_status({"kind": "count", "uses": 10}, 10, date(2027, 3, 1))
        self.assertEqual((s["left"], s["active"]), (0, False))


class CalculatorPassTest(unittest.TestCase):
    def test_pass_covers_court_and_shuttle_but_not_drinks(self):
        people = [{"id": i, "name": n} for i, n in ((1, "Host"), (2, "An"), (3, "Mai"))]
        expenses = [
            {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 300000, "participant_ids": [1, 2, 3]},
            {"id": 2, "category": "drink", "split_type": "equal_split", "payer_id": 2, "total_amount": 30000, "participant_ids": [3]},
        ]
        plain = calculate_session_summary(people, expenses)
        res = calculate_session_summary(people, expenses, pass_uses=[{"pass_id": 7, "member_id": 3, "to_member_id": 1}])
        mai = next(m for m in res["member_summaries"] if m["member_id"] == 3)
        self.assertEqual(mai["pass_covered"], 100000)
        self.assertEqual(mai["net"], -30000)  # only the drink is left
        self.assertEqual(res["pass_uses"][0]["amount"], 100000)
        self.assertEqual(sum(m["net"] for m in res["member_summaries"]), 0)
        self.assertEqual(res["total_spent"], plain["total_spent"])
        self.assertEqual(sum(t["amount"] for t in res["transfers"] if t["from_member_id"] == 3), 30000)


def test_pass_api_flow():
    from fastapi.testclient import TestClient

    from main import app

    auth = lambda t: {"Authorization": f"Bearer {t}"}
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Thẻ Buổi"}).json()["token"]
        host = client.post("/api/members", headers=auth(owner), json={"name": "Hưng"}).json()["id"]
        an = client.post("/api/members", headers=auth(owner), json={"name": "An"}).json()["id"]
        mai = client.post("/api/members", headers=auth(owner), json={"name": "Mai", "is_regular": False}).json()["id"]
        today = date.today().isoformat()
        res = client.post(
            "/api/passes", headers=auth(owner),
            json={"member_id": mai, "to_member_id": host, "kind": "count", "uses": 2, "price": 180000, "starts_on": today, "paid": True},
        )
        assert res.status_code == 200, res.text
        pass_id = res.json()["created_id"]
        assert client.post("/api/passes", headers=auth(owner), json={"member_id": mai, "to_member_id": mai}).status_code == 400

        def evening(day):
            sid = client.post("/api/sessions", headers=auth(owner), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": [host, an, mai]}).json()["session"]["id"]
            client.post(
                f"/api/sessions/{sid}/expenses", headers=auth(owner),
                json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": an, "total_amount": 300000, "participant_ids": [host, an, mai]},
            )
            return client.get(f"/api/sessions/{sid}", headers=auth(owner)).json()

        first = evening(today)
        assert [u["turn"] for u in first["pass_uses"]] == [1] and first["pass_uses"][0]["amount"] == 100000
        nets = {m["member_id"]: m["net"] for m in first["summary"]["member_summaries"]}
        assert nets[mai] == 0 and nets[host] == -200000 and nets[an] == 200000
        assert not [s for s in first["settlements"] if s["from_member_id"] == mai]

        # Host skips the pass for this evening, then undoes it.
        skipped = client.post(f"/api/sessions/{first['session']['id']}/passes/{pass_id}/skip", headers=auth(owner)).json()
        assert skipped["pass_uses"] == [] and skipped["pass_skips"][0]["pass_id"] == pass_id
        back = client.delete(f"/api/sessions/{first['session']['id']}/passes/{pass_id}/skip", headers=auth(owner)).json()
        assert back["pass_uses"] and back["pass_skips"] == []

        evening(today)
        third = evening(today)
        assert third["pass_uses"] == []  # 2 turns used up
        view = client.get("/api/passes", headers=auth(owner)).json()["passes"][0]
        assert (view["used"], view["left"], view["active"], view["paid"]) == (2, 0, False, True)
        assert client.delete(f"/api/passes/{pass_id}", headers=auth(owner)).status_code == 409
        closed = client.patch(f"/api/passes/{pass_id}", headers=auth(owner), json={"closed": True}).json()["passes"][0]
        assert closed["closed_on"] == date.today().isoformat() or closed["closed_on"]

        # Members cannot read or sell passes; another group cannot touch them.
        other = client.post("/api/groups", json={"name": "CLB Khác Thẻ"}).json()["token"]
        assert client.patch(f"/api/passes/{pass_id}", headers=auth(other), json={"paid": False}).status_code == 404
        assert client.post("/api/passes", headers=auth(other), json={"member_id": mai, "to_member_id": host}).status_code == 400


if __name__ == "__main__":
    unittest.main()
