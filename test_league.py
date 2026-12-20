"""Đợt 9: thi đua giữa các nhóm — điểm từ buổi chơi, người đi đều, trả đúng hạn; bảng chung
chỉ có nhóm đã tham gia; thưởng tích cầu cho top 3 tháng trước, đúng 1 lần."""

import os
import tempfile
import unittest
from datetime import date, datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-league-")

import pytest
from fastapi.testclient import TestClient

import league
from api import routes_league
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn


def _evening(i, day, players, spent=200000):
    return {"id": i, "day": day, "players": players, "spent": spent}


class LeagueMathTests(unittest.TestCase):
    def test_one_evening_a_day_three_a_week_twelve_a_month(self):
        first = date(2027, 3, 1)
        every_day = [_evening(i, first + timedelta(days=i), [1, 2, 3, 4]) for i in range(31)]
        counted = league.counted_sessions(every_day)
        self.assertEqual(len(counted), 12)
        weeks = {}
        for s in counted:
            week = s["day"].isocalendar()[:2]
            weeks[week] = weeks.get(week, 0) + 1
        self.assertLessEqual(max(weeks.values()), 3)
        same_day = [_evening(1, first, [1, 2, 3, 4]), _evening(2, first, [1, 2, 3, 4])]
        self.assertEqual(len(league.counted_sessions(same_day)), 1)
        thin = [_evening(1, first, [1, 2, 3]), _evening(2, first + timedelta(days=2), [1, 2, 3, 4], spent=0)]
        self.assertEqual(league.counted_sessions(thin), [])  # 3 people, or no money spent: not a real evening

    def test_keen_members_count_from_the_day_they_joined(self):
        days = [date(2027, 3, 2), date(2027, 3, 9), date(2027, 3, 16), date(2027, 3, 23)]
        sessions = [
            _evening(1, days[0], [1, 2, 5, 6]),
            _evening(2, days[1], [1, 5, 6, 7]),
            _evening(3, days[2], [5, 6, 7, 4]),
            _evening(4, days[3], [5, 6, 7, 8]),
        ]
        regulars = [
            {"id": 1, "joined": date(2027, 1, 1)},  # 2 of 4: keen (at least half)
            {"id": 2, "joined": date(2027, 1, 1)},  # 1 of 4: not keen
            {"id": 3, "joined": date(2027, 3, 30)},  # joined after the last evening: not counted
            {"id": 4, "joined": date(2027, 3, 15)},  # 1 of the 2 held since joining: keen
        ]
        out = league.group_month(sessions, regulars, [], date(2027, 4, 10))
        self.assertEqual((out["regulars"], out["keen"]), (3, 2))
        self.assertEqual(out["parts"]["regular"], 20.0)

    def test_transfers_are_on_time_within_three_days_and_not_due_before(self):
        d = date(2027, 3, 10)
        sessions = [_evening(1, d, [1, 2, 3, 4])]
        transfers = [
            {"session_id": 1, "paid_day": d + timedelta(days=2)},  # on time
            {"session_id": 1, "paid_day": d + timedelta(days=3)},  # late
            {"session_id": 1, "paid_day": None},
        ]
        early = league.group_month(sessions, [], transfers, today=d + timedelta(days=1))
        self.assertEqual((early["due"], early["on_time"]), (2, 1))  # the unpaid one is not due yet
        later = league.group_month(sessions, [], transfers, today=d + timedelta(days=3))
        self.assertEqual((later["due"], later["on_time"]), (3, 1))

    def test_a_group_without_enough_data_is_not_ranked(self):
        d = date(2027, 3, 10)
        regulars = [{"id": i, "joined": date(2027, 1, 1)} for i in range(1, 4)]
        out = league.group_month([_evening(1, d, [1, 2, 3, 9])], regulars, [{"session_id": 1, "paid_day": d}], date(2027, 4, 1))
        self.assertFalse(out["ranked"])
        self.assertEqual(out["missing"], ["sessions", "regulars", "transfers"])
        self.assertEqual(league.rank([{**out, "group_id": 1}]), [])

    def test_score_is_100_for_a_keen_group_that_pays_on_time(self):
        first = date(2027, 3, 1)
        sessions = [_evening(i, first + timedelta(days=3 * i), [1, 2, 3, 4]) for i in range(10)]
        regulars = [{"id": i, "joined": date(2027, 1, 1)} for i in range(1, 5)]
        transfers = [{"session_id": s["id"], "paid_day": s["day"]} for s in sessions]
        out = league.group_month(sessions, regulars, transfers, date(2027, 4, 5))
        self.assertTrue(out["ranked"])
        self.assertEqual(out["sessions"], 10)
        self.assertEqual(out["score"], round(40 * 10 / 12 + 30 + 30, 1))

    def test_ties_share_a_place_and_a_hidden_group_sees_where_it_would_stand(self):
        def entry(gid, score, sessions=8, on_time=9, due=10):
            return {"group_id": gid, "score": score, "sessions": sessions, "on_time": on_time, "due": due, "ranked": True}

        board = league.rank([entry(1, 80), entry(2, 90), entry(3, 90), entry(4, 70)])
        self.assertEqual([(e["group_id"], e["rank"]) for e in board], [(2, 1), (3, 1), (1, 3), (4, 4)])
        self.assertEqual(league.place_among(board, entry(9, 85)), 3)
        self.assertIsNone(league.place_among(board, {**entry(9, 85), "ranked": False}))

    def test_awards_need_five_groups_on_the_board(self):
        def entry(gid, score):
            return {"group_id": gid, "score": score, "sessions": 8, "on_time": 9, "due": 10, "ranked": True}

        four = league.rank([entry(i, 90 - i) for i in range(4)])
        self.assertEqual(league.awards(four), [])
        five = league.rank([entry(i, 90 - i) for i in range(5)])
        self.assertEqual([(a["rank"], a["points"]) for a in league.awards(five)], [(1, 6), (2, 4), (3, 2)])
        tied = league.rank([entry(1, 90), entry(2, 90), entry(3, 80), entry(4, 70), entry(5, 60)])
        self.assertEqual([(a["group_id"], a["points"]) for a in league.awards(tied)], [(1, 6), (2, 6), (3, 2)])

    def test_a_cluster_counts_once_and_only_its_best_group_wins(self):
        board = [{"group_id": g, "rank": r} for g, r in ((1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6))]
        self.assertEqual(len(league.awards(board)), 3)
        same = {1: 1, 2: 1, 3: 3, 4: 4, 5: 5, 6: 6}
        self.assertEqual([(a["group_id"], a["rank"]) for a in league.awards(board, same)], [(1, 1), (3, 3)])
        self.assertEqual(league.awards(board, {1: 1, 2: 1, 3: 1, 4: 4, 5: 5, 6: 6}), [])  # 4 clusters: below 5

    def test_months(self):
        today = date(2027, 3, 14)
        self.assertEqual(league.parse_month("", today), "2027-03")
        self.assertEqual(league.parse_month("2027-02", today), "2027-02")
        with self.assertRaises(ValueError):
            league.parse_month("2027-04", today)
        with self.assertRaises(ValueError):
            league.parse_month("tháng 3", today)
        self.assertEqual(league.closes_on("2027-02"), date(2027, 3, 4))
        self.assertEqual(league.previous_month("2027-01"), "2026-12")


# ---------------------------------------------------------------- API


@pytest.fixture()
def fresh(monkeypatch):
    init_db()
    reset_limiters()
    routes_league.clear_cache()
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET league_on = 0, league_on_at = NULL")
        cur.execute("DELETE FROM league_awards")
        cur.execute("DELETE FROM app_settings WHERE key = 'league_closed'")
    yield monkeypatch
    routes_league.clear_cache()
    reset_limiters()


ADMIN_KEY = "league-test-admin-key"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _last_month():
    return league.previous_month(today_vn().strftime("%Y-%m"))


def _seed(client, name, evenings, month, people=6, late=False):
    """A group with `people` regular members who all came to `evenings` evenings of `month`,
    each checking in with the QR on their own phone and confirming their transfers."""
    made = client.post("/api/groups", json={"name": name}).json()
    gid = made["group"]["id"]
    first, _ = league.month_bounds(month)
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET created_at = '2020-01-01 08:00:00' WHERE id = ?", (gid,))
        ids = []
        for i in range(people):
            cur.execute(
                "INSERT INTO members (name, group_id, is_regular, is_active, created_at) VALUES (?, ?, 1, 1, '2020-01-01 08:00:00')",
                (f"Người chơi {name} {i}", gid),
            )
            ids.append(cur.lastrowid)
        for n in range(evenings):
            day = first + timedelta(days=3 * n)
            cur.execute("INSERT INTO sessions (title, played_at, group_id) VALUES (?, ?, ?)", (f"Buổi {n}", day.isoformat(), gid))
            sid = cur.lastrowid
            for mid in ids:
                cur.execute("INSERT INTO session_participants (session_id, member_id) VALUES (?, ?)", (sid, mid))
                cur.execute(
                    "INSERT INTO session_checkins (session_id, member_id, device_hash, checked_at, new_name, flag) VALUES (?, ?, ?, ?, 0, '')",
                    (sid, mid, f"lg-{gid}-{mid}", f"{day.isoformat()} 20:00:00"),
                )
            cur.execute(
                "INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount) VALUES (?, 'court', 'Tiền sân', 'equal_split', ?, 250000)",
                (sid, ids[0]),
            )
            paid = datetime.combine(day + timedelta(days=4 if late else 1), datetime.min.time()).replace(hour=20)
            for mid in ids[1:]:
                cur.execute(
                    "INSERT INTO settlements (session_id, from_member_id, to_member_id, amount, is_paid, paid_at) VALUES (?, ?, ?, 50000, 1, ?)",
                    (sid, mid, ids[0], paid.strftime("%Y-%m-%d %H:%M:%S")),
                )
                cur.execute(
                    "INSERT INTO settlement_claims (group_id, session_id, from_member_id, to_member_id, amount, status, created_at, by_receiver) VALUES (?, ?, ?, ?, 50000, 'done', ?, 1)",
                    (gid, sid, mid, ids[0], paid.strftime("%Y-%m-%d %H:%M:%S")),
                )
    return made["token"], gid, made["group"]["invite_code"]


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def test_switch_off_hides_the_league(fresh):
    fresh.setattr(routes_league, "feature_on", lambda name: False)
    with TestClient(app) as client:
        token = client.post("/api/groups", json={"name": "CLB Tắt"}).json()["token"]
        assert client.get("/api/league").status_code == 403
        assert client.get("/api/league/mine", headers=_auth(token)).status_code == 403
        assert client.put("/api/league/join", headers=_auth(token), json={"on": True}).status_code == 403


def test_only_groups_that_joined_are_on_the_board_with_totals_and_no_names(fresh):
    fresh.setattr(routes_league, "feature_on", lambda name: name == "open_discovery")
    month = _last_month()
    with TestClient(app) as client:
        a_token, a_id, a_code = _seed(client, "Đội Chăm", 9, month)
        b_token, _, _ = _seed(client, "Đội Vừa", 5, month, late=True)
        c_token, _, _ = _seed(client, "Đội Kín", 10, month)
        d_token, _, _ = _seed(client, "Đội Mới", 1, month)
        assert client.post("/api/monetization/events", json={"event_type": "league_open", "target_id": "group"}).status_code == 200

        member = _member_token(client, a_token, a_code, "Máy Thu")
        assert client.put("/api/league/join", headers=_auth(member), json={"on": True}).status_code == 403
        for tok in (a_token, b_token, d_token):
            assert client.put("/api/league/join", headers=_auth(tok), json={"on": True}).status_code == 200

        res = client.get("/api/league", params={"month": month})
        assert res.status_code == 200
        body = res.json()
        assert [(r["rank"], r["name"]) for r in body["rows"]] == [(1, "Đội Chăm"), (2, "Đội Vừa")]  # Đội Mới lacks data; Đội Kín did not join
        top = body["rows"][0]
        assert top["sessions"] == 9 and top["keen_pct"] == 100 and top["on_time_pct"] == 100
        assert body["rows"][1]["on_time_pct"] == 0  # paid 4 days after each evening
        text = res.text
        assert "Người chơi" not in text and "Đội Kín" not in text and "group_id" not in text and a_code not in text

        # The group that stayed off sees its own month and where it would stand, only for itself.
        hidden = client.get("/api/league/mine", headers=_auth(c_token), params={"month": month}).json()
        assert hidden["joined"] is False and hidden["rank"] is None and hidden["would_rank"] == 1
        assert hidden["stats"]["ranked"] is True and hidden["stats"]["sessions"] == 10
        thin = client.get("/api/league/mine", headers=_auth(d_token), params={"month": month}).json()
        assert thin["stats"]["ranked"] is False and thin["stats"]["missing"] == ["sessions"]
        mine = client.get("/api/league/mine", headers=_auth(a_token), params={"month": month}).json()
        assert mine["joined"] is True and mine["rank"] == 1 and mine["key"] == top["key"]

        # Leaving takes the group off the board at once; a future month is refused.
        assert client.put("/api/league/join", headers=_auth(a_token), json={"on": False}).status_code == 200
        assert [r["name"] for r in client.get("/api/league", params={"month": month}).json()["rows"]] == ["Đội Vừa"]
        future = (today_vn().replace(day=1) + timedelta(days=40)).strftime("%Y-%m")
        assert client.get("/api/league", params={"month": future}).status_code == 400


def test_last_months_top_three_get_shuttles_once(fresh):
    fresh.setattr(routes_league, "feature_on", lambda name: name == "open_discovery")
    fresh.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    fresh.setenv("SMASHPAY_POINTS_FROM", "2020-01-01")
    month = _last_month()
    first, last = league.month_bounds(month)
    closing = league.closes_on(month)
    with TestClient(app) as client:
        groups = [_seed(client, f"Nhóm Đua {i}", 10 - i, month) for i in range(5)]
        late_token, late_id, _ = _seed(client, "Nhóm Vào Muộn", 10, month)
        with db_cursor() as cur:
            for _, gid, _ in groups:
                cur.execute("UPDATE groups SET league_on = 1, league_on_at = ? WHERE id = ?", (f"{first.isoformat()} 09:00:00", gid))
            # Joined after the month ended: on the board now, but not in that month's prizes.
            cur.execute("UPDATE groups SET league_on = 1, league_on_at = ? WHERE id = ?", (f"{closing.isoformat()} 09:00:00", late_id))

            routes_league.close_months(cur, today=closing - timedelta(days=1))  # last transfers not due yet
            cur.execute("SELECT COUNT(*) AS n FROM league_awards WHERE month = ?", (month,))
            assert cur.fetchone()["n"] == 0
            routes_league.close_months(cur, today=closing)
            routes_league.close_months(cur, today=closing + timedelta(days=5))  # never twice
            cur.execute("SELECT group_id, rank, points FROM league_awards WHERE month = ? ORDER BY rank", (month,))
            won = [(r["group_id"], r["rank"], r["points"]) for r in cur.fetchall()]
        ids = [gid for _, gid, _ in groups]
        assert won == [(ids[0], 1, 6), (ids[1], 2, 4), (ids[2], 3, 2)]

        # Nothing reaches Tích cầu before the site owner approves the month.
        assert client.get("/api/shuttle-points", headers=_auth(groups[0][0])).json()["league"] == 0
        admin = {"X-Admin-Key": ADMIN_KEY}
        pending = client.get("/api/admin/league-awards", headers=admin).json()["months"]
        assert pending[0]["month"] == month and pending[0]["pending"] is True and len(pending[0]["awards"]) == 3
        assert client.post(f"/api/admin/league-awards/{month}/approve", headers=admin).status_code == 200
        assert client.post(f"/api/admin/league-awards/{month}/approve", headers=admin).status_code == 404

        points = client.get("/api/shuttle-points", headers=_auth(groups[0][0])).json()
        assert points["league"] == 6
        assert points["total"] == points["earned"] + points["gift"] + 6
        assert client.get("/api/shuttle-points", headers=_auth(late_token)).json()["league"] == 0

        mine = client.get("/api/league/mine", headers=_auth(groups[0][0])).json()
        assert mine["awards"] == [{"month": month, "rank": 1, "points": 6, "approved": True}]
        board = client.get("/api/league", params={"month": month}).json()
        assert [(w["rank"], w["name"], w["points"]) for w in board["winners"]] == [
            (1, "Nhóm Đua 0", 6),
            (2, "Nhóm Đua 1", 4),
            (3, "Nhóm Đua 2", 2),
        ]


def test_evenings_need_qr_checkins_and_host_ticks_prove_nothing(fresh):
    fresh.setattr(routes_league, "feature_on", lambda name: name == "open_discovery")
    month = _last_month()
    with TestClient(app) as client:
        token, gid, _ = _seed(client, "Đội Bằng Chứng", 6, month)
        assert client.get("/api/league/mine", headers=_auth(token), params={"month": month}).json()["stats"]["ranked"] is True
        with db_cursor() as cur:
            cur.execute("DELETE FROM settlement_claims WHERE group_id = ?", (gid,))
        stats = client.get("/api/league/mine", headers=_auth(token), params={"month": month}).json()["stats"]
        assert stats["due"] == 0 and "transfers" in stats["missing"]  # ticked by the host only: left out
        with db_cursor() as cur:
            cur.execute("DELETE FROM session_checkins WHERE session_id IN (SELECT id FROM sessions WHERE group_id = ?)", (gid,))
            cur.execute("UPDATE groups SET created_at = datetime('now', 'localtime') WHERE id = ?", (gid,))
        stats = client.get("/api/league/mine", headers=_auth(token), params={"month": month}).json()["stats"]
        assert stats["sessions"] == 0 and {"sessions", "age", "devices"} <= set(stats["missing"])


if __name__ == "__main__":
    unittest.main()
