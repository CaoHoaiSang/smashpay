"""Mini tournament API: create, score (with Elo), final, finish, isolation."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-tournament-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, names):
    token = client.post("/api/groups", json={"name": "CLB Giải"}).json()["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    return token, ids


def _score_all_group(client, token, view, winner_first=True):
    for m in view["matches"]:
        if m["stage"] != "group":
            continue
        score = {"score_a": 21, "score_b": 15} if winner_first else {"score_a": 15, "score_b": 21}
        res = client.put(f"/api/tournaments/{view['id']}/matches/{m['no']}", headers=_auth(token), json=score)
        assert res.status_code == 200, res.text
        view = res.json()
    return view


def test_doubles_round_robin_with_final_and_elo():
    with TestClient(app) as client:
        token, ids = _group(client, ["An", "Bình", "Chi", "Dũng", "Em", "Giang"])
        res = client.post(
            "/api/tournaments",
            headers=_auth(token),
            json={"mode": "doubles", "member_ids": list(ids.values()), "points": 15, "with_final": True, "save_elo": True},
        )
        assert res.status_code == 201, res.text
        view = res.json()
        assert view["title"].startswith("Giải mini") and view["points"] == 15
        assert len(view["teams"]) == 3 and all(len(t["members"]) == 2 for t in view["teams"])
        assert " & " in view["teams"][0]["name"]
        assert view["progress"] == {"done": 0, "total": 3}

        # Only one open tournament at a time.
        again = client.post("/api/tournaments", headers=_auth(token), json={"mode": "singles", "member_ids": list(ids.values())[:3]})
        assert again.status_code == 409

        bad = client.put(f"/api/tournaments/{view['id']}/matches/1", headers=_auth(token), json={"score_a": 10, "score_b": 10})
        assert bad.status_code == 400

        view = _score_all_group(client, token, view)
        assert view["group_done"] is True
        final = [m for m in view["matches"] if m["stage"] == "final"]
        assert len(final) == 1 and view["progress"]["total"] == 4
        top = [r["team_id"] for r in view["standings"][:2]]
        assert {final[0]["a"], final[0]["b"]} == set(top)
        assert view["champion"] is None

        ranking = client.get("/api/matches", headers=_auth(token)).json()
        assert len(ranking["matches"]) == 3

        # Editing a result replaces its Elo match instead of adding another.
        first = view["matches"][0]
        client.put(f"/api/tournaments/{view['id']}/matches/{first['no']}", headers=_auth(token), json={"score_a": 18, "score_b": 21})
        assert len(client.get("/api/matches", headers=_auth(token)).json()["matches"]) == 3

        view = client.put(
            f"/api/tournaments/{view['id']}/matches/{final[0]['no']}", headers=_auth(token), json={"score_a": 21, "score_b": 19}
        ).json()
        final = next(m for m in view["matches"] if m["stage"] == "final")
        assert view["champion"]["team_id"] == final["a"]
        assert len(client.get("/api/matches", headers=_auth(token)).json()["matches"]) == 4

        # Clearing a result removes its Elo match too.
        view = client.delete(f"/api/tournaments/{view['id']}/matches/{final['no']}", headers=_auth(token)).json()
        assert view["champion"] is None
        assert len(client.get("/api/matches", headers=_auth(token)).json()["matches"]) == 3

        finished = client.post(f"/api/tournaments/{view['id']}/finish", headers=_auth(token)).json()
        assert finished["status"] == "finished"
        locked = client.put(f"/api/tournaments/{view['id']}/matches/1", headers=_auth(token), json={"score_a": 21, "score_b": 3})
        assert locked.status_code == 409
        listed = client.get("/api/tournaments", headers=_auth(token)).json()
        assert listed["active"] is None and listed["recent"][0]["id"] == view["id"]

        # A new tournament can start once the old one is finished.
        assert client.post("/api/tournaments", headers=_auth(token), json={"mode": "singles", "member_ids": list(ids.values())[:4]}).status_code == 201


def test_manual_teams_singles_without_elo_and_isolation():
    with TestClient(app) as client:
        token, ids = _group(client, ["An", "Bình", "Chi", "Dũng"])
        other, other_ids = _group(client, ["Khác 1", "Khác 2", "Khác 3"])
        people = list(ids.values())
        bad_teams = client.post(
            "/api/tournaments", headers=_auth(token), json={"mode": "doubles", "member_ids": people, "teams": [[people[0], people[1]], [people[2]]]}
        )
        assert bad_teams.status_code == 400
        odd = client.post("/api/tournaments", headers=_auth(token), json={"mode": "doubles", "member_ids": people[:3]})
        assert odd.status_code == 400
        foreign = client.post("/api/tournaments", headers=_auth(token), json={"mode": "singles", "member_ids": people[:2] + [other_ids["Khác 1"]]})
        assert foreign.status_code == 400

        view = client.post(
            "/api/tournaments",
            headers=_auth(token),
            json={"title": "Đơn nam", "mode": "singles", "member_ids": people, "with_final": False, "save_elo": False},
        ).json()
        assert view["title"] == "Đơn nam" and len(view["teams"]) == 4 and len(view["matches"]) == 6
        view = _score_all_group(client, token, view)
        assert view["champion"] is not None and not any(m["stage"] == "final" for m in view["matches"])
        assert client.get("/api/matches", headers=_auth(token)).json()["matches"] == []

        assert client.get("/api/tournaments", headers=_auth(other)).json() == {"active": None, "recent": []}
        assert client.put(f"/api/tournaments/{view['id']}/matches/1", headers=_auth(other), json={"score_a": 21, "score_b": 1}).status_code == 404
        assert client.delete(f"/api/tournaments/{view['id']}", headers=_auth(other)).status_code == 404
        assert client.delete(f"/api/tournaments/{view['id']}", headers=_auth(token)).json() == {"ok": True}
        assert client.get("/api/tournaments", headers=_auth(token)).json()["active"] is None
