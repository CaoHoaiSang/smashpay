import unittest

from calculator import calculate_session_summary, session_is_settled


def person(pid, name, payer=None):
    return {"id": pid, "name": name, "payer_member_id": payer}


def by_name(result):
    return {row["name"]: row for row in result["member_summaries"]}


def nets_clear_after_transfers(result):
    balances = {row["member_id"]: row["net"] for row in result["member_summaries"]}
    for transfer in result["transfers"]:
        balances[transfer["from_member_id"]] += transfer["amount"]
        balances[transfer["to_member_id"]] -= transfer["amount"]
    return balances


class CalculatorTests(unittest.TestCase):
    def test_equal_split_and_odd_dong(self):
        people = [person(1, "An"), person(2, "Binh"), person(3, "Chi")]
        result = calculate_session_summary(
            people,
            [{"id": 1, "category": "shuttle", "split_type": "equal_split", "payer_id": 2, "total_amount": 100000, "participant_ids": [1, 2, 3]}],
        )
        rows = by_name(result)
        self.assertEqual([rows["An"]["consumed"], rows["Binh"]["consumed"], rows["Chi"]["consumed"]], [33334, 33333, 33333])
        self.assertEqual(result["total_paid"], result["total_spent"])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_included_parking_one_invoice(self):
        people = [person(i, name) for i, name in enumerate(["An", "Binh", "Chi", "Dung"], start=1)]
        result = calculate_session_summary(
            people,
            [
                {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 260000, "participant_ids": [1, 2, 3, 4]},
                {"id": 2, "category": "parking", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]},
            ],
        )
        self.assertEqual(result["total_spent"], 260000)
        self.assertEqual(result["total_paid"], 260000)
        self.assertEqual(result["expense_computed_totals"][1], 240000)
        self.assertEqual(result["expense_meta"][1]["invoice_total"], 260000)
        self.assertEqual(result["expense_meta"][1]["parking_deducted"], 20000)
        self.assertEqual(result["expense_computed_totals"][2], 20000)
        self.assertEqual(by_name(result)["An"]["breakdown"]["court"], 60000)
        self.assertEqual(by_name(result)["An"]["breakdown"]["parking"], 5000)
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_removed_parker_does_not_leave_a_gap(self):
        people = [person(1, "An"), person(2, "Binh"), person(3, "Chi")]
        result = calculate_session_summary(
            people,
            [
                {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 200000, "participant_ids": [1, 2, 3, 4]},
                {"id": 2, "category": "parking", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]},
            ],
        )
        self.assertEqual(result["total_paid"], 200000)
        self.assertEqual(result["total_spent"], 200000)
        self.assertEqual(result["warnings"], [])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_parking_peels_across_later_court_invoices(self):
        people = [person(i, name) for i, name in enumerate(["An", "Binh", "Chi", "Dung"], start=1)]
        result = calculate_session_summary(
            people,
            [
                {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 10000, "participant_ids": [1, 2, 3, 4]},
                {"id": 2, "category": "court", "split_type": "equal_split", "payer_id": 2, "total_amount": 200000, "participant_ids": [1, 2, 3, 4]},
                {"id": 3, "category": "parking", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]},
            ],
        )
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["expense_meta"][1]["parking_deducted"], 10000)
        self.assertEqual(result["expense_meta"][2]["parking_deducted"], 10000)
        self.assertEqual(result["expense_computed_totals"][2], 190000)
        self.assertEqual(result["total_paid"], result["total_spent"])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_parking_above_every_court_invoice_is_capped(self):
        people = [person(i, name) for i, name in enumerate(["An", "Binh", "Chi", "Dung"], start=1)]
        result = calculate_session_summary(
            people,
            [
                {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 10000, "participant_ids": [1, 2, 3, 4]},
                {"id": 2, "category": "parking", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]},
            ],
        )
        self.assertEqual(result["total_paid"], 10000)
        self.assertEqual(result["total_spent"], 10000)
        self.assertEqual(result["expense_computed_totals"][2], 10000)
        self.assertEqual(result["expense_meta"][2]["parking_unfunded"], 10000)
        self.assertTrue(result["warnings"])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_included_parking_without_court_stays_visible_debt(self):
        people = [person(i, name) for i, name in enumerate(["An", "Binh", "Chi", "Dung"], start=1)]
        result = calculate_session_summary(
            people,
            [{"id": 3, "category": "parking", "split_type": "parking", "parking_mode": "included_in_court", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]}],
        )
        self.assertEqual(result["transfers"], [])
        self.assertEqual(sorted(row["net"] for row in result["member_summaries"]), [-5000, -5000, -5000, -5000])
        self.assertEqual(result["expense_meta"][3]["parking_unmatched"], 1)
        self.assertTrue(result["warnings"])

    def test_zero_parking_fee_stays_zero(self):
        people = [person(1, "An"), person(2, "Binh")]
        result = calculate_session_summary(
            people,
            [{"id": 1, "category": "parking", "split_type": "parking", "payer_id": 1, "parking_mode": "separate_payer", "unit_fee": 0, "participant_ids": [1, 2]}],
        )
        self.assertEqual(result["total_spent"], 0)
        self.assertEqual(result["total_paid"], 0)
        self.assertEqual(by_name(result)["An"]["breakdown"]["parking"], 0)

    def test_chain_rolls_to_final_payer_regardless_of_name_order(self):
        expense = [{"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 4, "total_amount": 120000, "participant_ids": [1, 2, 3]}]
        early_root = calculate_session_summary(
            [person(1, "An", payer=2), person(2, "Binh", payer=3), person(3, "Chi"), person(4, "Dung")],
            expense,
        )
        late_root = calculate_session_summary(
            [person(1, "An"), person(2, "Binh", payer=1), person(3, "Chi", payer=2), person(4, "Dung")],
            expense,
        )
        self.assertEqual(by_name(early_root)["Chi"]["net"], -120000)
        self.assertEqual(by_name(early_root)["An"]["net"], 0)
        self.assertEqual(by_name(early_root)["An"]["paid_by_name"], "Chi")
        self.assertEqual(by_name(late_root)["An"]["net"], -120000)
        self.assertEqual(by_name(late_root)["Binh"]["net"], 0)
        self.assertEqual(by_name(late_root)["Chi"]["paid_by_name"], "An")
        self.assertCountEqual(by_name(late_root)["An"]["paid_for_names"], ["Binh", "Chi"])
        self.assertEqual(early_root["transfers"], [{"from_member_id": 3, "to_member_id": 4, "amount": 120000}])
        self.assertEqual(late_root["transfers"], [{"from_member_id": 1, "to_member_id": 4, "amount": 120000}])

    def test_cycle_keeps_each_balance(self):
        result = calculate_session_summary(
            [person(1, "An", payer=2), person(2, "Binh", payer=1)],
            [{"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 100000, "participant_ids": [1, 2]}],
        )
        rows = by_name(result)
        self.assertTrue(rows["An"]["couple_cycle"])
        self.assertTrue(rows["Binh"]["couple_cycle"])
        self.assertEqual(rows["An"]["net"], 50000)
        self.assertEqual(rows["Binh"]["net"], -50000)
        self.assertEqual(result["transfers"], [{"from_member_id": 2, "to_member_id": 1, "amount": 50000}])
        self.assertTrue(any("vòng" in warning for warning in result["warnings"]))

    def test_one_payer_for_several_people_still_closes(self):
        result = calculate_session_summary(
            [person(1, "An"), person(2, "Binh", payer=1), person(3, "Chi", payer=1)],
            [{"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 3, "total_amount": 90000, "participant_ids": [1, 2, 3]}],
        )
        rows = by_name(result)
        self.assertEqual(rows["An"]["net"], 0)
        self.assertEqual(rows["Binh"]["net"], 0)
        self.assertEqual(rows["Chi"]["net"], 0)
        self.assertEqual(rows["Chi"]["raw_net"], 60000)
        self.assertEqual(result["transfers"], [])

    def test_removing_someone_keeps_invoice_rules(self):
        people = [person(1, "An"), person(2, "Binh"), person(3, "Chi")]
        court = calculate_session_summary(
            people,
            [{"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 200000, "participant_ids": [1, 2, 3, 4]}],
        )
        snack = calculate_session_summary(
            people,
            [{"id": 1, "category": "snack", "split_type": "itemized", "payer_id": 1, "items": [{"amount": 20000, "pricing_mode": "per_person", "participant_ids": [1, 2, 3, 4]}]}],
        )
        parking = calculate_session_summary(
            people,
            [{"id": 1, "category": "parking", "split_type": "parking", "payer_id": 3, "parking_mode": "separate_payer", "unit_fee": 5000, "participant_ids": [1, 2, 3, 4]}],
        )
        self.assertEqual(court["total_spent"], 200000)
        self.assertEqual(snack["total_spent"], 60000)
        self.assertEqual(parking["total_spent"], 15000)
        self.assertEqual(parking["total_paid"], 15000)

    def test_session_settled_requires_paid_transfers_and_no_leftover(self):
        balanced = [{"net": -180000}, {"net": 180000}]
        owed = [{"net": -5000}, {"net": -5000}]
        paid = [{"is_paid": 1}]
        unpaid = [{"is_paid": 0}]
        self.assertFalse(session_is_settled(balanced, []))
        self.assertFalse(session_is_settled(owed, []))
        self.assertFalse(session_is_settled(balanced, unpaid))
        self.assertFalse(session_is_settled(owed, paid))
        self.assertTrue(session_is_settled(balanced, paid))


def guest(pid, name):
    return {"id": pid, "name": name, "payer_member_id": None, "is_regular": 0}


class PrepaymentTests(unittest.TestCase):
    """Cọc giữ chỗ: money handed over before the session counts toward what you owe."""

    court = [{"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 300000, "participant_ids": [1, 2, 3]}]

    def test_deposit_to_the_court_payer_lowers_the_transfer(self):
        people = [person(1, "Hoang"), person(2, "An"), person(3, "Binh")]
        result = calculate_session_summary(people, self.court, prepayments=[{"from_member_id": 2, "to_member_id": 1, "amount": 50000}])
        rows = by_name(result)
        self.assertEqual(rows["An"]["net"], -50000)
        self.assertEqual(rows["An"]["prepaid_out"], 50000)
        self.assertEqual(rows["Hoang"]["prepaid_in"], 50000)
        self.assertEqual(rows["An"]["consumed"], 100000)  # the share itself does not change
        self.assertEqual(result["total_spent"], 300000)
        self.assertEqual(sum(r["net"] for r in result["member_summaries"]), 0)
        self.assertIn({"from_member_id": 2, "to_member_id": 1, "amount": 50000}, result["transfers"])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_deposit_held_by_someone_else_is_passed_on(self):
        # Binh collected the deposit but Hoang paid the court: Binh passes it on.
        people = [person(1, "Hoang"), person(2, "An"), person(3, "Binh")]
        result = calculate_session_summary(people, self.court, prepayments=[{"from_member_id": 2, "to_member_id": 3, "amount": 100000}])
        rows = by_name(result)
        self.assertEqual(rows["An"]["net"], 0)
        self.assertEqual(rows["Binh"]["net"], -200000)
        self.assertEqual(result["transfers"], [{"from_member_id": 3, "to_member_id": 1, "amount": 200000}])

    def test_deposit_larger_than_the_share_comes_back(self):
        people = [person(1, "Hoang"), person(2, "An"), person(3, "Binh")]
        result = calculate_session_summary(people, self.court, prepayments=[{"from_member_id": 2, "to_member_id": 1, "amount": 150000}])
        self.assertEqual(by_name(result)["An"]["net"], 50000)
        # An gets the extra 50.000đ back (here straight from Binh, who still owes the court).
        self.assertEqual(sum(t["amount"] for t in result["transfers"] if t["to_member_id"] == 2), 50000)
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_deposit_of_someone_not_in_the_session_is_ignored_with_a_warning(self):
        people = [person(1, "Hoang"), person(2, "An"), person(3, "Binh")]
        result = calculate_session_summary(people, self.court, prepayments=[{"from_member_id": 9, "to_member_id": 1, "amount": 50000}])
        self.assertEqual(by_name(result)["Hoang"]["prepaid_in"], 0)
        self.assertEqual(sum(r["net"] for r in result["member_summaries"]), 0)
        self.assertTrue(any("cọc" in w for w in result["warnings"]))

    def test_no_prepayments_keeps_the_old_result(self):
        people = [person(1, "Hoang"), person(2, "An"), person(3, "Binh")]
        plain = calculate_session_summary(people, self.court)
        self.assertEqual(plain["transfers"], calculate_session_summary(people, self.court, prepayments=[])["transfers"])
        self.assertEqual({r["prepaid_out"] for r in plain["member_summaries"]}, {0})


class GuestFeeTests(unittest.TestCase):
    """Drop-in players pay a fixed price for court + shuttles; regulars share the rest."""

    def court_and_shuttle(self, ids):
        return [
            {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 240000, "participant_ids": ids},
            {"id": 2, "category": "shuttle", "split_type": "equal_split", "payer_id": 1, "total_amount": 60000, "participant_ids": ids},
        ]

    def test_without_fee_everyone_splits_evenly(self):
        people = [person(1, "An"), person(2, "Binh"), guest(3, "Khach")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2, 3]))
        self.assertEqual([r["consumed"] for r in result["member_summaries"]], [100000, 100000, 100000])
        self.assertFalse(result["guest_fee"]["applied"])

    def test_guest_pays_fixed_price_and_regulars_share_the_rest(self):
        people = [person(1, "An"), person(2, "Binh"), guest(3, "Khach")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2, 3]), guest_fee=120000)
        rows = by_name(result)
        self.assertEqual(rows["Khach"]["consumed"], 120000)
        self.assertEqual(rows["An"]["consumed"], 90000)
        self.assertEqual(rows["Binh"]["consumed"], 90000)
        # category mix is kept: 4/5 court, 1/5 shuttle
        self.assertEqual(rows["Khach"]["breakdown"]["court"], 96000)
        self.assertEqual(rows["Khach"]["breakdown"]["shuttle"], 24000)
        self.assertEqual(sum(r["consumed"] for r in result["member_summaries"]), result["total_spent"])
        self.assertTrue(rows["Khach"]["is_guest"])
        self.assertFalse(rows["An"]["is_guest"])
        self.assertEqual(result["guest_fee"]["per_guest"], 120000)
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})

    def test_cheaper_guest_price_raises_regular_shares(self):
        people = [person(1, "An"), person(2, "Binh"), guest(3, "Khach")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2, 3]), guest_fee=50000)
        rows = by_name(result)
        self.assertEqual(rows["Khach"]["consumed"], 50000)
        self.assertEqual(rows["An"]["consumed"] + rows["Binh"]["consumed"], 250000)

    def test_drinks_and_parking_are_not_part_of_the_guest_price(self):
        people = [person(1, "An"), person(2, "Binh"), guest(3, "Khach")]
        expenses = self.court_and_shuttle([1, 2, 3]) + [
            {"id": 3, "category": "drink", "split_type": "equal_split", "payer_id": 2, "total_amount": 30000, "participant_ids": [1, 2, 3]},
            {"id": 4, "category": "parking", "split_type": "parking", "parking_mode": "separate_payer", "payer_id": 2, "unit_fee": 5000, "participant_ids": [1, 2, 3]},
        ]
        result = calculate_session_summary(people, expenses, guest_fee=120000)
        rows = by_name(result)
        self.assertEqual(rows["Khach"]["consumed"], 120000 + 10000 + 5000)
        self.assertEqual(rows["Khach"]["breakdown"]["drink"], 10000)
        self.assertEqual(sum(r["consumed"] for r in result["member_summaries"]), result["total_spent"])

    def test_guest_price_is_capped_at_the_pool(self):
        people = [person(1, "An"), guest(2, "K1"), guest(3, "K2")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2, 3]), guest_fee=200000)
        rows = by_name(result)
        self.assertEqual(rows["K1"]["consumed"] + rows["K2"]["consumed"], 300000)
        self.assertEqual(rows["An"]["consumed"], 0)
        self.assertTrue(any("vượt" in w for w in result["warnings"]))

    def test_only_guests_keeps_even_split(self):
        people = [guest(1, "K1"), guest(2, "K2")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2]), guest_fee=50000)
        self.assertEqual([r["consumed"] for r in result["member_summaries"]], [150000, 150000])
        self.assertFalse(result["guest_fee"]["applied"])
        self.assertTrue(result["warnings"])

    def test_guest_left_out_of_court_is_not_charged(self):
        people = [person(1, "An"), person(2, "Binh"), guest(3, "Khach")]
        result = calculate_session_summary(people, self.court_and_shuttle([1, 2]), guest_fee=120000)
        rows = by_name(result)
        self.assertEqual(rows["Khach"]["consumed"], 0)
        self.assertEqual(rows["An"]["consumed"], 150000)

    def test_odd_amounts_still_add_up(self):
        people = [person(1, "An"), person(2, "Binh"), person(4, "Dung"), guest(3, "Khach")]
        expenses = [
            {"id": 1, "category": "court", "split_type": "equal_split", "payer_id": 1, "total_amount": 233333, "participant_ids": [1, 2, 3, 4]},
            {"id": 2, "category": "shuttle", "split_type": "equal_split", "payer_id": 2, "total_amount": 77777, "participant_ids": [1, 2, 3, 4]},
        ]
        result = calculate_session_summary(people, expenses, guest_fee=70000)
        rows = by_name(result)
        self.assertEqual(rows["Khach"]["consumed"], 70000)
        self.assertEqual(sum(r["consumed"] for r in result["member_summaries"]), 311110)
        for row in result["member_summaries"]:
            self.assertEqual(sum(row["breakdown"].values()), row["consumed"])
        self.assertEqual(set(nets_clear_after_transfers(result).values()), {0})


if __name__ == "__main__":
    unittest.main()
