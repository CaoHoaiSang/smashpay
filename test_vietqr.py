"""VietQR drawn on the phone (static/vietqr.js), 16/12/2026.

The QR people scan decides where the money goes, so the app no longer asks img.vietqr.io to
draw it. These tests hold the replacement to what it replaced and to what phones read:

- the text inside the code is exactly what img.vietqr.io put in codes it served on 16/12/2026
  (read back from its SVGs with zxing, dummy account numbers);
- the code itself is the same, module by module, as qr.py (which test_qr.py holds to the
  `qrcode` package), and a phone-style reader reads the transfer text back;
- nothing in the page sends account numbers to img.vietqr.io any more.
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import qr

ROOT = Path(__file__).resolve().parent
VIETQR = (ROOT / "static" / "vietqr.js").read_text(encoding="utf-8")
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")

# (input, text img.vietqr.io encoded for the same input)
SERVED = [
    ({"bankId": "MB", "accountNo": "0123456789", "amount": 150000, "addInfo": "SP12345678 CL 1312 THAO"},
     "00020101021238540010A00000072701240006970422011001234567890208QRIBFTTA530370454061500005802VN62270823SP12345678 CL 1312 THAO6304F430"),
    ({"bankId": "VCB", "accountNo": "0011001234567", "amount": 0, "addInfo": ""},
     "00020101021138570010A00000072701270006970436011300110012345670208QRIBFTTA53037045802VN6304E8DB"),
    ({"bankId": "CAKE", "accountNo": "0366000000", "amount": 25000, "addInfo": "Cau long 3 buoi NGUYEN VAN A chuyen TRAN B"},
     "00020101021238540010A00000072701240006546034011003660000000208QRIBFTTA53037045405250005802VN62440840Cau long 3 buoi NGUYEN VAN A chuyen TRAN63048C9A"),
    ({"bankId": "EXB", "accountNo": "0123456789", "amount": 1000, "addInfo": "QUY12 THAO"},
     "00020101021238540010A00000072701240006970431011001234567890208QRIBFTTA5303704540410005802VN62140810QUY12 THAO63046942"),
    ({"bankId": "MOMO", "accountNo": "0901234567", "amount": 5000, "addInfo": "x"},
     "00020101021238540010A00000072701240006971025011009012345670208QRIBFTTA5303704540450005802VN62050801x6304FE32"),
    ({"bankId": "MB", "accountNo": "0123456789", "amount": 1000, "addInfo": "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmn"},
     "00020101021238540010A00000072701240006970422011001234567890208QRIBFTTA5303704540410005802VN62440840ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcd630441F2"),
    ({"bankId": "MB", "accountNo": "0123456789", "amount": 1000, "addInfo": "Nop quy Đức & bạn: ok!"},
     "00020101021238540010A00000072701240006970422011001234567890208QRIBFTTA5303704540410005802VN62220818Nop quy Duc ban ok6304D83C"),
]

RUNNER = r"""
const q = require(process.argv[1]);
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = {
  payloads: input.cases.map((c) => q.payload(c)),
  matrices: input.texts.map((t) => q.matrix(t)),
  forced: input.forced.map(([t, m, v]) => q.matrix(t, m, v)),
  bins: q.BANK_BINS,
  crc: q.crc16("123456789"),
  unknown: q.payload({ bankId: "NOPE", accountNo: "123", amount: 1 }),
  badAccount: q.payload({ bankId: "MB", accountNo: "12-34", amount: 1 }),
  placeholder: q.transferImage({ bankId: "NOPE", accountNo: "1" }).startsWith("data:image/svg+xml"),
};
process.stdout.write(JSON.stringify(out));
"""


def run_node(cases, texts, forced):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    done = subprocess.run(
        [node, "-e", RUNNER, str(ROOT / "static" / "vietqr.js")],
        input=json.dumps({"cases": cases, "texts": texts, "forced": forced}),
        capture_output=True, text=True, encoding="utf-8", timeout=120,
    )
    if done.returncode != 0:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout)


def crc16(text: str) -> str:
    crc = 0xFFFF
    for ch in text.encode("ascii"):
        crc ^= ch << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def tlv(text: str) -> dict:
    out, i = {}, 0
    while i < len(text):
        tag, size = text[i : i + 2], int(text[i + 2 : i + 4])
        out[tag] = text[i + 4 : i + 4 + size]
        i += 4 + size
    return out


class VietQrTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = run_node([c for c, _ in SERVED], [], [])

    def test_same_text_as_img_vietqr_io(self):
        for (case, served), mine in zip(SERVED, self.out["payloads"]):
            self.assertEqual(mine, served, case)

    def test_text_is_well_formed_and_checksummed(self):
        self.assertEqual(self.out["crc"], "29B1")  # CRC-16/CCITT-FALSE check value
        for (case, _), text in zip(SERVED, self.out["payloads"]):
            self.assertEqual(text[-4:], crc16(text[:-4]))
            top = tlv(text)
            self.assertEqual(top["00"], "01")
            self.assertEqual(top["01"], "12" if case["amount"] else "11")
            account = tlv(tlv(top["38"])["01"])
            self.assertEqual(account["01"], case["accountNo"])
            self.assertEqual(top.get("54", ""), str(case["amount"]) if case["amount"] else "")
            self.assertEqual(top["53"], "704")
            self.assertEqual(top["58"], "VN")

    def test_unknown_bank_or_odd_account_gives_no_code(self):
        self.assertEqual(self.out["unknown"], "")
        self.assertEqual(self.out["badAccount"], "")
        self.assertTrue(self.out["placeholder"])

    def test_every_bin_is_six_digits(self):
        for code, bin_ in self.out["bins"].items():
            self.assertRegex(bin_, r"^\d{6}$", code)
        # The app's own bank list must all be known.
        listed = set(re.findall(r'\{ code: "([A-Z]+)"', APP[:6000]))
        self.assertTrue(listed)
        self.assertLessEqual(listed, set(self.out["bins"]), listed - set(self.out["bins"]))


class VietQrCodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        texts = [t for _, t in SERVED]
        forced = [[SERVED[2][1], mask, version] for version in (8, 9, 10) for mask in range(8)]
        cls.texts, cls.forced = texts, forced
        cls.out = run_node([], texts, forced)

    def test_same_modules_as_qr_py(self):
        for text, mine in zip(self.texts, self.out["matrices"]):
            self.assertEqual(mine, qr.matrix(text), text[:30])
        for (text, mask, version), mine in zip(self.forced, self.out["forced"]):
            self.assertEqual(mine, qr.matrix(text, mask=mask, version=version), (version, mask))

    def test_a_phone_style_reader_reads_the_transfer_back(self):
        try:
            import numpy as np
            import zxingcpp
        except ImportError:  # pragma: no cover
            self.skipTest("zxing-cpp not installed")
        for text, grid in zip(self.texts, self.out["matrices"]):
            size, scale, quiet = len(grid), 6, 4
            img = np.full(((size + 2 * quiet) * scale,) * 2, 255, np.uint8)
            for r, row in enumerate(grid):
                for c, dark in enumerate(row):
                    if dark:
                        img[(r + quiet) * scale : (r + quiet + 1) * scale, (c + quiet) * scale : (c + quiet + 1) * scale] = 0
            found = zxingcpp.read_barcodes(img)
            self.assertTrue(found and found[0].text == text, text[:30])


class NoThirdPartyQrTest(unittest.TestCase):
    def test_vietqr_js_never_talks_to_the_network(self):
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "localStorage", "document.cookie"):
            self.assertFalse(word in VIETQR, word)

    def test_app_no_longer_sends_accounts_to_img_vietqr_io(self):
        self.assertFalse("https://img.vietqr.io" in APP)
        self.assertFalse("compact2" in APP)

    def test_page_loads_it_before_app_js_with_the_same_version(self):
        qr_tag = re.search(r'<script src="/static/vietqr\.js\?v=([\d.]+)"></script>', INDEX)
        app_tag = re.search(r'<script src="/static/app\.js\?v=([\d.]+)"></script>', INDEX)
        self.assertTrue(qr_tag and app_tag)
        self.assertEqual(qr_tag.group(1), app_tag.group(1))
        self.assertLess(qr_tag.start(), app_tag.start())


class FontsServedByTheAppTest(unittest.TestCase):
    """Opening the app no longer asks Google for fonts (16/12/2026)."""

    def test_no_google_fonts_and_every_file_is_here(self):
        self.assertFalse("fonts.googleapis.com" in INDEX or "fonts.gstatic.com" in INDEX)
        self.assertIn('href="/static/fonts.css?v=', INDEX)
        css = (ROOT / "static" / "fonts.css").read_text(encoding="utf-8")
        files = re.findall(r"url\(/static/fonts/([\w.-]+)\)", css)
        self.assertEqual(len(files), 6)
        for name in files:
            data = (ROOT / "static" / "fonts" / name).read_bytes()
            self.assertEqual(data[:4], b"wOF2", name)
        # ă đ ơ ư are in both parts and the later rule wins: Vietnamese last, or 83 KB more on every phone
        for family in ("inter", "jakarta"):
            self.assertLess(files.index(f"{family}-latin-ext.woff2"), files.index(f"{family}-vietnamese.woff2"))
        for licence in ("OFL-Inter.txt", "OFL-PlusJakartaSans.txt"):
            self.assertIn("SIL Open Font License", (ROOT / "static" / "fonts" / licence).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
