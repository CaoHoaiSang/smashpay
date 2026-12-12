"""Fund outlook (quỹ sắp cạn): sessions left, who runs low, suggested top-ups."""

import unittest

import fund_outlook
from fund_outlook import outlook, round_up, suggest_topup


class FundOutlookTest(unittest.TestCase):
    def test_round_up_to_tidy_transfers(self):
        self.assertEqual(round_up(0), 0)
        self.assertEqual(round_up(-5), 0)
        self.assertEqual(round_up(1), 10_000)
        self.assertEqual(round_up(110_000), 110_000)
        self.assertEqual(round_up(110_001), 120_000)

    def test_sessions_left_and_low_fund(self):
        # Two sessions of 400k shared by four, newest first.
        sessions = [{1: -100_000, 2: -100_000, 3: -100_000, 4: -100_000}] * 2
        balances = {1: 200_000, 2: 100_000, 3: 50_000, 4: 0}
        result = outlook(350_000, balances, sessions)
        self.assertEqual(result["avg_session_cost"], 400_000)
        self.assertEqual(result["sessions_left"], 0)
        self.assertTrue(result["low"])
        members = result["members"]
        self.assertEqual(members[1]["status"], "ok")
        self.assertEqual(members[2]["status"], "ok")  # exactly enough for one more session
        self.assertEqual((members[3]["status"], members[3]["need"]), ("low", 50_000))
        # No set amount: top up to about four sessions.
        self.assertEqual(members[3]["suggest"], 350_000)
        self.assertEqual(members[4]["suggest"], 400_000)
        self.assertEqual(members[1]["suggest"], 0)

        healthy = outlook(2_000_000, {1: 500_000}, sessions)
        self.assertEqual(healthy["sessions_left"], 5)
        self.assertFalse(healthy["low"])

    def test_owing_members_and_the_groups_usual_amount(self):
        sessions = [{1: -60_000, 2: -60_000}, {1: -40_000, 2: -40_000}]
        result = outlook(-30_000, {1: -50_000, 2: 20_000}, sessions, monthly_amount=200_000)
        owing, low = result["members"][1], result["members"][2]
        self.assertEqual(owing["avg_cost"], 50_000)
        self.assertEqual((owing["status"], owing["need"], owing["suggest"]), ("owing", 100_000, 200_000))
        self.assertEqual((low["status"], low["need"], low["suggest"]), ("low", 30_000, 200_000))
        # A debt bigger than the usual amount asks for the debt plus the next session.
        self.assertEqual(suggest_topup(-300_000, 50_000, 200_000), 350_000)

    def test_payers_credits_and_hidden_members(self):
        # Member 3 paid the drinks himself (+), so that session does not count as his cost.
        sessions = [{1: -100_000, 2: -100_000, 3: 60_000}]
        result = outlook(500_000, {1: 300_000, 2: 50_000, 3: 10_000}, sessions, active=[1, 3])
        self.assertEqual(result["members"][3]["avg_cost"], 0)
        self.assertEqual(result["members"][3]["status"], "ok")
        # Hidden member 2 is not nagged about running low (only about a debt).
        self.assertEqual(result["members"][2]["status"], "ok")
        self.assertEqual(result["avg_session_cost"], 200_000)

    def test_no_sessions_yet_means_no_forecast(self):
        result = outlook(400_000, {1: 200_000, 2: -10_000}, [])
        self.assertEqual(result["sessions_counted"], 0)
        self.assertIsNone(result["sessions_left"])
        self.assertFalse(result["low"])
        self.assertEqual(result["members"][2]["status"], "owing")
        self.assertEqual(result["members"][2]["suggest"], 10_000)

    def test_only_recent_sessions_count(self):
        old = [{1: -900_000}] * 10
        new = [{1: -100_000}] * fund_outlook.RECENT_SESSIONS
        self.assertEqual(outlook(0, {1: 0}, new + old)["avg_session_cost"], 100_000)


if __name__ == "__main__":
    unittest.main()
