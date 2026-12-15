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
        target = view["points"]
        score = {"score_a": target, "score_b": target - 6} if winner_first else {"score_a": target - 6, "score_b": target}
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
        edited = client.put(f"/api/tournaments/{view['id']}/matches/{first['no']}", headers=_auth(token), json={"score_a": 12, "score_b": 15})
        assert edited.status_code == 200, edited.text
        assert len(client.get("/api/matches", headers=_auth(token)).json()["matches"]) == 3

        view = client.put(
            f"/api/tournaments/{view['id']}/matches/{final[0]['no']}", headers=_auth(token), json={"score_a": 15, "score_b": 13}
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


@pytest.mark.parametrize("target", [11, 15, 21])
@pytest.mark.parametrize("save_elo", [False, True])
def test_tournament_scores_follow_target_and_invalid_edits_keep_old_result(target, save_elo):
    with TestClient(app) as client:
        token, ids = _group(client, ["An", "Bình", "Chi"])
        view = client.post("/api/tournaments", headers=_auth(token), json={
            "mode": "singles", "member_ids": list(ids.values()), "points": target, "save_elo": save_elo,
        }).json()
        url = f"/api/tournaments/{view['id']}/matches/1"
        good = client.put(url, headers=_auth(token), json={"score_a": target, "score_b": target - 2})
        assert good.status_code == 200, good.text
        before = client.get("/api/matches", headers=_auth(token)).json()
        bad = client.put(url, headers=_auth(token), json={"score_a": target, "score_b": target - 1})
        assert bad.status_code == 400 and f"Ván {target} điểm" in bad.json()["detail"]
        after = client.get("/api/matches", headers=_auth(token)).json()
        assert after["ratings"] == before["ratings"] and after["total_matches"] == before["total_matches"]
        assert client.get("/api/tournaments", headers=_auth(token)).json()["active"] == good.json()


def test_knockout_bracket_byes_third_place_and_locked_edits():
    with TestClient(app) as client:
        names = ["An", "Bình", "Chi", "Dũng", "Em", "Giang"]
        token, ids = _group(client, names)
        # Twelve singles players are too many for round-robin, fine for knockout.
        many_token, many = _group(client, [f"Người {i}" for i in range(12)])
        too_many = client.post("/api/tournaments", headers=_auth(many_token), json={"mode": "singles", "member_ids": list(many.values())})
        assert too_many.status_code == 400 and "Loại trực tiếp" in too_many.json()["detail"]
        big = client.post(
            "/api/tournaments",
            headers=_auth(many_token),
            json={"mode": "singles", "member_ids": list(many.values()), "format": "knockout", "save_elo": False},
        )
        assert big.status_code == 201, big.text
        assert big.json()["progress"]["total"] == 11 and big.json()["rounds"] == 4

        res = client.post(
            "/api/tournaments",
            headers=_auth(token),
            json={"mode": "singles", "member_ids": list(ids.values()), "format": "knockout", "third_place": True, "points": 11},
        )
        assert res.status_code == 201, res.text
        view = res.json()
        assert view["format"] == "knockout" and view["third_place"] is True and view["standings"] == []
        assert view["progress"] == {"done": 0, "total": 6}
        by_no = {m["no"]: m for m in view["matches"]}
        assert [m["round_name"] for m in view["matches"]] == ["Tứ kết", "Tứ kết", "Bán kết", "Bán kết", "Tranh hạng ba", "Chung kết"]
        semi = by_no[3]
        assert semi["a"] is not None and semi["b"] is None and semi["b_hint"] == "Thắng trận 1"
        assert by_no[5]["a_hint"] == "Thua trận 3"

        def put(no, a, b):
            return client.put(f"/api/tournaments/{view['id']}/matches/{no}", headers=_auth(token), json={"score_a": a, "score_b": b})

        assert put(3, 11, 5).status_code == 409  # its second team is not known yet
        view = put(1, 11, 7).json()
        view = put(2, 8, 11).json()
        by_no = {m["no"]: m for m in view["matches"]}
        assert by_no[3]["b"] == by_no[1]["a"] and by_no[4]["b"] == by_no[2]["b"]
        view = put(3, 11, 9).json()
        view = put(4, 6, 11).json()
        view = put(5, 11, 4).json()
        view = put(6, 11, 13).json()
        assert view["champion"] is not None and view["progress"]["done"] == 6
        final = {m["no"]: m for m in view["matches"]}[6]
        assert view["champion"]["team_id"] == final["b"]
        assert [p["label"] for p in view["placements"][:4]] == ["Vô địch", "Á quân", "Hạng ba", "Hạng tư"]
        assert view["placements"][4]["label"] == "Dừng ở Tứ kết"

        # A semi-final cannot change under a played final.
        blocked = put(3, 5, 11)
        assert blocked.status_code == 409 and "trận 5 và 6" in blocked.json()["detail"]
        assert client.delete(f"/api/tournaments/{view['id']}/matches/3", headers=_auth(token)).status_code == 409
        assert client.delete(f"/api/tournaments/{view['id']}/matches/6", headers=_auth(token)).status_code == 200
        assert client.delete(f"/api/tournaments/{view['id']}/matches/5", headers=_auth(token)).status_code == 200
        view = put(3, 5, 11).json()
        by_no = {m["no"]: m for m in view["matches"]}
        assert by_no[6]["a"] == by_no[3]["b"] and view["champion"] is None

        # Every scored match counted once in the Elo (edits replace, clears remove).
        matches = client.get("/api/matches", headers=_auth(token)).json()
        assert matches["total_matches"] == 4
