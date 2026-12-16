"""Hẹn ngày chuyển (12/2026): the pure date helpers. Runs with unittest or pytest."""

import unittest
from datetime import date

import promises


class OptionTests(unittest.TestCase):
    def test_tonight_friday_and_month_end_in_order(self):
        # Wednesday 16/12/2026.
        opts = promises.options(date(2026, 12, 16))
        self.assertEqual([o["key"] for o in opts], ["tonight", "friday", "month_end"])
        self.assertEqual([o["due_on"] for o in opts], ["2026-12-16", "2026-12-18", "2026-12-31"])
        self.assertEqual(opts[1]["day"], "Thứ 6 18/12")

    def test_friday_is_never_today(self):
        opts = promises.options(date(2026, 12, 18))  # a Friday
        self.assertEqual(next(o for o in opts if o["key"] == "friday")["due_on"], "2026-12-25")

    def test_last_day_of_month_moves_to_next_month(self):
        opts = promises.options(date(2026, 12, 31))  # a Thursday
        self.assertEqual([o["due_on"] for o in opts], ["2026-12-31", "2027-01-01", "2027-01-31"])

    def test_same_day_shows_once(self):
        # Wednesday 29/4/2026: the coming Friday is 1/5, the month ends on Thursday 30/4.
        opts = promises.options(date(2026, 4, 29))
        self.assertEqual(len({o["due_on"] for o in opts}), len(opts))
        # Friday 25/9/2026 → next Friday 2/10; month end 30/9 comes first.
        opts = promises.options(date(2026, 9, 25))
        self.assertEqual([o["key"] for o in opts], ["tonight", "month_end", "friday"])
        # Wednesday 27/1/2027 → Friday 29/1 and month end 31/1 are both kept.
        self.assertEqual(len(promises.options(date(2027, 1, 27))), 3)

    def test_parse_due_keeps_today_to_45_days(self):
        today = date(2026, 12, 16)
        self.assertEqual(promises.parse_due("2026-12-16", today), today)
        self.assertEqual(promises.parse_due("2027-01-30", today), date(2027, 1, 30))
        self.assertIsNone(promises.parse_due("2027-01-31", today))
        self.assertIsNone(promises.parse_due("2026-12-15", today))
        self.assertIsNone(promises.parse_due("not a day", today))

    def test_describe_and_latest(self):
        today = date(2026, 12, 16)
        self.assertEqual(promises.describe("2026-12-15", today)["late"], True)
        self.assertEqual(promises.describe("2026-12-16", today)["today"], True)
        self.assertIsNone(promises.describe("", today))
        items = [{"promise": None}, {"promise": {"due_on": "2026-12-18"}}, {"promise": {"due_on": "2026-12-31"}}]
        self.assertEqual(promises.latest(items, today)["due_on"], "2026-12-31")
        self.assertIsNone(promises.latest([{"promise": None}], today))


if __name__ == "__main__":
    unittest.main()
