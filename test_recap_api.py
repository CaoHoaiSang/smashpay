"""Group recap (Nhìn lại tháng / năm): GET /api/group/recap."""

import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-recap-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app
from monetization import today_vn


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name="CLB Nhìn lại", names=("An", "Bình", "Chi", "Dũng")):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _session(client, token, people, payer, amount, day):
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": f"Cầu {day}", "played_at": day, "participant_ids": people}
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": payer, "total_amount": amount, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    return sid


def test_month_and_year_recap_of_one_group():
    today = today_vn()
    month = today.strftime("%Y-%m")
    first = today.replace(day=1).isoformat()
    last_month = (today.replace(day=1) - timedelta(days=1)).isoformat()
    with TestClient(app) as client:
        token, ids = _group(client)
        everyone = list(ids.values())
        _session(client, token, everyone, ids["An"], 400_000, first)
        _session(client, token, [ids["An"], ids["Bình"]], ids["Bình"], 200_000, today.isoformat())
        _session(client, token, everyone, ids["Chi"], 400_000, last_month)  # outside this month
        games_played = [
            ([ids["An"], ids["Bình"]], [ids["Chi"], ids["Dũng"]], [[22, 20]]),
            # Same people + same score within 2 minutes counts as a double save: vary the score.
            ([ids["An"]], [ids["Dũng"]], [[21, 10]]),
            ([ids["An"]], [ids["Dũng"]], [[21, 11]]),
            ([ids["An"]], [ids["Dũng"]], [[21, 12]]),
        ]
        for side_a, side_b, sets in games_played:
            res = client.post("/api/matches", headers=_auth(token), json={"side_a": side_a, "side_b": side_b, "set_scores": sets})
            assert res.status_code in (200, 201) and not res.json().get("duplicate"), res.text

        other_token, _other_ids = _group(client, name="CLB Khác", names=("Giang",))

        res = client.get(f"/api/group/recap?period={month}", headers=_auth(token))
        assert res.status_code == 200, res.text
        r = res.json()
        assert r["period"]["kind"] == "month" and r["period"]["key"] == month
        assert r["group_name"] == "CLB Nhìn lại" and r["has_data"]
        money = r["money"]
        assert (money["sessions"], money["total"]) == (2, 600_000)
        assert [p["name"] for p in money["most_present"]][:2] == ["An", "Bình"]
        an = next(p for p in money["members"] if p["name"] == "An")
        assert (an["sessions"], an["consumed"], an["paid"]) == (2, 200_000, 400_000)
        assert money["top_backer"]["name"] == "An"
        games = r["matches"]
        assert games["matches"] == 4 and games["doubles"] == 1 and games["singles"] == 3
        assert games["most_wins"]["name"] == "An"
        assert games["thriller"]["score"] == [22, 20] and games["thriller"]["a_name"] == "An & Bình"
        assert {"key": month, "label": f"Tháng {today.month}/{today.year}"} in r["available"]["months"]
        assert r["available"]["years"][0]["key"] == str(today.year)

        year = client.get(f"/api/group/recap?period={today.year}", headers=_auth(token)).json()
        assert year["period"]["kind"] == "year"
        expected_sessions = 3 if last_month[:4] == str(today.year) else 2
        assert year["money"]["sessions"] == expected_sessions
        assert year["money"]["busiest_month"] is not None

        # Another group sees only its own (empty) numbers.
        other = client.get(f"/api/group/recap?period={month}", headers=_auth(other_token)).json()
        assert other["has_data"] is False and other["money"]["sessions"] == 0 and other["matches"]["matches"] == 0

        default = client.get("/api/group/recap", headers=_auth(token)).json()
        assert default["period"]["key"] == month


def test_bad_period_and_no_group():
    with TestClient(app) as client:
        token, _ids = _group(client)
        assert client.get("/api/group/recap?period=2026-13", headers=_auth(token)).status_code == 400
        assert client.get(f"/api/group/recap?period={today_vn().year + 1}", headers=_auth(token)).status_code == 400
        assert client.get("/api/group/recap").status_code == 401


def test_evening_highlights_lead_with_the_fun_part():
    today = today_vn()
    yesterday = (today - timedelta(days=1)).isoformat()
    with TestClient(app) as client:
        token, ids = _group(client, name="CLB Tối Nay")
        first = _session(client, token, [ids["An"], ids["Bình"]], ids["An"], 200_000, yesterday)
        # The group's very first evening: nobody is singled out as new.
        assert client.get(f"/api/sessions/{first}/highlights", headers=_auth(token)).json()["newcomers"] == []

        tonight = _session(client, token, [ids["An"], ids["Bình"], ids["Chi"]], ids["An"], 400_000, today.isoformat())
        for category, payer, amount in (("shuttle", "Bình", 100_000), ("drink", "Chi", 30_000)):
            client.post(
                f"/api/sessions/{tonight}/expenses",
                headers=_auth(token),
                json={"category": category, "title": category, "split_type": "equal_split", "payer_id": ids[payer], "total_amount": amount, "participant_ids": [ids["An"], ids["Bình"], ids["Chi"]]},
            )
        for sets in ([[22, 20]], [[21, 12]]):
            res = client.post("/api/matches", headers=_auth(token), json={"side_a": [ids["An"]], "side_b": [ids["Chi"]], "set_scores": sets})
            assert res.status_code in (200, 201), res.text
        later = (today + timedelta(days=5)).isoformat()
        sheet = client.post("/api/signups", headers=_auth(token), json={"title": "Cầu tuần sau", "date": later, "time": "19:00"}).json()

        res = client.get(f"/api/sessions/{tonight}/highlights", headers=_auth(token))
        assert res.status_code == 200, res.text
        h = res.json()
        assert h["date"] == today.isoformat() and h["matches"] == 2
        assert (h["most_wins"]["name"], h["most_wins"]["wins"]) == ("An", 2)
        assert h["thriller"]["score"] == [22, 20] and h["thriller"]["a_name"] == "An" and h["thriller"]["b_name"] == "Chi"
        assert h["newcomers"] == ["Chi"]
        assert [(t["name"], t["items"]) for t in h["thanks"]] == [("An", ["sân"]), ("Bình", ["cầu"])]
        assert h["next_signup"]["token"] == sheet["token"]

        # Yesterday's evening had no matches; another group cannot read it.
        quiet = client.get(f"/api/sessions/{first}/highlights", headers=_auth(token)).json()
        assert quiet["matches"] == 0 and quiet["thriller"] is None and quiet["most_wins"] is None
        other_token, _ = _group(client, name="CLB Khác Tối Nay", names=("Giang",))
        assert client.get(f"/api/sessions/{tonight}/highlights", headers=_auth(other_token)).status_code == 404
