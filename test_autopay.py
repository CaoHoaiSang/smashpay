"""Pure parts of 'Tự đánh dấu khi tiền về' (autopay.py)."""

import hashlib
import hmac
import unittest

from autopay import check_auth, cover_oldest, find_codes, new_code, note_with_code, parse_amount, same_account


class CodeTests(unittest.TestCase):
    def test_codes_are_found_however_the_bank_writes_the_note(self):
        self.assertRegex(new_code(), r"^SP\d{8}$")
        self.assertEqual(find_codes("SP12345678 LAN CHUYEN TU"), ["SP12345678"])
        self.assertEqual(find_codes("MBVCB.123.sp12345678lan chuyen"), ["SP12345678"])
        self.assertEqual(find_codes("SP12345678", "SP12345678 LAN SP87654321"), ["SP12345678", "SP87654321"])
        self.assertEqual(find_codes("SP123456789 too long", "SP1234567 too short", None, ""), [])

    def test_note_keeps_the_code_first(self):
        self.assertEqual(note_with_code("SP12345678", "Cau long 12/12 Lan chuyen Tu", 25), "SP12345678 Cau long 12/12")
        self.assertEqual(note_with_code(None, "QUY3 MINH"), "QUY3 MINH")

    def test_amounts(self):
        self.assertEqual(parse_amount("120000"), 120000)
        self.assertEqual(parse_amount(99999.6), 100000)
        self.assertEqual(parse_amount(-5), 0)
        self.assertEqual(parse_amount("abc"), 0)


class AuthTests(unittest.TestCase):
    KEY = "k" * 32

    def test_api_key_header(self):
        self.assertTrue(check_auth(self.KEY, f"Apikey {self.KEY}", None, None, b"{}", 0))
        self.assertTrue(check_auth(self.KEY, f"apikey  {self.KEY} ", None, None, b"{}", 0))
        self.assertFalse(check_auth(self.KEY, "Apikey wrong", None, None, b"{}", 0))
        self.assertFalse(check_auth(self.KEY, None, None, None, b"{}", 0))
        self.assertFalse(check_auth("", "Apikey ", None, None, b"{}", 0))

    def test_hmac_signature_and_its_time_window(self):
        body = b'{"id":1}'
        sig = hmac.new(self.KEY.encode(), b"1700000000." + body, hashlib.sha256).hexdigest()
        self.assertTrue(check_auth(self.KEY, None, f"sha256={sig}", "1700000000", body, 1700000100))
        self.assertFalse(check_auth(self.KEY, None, f"sha256={sig}", "1700000000", body, 1700000400))
        self.assertFalse(check_auth(self.KEY, None, f"sha256={sig}", "1700000000", b'{"id":2}', 1700000000))
        self.assertFalse(check_auth(self.KEY, None, f"sha256={sig}", "not-a-time", body, 1700000000))


class CoverTests(unittest.TestCase):
    def test_oldest_first_and_never_skips_an_older_debt(self):
        items = [(1, 100000), (2, 80000), (3, 20000)]
        self.assertEqual(cover_oldest(items, 150000), ([1], 100000))
        self.assertEqual(cover_oldest(items, 200000), ([1, 2, 3], 200000))
        self.assertEqual(cover_oldest(items, 90000), ([], 0))


class AccountTests(unittest.TestCase):
    def test_money_must_reach_the_members_account(self):
        self.assertTrue(same_account("0011 223 344", "0011223344"))
        self.assertTrue(same_account("0011223344", "5550001111", "0011223344"))  # virtual account
        self.assertFalse(same_account("0011223344", "9999888877"))
        self.assertFalse(same_account("", "9999888877"))
        self.assertTrue(same_account("0011223344", None, ""))  # SePay sent no account


if __name__ == "__main__":
    unittest.main()
