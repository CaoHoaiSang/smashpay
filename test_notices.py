"""notices.py: which notices apply today, by the Vietnam calendar."""
import unittest
from datetime import date, datetime, timedelta, timezone

import notices

UTC = timezone.utc


def vn(y, mo, d, h, mi):
    """A moment given in Vietnam time, expressed in UTC like a server clock would see it."""
    return datetime(y, mo, d, h, mi, tzinfo=timezone(timedelta(hours=7))).astimezone(UTC)


class YearReviewWindowTests(unittest.TestCase):
    def shown(self, moment):
        return notices.year_review_notice(notices.vn_today(moment), sessions_that_year=5) is not None

    def test_starts_at_midnight_on_20_december_vietnam_time(self):
        self.assertFalse(self.shown(vn(2026, 12, 19, 23, 59)))
        self.assertTrue(self.shown(vn(2026, 12, 20, 0, 0)))

    def test_ends_after_10_january(self):
        self.assertTrue(self.shown(vn(2027, 1, 10, 23, 59)))
        self.assertFalse(self.shown(vn(2027, 1, 11, 0, 0)))

    def test_a_naive_server_clock_is_utc(self):
        # 17:00 UTC on 19/12 is already 00:00 on 20/12 in Vietnam.
        self.assertEqual(notices.vn_today(datetime(2026, 12, 19, 17, 0)), date(2026, 12, 20))
        self.assertEqual(notices.vn_today(datetime(2026, 12, 19, 16, 59)), date(2026, 12, 19))

    def test_january_looks_back_on_the_year_that_ended(self):
        n = notices.year_review_notice(date(2027, 1, 3), 12)
        self.assertEqual(n["id"], "year_review_2026")
        self.assertEqual(n["cta"], {"label": "Nhìn lại cả năm", "action": "recap", "arg": "2026"})
        self.assertEqual(n["until"], "2027-01-10")
        self.assertEqual(n["max_views"], 3)
        self.assertEqual(notices.year_review_notice(date(2026, 12, 31), 12)["id"], "year_review_2026")

    def test_no_banner_for_a_group_without_evenings_that_year(self):
        self.assertIsNone(notices.year_review_notice(date(2026, 12, 25), 0))

    def test_outside_the_window(self):
        for day in (date(2026, 6, 1), date(2026, 12, 19), date(2027, 1, 11)):
            self.assertIsNone(notices.year_review_window(day))

    def test_pick_orders_by_priority_and_drops_empty(self):
        a = {"id": "b", "priority": 40}
        b = {"id": "a", "priority": 30}
        self.assertEqual(notices.pick([None, a, b]), [b, a])


if __name__ == "__main__":
    unittest.main()
