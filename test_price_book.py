"""Bảng giá của nhóm — pure functions in price_book.py."""

import unittest

import price_book


class PriceBookTest(unittest.TestCase):
    def test_clean_book_empty_or_not_a_dict_is_empty(self):
        self.assertEqual(price_book.clean_book({}), {})
        for raw in (None, "book", [], 0, 3):
            self.assertEqual(price_book.clean_book(raw), {})

    def test_clean_book_bad_values_fall_back_to_defaults(self):
        book = price_book.clean_book({
            "courts": 0,
            "shuttle_mode": "nope",
            "shuttle_price": -5,
            "shuttle_count": price_book.MAX_SHUTTLE_COUNT + 1,
            "parking": "nope",
            "parking_mode": "nope",
            "extra": 1,
        })
        self.assertEqual(book, dict(price_book.DEFAULT_BOOK))

        mixed = price_book.clean_book({
            "courts": 21,
            "shuttle_mode": "buy",
            "shuttle_price": price_book.MAX_SHUTTLE_PRICE + 1,
            "shuttle_count": "6",
            "parking": 8000,
            "parking_mode": "court",
        })
        self.assertEqual(mixed["courts"], price_book.DEFAULT_BOOK["courts"])
        self.assertEqual(mixed["shuttle_mode"], "buy")
        self.assertEqual(mixed["shuttle_price"], price_book.DEFAULT_BOOK["shuttle_price"])
        self.assertEqual(mixed["shuttle_count"], 6)
        self.assertEqual(mixed["parking"], 8000)
        self.assertEqual(mixed["parking_mode"], "court")
        self.assertEqual(set(mixed), set(price_book.DEFAULT_BOOK))

    def test_check_book_rejects_bad_values_in_vietnamese(self):
        courts = f"Số sân phải từ 1 đến {price_book.MAX_COURTS}."
        for courts_value in (0, 21):
            with self.assertRaises(ValueError) as caught:
                price_book.check_book({"courts": courts_value})
            self.assertEqual(str(caught.exception), courts)

        for shuttle_price in (-1, price_book.MAX_SHUTTLE_PRICE + 1):
            with self.assertRaises(ValueError) as caught:
                price_book.check_book({"shuttle_price": shuttle_price})
            self.assertEqual(str(caught.exception), "Giá 1 quả cầu không hợp lệ.")

        with self.assertRaises(ValueError) as caught:
            price_book.check_book({"shuttle_mode": "nope"})
        self.assertEqual(str(caught.exception), "Chọn cầu nhóm lấy ở đâu.")

        with self.assertRaises(ValueError) as caught:
            price_book.check_book({"parking_mode": "nope"})
        self.assertEqual(str(caught.exception), "Chọn cách trả tiền gửi xe.")

        with self.assertRaises(ValueError) as caught:
            price_book.check_book("book")
        self.assertEqual(str(caught.exception), "Bảng giá không hợp lệ.")

    def test_check_book_accepts_numeric_strings(self):
        book = price_book.check_book({
            "courts": "3",
            "shuttle_price": "25000",
            "shuttle_count": "6",
            "parking": "5000",
            "shuttle_mode": "buy",
            "parking_mode": "court",
        })
        self.assertEqual(book["courts"], 3)
        self.assertEqual(book["shuttle_price"], 25000)
        self.assertEqual(book["shuttle_count"], 6)
        self.assertEqual(book["parking"], 5000)
        self.assertEqual(book["shuttle_mode"], "buy")
        self.assertEqual(book["parking_mode"], "court")
        self.assertEqual(price_book.check_book({"courts": "3"})["courts"], 3)

    def test_clean_plan_keeps_only_known_usable_keys(self):
        self.assertEqual(price_book.clean_plan(None), {})
        self.assertEqual(price_book.clean_plan("plan"), {})
        self.assertEqual(
            price_book.clean_plan({
                "court_price": 140000,
                "courts": 3,
                "bogus": 1,
                "shuttle_mode": "nope",
                "parking": 9000,
            }),
            {"courts": 3, "court_price": 140000},
        )
        self.assertEqual(
            price_book.clean_plan({
                "court_price": 0,
                "courts": "2",
                "shuttle_price": -1,
                "shuttle_count": None,
                "parking_mode": "payer",
                "extra": True,
            }),
            {"courts": 2, "parking_mode": "payer"},
        )
        self.assertNotIn("court_price", price_book.clean_plan({"court_price": 0}))
        kept = price_book.clean_plan({"court_price": 150000})
        self.assertEqual(kept, {"court_price": 150000})
        self.assertEqual(set(kept), {"court_price"})
        for key in kept:
            self.assertIn(key, price_book.PLAN_KEYS)

    def test_session_prices_merge_book_and_plan(self):
        book = {
            "courts": 2,
            "shuttle_mode": "buy",
            "shuttle_price": 25000,
            "shuttle_count": 6,
            "parking": 8000,
            "parking_mode": "court",
            "court_price": 999999,
        }
        plan = {"court_price": 140000, "courts": "3", "bogus": 1, "shuttle_mode": "nope"}
        got = price_book.session_prices(book, plan, 3000)
        self.assertEqual(got, {
            "courts": 3,
            "shuttle_mode": "buy",
            "shuttle_price": 25000,
            "shuttle_count": 6,
            "parking_mode": "court",
            "court_price": 140000,
            "court_total": 0,
            "parking": 3000,
            "own": ["court_price", "courts"],
        })
        total = price_book.session_prices(book, {"court_total": 555000, "court_price": 0}, 0)
        self.assertEqual((total["court_total"], total["court_price"], total["own"]), (555000, 0, ["court_total"]))
        no_plan = price_book.session_prices(book, {}, 0)
        self.assertEqual(no_plan["court_price"], 0)
        self.assertEqual(no_plan["parking"], 0)
        self.assertEqual(no_plan["courts"], 2)
        self.assertEqual(no_plan["own"], [])

        negative = price_book.session_prices({}, {"parking_mode": "self"}, -5000)
        self.assertEqual(negative["parking"], 0)
        self.assertEqual(negative["court_price"], 0)
        self.assertEqual(negative["courts"], price_book.DEFAULT_BOOK["courts"])
        self.assertEqual(negative["shuttle_mode"], price_book.DEFAULT_BOOK["shuttle_mode"])
        self.assertEqual(negative["own"], ["parking_mode"])

        untouched = price_book.session_prices({}, {}, 5000)
        for key, value in price_book.DEFAULT_BOOK.items():
            if key == "parking":
                continue
            self.assertEqual(untouched[key], value)
        self.assertEqual(untouched["parking"], 5000)
        self.assertEqual(untouched["court_price"], 0)
        self.assertEqual(untouched["own"], [])


if __name__ == "__main__":
    unittest.main()
