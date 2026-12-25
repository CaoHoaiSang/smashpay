import unittest
from datetime import date

from rating import compute_ratings
from recap import (
    companions,
    fastest_payer,
    match_recap,
    money_recap,
    night_highlights,
    parse_period,
    session_thanks,
    story_titles,
    vn_day,
)


def _session(day, total, members, categories=None):
    return {"id": day, "date": day, "total": total, "categories": categories or {"court": total}, "members": members}


def _m(mid, name, consumed, paid=0, present=True):
    return {"member_id": mid, "name": name, "consumed": consumed, "paid": paid, "present": present}


def _match(mid, day, side_a, side_b, winner, sets=None):
    return {"id": mid, "played_at": f"{day} 20:00:00", "side_a": side_a, "side_b": side_b, "winner": winner, "set_scores": sets or [[21, 15]]}


class PeriodTests(unittest.TestCase):
    def test_play_hours_only_from_a_start_and_an_end(self):
        from recap import play_hours, play_minutes

        self.assertEqual(play_minutes("19:00", "21:30"), 150)
        self.assertEqual(play_minutes("21:00", "00:30"), 210)  # after midnight
        self.assertIsNone(play_minutes("19:00", ""))
        self.assertIsNone(play_minutes("19:00", "19:05"))  # too short: a typo
        self.assertIsNone(play_minutes("06:00", "23:00"))  # too long
        self.assertIsNone(play_minutes("7pm", "9pm"))
        people = [{"member_id": 1, "present": True}, {"member_id": 2, "present": False}]
        sessions = [
            {"date": "2026-12-01", "start_time": "19:00", "end_time": "21:00", "members": people},
            {"date": "2026-12-03", "start_time": "19:00", "end_time": "20:30", "members": people},
            {"date": "2026-12-09", "start_time": "18:00", "end_time": "", "members": people},  # no end: not counted
            {"date": "2026-12-10", "start_time": "", "end_time": "", "members": people},
        ]
        month = play_hours(sessions, "month")
        self.assertEqual((month["minutes"], month["timed_sessions"], month["untimed_sessions"]), (210, 2, 2))
        self.assertEqual([(b["label"], b["minutes"], b["sessions"]) for b in month["by"]], [("30/11–6/12", 210, 2)])
        self.assertEqual(month["people"], {1: 210})
        year = play_hours(sessions, "year")
        self.assertEqual([(b["label"], b["minutes"]) for b in year["by"]], [("Tháng 12", 210)])
        recap = money_recap(sessions, "month")
        self.assertEqual(recap["hours"]["minutes"], 210)
        self.assertNotIn("people", recap["hours"])

    def test_evenings_per_month_or_week_with_or_without_hours(self):
        """The small chart of the page (mẫu TK1) counts evenings, also those with no end time."""
        sessions = [{"date": d, "members": []} for d in ("2026-03-03", "2026-03-10", "2026-12-01", "2026-11-30")]
        self.assertEqual(money_recap(sessions, "year")["by"], [{"key": "2026-03", "sessions": 2}, {"key": "2026-11", "sessions": 1}, {"key": "2026-12", "sessions": 1}])
        weeks = money_recap(sessions[2:3] + [{"date": "2026-12-06", "members": []}, {"date": "2026-12-07", "members": []}], "month")["by"]
        self.assertEqual(weeks, [{"key": "2026-11-30", "sessions": 2}, {"key": "2026-12-07", "sessions": 1}])
        self.assertEqual(money_recap([], "year")["by"], [])

    def test_month_year_and_default(self):
        today = date(2026, 12, 12)
        month = parse_period("2026-02", today)
        self.assertEqual((month["kind"], month["start"], month["end"], month["label"]), ("month", "2026-02-01", "2026-02-28", "Tháng 2/2026"))
        dec = parse_period("", today)
        self.assertEqual((dec["key"], dec["end"]), ("2026-12", "2026-12-31"))
        year = parse_period("2026", today)
        self.assertEqual((year["kind"], year["start"], year["end"], year["label"]), ("year", "2026-01-01", "2026-12-31", "Năm 2026"))

    def test_bad_or_future_periods(self):
        today = date(2026, 12, 12)
        for bad in ("2026-13", "26-1", "abc", "2027", "2027-01", "1999"):
            with self.assertRaises(ValueError, msg=bad):
                parse_period(bad, today)


class MoneyTests(unittest.TestCase):
    def test_totals_attendance_and_backer(self):
        sessions = [
            _session("2026-12-01", 300_000, [_m(1, "An", 100_000, 300_000), _m(2, "Bình", 100_000), _m(3, "Chi", 100_000)]),
            _session("2026-12-08", 200_000, [_m(1, "An", 100_000), _m(2, "Bình", 100_000, 200_000), _m(3, "Chi", 0, present=False)]),
            _session("2026-12-15", 100_000, [_m(1, "An", 100_000, 100_000)], {"court": 80_000, "shuttle": 20_000}),
        ]
        r = money_recap(sessions)
        self.assertEqual((r["sessions"], r["total"], r["avg_session"]), (3, 600_000, 200_000))
        self.assertEqual([p["name"] for p in r["most_present"]], ["An", "Bình", "Chi"])
        an = r["members"][0]
        self.assertEqual((an["sessions"], an["consumed"], an["avg"], an["rate"]), (3, 300_000, 100_000, 100))
        self.assertEqual(r["top_backer"]["name"], "An")
        self.assertEqual(r["categories"][0], {"category": "court", "amount": 580_000})
        self.assertEqual(r["favourite_weekday"]["label"], "Thứ Ba")  # 1, 8, 15/12/2026 are Tuesdays
        self.assertIsNone(r["busiest_month"])
        self.assertIsNone(money_recap(sessions, "year")["busiest_month"])  # one month only

    def test_year_busiest_month_and_empty(self):
        sessions = [_session(d, 100, [_m(1, "An", 100)]) for d in ("2026-03-02", "2026-07-01", "2026-07-08", "2026-03-09")]
        r = money_recap(sessions, "year")
        self.assertEqual(r["busiest_month"], {"month": "2026-03", "label": "Tháng 3", "sessions": 2})  # tie → earlier
        empty = money_recap([], "year")
        self.assertEqual((empty["sessions"], empty["total"], empty["avg_session"], empty["most_present"]), (0, 0, 0, []))
        self.assertIsNone(empty["top_backer"])


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.matches = [
            _match(1, "2026-11-20", [1, 2], [3, 4], "A"),  # before the period
            _match(2, "2026-12-01", [1, 2], [3, 4], "A"),
            _match(3, "2026-12-02", [1, 2], [3, 4], "A", [[29, 27]]),
            _match(4, "2026-12-03", [1, 2], [3, 4], "A", [[22, 20]]),
            _match(5, "2026-12-04", [3], [1], "A", [[21, 19]]),
            _match(6, "2027-01-02", [3], [4], "B"),  # after
        ]
        self.deltas = compute_ratings(self.matches)["deltas"]

    def test_only_matches_inside_the_period_count(self):
        r = match_recap(self.matches, self.deltas, "2026-12-01", "2026-12-31")
        self.assertEqual((r["matches"], r["doubles"], r["singles"]), (4, 3, 1))
        self.assertEqual(r["most_wins"]["member_id"], 2)  # 3 wins at 100%; An lost the singles
        self.assertEqual(r["best_pair"]["members"], [1, 2])
        self.assertEqual((r["best_pair"]["played"], r["best_pair"]["wins"]), (3, 3))
        self.assertEqual(r["best_streak"]["best_streak"], 3)
        self.assertEqual(r["thriller"]["score"], [29, 27])
        # every game of that match comes along, with which one was the close game
        self.assertEqual(r["thriller"]["sets"][r["thriller"]["game"] - 1], [29, 27])
        expected_change = sum(self.deltas[i]["a"] for i in (2, 3, 4))
        self.assertEqual(r["most_wins"]["change"], expected_change)
        self.assertGreater(r["climber"]["change"], 0)

    def test_quiet_period(self):
        r = match_recap(self.matches, self.deltas, "2026-10-01", "2026-10-31")
        self.assertEqual(r["matches"], 0)
        for key in ("most_wins", "most_played", "climber", "best_streak", "best_pair", "thriller"):
            self.assertIsNone(r[key], key)


class NightTests(unittest.TestCase):
    def test_one_match_is_not_a_winner_story_but_a_close_game_is(self):
        matches = [_match(1, "2026-12-12", [1], [2], "A", [[22, 20]])]
        night = night_highlights(match_recap(matches, compute_ratings(matches)["deltas"], "2026-12-12", "2026-12-12"))
        self.assertEqual(night["matches"], 1)
        self.assertIsNone(night["most_wins"])
        self.assertIsNone(night["climber"])
        self.assertEqual(night["thriller"]["score"], [22, 20])

    def test_climber_is_left_out_when_it_is_the_same_player(self):
        matches = [_match(i, "2026-12-12", [1], [2], "A", [[21, 10 + i]]) for i in range(1, 4)]
        night = night_highlights(match_recap(matches, compute_ratings(matches)["deltas"], "2026-12-12", "2026-12-12"))
        self.assertEqual((night["most_wins"]["member_id"], night["most_wins"]["wins"]), (1, 3))
        self.assertIsNone(night["climber"])
        self.assertEqual(night["best_streak"]["best_streak"], 3)

    def test_thanks_biggest_payer_first_with_what_they_paid_for(self):
        rows = [
            {"payer_id": 2, "category": "shuttle", "amount": 100000},
            {"payer_id": 1, "category": "court", "amount": 400000},
            {"payer_id": 2, "category": "drink", "amount": 30000},
            {"payer_id": 3, "category": "snack", "amount": 20000},
            {"payer_id": None, "category": "parking", "amount": 10000},
            {"payer_id": 4, "category": "court", "amount": 0},
        ]
        thanks = session_thanks(rows)
        self.assertEqual([(t["member_id"], t["items"]) for t in thanks], [(1, ["sân"]), (2, ["cầu", "nước"])])
        self.assertEqual(thanks[1]["amount"], 130000)
        self.assertEqual(session_thanks([]), [])


class StoryTests(unittest.TestCase):
    def _pay(self, mid, played, paid):
        return {"member_id": mid, "played_at": played, "paid_at": paid}

    def test_paid_at_is_read_in_vietnam_time(self):
        self.assertEqual(vn_day("2026-12-12T16:59:00Z"), date(2026, 12, 12))
        self.assertEqual(vn_day("2026-12-12T17:00:00.123Z"), date(2026, 12, 13))
        self.assertIsNone(vn_day("hôm qua"))
        self.assertIsNone(vn_day(None))

    def test_fastest_payer_needs_enough_transfers_and_mostly_on_time(self):
        rows = [
            # An: 3 transfers, all the same evening (21:00 VN = 14:00 UTC).
            self._pay(1, "2026-03-01", "2026-03-01T14:00:00Z"),
            self._pay(1, "2026-03-08", "2026-03-08T14:00:00Z"),
            self._pay(1, "2026-03-15", "2026-03-16T02:00:00Z"),  # next morning: still quick
            # Bình: always on time but only twice: not enough to say.
            self._pay(2, "2026-03-01", "2026-03-01T14:00:00Z"),
            self._pay(2, "2026-03-08", "2026-03-08T14:00:00Z"),
            # Chi: 3 transfers, mostly a week late: never praised as fast.
            self._pay(3, "2026-03-01", "2026-03-09T14:00:00Z"),
            self._pay(3, "2026-03-08", "2026-03-15T14:00:00Z"),
            self._pay(3, "2026-03-15", "2026-03-15T14:00:00Z"),
        ]
        best = fastest_payer(rows)
        self.assertEqual((best["member_id"], best["payments"], best["quick"], best["quick_rate"]), (1, 3, 3, 100))
        self.assertIsNone(fastest_payer([r for r in rows if r["member_id"] == 3]))
        self.assertIsNone(fastest_payer([]))

    def test_ties_go_to_the_quicker_average(self):
        rows = [self._pay(1, "2026-03-0%d" % d, "2026-03-0%dT14:00:00Z" % (d + 1)) for d in (1, 2, 3)]
        rows += [self._pay(2, "2026-03-0%d" % d, "2026-03-0%dT14:00:00Z" % d) for d in (1, 2, 3)]
        self.assertEqual(fastest_payer(rows)["member_id"], 2)

    def test_companions_count_evenings_together(self):
        sessions = [
            _session("2026-03-01", 0, [_m(1, "An", 0), _m(2, "Bình", 0), _m(3, "Chi", 0)]),
            _session("2026-03-08", 0, [_m(1, "An", 0), _m(2, "Bình", 0), _m(3, "Chi", 0, present=False)]),
            _session("2026-03-15", 0, [_m(1, "An", 0), _m(2, "Bình", 0)]),
        ]
        out = companions(sessions)
        self.assertEqual(out[1], [{"member_id": 2, "sessions": 3}])  # Chi only once with An: left out
        self.assertNotIn(3, out)

    def test_titles_only_praise(self):
        members = [
            {"member_id": 1, "name": "An", "sessions": 10, "consumed": 0, "paid": 0},
            {"member_id": 2, "name": "Bình", "sessions": 9, "consumed": 0, "paid": 0},
            {"member_id": 3, "name": "Chi", "sessions": 2, "consumed": 0, "paid": 0},
        ]
        money = {"sessions": 10, "members": members, "top_backer": {"member_id": 3, "paid": 900_000}}
        games = {"most_wins": {"member_id": 2, "wins": 5}, "climber": {"member_id": 3, "change": 40}, "best_streak": None}
        fast = {"member_id": 3, "payments": 4, "quick": 4, "quick_rate": 100, "avg_days": 0}
        titles = story_titles(money, games, fast)
        keys = [(t["key"], t["member_id"]) for t in titles]
        # 9/10 is exactly 90%: "more than 90%" is not met.
        self.assertEqual(keys, [("regular", 1), ("fast_payer", 3), ("backer", 3), ("wins", 2), ("climber", 3)])
        for t in titles:
            self.assertNotIn("đ", t["note"].replace("điểm", ""))  # no money amounts in titles
        self.assertEqual(story_titles({"sessions": 3, "members": members[:1]}, {}, None), [])


if __name__ == "__main__":
    unittest.main()
