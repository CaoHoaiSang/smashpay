"""Đợt 4.7: milestones, coming back, the weekly streak (pure functions in milestones.py)."""

import unittest
from datetime import date, timedelta

import milestones as m


def evenings(count, start=date(2027, 3, 1), step=3, total=200_000):
    return [
        {"id": i + 1, "created": (start + timedelta(days=i * step)).isoformat(), "played": (start + timedelta(days=i * step)).isoformat(), "total": total}
        for i in range(count)
    ]


class SessionMilestoneTests(unittest.TestCase):
    def test_tenth_evening_for_ten_days_then_never_again(self):
        rows = evenings(10)
        reached = date.fromisoformat(rows[9]["created"])
        n = m.session_milestone(rows, reached, "CLB A", "member")
        self.assertEqual((n["id"], n["place"]), ("moc-buoi-10", "session_top"))
        self.assertIn("CLB A", n["title"])
        self.assertIsNotNone(m.session_milestone(rows, reached + timedelta(days=9), "CLB A", "member"))
        self.assertIsNone(m.session_milestone(rows, reached + timedelta(days=10), "CLB A", "member"))
        self.assertIsNone(m.session_milestone(evenings(9), reached, "CLB A", "member"))

    def test_fiftieth_is_a_modal_for_the_owner_only(self):
        rows = evenings(50, step=1)
        day = date.fromisoformat(rows[49]["created"])
        self.assertEqual(m.session_milestone(rows, day, "CLB", "owner")["place"], "modal")
        self.assertEqual(m.session_milestone(rows, day, "CLB", "member")["place"], "session_top")

    def test_a_new_device_in_an_old_group_gets_nothing(self):
        rows = evenings(120)
        self.assertIsNone(m.session_milestone(rows, date(2028, 6, 1), "CLB", "member"))

    def test_money_crossing_ten_million(self):
        rows = evenings(51, total=200_000)  # 50 × 200k = 10 triệu at the 50th evening
        day = date.fromisoformat(rows[49]["created"])
        n = m.money_milestone(rows, day, "CLB")
        self.assertEqual(n["id"], "moc-tien-10000000")
        self.assertIn("10.000.000đ", n["title"])
        self.assertIsNone(m.money_milestone(rows, day + timedelta(days=30), "CLB"))

    def test_one_year_and_seven_days(self):
        self.assertIsNone(m.anniversary("2026-03-10 20:00:00", date(2027, 3, 9), "CLB", "owner", 12))
        n = m.anniversary("2026-03-10 20:00:00", date(2027, 3, 10), "CLB", "owner", 12)
        self.assertEqual((n["id"], n["place"], n["cta"]["arg"]), ("tron-nam-1", "modal", "2026"))
        self.assertEqual(m.anniversary("2026-03-10", date(2027, 3, 16), "CLB", "member", 12)["place"], "session_top")
        self.assertIsNone(m.anniversary("2026-03-10", date(2027, 3, 17), "CLB", "member", 12))
        self.assertIsNone(m.anniversary("2026-03-10", date(2027, 3, 10), "CLB", "member", 2))

    def test_twentieth_evening_of_this_member(self):
        days = [date(2027, 1, 1) + timedelta(days=4 * i) for i in range(20)]
        n = m.personal_milestone(7, days, days[-1])
        self.assertEqual(n["id"], "moc-ban-7-20")
        self.assertIsNone(m.personal_milestone(7, days[:19], days[-1]))
        self.assertIsNone(m.personal_milestone(7, days, days[-1] + timedelta(days=12)))


class StreakTests(unittest.TestCase):
    def weekly(self, start, end, skip=()):
        out, d = [], start
        while d <= end:
            if d not in skip:
                out.append(d)
            d += timedelta(days=7)
        return out

    def test_this_week_does_not_break_the_streak_before_it_ends(self):
        plays = self.weekly(date(2026, 11, 5), date(2026, 12, 3))  # Thursdays, 5 weeks
        wed = date(2026, 12, 9)
        s = m.weekly_streak(plays, wed)
        self.assertEqual((s["weeks"], s["this_week"]), (5, False))
        s = m.weekly_streak(plays + [date(2026, 12, 10)], date(2026, 12, 10))
        self.assertEqual((s["weeks"], s["this_week"]), (6, True))

    def test_resting_when_last_week_was_off_too(self):
        plays = self.weekly(date(2026, 11, 5), date(2026, 12, 3))  # Thursdays, 5 weeks
        s = m.weekly_streak(plays, date(2026, 12, 9))  # Wednesday after: last week played
        self.assertEqual((s["weeks"], s["resting"]), (5, False))
        s = m.weekly_streak(plays, date(2026, 12, 16))  # a week with no evening in between
        self.assertEqual((s["weeks"], s["resting"], s["tet_now"]), (5, True, False))
        s = m.weekly_streak(plays + [date(2026, 12, 17)], date(2026, 12, 17))
        self.assertEqual((s["weeks"], s["resting"]), (6, False))

    def test_tet_weeks_are_free_and_a_few_weeks_off_a_year(self):
        # Thursdays from October 2026 to March 2027, no evening in the two Tết weeks
        # (4 and 11 February 2027) and in two more weeks.
        skip = {date(2027, 2, 4), date(2027, 2, 11), date(2026, 11, 12), date(2027, 1, 14)}
        plays = self.weekly(date(2026, 10, 8), date(2027, 2, 25), skip)
        s = m.weekly_streak(plays, date(2027, 2, 26))
        self.assertEqual((s["weeks"], s["tet_weeks"], s["leave_used"]), (len(plays), 2, 2))
        self.assertEqual(s["leave_left"], 2)  # one week off in 2027 so far

    def test_four_weeks_off_in_a_year_break_it(self):
        skip = {date(2027, 3, 4), date(2027, 3, 11), date(2027, 3, 18), date(2027, 3, 25)}
        plays = self.weekly(date(2027, 2, 25), date(2027, 4, 29), skip)
        s = m.weekly_streak(plays, date(2027, 4, 30))
        self.assertEqual(s["weeks"], 5)  # April only
        self.assertEqual(s["leave_left"], 3)  # the gap that broke it is not "used"

    def test_milestone_and_one_owner_reminder_a_week(self):
        plays = self.weekly(date(2027, 3, 4), date(2027, 4, 22))  # 8 Thursdays
        s = m.weekly_streak(plays, date(2027, 4, 22))
        ids = [n["id"] for n in m.streak_notices(s, date(2027, 4, 22), "CLB", "member", False)]
        self.assertEqual(ids, ["chuoi-8-2027-04-19"])
        wed = date(2027, 4, 28)
        s = m.weekly_streak(plays, wed)
        owner = [n["id"] for n in m.streak_notices(s, wed, "CLB", "owner", False)]
        self.assertIn("chuoi-nhac-2027-04-26", owner)
        self.assertEqual([n["id"] for n in m.streak_notices(s, wed, "CLB", "member", False)], ["chuoi-8-2027-04-19"])
        self.assertNotIn("chuoi-nhac-2027-04-26", [n["id"] for n in m.streak_notices(s, wed, "CLB", "owner", True)])
        tue = date(2027, 4, 27)
        self.assertNotIn("chuoi-nhac-2027-04-26", [n["id"] for n in m.streak_notices(m.weekly_streak(plays, tue), tue, "CLB", "owner", False)])


class ComebackTests(unittest.TestCase):
    def test_group_without_evenings_for_two_weeks(self):
        self.assertIsNone(m.group_comeback("2027-04-01", date(2027, 4, 14), False, "owner"))
        n = m.group_comeback("2027-04-01", date(2027, 4, 15), False, "owner")
        self.assertEqual((n["id"], n["cta"]["action"]), ("quay-lai-nhom-2027-04-01", "signup"))
        self.assertIsNone(m.group_comeback("2027-04-01", date(2027, 4, 15), False, "member"))
        self.assertIsNone(m.group_comeback("2027-04-01", date(2027, 4, 15), True, "owner"))
        self.assertIsNone(m.group_comeback("2027-01-20", date(2027, 2, 10), False, "owner"))  # Tết

    def test_device_away_three_weeks_neutral_voice(self):
        self.assertIsNone(m.device_comeback("2027-04-01", date(2027, 4, 21), 3, None))
        n = m.device_comeback("2027-04-01", date(2027, 4, 22), 3, 0)
        self.assertIn("3 buổi", n["body"])
        self.assertIn("trả hết", n["body"])
        n = m.device_comeback("2027-04-01", date(2027, 4, 22), 3, 2)
        self.assertEqual((n["body"], n["cta"]["action"]), ("Bạn còn 2 buổi chưa đánh dấu chuyển khoản.", "history"))
        n = m.device_comeback("2027-04-01", date(2027, 4, 22), 3, None)
        self.assertNotIn("trả hết", n["body"])  # we do not know who this device is
        for blame in ("sao lâu", "bỏ nhóm", "quên"):
            self.assertNotIn(blame, n["body"].lower())

    def test_sixty_days_lists_up_to_three_new_things(self):
        news = [{"date": f"2027-05-0{i}", "title": f"Tính năng {i}"} for i in range(1, 6)] + [{"date": "2027-03-01", "title": "Cũ"}]
        n = m.device_comeback("2027-04-01", date(2027, 6, 1), 4, 0, news)
        self.assertEqual(n["title"], "Chào mừng trở lại! ✨")
        self.assertIn("Tính năng 3", n["body"])
        self.assertNotIn("Tính năng 4", n["body"])
        self.assertNotIn("Cũ", n["body"])
        self.assertEqual(n["cta"]["arg"], "discover")

    def test_first_open_during_tet_is_a_new_year_line(self):
        n = m.device_comeback("2027-01-05", date(2027, 2, 12), 2, 1)
        self.assertEqual(n["title"], "Năm mới quay lại sân thôi! 🧧")
        self.assertIn("Đinh Mùi", n["body"])
        self.assertIsNotNone(m.tet_window(date(2027, 2, 20)))
        self.assertIsNone(m.tet_window(date(2027, 2, 21)))


if __name__ == "__main__":
    unittest.main()
