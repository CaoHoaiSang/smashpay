"""notices.py: which notices apply today, by the Vietnam calendar."""
import unittest
from datetime import date, datetime, timedelta, timezone

import lunar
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




class LunarCalendarTests(unittest.TestCase):
    """Hồ Ngọc Đức's algorithm at UTC+7 against the table in the handoff doc."""

    def test_table_2027_and_2028(self):
        table = {
            (1, 1): (date(2027, 2, 6), date(2028, 1, 26)),  # Tết
            (1, 15): (date(2027, 2, 20), date(2028, 2, 9)),  # Rằm tháng Giêng
            (3, 10): (date(2027, 4, 16), date(2028, 4, 4)),  # Giỗ Tổ
            (8, 15): (date(2027, 9, 15), date(2028, 10, 3)),  # Trung thu
        }
        for (month, day), (y2027, y2028) in table.items():
            self.assertEqual(lunar.lunar_to_solar(day, month, 2027), y2027)
            self.assertEqual(lunar.lunar_to_solar(day, month, 2028), y2028)

    def test_vietnam_time_zone_not_china(self):
        # Tết 2007: 17/2 in Vietnam, 18/2 with a Chinese (UTC+8) calendar.
        self.assertEqual(lunar.lunar_to_solar(1, 1, 2007), date(2007, 2, 17))
        self.assertEqual(lunar.lunar_to_solar(1, 1, 2007, tz=8), date(2007, 2, 18))

    def test_round_trip_and_leap_month(self):
        self.assertEqual(lunar.solar_to_lunar(date(2027, 2, 6)), (1, 1, 2027, False))
        # 2025 (Ất Tỵ) has a leap 6th month: nhuận 6 starts 25/7/2025.
        self.assertEqual(lunar.lunar_to_solar(1, 6, 2025, leap=True), date(2025, 7, 25))
        self.assertIsNone(lunar.lunar_to_solar(1, 5, 2025, leap=True))
        for day in (date(2026, 12, 13), date(2025, 8, 1), date(2028, 1, 26)):
            d, m, y, leap = lunar.solar_to_lunar(day)
            self.assertEqual(lunar.lunar_to_solar(d, m, y, leap), day)


class OccasionTests(unittest.TestCase):
    def ids(self, today, role="member", rows=None):
        return [n["id"] for n in notices.occasion_notices(today, "CLB Test", role, rows)]

    def test_noel_22_to_25_december(self):
        self.assertNotIn("noel-2026", self.ids(date(2026, 12, 21)))
        for day in (22, 23, 24, 25):
            self.assertIn("noel-2026", self.ids(date(2026, 12, day)))
        self.assertNotIn("noel-2026", self.ids(date(2026, 12, 26)))

    def test_new_year_30_december_to_2_january_with_zalo_line(self):
        self.assertNotIn("new-year-2027", self.ids(date(2026, 12, 29)))
        found = notices.occasion_notices(date(2026, 12, 30), "CLB Test", "member")
        new_year = next(n for n in found if n["id"] == "new-year-2027")
        self.assertEqual(new_year["title"], "Chào 2027! 🎆")
        self.assertIn("CLB Test", new_year["body"])
        self.assertIn("2027", new_year["zalo_line"])
        self.assertIn("new-year-2027", self.ids(date(2027, 1, 2)))
        self.assertNotIn("new-year-2027", self.ids(date(2027, 1, 3)))

    def test_rules_banner_from_28_december_to_10_january(self):
        self.assertNotIn("luat-3x15-2026", self.ids(date(2026, 12, 27)))
        self.assertIn("luat-3x15-2026", self.ids(date(2026, 12, 28)))
        self.assertIn("luat-3x15-2026", self.ids(date(2027, 1, 10)))
        self.assertNotIn("luat-3x15-2026", self.ids(date(2027, 1, 11)))

    def test_one_more_line_is_one_more_occasion(self):
        rows = [
            {"id": "tet", "kind": "greeting", "date": {"lunar": [1, 1]}, "show_from": 0, "show_to": 8, "title": "Chúc mừng năm mới {group}!"},
            {"id": "chu-nhom", "date": {"solar": [4, 13]}, "show_to": 2, "audience": "owner", "title": "Nghỉ 3 ngày"},
            {"id": "tat", "date": {"solar": [6, 1]}, "enabled": False, "title": "x"},
            {"id": "hong", "date": {"solar": [2, 30]}, "title": "ngày không có thật"},
        ]
        self.assertEqual(self.ids(date(2027, 2, 14), rows=rows), ["tet-2027"])
        self.assertEqual(self.ids(date(2027, 2, 15), rows=rows), [])
        self.assertEqual(self.ids(date(2027, 4, 14), rows=rows), [])
        self.assertEqual(self.ids(date(2027, 4, 14), role="owner", rows=rows), ["chu-nhom-2027"])
        self.assertEqual(self.ids(date(2027, 6, 1), rows=rows), [])
        tet = notices.occasion_notices(date(2027, 2, 6), "CLB Test", "member", rows)[0]
        self.assertEqual((tet["title"], tet["priority"], tet["max_views"]), ("Chúc mừng năm mới CLB Test!", notices.PRIORITY_GREETING, 3))

    def test_tet_season_2027(self):
        self.assertEqual(self.ids(date(2027, 1, 29)), [])
        hint = next(n for n in notices.occasion_notices(date(2027, 1, 30), "CLB Test", "member") if n["id"] == "tat-nien-2027")
        self.assertEqual((hint["place"], hint["suggest_title"]), ("session_create", "Tất niên 2027"))
        self.assertIn("tat-nien-2027", self.ids(date(2027, 2, 5)))
        self.assertNotIn("tat-nien-2027", self.ids(date(2027, 2, 6)))
        tet = next(n for n in notices.occasion_notices(date(2027, 2, 6), "CLB Test", "member") if n["id"] == "tet-2027")
        self.assertIn("Đinh Mùi", tet["body"])
        self.assertIn("tet-2027", self.ids(date(2027, 2, 14)))
        self.assertNotIn("tet-2027", self.ids(date(2027, 2, 15)))
        self.assertEqual(notices.can_chi(2028), "Mậu Thân")

    def test_pause_weekly_sheets_only_for_owners_with_one(self):
        day = date(2027, 2, 2)
        self.assertNotIn("nghi-tet-2027", self.ids(day, role="owner"))
        owner = [n["id"] for n in notices.occasion_notices(day, "CLB", "owner", facts={"weekly_signups": True})]
        member = [n["id"] for n in notices.occasion_notices(day, "CLB", "member", facts={"weekly_signups": True})]
        self.assertIn("nghi-tet-2027", owner)
        self.assertNotIn("nghi-tet-2027", member)
        self.assertNotIn("nghi-tet-2027", self.ids(date(2027, 1, 31), role="owner"))

    def test_only_one_occasion_when_valentine_falls_in_tet(self):
        on_14 = self.ids(date(2027, 2, 14))
        self.assertIn("tet-2027", on_14)
        self.assertNotIn("valentine-2027", on_14)
        self.assertEqual(self.ids(date(2028, 2, 14)), ["valentine-2028"])

    def test_rest_of_2027(self):
        expect = {
            date(2027, 3, 7): "phu-nu-8-3-2027",
            date(2027, 4, 30): "le-30-4-2027",
            date(2027, 9, 2): "quoc-khanh-2027",
            date(2027, 9, 13): "trung-thu-2027",
            date(2027, 10, 19): "phu-nu-vn-2027",
            date(2027, 11, 20): "nha-giao-2027",
        }
        for day, occasion in expect.items():
            self.assertIn(occasion, self.ids(day), day)
        for day in (date(2027, 4, 13), date(2027, 4, 27), date(2027, 8, 30)):
            self.assertEqual(self.ids(day), [], day)  # suggestions to organise are for the owner
            self.assertEqual(len(self.ids(day, role="owner")), 1, day)
        self.assertIn("trung-thu-buoi-2027", self.ids(date(2027, 9, 15)))
        self.assertNotIn("trung-thu-2027", self.ids(date(2027, 9, 16)))

    def test_priority_order_moment_before_news_before_greeting(self):
        listed = notices.pick(
            notices.occasion_notices(date(2026, 12, 30), "CLB", "member")
            + [notices.year_review_notice(date(2026, 12, 30), 4)]
        )
        self.assertEqual([n["id"] for n in listed], ["year_review_2026", "luat-3x15-2026", "new-year-2027"])

    def test_holdout_is_stable_and_about_ten_percent(self):
        held = [g for g in range(1, 2001) if notices.in_holdout(g)]
        self.assertTrue(150 <= len(held) <= 250, len(held))
        self.assertEqual(held[:5], [g for g in range(1, 2001) if notices.in_holdout(g)][:5])
        self.assertFalse(any(notices.in_holdout(g, percent=0) for g in range(1, 200)))


if __name__ == "__main__":
    unittest.main()
