"""Kho cầu, nhắc mua đúng lúc: số quả mỗi buổi, ngày hay đánh, buổi tới, lúc nào gửi nhắc."""

import unittest
from datetime import date, datetime, timedelta

import shuttle_habits as h
from shuttle_stock import estimate


class NeedTests(unittest.TestCase):
    def test_need_is_the_usual_evening_rounded_up(self):
        self.assertEqual(estimate(20, [8, 7, 9])["need"], 8)
        self.assertEqual(estimate(20, [6, 7])["need"], 7)  # 6.5 → 7: never short by rounding
        self.assertIsNone(estimate(20, [])["need"])
        # Only the last 8 evenings count.
        self.assertEqual(estimate(20, [4] * 8 + [40])["need"], 4)

    def test_low_means_short_for_one_evening(self):
        self.assertTrue(estimate(7, [8, 8, 8])["low"])
        self.assertFalse(estimate(8, [8, 8, 8])["low"])  # exactly one evening left is not "short"
        self.assertTrue(estimate(0, [3])["low"])
        self.assertTrue(estimate(5, [])["low"])  # nothing used yet: under half a tube
        self.assertFalse(estimate(6, [])["low"])


class PlayDayTests(unittest.TestCase):
    TODAY = date(2026, 12, 15)  # Thứ 3

    def _weeks(self, weekday, count, skip=0):
        """`count` past dates on `weekday`, one per week, newest first."""
        first = self.TODAY - timedelta(days=(self.TODAY.weekday() - weekday) % 7 or 7)
        return [first - timedelta(days=7 * (i + skip)) for i in range(count)]

    def test_weekdays_the_group_plays_on(self):
        played = self._weeks(1, 6) + self._weeks(3, 5) + self._weeks(5, 1)  # Thứ 3, Thứ 5, one Thứ 7
        self.assertEqual(sorted(h.play_weekdays(played, self.TODAY)), [1, 3])
        self.assertEqual(h.weekdays_text([3, 1]), "Thứ 3, Thứ 5")

    def test_one_evening_is_not_a_habit_and_old_ones_are_forgotten(self):
        self.assertEqual(h.play_weekdays([self.TODAY - timedelta(days=7)], self.TODAY), [])
        old = [self.TODAY - timedelta(days=7 * w) for w in range(9, 14)]
        self.assertEqual(h.play_weekdays(old, self.TODAY), [])
        self.assertEqual(h.play_weekdays([], self.TODAY), [])
        # Strings from the database work too; a future date is not a habit.
        self.assertEqual(h.play_weekdays(["2026-12-08 20:00:00", "2026-12-01", "2026-12-22"], self.TODAY), [1])

    def test_next_evening_from_the_habit(self):
        day, source = h.next_play(self.TODAY, [3])
        self.assertEqual((day, source), (date(2026, 12, 17), "habit"))
        # Today is a play day: it counts until the group has played today.
        self.assertEqual(h.next_play(self.TODAY, [1])[0], self.TODAY)
        self.assertEqual(h.next_play(self.TODAY, [1], played_today=True)[0], date(2026, 12, 22))
        self.assertEqual(h.next_play(self.TODAY, []), (None, None))

    def test_a_planned_evening_wins_over_the_habit(self):
        day, source = h.next_play(self.TODAY, [5], planned=["2026-12-16", "2026-12-30"])
        self.assertEqual((day, source), (date(2026, 12, 16), "plan"))
        # A plan further away does not hide the habit evening before it.
        self.assertEqual(h.next_play(self.TODAY, [3], planned=["2026-12-30"]), (date(2026, 12, 17), "habit"))
        # No habit yet (new group): the sign-up sheet is all there is.
        self.assertEqual(h.next_play(self.TODAY, [], planned=["2026-12-20"]), (date(2026, 12, 20), "plan"))
        self.assertEqual(h.next_play(self.TODAY, [], planned=["2026-12-01"]), (None, None))  # past

    def test_kinds_ignore_case_and_spaces(self):
        self.assertEqual(h.brand_key("  Thành  Công 77 "), h.brand_key("thành công 77"))
        self.assertNotEqual(h.brand_key("Thành Công 77"), h.brand_key("Yonex AS-30"))
        self.assertEqual(h.brand_key(None), "")


class DueTests(unittest.TestCase):
    PLAY = date(2026, 12, 17)

    def _at(self, day, hour):
        return datetime(2026, 12, day, hour, 5)

    def test_first_notice_by_day_never_at_night(self):
        self.assertEqual(h.due_stage(self._at(15, 10), 2, self.PLAY, {}), "first")
        self.assertIsNone(h.due_stage(self._at(15, 21), 2, self.PLAY, {}))
        self.assertIsNone(h.due_stage(self._at(15, 23), 2, self.PLAY, {}))
        self.assertIsNone(h.due_stage(self._at(16, 7), 1, self.PLAY, {}))
        self.assertEqual(h.due_stage(self._at(16, 8), 1, self.PLAY, {}), "first")
        # No known next evening: the first notice still goes.
        self.assertEqual(h.due_stage(self._at(15, 10), None, None, {}), "first")

    def test_two_days_then_one_day_before_once_each(self):
        row = {"first_sent_at": "2026-12-10 09:00:00", "last_push_on": "2026-12-10", "pushes": 1}
        self.assertIsNone(h.due_stage(self._at(14, 10), 3, self.PLAY, row))  # 3 days ahead: too early
        self.assertEqual(h.due_stage(self._at(15, 10), 2, self.PLAY, row), "d2")
        row.update(reminded_for=h.stage_key(self.PLAY, 2), last_push_on="2026-12-15", pushes=2)
        self.assertIsNone(h.due_stage(self._at(15, 15), 2, self.PLAY, row))  # already told for this stage
        self.assertEqual(h.due_stage(self._at(16, 10), 1, self.PLAY, row), "d1")
        row.update(reminded_for=h.stage_key(self.PLAY, 1), last_push_on="2026-12-16", pushes=3)
        self.assertIsNone(h.due_stage(self._at(17, 10), 0, self.PLAY, row))  # the day itself: too late to buy

    def test_once_a_day_snooze_and_a_ceiling(self):
        row = {"first_sent_at": "2026-12-15 09:00:00", "last_push_on": "2026-12-15", "pushes": 1}
        self.assertIsNone(h.due_stage(self._at(15, 18), 2, self.PLAY, row))  # one push a day
        row = {"first_sent_at": "2026-12-10 09:00:00", "pushes": 1, "snooze_until": "2026-12-16"}
        self.assertIsNone(h.due_stage(self._at(15, 10), 2, self.PLAY, row))
        self.assertEqual(h.due_stage(self._at(16, 10), 1, self.PLAY, row), "d1")
        row = {"first_sent_at": "2026-12-01 09:00:00", "pushes": h.MAX_PUSHES}
        self.assertIsNone(h.due_stage(self._at(15, 10), 2, self.PLAY, row))


class MessageTests(unittest.TestCase):
    def test_numbers_the_day_and_a_bought_button_but_no_shop_link(self):
        msg = h.stock_message({"stock": 5, "need": 8, "next_play": "2026-12-17", "days_to_play": 2}, "CLB Kho Cầu", 7)
        self.assertIn("sắp hết", msg["title"])
        self.assertIn("CLB Kho Cầu", msg["title"])
        self.assertIn("Còn 5 quả", msg["body"])
        self.assertIn("~8 quả", msg["body"])
        self.assertIn("Thứ 5 17/12 (còn 2 ngày)", msg["body"])
        self.assertEqual(msg["url"], "/?kho=1&g=7")
        self.assertEqual([a["action"] for a in msg["actions"]], ["bought", "view"])
        self.assertEqual(msg["actions"][0]["url"], "/?kho=mua&g=7")
        self.assertNotIn("http", str(msg))

    def test_empty_stock_and_tomorrow(self):
        msg = h.stock_message({"stock": 0, "need": 8, "next_play": "2026-12-16", "days_to_play": 1})
        self.assertIn("đã hết", msg["title"])
        self.assertIn("ngày mai", msg["body"])
        plain = h.stock_message({"stock": 3, "need": None, "next_play": None, "days_to_play": None})
        self.assertIn("Còn 3 quả.", plain["body"])
        self.assertIn("Mua thêm cho buổi tới", plain["body"])


if __name__ == "__main__":
    unittest.main()
