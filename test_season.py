"""Đợt 4.4–4.5: Buổi Khai xuân (lì xì, badge, PRO month, lucky spin) and Tích cầu."""

import os
import tempfile
import unittest
from datetime import date, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-season-")

import khai_xuan
import shuttle_points as sp


class KhaiXuanTests(unittest.TestCase):
    def test_seasons_from_config_and_lunar_calendar(self):
        seasons = khai_xuan.load_seasons()
        by_year = {s["year"]: s for s in seasons}
        self.assertEqual((by_year[2027]["from"], by_year[2027]["to"]), (date(2027, 2, 6), date(2027, 2, 20)))
        # 2028 has no dates in the file: mùng 1 and Rằm come from the Vietnamese lunar calendar.
        self.assertEqual((by_year[2028]["from"], by_year[2028]["to"]), (date(2028, 1, 26), date(2028, 2, 9)))
        self.assertIsNone(khai_xuan.season_on(date(2027, 2, 21), seasons))
        self.assertEqual(khai_xuan.season_on(date(2027, 2, 20), seasons)["year"], 2027)
        # The badge stays until the next Tết.
        self.assertEqual(khai_xuan.badge_season(date(2027, 12, 31), seasons)["year"], 2027)
        self.assertEqual(khai_xuan.badge_season(date(2028, 1, 26), seasons)["year"], 2028)
        self.assertIsNone(khai_xuan.badge_season(date(2027, 2, 5), seasons))

    def test_gift_is_exactly_one_month(self):
        self.assertEqual(khai_xuan.gift_until(date(2027, 2, 8), "", 1), "2027-03-07")
        self.assertEqual(khai_xuan.gift_until(date(2027, 1, 31), "", 1), "2027-02-27")
        # Already on PRO until 10/3: the same number of days (28) is added to its end.
        self.assertEqual(khai_xuan.gift_until(date(2027, 2, 8), "2027-03-10", 1), "2027-04-07")
        # An expired plan counts from today.
        self.assertEqual(khai_xuan.gift_until(date(2027, 2, 8), "2027-01-01", 1), "2027-03-07")

    def test_lixi_is_stable_and_has_no_money(self):
        season = khai_xuan.load_seasons()[0]
        a = khai_xuan.lixi(season, 10, 3)
        self.assertEqual(a, khai_xuan.lixi(season, 10, 3))
        self.assertIn(a["title"], season["titles"])
        self.assertIn(a["greeting"], season["greetings"])
        for text in season["greetings"] + season["titles"]:
            self.assertNotRegex(text, r"\d+\.?\d*\s*(đ|k\b|nghìn|triệu)")

    def test_partner_prize_needs_the_switch_and_a_full_entry(self):
        season = {**khai_xuan.load_seasons()[0], "lucky_prize": {"label": "Giảm 10% ống cầu", "code": "KX27", "url": "javascript:x"}}
        self.assertIsNone(khai_xuan.lucky_prize(season, False))
        prize = khai_xuan.lucky_prize(season, True)
        self.assertEqual(prize["code"], "KX27")
        self.assertEqual(prize["url"], "")
        self.assertIsNone(khai_xuan.lucky_prize(khai_xuan.load_seasons()[0], True))


def _s(sid, day, players=4, settled=True, devices=4):
    return {"id": sid, "day": day, "settled": settled, "players": list(range(1, players + 1)), "devices": devices}


class ShuttlePointsTests(unittest.TestCase):
    def test_only_paid_sessions_of_four_or_more_count_two_per_week(self):
        week = [_s(1, date(2027, 3, 1)), _s(2, date(2027, 3, 2)), _s(3, date(2027, 3, 3)), _s(4, date(2027, 3, 7))]
        others = [_s(5, date(2027, 3, 8), players=3), _s(6, date(2027, 3, 9), settled=False), _s(7, date(2027, 3, 10))]
        counted = sp.counted_sessions(week + others)
        self.assertEqual([s["id"] for s in counted], [1, 2, 7])

    def test_khai_xuan_counts_double_and_there_is_no_random_extra(self):
        counted = sp.counted_sessions([_s(1, date(2027, 2, 8)), _s(2, date(2027, 2, 16))], double_ids=[1])
        self.assertEqual([s["points"] for s in counted], [2, 1])
        self.assertFalse(hasattr(sp, "extra_roll"))

    def test_a_session_needs_four_qr_checkins_from_different_phones(self):
        sessions = [_s(1, date(2027, 3, 1), devices=3), _s(2, date(2027, 3, 2), devices=4), _s(3, date(2027, 3, 3), players=6, devices=0)]
        self.assertEqual([s["id"] for s in sp.counted_sessions(sessions)], [2])

    def test_shuttles_wait_fourteen_days_and_the_welcome_gift_comes_with_the_first_session(self):
        self.assertEqual(sp.tally([])["gift"], 0)
        counted = sp.counted_sessions([_s(1, date(2027, 3, 1)), _s(2, date(2027, 3, 20))])
        total = sp.tally(counted, today=date(2027, 3, 25))
        self.assertEqual((total["total"], total["waiting"], total["gift"]), (4, 1, sp.WELCOME))
        p = sp.progress(total["total"], 0, total["waiting"])
        self.assertEqual((p["available"], p["waiting"]), (3, 1))

    def test_each_recent_session_says_why_it_does_or_does_not_count(self):
        today = date(2027, 3, 25)
        sessions = [
            _s(1, date(2027, 3, 1)),
            _s(2, date(2027, 3, 2)),
            _s(3, date(2027, 3, 3)),  # third that week
            _s(4, date(2027, 3, 16), devices=2),
            _s(5, date(2027, 3, 17), settled=False),
            _s(6, date(2027, 3, 20)),
            _s(7, date(2027, 3, 30)),  # not played yet
        ]
        counted = sp.counted_sessions(sessions)
        got = {r["session_id"]: r["status"] for r in sp.statuses(sessions, counted, today, limit=10)}
        self.assertEqual(got, {6: "waiting", 5: "unpaid", 4: "need_checkins", 3: "week_full", 2: "counted", 1: "counted"})

    def test_people_shares_add_up_to_the_group_total(self):
        sessions = [_s(i, date(2027, 3, 1) + timedelta(days=7 * i), players=3 + i % 4) for i in range(1, 9)]
        counted = sp.counted_sessions(sessions, double_ids=[2])
        total = sp.tally(counted, referrals=1)
        self.assertEqual(total["gift"], sp.WELCOME + sp.REFERRAL_BONUS)
        self.assertEqual(sum(total["by_member_milli"].values()) + total["gift"] * sp.MILLI, total["total"] * sp.MILLI)
        self.assertEqual(sp.split_milli(1000, [3, 1, 2]), {1: 334, 2: 333, 3: 333})

    def test_points_start_with_the_feature(self):
        old = [_s(1, date(2026, 11, 2)), _s(2, date(2026, 12, 28))]
        counted = sp.counted_sessions(old + [_s(3, date(2027, 1, 4))], start=date(2027, 1, 1))
        self.assertEqual([s["id"] for s in counted], [3])

    def test_progress_to_the_next_tube(self):
        self.assertEqual(sp.progress(4, 0)["left"], 2)
        self.assertEqual(sp.progress(4, 0)["next_tube"], 6)
        p = sp.progress(8, 0)
        self.assertEqual((p["next_tube"], p["left"], p["can_redeem"]), (12, 3, [6]))
        self.assertEqual(sp.progress(13, 6)["available"], 7)


if __name__ == "__main__":
    unittest.main()
