import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-matches-")

import pytest
from fastapi.testclient import TestClient

from api import routes_matches
from api.deps import reset_limiters
from database import db_cursor, init_db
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


def _new_group(client, name, members):
    body = client.post("/api/groups", json={"name": name})
    assert body.status_code == 201
    token = body.json()["token"]
    ids = {}
    for member in members:
        created = client.post("/api/members", headers=_auth(token), json={"name": member})
        assert created.status_code == 201
        ids[member] = created.json()["id"]
    return token, body.json()["group"], ids


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _save(client, token, side_a, side_b, set_scores):
    return client.post(
        "/api/matches",
        headers=_auth(token),
        json={"side_a": side_a, "side_b": side_b, "set_scores": set_scores},
    )


def test_impossible_games_never_change_matches_or_elo():
    with TestClient(app) as client:
        token, group, ids = _new_group(client, "CLB Luật tỷ số", ["An", "Bình"])

        def post(scores, points=0):
            return client.post("/api/matches", headers=_auth(token), json={
                "side_a": [ids["An"]], "side_b": [ids["Bình"]], "set_scores": scores, "points": points,
            })

        assert post([[21, 18]], 21).status_code == 201
        before = client.get("/api/matches", headers=_auth(token)).json()
        for points in (0, 21):
            bad = post([[30, 2]], points)
            assert bad.status_code == 400 and "30–2" in bad.json()["detail"]
            after = client.get("/api/matches", headers=_auth(token)).json()
            assert after["ratings"] == before["ratings"]
            assert after["total_matches"] == before["total_matches"]
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM matches WHERE group_id = ?", (group["id"],))
            assert cur.fetchone()["n"] == 1
        assert post([[21, 19]], 21).status_code == 201
        assert post([[21, 20]], 21).status_code == 400
        assert post([[31, 29]], 31).status_code == 201
        assert post([[40, 39]], 31).status_code == 201
        assert post([[31, 30]], 31).status_code == 400
        assert post([[40, 38]], 40).status_code == 201


def test_saved_matches_build_an_elo_table_per_group():
    with TestClient(app) as client:
        token_a, _, ids = _new_group(client, "CLB Elo A", ["An", "Bình", "Chi", "Dũng"])
        token_b, _, ids_b = _new_group(client, "CLB Elo B", ["Xuân"])

        assert client.get("/api/matches").status_code == 401
        empty = client.get("/api/matches", headers=_auth(token_a)).json()
        assert empty["ratings"] == [] and empty["matches"] == [] and empty["total_matches"] == 0
        assert empty["base_rating"] == 1000 and empty["k_factor"] == 24

        singles = _save(client, token_a, [ids["An"]], [ids["Bình"]], [[21, 18], [21, 19]])
        assert singles.status_code == 201
        body = singles.json()
        assert body["duplicate"] is False
        assert body["match"]["winner"] == "A"
        assert (body["match"]["sets_a"], body["match"]["sets_b"]) == (2, 0)
        assert body["match"]["set_scores"] == [[21, 18], [21, 19]]
        assert {p["name"]: (p["points"], p["rating"]) for p in body["players"]} == {
            "An": (12, 1012),
            "Bình": (-12, 988),
        }

        doubles = _save(
            client,
            token_a,
            [ids["Bình"], ids["Dũng"]],
            [ids["An"], ids["Chi"]],
            [[21, 15], [18, 21], [21, 19]],
        )
        assert doubles.status_code == 201
        assert doubles.json()["match"]["winner"] == "A"
        # (988 + 1000) / 2 = 994 beat (1012 + 1000) / 2 = 1006 -> 24 * (1 - 0.4827) = 12.4
        assert doubles.json()["match"]["points_a"] == 12

        table = client.get("/api/matches", headers=_auth(token_a)).json()
        assert table["total_matches"] == 2 and table["full_history"] is True and table["older_hidden"] == 0
        by_name = {row["name"]: row for row in table["ratings"]}
        assert by_name["Dũng"]["rating"] == 1012 and by_name["Dũng"]["matches"] == 1
        assert by_name["An"]["rating"] == 1000 and by_name["An"]["win_rate"] == 50
        assert by_name["An"]["form"] == ["W", "L"] and by_name["An"]["provisional"] is True
        assert sum(row["rating"] for row in table["ratings"]) == 4000
        assert [row["rank"] for row in table["ratings"]] == [1, 2, 3, 4]
        assert table["ratings"][0]["rating"] >= table["ratings"][-1]["rating"]
        # Newest first, with names and the points each side moved.
        assert table["matches"][0]["id"] == doubles.json()["match"]["id"]
        assert [p["name"] for p in table["matches"][0]["side_a"]] == ["Bình", "Dũng"]
        assert table["matches"][1]["points_b"] == -12
        assert len(client.get("/api/matches?limit=1", headers=_auth(token_a)).json()["matches"]) == 1

        # Other groups see nothing and cannot use or delete this group's players/matches.
        other = client.get("/api/matches", headers=_auth(token_b)).json()
        assert other["ratings"] == [] and other["total_matches"] == 0
        assert _save(client, token_b, [ids_b["Xuân"]], [ids["An"]], [[21, 5]]).status_code == 400
        assert _save(client, token_a, [ids["An"]], [ids_b["Xuân"]], [[21, 5]]).status_code == 400
        assert _save(client, token_a, [ids["An"]], [999999], [[21, 5]]).status_code == 400
        match_id = singles.json()["match"]["id"]
        assert client.delete(f"/api/matches/{match_id}", headers=_auth(token_b)).status_code == 404
        assert client.get("/api/matches", headers=_auth(token_a)).json()["total_matches"] == 2

        # A hidden member still counts for everyone else's rating but leaves the table.
        assert client.delete(f"/api/members/{ids['Chi']}", headers=_auth(token_a)).status_code == 200
        hidden = client.get("/api/matches", headers=_auth(token_a)).json()
        assert "Chi" not in {row["name"] for row in hidden["ratings"]}
        assert {row["name"]: row["rating"] for row in hidden["ratings"]}["Dũng"] == 1012


def test_match_payload_validation_and_double_tap():
    with TestClient(app) as client:
        token, _, ids = _new_group(client, "CLB Kiểm tra", ["An", "Bình", "Chi", "Dũng", "Em"])
        an, binh, chi, dung, em = (ids[n] for n in ("An", "Bình", "Chi", "Dũng", "Em"))
        bad = [
            ([an], [binh, chi], [[21, 10]]),  # 1 vs 2
            ([an, binh], [an, chi], [[21, 10]]),  # same person on both sides
            ([an, an], [binh, chi], [[21, 10]]),  # same person twice
            ([an], [binh], [[21, 21]]),  # tied game
            ([an], [binh], [[21, 10], [10, 21]]),  # 1-1 in games, no winner
            ([an], [binh], [[61, 10]]),  # impossible score
        ]
        for side_a, side_b, sets in bad:
            res = _save(client, token, side_a, side_b, sets)
            assert res.status_code == 400, (side_a, side_b, sets, res.text)
            assert res.json()["detail"]
        assert _save(client, token, [an, binh, chi], [dung, em, an], [[21, 10]]).status_code == 422
        assert _save(client, token, [an], [binh], []).status_code == 422
        assert _save(client, token, [an], [binh], [[21, 1]] * 6).status_code == 422
        assert client.get("/api/matches", headers=_auth(token)).json()["total_matches"] == 0

        first = _save(client, token, [an, binh], [chi, dung], [[21, 17], [21, 12]])
        again = _save(client, token, [binh, an], [dung, chi], [[21, 17], [21, 12]])
        assert first.status_code == 201
        assert again.status_code == 200 and again.json()["duplicate"] is True
        assert again.json()["match"]["id"] == first.json()["match"]["id"]
        different = _save(client, token, [an, binh], [chi, dung], [[21, 17], [21, 13]])
        assert different.status_code == 201
        assert client.get("/api/matches", headers=_auth(token)).json()["total_matches"] == 2

        with db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS n FROM monetization_events WHERE event_type = 'match_save' AND target_id = 'doubles'"
            )
            assert cur.fetchone()["n"] >= 2


def test_only_the_owner_deletes_and_ratings_are_rebuilt():
    with TestClient(app) as client:
        owner, group, ids = _new_group(client, "CLB Xóa trận", ["An", "Bình"])
        member = _member_token(client, owner, group["invite_code"], "Máy bạn Bình")
        an, binh = ids["An"], ids["Bình"]

        # Any device of the group may save a result.
        first = _save(client, member, [an], [binh], [[21, 9]])
        assert first.status_code == 201
        second = _save(client, owner, [binh], [an], [[21, 19], [21, 19]])
        assert second.status_code == 201
        before = {r["name"]: r["rating"] for r in client.get("/api/matches", headers=_auth(member)).json()["ratings"]}
        assert before == {"An": 1012 - 13, "Bình": 988 + 13}

        first_id = first.json()["match"]["id"]
        # A member's device cannot delete a match another device saved.
        assert client.delete(f"/api/matches/{second.json()['match']['id']}", headers=_auth(member)).status_code == 403
        assert client.delete(f"/api/matches/{first_id}").status_code == 401
        assert client.delete(f"/api/matches/{first_id}", headers=_auth(owner)).status_code == 200
        assert client.delete(f"/api/matches/{first_id}", headers=_auth(owner)).status_code == 404

        after = client.get("/api/matches", headers=_auth(member)).json()
        assert after["total_matches"] == 1
        # Replayed without the deleted match: Bình simply won one even match.
        assert {r["name"]: (r["rating"], r["matches"]) for r in after["ratings"]} == {
            "Bình": (1012, 1),
            "An": (988, 1),
        }
        assert after["matches"][0]["points_a"] == 12


def test_the_saving_device_can_undo_for_ten_minutes(monkeypatch):
    with TestClient(app) as client:
        owner, group, ids = _new_group(client, "CLB Hoàn tác", ["An", "Bình", "Chi"])
        saver = _member_token(client, owner, group["invite_code"], "Máy lưu nhầm")
        other = _member_token(client, owner, group["invite_code"], "Máy khác")
        an, binh, chi = ids["An"], ids["Bình"], ids["Chi"]

        kept = _save(client, saver, [an], [binh], [[21, 15]])
        assert kept.status_code == 201
        wrong = _save(client, saver, [an], [chi], [[21, 3]])
        assert wrong.status_code == 201
        wrong_id = wrong.json()["match"]["id"]
        window = routes_matches.UNDO_WINDOW_SECONDS
        assert window - 5 <= wrong.json()["undo_seconds"] <= window
        # Double tap returns the first save, still undoable from this device.
        again = _save(client, saver, [an], [chi], [[21, 3]])
        assert again.status_code == 200 and again.json()["duplicate"] is True
        assert again.json()["undo_seconds"] > 0

        # Only the device that saved it sees the undo; others do not.
        mine = {m["id"]: m["undo_seconds"] for m in client.get("/api/matches", headers=_auth(saver)).json()["matches"]}
        assert mine[wrong_id] > 0
        theirs = client.get("/api/matches", headers=_auth(other)).json()
        assert all(m["undo_seconds"] == 0 for m in theirs["matches"])
        assert theirs["undo_window_seconds"] == window
        assert client.delete(f"/api/matches/{wrong_id}", headers=_auth(other)).status_code == 403

        # Too late: past the window only the owner can delete.
        real_now = routes_matches._now_vn
        monkeypatch.setattr(routes_matches, "_now_vn", lambda: real_now() + timedelta(seconds=window + 60))
        late = client.delete(f"/api/matches/{wrong_id}", headers=_auth(saver))
        assert late.status_code == 403 and "10 phút" in late.json()["detail"]
        assert all(m["undo_seconds"] == 0 for m in client.get("/api/matches", headers=_auth(saver)).json()["matches"])
        monkeypatch.setattr(routes_matches, "_now_vn", real_now)

        undone = client.delete(f"/api/matches/{wrong_id}", headers=_auth(saver))
        assert undone.status_code == 200 and undone.json()["undone"] is True
        after = client.get("/api/matches", headers=_auth(owner)).json()
        assert after["total_matches"] == 1
        assert {r["name"]: r["rating"] for r in after["ratings"]} == {"An": 1012, "Bình": 988}
        with db_cursor() as cur:
            # Usage events are plain counts (20/12/2026): counted, never tied to the group.
            cur.execute("SELECT COUNT(*) AS n FROM monetization_events WHERE event_type = 'match_undo'")
            assert cur.fetchone()["n"] >= 1
            cur.execute(
                "SELECT COUNT(*) AS n FROM monetization_events WHERE event_type = 'match_undo' AND group_id = ?",
                (group["id"],),
            )
            assert cur.fetchone()["n"] == 0

        # The owner still deletes any match, at any time, without it counting as an undo.
        kept_id = kept.json()["match"]["id"]
        gone = client.delete(f"/api/matches/{kept_id}", headers=_auth(owner))
        assert gone.status_code == 200 and gone.json()["undone"] is False


def test_history_older_than_30_days_can_become_a_pro_perk(monkeypatch):
    with TestClient(app) as client:
        token, group, ids = _new_group(client, "CLB Lịch sử", ["An", "Bình"])
        an, binh = ids["An"], ids["Bình"]
        assert _save(client, token, [an], [binh], [[21, 10]]).status_code == 201
        old_day = (today_vn() - timedelta(days=45)).isoformat() + " 19:30:00"
        with db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO matches (group_id, played_at, a1_id, b1_id, sets_a, sets_b, set_scores, winner)
                VALUES (?, ?, ?, ?, 0, 1, '[[15,21]]', 'B')
                """,
                (group["id"], old_day, an, binh),
            )

        free_now = client.get("/api/matches", headers=_auth(token)).json()
        assert free_now["full_history"] is True
        assert len(free_now["matches"]) == 2 and free_now["older_hidden"] == 0
        assert free_now["matches"][-1]["played_at"] == old_day

        monkeypatch.setattr(routes_matches, "FULL_MATCH_HISTORY_FREE", False)
        limited = client.get("/api/matches", headers=_auth(token)).json()
        assert limited["full_history"] is False and limited["history_days"] == 30
        assert len(limited["matches"]) == 1 and limited["older_hidden"] == 1
        # The old match still counts: An lost it first (988), then won an even-ish match.
        assert limited["total_matches"] == 2
        assert {r["name"]: r["matches"] for r in limited["ratings"]} == {"An": 2, "Bình": 2}
        assert limited["ratings"] == free_now["ratings"]

        with db_cursor() as cur:
            cur.execute(
                "UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?",
                ((today_vn() + timedelta(days=10)).isoformat(), group["id"]),
            )
        pro = client.get("/api/matches", headers=_auth(token)).json()
        assert pro["full_history"] is True and len(pro["matches"]) == 2


def test_pairing_uses_group_ratings_and_stays_inside_the_group():
    with TestClient(app) as client:
        token, _, ids = _new_group(client, "CLB Chia Cặp", ["An", "Bình", "Chi", "Dũng", "Em", "Phong"])
        other_token, _, other_ids = _new_group(client, "CLB Khác", ["Lạ"])
        # An and Bình win a few times so they rate higher than the rest.
        for loser_points in (10, 12, 14):
            assert _save(
                client, token, [ids["An"], ids["Bình"]], [ids["Chi"], ids["Dũng"]], [[21, loser_points], [21, 12]]
            ).status_code == 201
        everyone = list(ids.values())
        res = client.post("/api/matches/pairing", headers=_auth(token), json={"player_ids": everyone, "courts": 1})
        assert res.status_code == 200
        plan = res.json()
        assert plan["courts_used"] == 1
        court = plan["courts"][0]
        sides = [{p["name"] for p in court["side_a"]}, {p["name"] for p in court["side_b"]}]
        # Two strong players never end up on the same side.
        assert not any({"An", "Bình"} <= side for side in sides)
        assert len(plan["bench"]) == 2
        assert court["win_a"] + court["win_b"] == 100
        unrated = [p for p in plan["bench"] + court["side_a"] + court["side_b"] if p["name"] in ("Em", "Phong")]
        assert all(p["rating"] == 1000 and p["provisional"] for p in unrated)

        # People who sat out last round play now.
        benched = [p["id"] for p in plan["bench"]]
        again = client.post(
            "/api/matches/pairing",
            headers=_auth(token),
            json={"player_ids": everyone, "courts": 1, "sat_out": {str(b): 1 for b in benched}},
        ).json()
        on_court = {p["id"] for side in ("side_a", "side_b") for p in again["courts"][0][side]}
        assert set(benched) <= on_court

        # Members of another group are refused; bad input is a 422.
        assert client.post(
            "/api/matches/pairing", headers=_auth(token), json={"player_ids": [ids["An"], other_ids["Lạ"]]}
        ).status_code == 400
        assert client.post("/api/matches/pairing", headers=_auth(token), json={"player_ids": everyone, "courts": 0}).status_code == 422
        assert client.post("/api/matches/pairing", headers=_auth(token), json={"player_ids": everyone, "mode": "triples"}).status_code == 422
        assert client.post("/api/matches/pairing", json={"player_ids": everyone}).status_code == 401
        assert other_token


def test_back_dated_match_typed_by_hand():
    with TestClient(app) as client:
        token, _, ids = _new_group(client, "CLB Nhập Tay", ["An", "Bình"])
        today = today_vn()

        def post(day, scores=([21, 15],)):
            return client.post(
                "/api/matches",
                headers=_auth(token),
                json={"side_a": [ids["An"]], "side_b": [ids["Bình"]], "set_scores": list(scores), "played_on": day},
            )

        assert post((today + timedelta(days=1)).isoformat()).status_code == 400
        assert post((today - timedelta(days=31)).isoformat()).status_code == 400
        assert post("2026-02-30").status_code in (400, 422)

        yesterday = (today - timedelta(days=1)).isoformat()
        first = post(yesterday)
        assert first.status_code == 201 and first.json()["duplicate"] is False
        # Typing the same match for the same day again is caught, not counted twice.
        again = post(yesterday)
        assert again.status_code == 200 and again.json()["duplicate"] is True
        # A match today (no day given) lands after yesterday's in the history.
        assert _save(client, token, [ids["Bình"]], [ids["An"]], [[21, 19]]).status_code == 201
        data = client.get("/api/matches", headers=_auth(token)).json()
        assert data["total_matches"] == 2
        days = sorted(m["played_at"][:10] for m in data["matches"])
        assert days == [yesterday, today.isoformat()]
        # Today's date given explicitly behaves like "now".
        assert post(today.isoformat(), ([21, 10],)).status_code == 201


def test_player_profile_is_group_only_and_named():
    with TestClient(app) as client:
        token, _, ids = _new_group(client, "CLB Hồ Sơ", ["An", "Bình", "Chi", "Dũng"])
        other_token, _, other_ids = _new_group(client, "CLB Khác", ["Xuân"])
        for _ in range(2):
            assert _save(client, token, [ids["An"], ids["Bình"]], [ids["Chi"], ids["Dũng"]], [[21, 15]]).status_code in (200, 201)
            # Different scores so the second save is not a double tap.
            _save(client, token, [ids["An"], ids["Bình"]], [ids["Chi"], ids["Dũng"]], [[21, 17]])
        res = client.get(f"/api/matches/players/{ids['An']}", headers=_auth(token))
        assert res.status_code == 200, res.text
        profile = res.json()
        assert profile["name"] == "An" and profile["matches"] == 2 and profile["wins"] == 2
        assert profile["best_partner"]["name"] == "Bình" and profile["best_partner"]["played"] == 2
        assert profile["favourite_opponent"]["name"] in ("Chi", "Dũng")
        assert profile["toughest_opponent"] is None
        assert [h["rating"] for h in profile["history"]][-1] == profile["rating"]
        assert len(profile["recent"]) == 2 and profile["recent"][0]["side_a"][0]["name"] == "An"

        fresh = client.get(f"/api/matches/players/{other_ids['Xuân']}", headers=_auth(other_token)).json()
        assert fresh["matches"] == 0 and fresh["rating"] == fresh["base_rating"] and fresh["history"] == []
        # Another group's member is not visible.
        assert client.get(f"/api/matches/players/{other_ids['Xuân']}", headers=_auth(token)).status_code == 404
        assert client.get(f"/api/matches/players/{ids['An']}").status_code == 401


def test_friendly_match_is_listed_but_never_moves_elo():
    """Giao hữu (12/2026): kept in the history with 0 points, left out of ratings, wins,
    the 30-day progress board and player profiles; still a match played that evening."""
    with TestClient(app) as client:
        token, group, ids = _new_group(client, "CLB Giao Hữu", ["An", "Bình"])
        friendly = client.post(
            "/api/matches",
            headers=_auth(token),
            json={"side_a": [ids["Bình"]], "side_b": [ids["An"]], "set_scores": [[21, 5]], "friendly": True},
        )
        assert friendly.status_code == 201, friendly.text
        body = friendly.json()
        assert body["match"]["friendly"] is True
        assert [p["points"] for p in body["players"]] == [0, 0]
        assert all(p["rating"] == 1000 for p in body["players"])

        listed = client.get("/api/matches", headers=_auth(token)).json()
        assert listed["ratings"] == [] and listed["progress"] == []
        assert listed["total_matches"] == 1
        assert listed["matches"][0]["friendly"] is True and listed["matches"][0]["points_a"] == 0

        assert _save(client, token, [ids["An"]], [ids["Bình"]], [[21, 19]]).status_code == 201
        listed = client.get("/api/matches", headers=_auth(token)).json()
        table = {r["name"]: r for r in listed["ratings"]}
        assert table["An"]["rating"] == 1012 and table["An"]["matches"] == 1 and table["An"]["wins"] == 1
        assert table["Bình"]["rating"] == 988 and table["Bình"]["matches"] == 1
        assert [m["friendly"] for m in listed["matches"]] == [False, True]

        profile = client.get(f"/api/matches/players/{ids['Bình']}", headers=_auth(token)).json()
        assert profile["matches"] == 1 and profile["wins"] == 0
        assert len(profile["history"]) == 1 and len(profile["recent"]) == 1

        # Still a match played that day: sharing shuttles by match count sees both.
        from api.ledger import session_match_counts

        with db_cursor() as cur:
            counts = session_match_counts(
                cur, group["id"], [{"id": 1, "shuttle_by_matches": 1, "played_at": str(today_vn()), "participant_ids": [ids["An"], ids["Bình"]]}]
            )
        assert counts[1][ids["An"]] == 2 and counts[1][ids["Bình"]] == 2
