"""Tiềm năng (mẫu TN1–TN5 bản 2): số đo chuẩn theo nhóm, nguồn nhóm, câu hỏi Sean Ellis cho Trưởng nhóm.

The pure part runs with unittest (python -m unittest test_potential.py); the API part with pytest."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-potential-")

import potential as pt

TODAY = date(2026, 12, 20)  # a Sunday


def d(ago):
    return TODAY - timedelta(days=ago)


class NumbersTest(unittest.TestCase):
    def test_windows_are_seven_days_and_end_today(self):
        w = pt.windows(TODAY, 3)
        self.assertEqual(w[-1], (d(6), TODAY))
        self.assertEqual(w[0], (d(20), d(14)))

    def test_weekly_active_counts_groups_by_source(self):
        days = {1: [d(2)], 2: [d(9), d(3)], 3: [d(30)]}  # sorted, oldest first
        src = {1: "owner", 2: "ref", 3: "direct"}
        rows = pt.weekly_active(days, src, TODAY, 3)
        self.assertEqual(rows[-1]["total"], 2)
        self.assertEqual((rows[-1]["owner"], rows[-1]["ref"]), (1, 1))
        self.assertEqual(rows[-2]["total"], 1)  # group 2 played 9 days ago
        self.assertEqual(rows[0]["total"], 0)

    def test_growth_counts_rises_and_compound_rate(self):
        rows = [{"total": t} for t in (2, 3, 4, 5, 6, 8)]
        g = pt.growth(rows)
        self.assertEqual((g["last"], g["prev"], g["delta"], g["rises"]), (8, 6, 2, 4))
        self.assertEqual(g["rate"], round(((8 / 3) ** 0.25 - 1) * 100))
        flat = pt.growth([{"total": 0}] * 6)
        self.assertIsNone(flat["rate"])

    def test_cohort_week_zero_is_always_full_and_only_finished_weeks_count(self):
        # Group 1 started 3 weeks ago and played again in week 1 only; group 2 started 4 days ago.
        days = {1: [d(21), d(14)], 2: [d(4)]}
        c = pt.cohorts(days, TODAY)
        self.assertEqual(c["avg"][0]["pct"], 100)
        self.assertEqual(c["avg"][0]["eligible"], 2)  # week 0 always counts
        self.assertEqual((c["avg"][1]["active"], c["avg"][1]["eligible"]), (1, 1))  # group 2's week 1 is not over
        self.assertEqual((c["avg"][2]["active"], c["avg"][2]["eligible"]), (0, 1))  # N-week: played in week 1, not week 2
        self.assertIsNone(c["avg"][3])  # group 1's week 3 (days 21–27) is not over
        first_rows = [r["start"] for r in c["rows"]]
        self.assertEqual(first_rows, sorted(first_rows))
        self.assertEqual(c["groups"], 2)

    def test_cohort_average_weights_by_group(self):
        days = {g: [d(70)] + ([d(70 - 7 * 8)] if g < 3 else []) for g in range(1, 6)}  # 5 groups, 2 still play in week 8
        c = pt.cohorts(days, TODAY)
        self.assertEqual(c["avg"][8], {"pct": 40, "active": 2, "eligible": 5})

    def test_new_sources_and_not_invited_share(self):
        created = {1: d(1), 2: d(5), 3: d(10), 4: d(40)}
        src = {1: "owner", 2: "owner", 3: "page", 4: "ref"}
        s = pt.new_sources(created, src, TODAY)
        self.assertEqual(s["total"], 3)  # group 4 is older than 30 days
        self.assertEqual(s["counts"]["owner"], 2)
        self.assertEqual((s["not_invited"], s["not_invited_pct"]), (1, 33))

    def test_activation_needs_a_session_in_the_first_seven_days(self):
        created = {1: d(10), 2: d(12), 3: d(3), 4: d(60)}
        days = {1: [d(8)], 2: [d(2)]}
        a = pt.activation(created, days, TODAY)
        self.assertEqual((a["played"], a["total"]), (1, 2))  # 3 is too new, 4 too old

    def test_survey_leaves_no_longer_use_out(self):
        s = pt.survey([("very", "ask"), ("very", "split"), ("very", "ask"), ("not", ""), ("na", ""), ("bogus", "")])
        self.assertEqual((s["counted"], s["na"], s["very_pct"]), (4, 1, 75))
        self.assertEqual(s["benefits"][0], {"key": "ask", "n": 2})

    def test_verdict_states(self):
        grow = {"steps": 4, "rises": 3, "last": 10, "prev": 9}
        src = {"total": 9, "not_invited": 3}
        pmf = {"counted": 10, "very_pct": 50}
        v = pt.verdict(10, {"pct": 45, "eligible": 5}, src, grow, pmf)
        self.assertEqual(v["state"], "early")
        self.assertEqual(v["checks"], {"retain": "ok", "organic": "ok", "growth": "warn", "pmf": "warn", "pay": "off"})
        v = pt.verdict(60, {"pct": 45, "eligible": 30}, src, dict(grow, rises=4), {"counted": 40, "very_pct": 40})
        self.assertEqual(v["state"], "good")
        v = pt.verdict(60, None, {"total": 0, "not_invited": 0}, dict(grow, steps=2), {"counted": 0, "very_pct": None})
        self.assertEqual(v["state"], "notyet")
        self.assertEqual({k for k, x in v["checks"].items() if x == "none"}, {"retain", "organic", "growth", "pmf"})

    def test_source_of_owner_wins(self):
        self.assertEqual(pt.source_of(1, "ref", 5), "owner")
        self.assertEqual(pt.source_of(0, "", 5), "ref")
        self.assertEqual(pt.source_of(0, "page", None), "page")
        self.assertEqual(pt.source_of(0, "", None), "direct")


# ---------------------------------------------------------------- API (pytest)

try:
    import pytest
    from fastapi.testclient import TestClient
except ImportError:  # unittest-only run
    pytest = None

if pytest:
    from api.deps import reset_limiters
    from database import db_cursor, init_db
    from main import app
    from monetization import today_vn

    ADMIN_KEY = "potential-test-admin-key"
    ADMIN = {"X-Admin-Key": ADMIN_KEY}

    @pytest.fixture(autouse=True)
    def _fresh(monkeypatch):
        init_db()
        reset_limiters()
        monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
        yield
        reset_limiters()

    def _auth(token):
        return {"Authorization": f"Bearer {token}"}

    def _play(client, token, members, ago):
        day = (today_vn() - timedelta(days=ago)).isoformat()
        sid = client.post("/api/sessions", headers=_auth(token), json={"title": day, "played_at": day, "participant_ids": members}).json()["session"]["id"]
        res = client.post(
            f"/api/sessions/{sid}/expenses", headers=_auth(token),
            json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": members[0], "total_amount": 120000, "participant_ids": members},
        )
        assert res.status_code in (200, 201), res.text
        return sid

    def _group(client, name, **extra):
        token = client.post("/api/groups", json={"name": name, **extra}).json()["token"]
        people = [client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in ("An", "Bình")]
        return token, people

    def _member_token(client, owner_token, display_name):
        invite = client.get("/api/group", headers=_auth(owner_token)).json()["invite_code"]
        sent = client.post("/api/groups/requests", json={"code": invite, "display_name": display_name}).json()
        pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
        req = next(r for r in pending if r["display_name"] == display_name)
        assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
        return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]

    def _gid(token):
        with db_cursor() as cur:
            cur.execute("SELECT group_id FROM access_tokens WHERE token = ?", (token,))
            return cur.fetchone()["group_id"]

    def test_admin_page_is_numbers_only_and_needs_the_key():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Tiềm Năng Riêng")
            _play(client, token, people, 2)
            assert client.get("/api/admin/potential").status_code in (401, 403)
            data = client.get("/api/admin/potential", headers=ADMIN).json()
            assert len(data["weekly"]) == 12 and data["weekly"][-1]["end"] == today_vn().isoformat()
            assert data["weekly"][-1]["total"] >= 1
            assert data["cohorts"]["avg"][0]["pct"] == 100
            assert data["verdict"]["checks"]["pay"] == "off"
            assert "/?moi=" in data["invite_url"]
            text = str(data)
            group = client.get("/api/group", headers=_auth(token)).json()
            for secret in ("CLB Tiềm Năng Riêng", "An", "Bình", token, group["invite_code"]):
                assert secret not in text

    def test_a_template_one_person_or_free_session_is_not_counted():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Không Tính")
            gid = _gid(token)
            day = today_vn().isoformat()
            client.post("/api/sessions", headers=_auth(token), json={"title": "Không tiền", "played_at": day, "participant_ids": people})
            _play(client, token, people[:1], 1)  # one person
            from api.routes_potential import real_days

            with db_cursor() as cur:
                assert gid not in real_days(cur, today_vn())
            _play(client, token, people, 1)
            with db_cursor() as cur:
                assert real_days(cur, today_vn())[gid] == [today_vn() - timedelta(days=1)]

    def test_owner_invite_link_marks_the_group_and_the_switch_changes_it():
        with TestClient(app) as client:
            code = client.get("/api/admin/potential", headers=ADMIN).json()["invite_url"].rsplit("=", 1)[1]
            token, _ = _group(client, "CLB Bạn Mời", came="owner", invite=code)
            gid = _gid(token)
            detail = client.get(f"/api/admin/groups/{gid}", headers=ADMIN).json()
            assert detail["owner_invited"] is True and detail["source"] == "owner" and detail["came_from"] == "owner"
            wrong, _ = _group(client, "CLB Mã Sai", came="owner", invite="00000000")
            assert client.get(f"/api/admin/groups/{_gid(wrong)}", headers=ADMIN).json()["source"] == "direct"
            page, _ = _group(client, "CLB Từ Trang", came="page")
            assert client.get(f"/api/admin/groups/{_gid(page)}", headers=ADMIN).json()["source"] == "page"
            res = client.put(f"/api/admin/groups/{gid}/invited", headers=ADMIN, json={"on": False})
            assert res.status_code == 200 and res.json() == {"owner_invited": False, "source": "direct"}
            assert client.get(f"/api/admin/groups/{gid}", headers=ADMIN).json()["source"] == "direct"
            assert client.put(f"/api/admin/groups/{_gid(page)}/invited", headers=ADMIN, json={"on": True}).json()["source"] == "owner"
            assert client.put("/api/admin/groups/999999/invited", headers=ADMIN, json={"on": True}).status_code == 404
            assert client.put(f"/api/admin/groups/{gid}/invited", json={"on": True}).status_code in (401, 403)

    def test_bo_nhom_ban_moi_leaves_invited_groups_out():
        with TestClient(app) as client:
            code = client.get("/api/admin/potential", headers=ADMIN).json()["invite_url"].rsplit("=", 1)[1]
            token, people = _group(client, "CLB Mời Có Chơi", came="owner", invite=code)
            _play(client, token, people, 0)
            all_ = client.get("/api/admin/potential", headers=ADMIN).json()
            mine = client.get("/api/admin/potential", headers=ADMIN, params={"mine": 1}).json()
            assert mine["exclude_invited"] is True
            assert mine["weekly"][-1]["owner"] == 0 and all_["weekly"][-1]["owner"] >= 1
            assert mine["weekly"][-1]["total"] == all_["weekly"][-1]["total"] - all_["weekly"][-1]["owner"]
            assert mine["sources"] == all_["sources"]  # where new groups came from is always over every group

    def test_survey_asks_the_leader_once_after_two_weeks():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Khảo Sát")
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": False}  # not used yet
            _play(client, token, people, 20)
            _play(client, token, people, 3)
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": True}
            member = _member_token(client, token, "Máy của Bình")
            assert client.get("/api/group/survey", headers=_auth(member)).json() == {"ask": False}
            assert client.post("/api/group/survey", headers=_auth(member), json={"answer": "very"}).status_code == 403
            assert client.post("/api/group/survey", headers=_auth(token), json={"answer": "maybe"}).status_code == 422
            res = client.post("/api/group/survey", headers=_auth(token), json={"answer": "very", "benefit": "ask"})
            assert res.status_code == 200
            assert client.post("/api/group/survey", headers=_auth(token), json={"answer": "not"}).status_code == 409
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": False}
            with db_cursor() as cur:
                cur.execute("SELECT answer, benefit FROM group_surveys WHERE group_id = ?", (_gid(token),))
                assert tuple(cur.fetchone()) == ("very", "ask")
            survey = client.get("/api/admin/potential", headers=ADMIN).json()["survey"]
            assert survey["counts"]["very"] >= 1

    def test_survey_not_asked_when_the_group_stopped_playing():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Nghỉ Lâu")
            _play(client, token, people, 40)
            _play(client, token, people, 20)
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": False}
            assert client.post("/api/group/survey", headers=_auth(token), json={"answer": "very"}).status_code == 409

    def test_survey_later_snoozes_and_stops_after_three_times():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Để Sau")
            _play(client, token, people, 20)
            _play(client, token, people, 2)
            assert client.post("/api/group/survey/later", headers=_auth(token)).json()["until"] == (today_vn() + timedelta(days=7)).isoformat()
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": False}
            gid = _gid(token)
            with db_cursor() as cur:
                cur.execute("UPDATE group_surveys SET snooze_until = '' WHERE group_id = ?", (gid,))
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": True}
            with db_cursor() as cur:
                cur.execute("UPDATE group_surveys SET skips = 3, snooze_until = '' WHERE group_id = ?", (gid,))
            assert client.get("/api/group/survey", headers=_auth(token)).json() == {"ask": False}
            # "Na" still works when the leader opens it some other way; the answer is what counts.
            assert client.post("/api/group/survey", headers=_auth(token), json={"answer": "na", "benefit": "fund"}).status_code == 200
            with db_cursor() as cur:
                cur.execute("SELECT answer, benefit FROM group_surveys WHERE group_id = ?", (gid,))
                assert tuple(cur.fetchone()) == ("na", "")

    def test_survey_answers_stay_out_of_the_group_backup():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Sao Lưu Khảo Sát")
            _play(client, token, people, 20)
            _play(client, token, people, 2)
            assert client.post("/api/group/survey", headers=_auth(token), json={"answer": "somewhat"}).status_code == 200
            res = client.get("/api/group/backup", headers=_auth(token))
            assert res.status_code == 200
            path = os.path.join(tempfile.mkdtemp(prefix="smashpay-bk-"), "b.db")
            with open(path, "wb") as f:
                f.write(res.content)
            import sqlite3

            con = sqlite3.connect(path)
            try:
                assert con.execute("SELECT COUNT(*) FROM group_surveys").fetchone()[0] == 0
            finally:
                con.close()

    def test_deleting_a_group_deletes_its_answer():
        with TestClient(app) as client:
            token, people = _group(client, "CLB Xoá Khảo Sát")
            _play(client, token, people, 20)
            _play(client, token, people, 2)
            client.post("/api/group/survey", headers=_auth(token), json={"answer": "not"})
            gid = _gid(token)
            # The group still has money open (M01 blocks the leader), so the site owner deletes it.
            res = client.request("DELETE", f"/api/admin/groups/{gid}", headers=ADMIN, json={"confirm_name": "CLB Xoá Khảo Sát"})
            assert res.status_code == 200, res.text
            with db_cursor() as cur:
                cur.execute("SELECT COUNT(*) AS n FROM group_surveys WHERE group_id = ?", (gid,))
                assert cur.fetchone()["n"] == 0


if __name__ == "__main__":
    unittest.main()
