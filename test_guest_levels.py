"""Đợt 8.8 Trình khách theo số đông."""

import json
import os
import tempfile
import unittest
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-levels-")

from guest_levels import crowd_level, implied_level


class LevelMathTests(unittest.TestCase):
    def test_a_vote_names_a_level(self):
        self.assertEqual(implied_level("TB", "right"), "TB")
        self.assertEqual(implied_level("TB", "higher"), "TB+")
        self.assertEqual(implied_level("TB", "lower"), "TBY")
        self.assertEqual(implied_level("K", "higher"), "K")  # top of the scale stays there
        self.assertEqual(implied_level("Y", "lower"), "Y")
        self.assertEqual(implied_level("", "TBK"), "TBK")  # nothing shown: a level is picked
        self.assertEqual(implied_level("TB", "TBK"), "")  # but not when a level is shown
        self.assertEqual(implied_level("", "higher"), "")

    def test_the_crowd_needs_three_votes_and_the_most_common_wins(self):
        self.assertIsNone(crowd_level(["TB+", "TB+"]))
        self.assertEqual(crowd_level(["TB+", "TB", "TB+"])["level"], "TB+")
        tie = crowd_level(["Y", "TB", "TB+", "TB+", "TB"])
        self.assertEqual(tie["level"], "TB")  # tie TB / TB+: the middle vote decides
        self.assertEqual(tie["votes"], 5)


class EloLevelTests(unittest.TestCase):
    """Đợt 8.10: the level next to Elo — 1000 = the group's usual level, 100 points a step."""

    def test_steps_and_bounds(self):
        from guest_levels import level_bands, level_from_elo, sheet_anchor

        self.assertEqual(level_from_elo(1000, "TB"), "TB")
        self.assertEqual(level_from_elo(1049, "TB"), "TB")
        self.assertEqual(level_from_elo(1050, "TB"), "TB+")
        self.assertEqual(level_from_elo(950, "TB"), "TB")
        self.assertEqual(level_from_elo(949, "TB"), "TBY")
        self.assertEqual(level_from_elo(849, "TB"), "Y")
        self.assertEqual(level_from_elo(600, "TB"), "Y")  # clamped
        self.assertEqual(level_from_elo(1400, "TB"), "K")
        self.assertEqual(level_from_elo(1000, "TBK"), "TBK")
        self.assertEqual(level_from_elo(1000, "??"), "TB")
        bands = level_bands("TB")
        self.assertEqual(bands[0], {"level": "Y", "from": None, "to": 849})
        self.assertEqual(bands[2], {"level": "TB", "from": 950, "to": 1049})
        self.assertEqual(bands[-1], {"level": "K", "from": 1250, "to": None})
        self.assertEqual(sheet_anchor("TBY", "TB+"), "TB")
        self.assertEqual(sheet_anchor("", "TBK"), "TBK")
        self.assertEqual(sheet_anchor("", ""), "")


if __name__ == "__main__":
    unittest.main()


import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.deps import reset_limiters  # noqa: E402
from database import db_cursor, init_db  # noqa: E402
from main import app  # noqa: E402
from monetization import today_vn  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def test_people_who_played_rate_a_guest_once_each_and_nobody_sees_who():
    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Trình Khách"}).json()["token"]
        invite = client.get("/api/group", headers=_auth(host)).json()["invite_code"]
        phones = {n: _member_token(client, host, invite, f"Máy {n}") for n in ("An", "Bình", "Chi")}
        ids = {n: client.post("/api/members", headers=_auth(host), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi", "Dũng")}
        khoa = client.post("/api/members", headers=_auth(host), json={"name": "Khoa", "is_regular": False}).json()["id"]
        assert client.put(f"/api/guests/{khoa}", headers=_auth(host), json={"contact": "", "level": "TB"}).status_code == 200
        today = today_vn().isoformat()
        sid = client.post(
            "/api/sessions", headers=_auth(host), json={"title": "Tối nay", "played_at": today, "participant_ids": [ids["An"], ids["Bình"], ids["Chi"], khoa]}
        ).json()["session"]["id"]

        view = client.get(f"/api/sessions/{sid}/guest-levels", headers=_auth(phones["An"])).json()
        assert view["open"] is True
        assert [(g["name"], g["level"], g["level_from"]) for g in view["guests"]] == [("Khoa", "TB", "host")]

        url = f"/api/sessions/{sid}/guest-levels/{khoa}"
        assert client.post(url, headers=_auth(phones["An"]), json={"voter_member_id": ids["An"], "vote": "higher"}).status_code == 200
        # One phone speaks for one person, one person rates once (changing the answer is fine).
        assert client.post(url, headers=_auth(phones["An"]), json={"voter_member_id": ids["Bình"], "vote": "higher"}).status_code == 409
        assert client.post(url, headers=_auth(phones["Bình"]), json={"voter_member_id": ids["An"], "vote": "lower"}).status_code == 409
        changed = client.post(url, headers=_auth(phones["An"]), json={"voter_member_id": ids["An"], "vote": "right"}).json()
        assert changed["guests"][0]["votes_here"] == 1 and changed["guests"][0]["mine"] == "right"
        assert client.post(url, headers=_auth(phones["An"]), json={"voter_member_id": ids["An"], "vote": "higher"}).status_code == 200
        # Only people in the evening; never yourself; a real answer.
        assert client.post(url, headers=_auth(phones["Chi"]), json={"voter_member_id": ids["Dũng"], "vote": "higher"}).status_code == 403
        assert client.post(url, headers=_auth(phones["Chi"]), json={"voter_member_id": khoa, "vote": "higher"}).status_code == 400
        assert client.post(url, headers=_auth(phones["Chi"]), json={"voter_member_id": ids["Chi"], "vote": "giỏi"}).status_code == 400
        assert client.post(f"/api/sessions/{sid}/guest-levels/{ids['Bình']}", headers=_auth(phones["Chi"]), json={"voter_member_id": ids["Chi"], "vote": "higher"}).status_code == 404

        # Two votes: still the host's level. Three: the crowd's.
        client.post(url, headers=_auth(phones["Bình"]), json={"voter_member_id": ids["Bình"], "vote": "higher"})
        assert client.get(f"/api/sessions/{sid}/guest-levels", headers=_auth(host)).json()["guests"][0]["level"] == "TB"
        last = client.post(url, headers=_auth(phones["Chi"]), json={"voter_member_id": ids["Chi"], "vote": "right"}).json()
        g = last["guests"][0]
        assert (g["level"], g["level_from"], g["crowd_votes"], g["votes_here"]) == ("TB+", "crowd", 3, 3)
        # Nobody sees who rated whom: a phone gets counts and its own answer only.
        host_view = client.get(f"/api/sessions/{sid}/guest-levels", headers=_auth(host)).json()
        assert host_view["guests"][0]["mine"] == "" and host_view["guests"][0]["mine_as"] is None
        assert "voter" not in json.dumps(host_view) and "device" not in json.dumps(host_view)

        book = client.get("/api/guests", headers=_auth(host)).json()["guests"]
        row = next(r for r in book if r["name"] == "Khoa")
        assert (row["level"], row["level_from"], row["own_level"], row["crowd_votes"]) == ("TB+", "crowd", "TB", 3)

        # A sheet shows the crowd's level over the ticked one, and flags off-level from it.
        sheet = client.post(
            "/api/signups",
            headers=_auth(host),
            json={"title": "Tuần sau", "date": (today_vn() + timedelta(days=7)).isoformat(), "time": "19:00", "slots": 8, "level_min": "TBY", "level_max": "TB"},
        ).json()
        client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "khoa", "device_key": "dev-khoa-12345", "level": "TB"})
        listed = next(s for s in client.get("/api/signups", headers=_auth(host)).json() if s["id"] == sheet["id"])
        entry = next(e for e in listed["going"] if e["name"] == "khoa")
        assert (entry["level"], entry["self_level"], entry["level_from"], entry["off_level"]) == ("TB+", "TB", "crowd", True)

        # Another group cannot see or rate it.
        other = client.post("/api/groups", json={"name": "CLB Khác"}).json()["token"]
        assert client.get(f"/api/sessions/{sid}/guest-levels", headers=_auth(other)).status_code == 404


def test_rating_opens_on_the_day_and_closes_after_two_weeks():
    with TestClient(app) as client:
        host = client.post("/api/groups", json={"name": "CLB Hạn Đánh Giá"}).json()["token"]
        an = client.post("/api/members", headers=_auth(host), json={"name": "An"}).json()["id"]
        guest = client.post("/api/members", headers=_auth(host), json={"name": "Vy", "is_regular": False}).json()["id"]
        made = {}
        for label, days in (("cũ", -20), ("mai", 1), ("tuần trước", -6)):
            day = (today_vn() + timedelta(days=days)).isoformat()
            made[label] = client.post("/api/sessions", headers=_auth(host), json={"title": label, "played_at": day, "participant_ids": [an, guest]}).json()["session"]["id"]
        body = {"voter_member_id": an, "vote": "TB"}  # no level known yet: pick one directly
        assert client.post(f"/api/sessions/{made['cũ']}/guest-levels/{guest}", headers=_auth(host), json=body).status_code == 403
        assert client.post(f"/api/sessions/{made['mai']}/guest-levels/{guest}", headers=_auth(host), json=body).status_code == 403
        ok = client.post(f"/api/sessions/{made['tuần trước']}/guest-levels/{guest}", headers=_auth(host), json=body)
        assert ok.status_code == 200 and ok.json()["guests"][0]["mine"] == "TB"
        assert client.post(f"/api/sessions/{made['tuần trước']}/guest-levels/{guest}", headers=_auth(host), json={"voter_member_id": an, "vote": "higher"}).status_code == 400
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM level_votes WHERE session_id = ?", (made["tuần trước"],))
            assert cur.fetchone()[0] == 1


def test_level_next_to_elo_follows_the_group_anchor():
    with TestClient(app) as client:
        owner = client.post("/api/groups", json={"name": "CLB Trình Elo"}).json()
        token = owner["token"]
        ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bảo", "Cúc")}
        for n in range(5, 11):  # An beats Bảo six times; Cúc plays once
            res = client.post("/api/matches", headers=_auth(token), json={"side_a": [ids["An"]], "side_b": [ids["Bảo"]], "set_scores": [[21, n], [21, n]]})
            assert res.status_code == 201, res.text
        client.post("/api/matches", headers=_auth(token), json={"side_a": [ids["Cúc"]], "side_b": [ids["Bảo"]], "set_scores": [[21, 3], [21, 4]]})

        table = client.get("/api/matches", headers=_auth(token)).json()
        assert table["level_anchor"]["level"] == "TB" and table["level_anchor"]["from"] == "default"
        rows = {r["name"]: r for r in table["ratings"]}
        assert rows["An"]["rating"] > 1050 and rows["An"]["level"] == "TB+"
        assert rows["Bảo"]["level"] in ("TBY", "Y")
        assert rows["Cúc"]["level"] == ""  # one match: no label yet

        # The latest sheet's level range sets the anchor until the host picks one.
        client.post("/api/signups", headers=_auth(token), json={"title": "Kèo", "date": "2027-01-10", "level_min": "TB+", "level_max": "TBK"})
        table = client.get("/api/matches", headers=_auth(token)).json()
        assert table["level_anchor"]["from"] == "sheet" and table["level_anchor"]["level"] == "TB+"
        assert {r["name"]: r["level"] for r in table["ratings"]}["An"] == "TBK"

        assert client.put("/api/group/level-anchor", headers=_auth(token), json={"level": "Z"}).status_code == 400
        picked = client.put("/api/group/level-anchor", headers=_auth(token), json={"level": "TBY"}).json()
        assert picked["from"] == "host" and picked["level"] == "TBY"
        assert {r["name"]: r["level"] for r in client.get("/api/matches", headers=_auth(token)).json()["ratings"]}["An"] == "TB"
        auto = client.put("/api/group/level-anchor", headers=_auth(token), json={"level": ""}).json()
        assert auto["from"] == "sheet"

        member = _member_token(client, token, owner["group"]["invite_code"], "Máy Cúc")
        assert client.put("/api/group/level-anchor", headers=_auth(member), json={"level": "K"}).status_code == 403
