import unittest

from shuttle_stock import allocate, cost_of_first, estimate, usage_amount


class ShuttleStockTest(unittest.TestCase):
    def test_a_used_up_tube_adds_up_to_its_price(self):
        # 265.000đ for 12 shuttles is not a whole number per shuttle.
        price, per = 265000, 12
        used, paid = 0, 0
        for n in (5, 4, 3):
            paid += usage_amount(used, n, price, per)
            used += n
        self.assertEqual(paid, price)
        self.assertEqual(cost_of_first(12, price, per), price)
        self.assertEqual(usage_amount(0, 1, price, per), 22083)

    def test_oldest_batch_first_and_split_across_batches(self):
        available = [
            {"id": 1, "remaining": 3, "used_before": 9, "price_per_tube": 240000, "per_tube": 12, "payer_id": 7},
            {"id": 2, "remaining": 24, "used_before": 0, "price_per_tube": 300000, "per_tube": 12, "payer_id": 8},
        ]
        lines = allocate(available, 5)
        self.assertEqual([(l["batch_id"], l["count"], l["payer_id"]) for l in lines], [(1, 3, 7), (2, 2, 8)])
        self.assertEqual(lines[0]["amount"], 60000)
        self.assertEqual(lines[1]["amount"], 50000)
        self.assertEqual(allocate(available, 0), [])
        with self.assertRaises(ValueError):
            allocate(available, 28)

    def test_estimate_and_low_stock(self):
        self.assertEqual(estimate(30, [6, 6, 8, 0])["sessions_left"], 4)
        self.assertFalse(estimate(30, [6, 6, 8])["low"])
        self.assertTrue(estimate(6, [6, 6, 8])["low"])
        fresh = estimate(24, [])
        self.assertIsNone(fresh["avg_per_session"])
        self.assertFalse(fresh["low"])
        self.assertTrue(estimate(4, [])["low"])


if __name__ == "__main__":
    unittest.main()
