"""qr.py against the `qrcode` package, module by module (skipped when it is not installed)."""

import unittest

import qr

try:
    import qrcode
    from qrcode.util import MODE_8BIT_BYTE, QRData
except ImportError:  # pragma: no cover - the package is only a test reference
    qrcode = None


@unittest.skipIf(qrcode is None, "qrcode package not installed")
class QrMatchesReferenceTest(unittest.TestCase):
    def _reference(self, text, version, mask):
        code = qrcode.QRCode(version=version, error_correction=qrcode.constants.ERROR_CORRECT_M, border=0, mask_pattern=mask)
        code.add_data(QRData(text.encode("utf-8"), mode=MODE_8BIT_BYTE))
        code.make(fit=False)
        return [[bool(cell) for cell in row] for row in code.get_matrix()]

    def test_every_version_and_mask_matches(self):
        for version in range(1, 11):
            text = "https://smashpay.bot-keep.xyz/?diemdanh=" + "Ab3xY9"[: version % 6 + 1] + "Đ" * (version - 1)
            text = text[: max(1, min(len(text), qr._data_capacity(version) - 3))]
            for mask in range(8):
                mine = qr.matrix(text, mask=mask, version=version)
                self.assertEqual(mine, self._reference(text, version, mask), (version, mask))

    def test_auto_version_and_mask_are_valid_symbols(self):
        for text in ("https://smashpay.bot-keep.xyz/?diemdanh=Kx7Pq2Ma9Z", "x", "a" * 200):
            mine = qr.matrix(text)
            version = (len(mine) - 17) // 4
            # Whatever mask was picked, the reference draws the same symbol with it.
            fmt = None
            for mask in range(8):
                if self._reference(text, version, mask) == mine:
                    fmt = mask
            self.assertIsNotNone(fmt, text[:20])

    def test_too_long_is_refused_and_svg_has_quiet_zone(self):
        with self.assertRaises(ValueError):
            qr.matrix("a" * 300)
        out = qr.svg("https://example.com/?diemdanh=abc")
        self.assertTrue(out.startswith("<svg") and 'viewBox="0 0 37 37"' in out)


try:
    import numpy as np
    import zxingcpp
except ImportError:  # pragma: no cover
    zxingcpp = None


@unittest.skipIf(zxingcpp is None, "zxing-cpp not installed")
class QrScansTest(unittest.TestCase):
    def test_a_phone_style_reader_reads_the_link_back(self):
        for text in ("https://smashpay.bot-keep.xyz/?diemdanh=KX7PQ2MA9Z", "http://localhost:8765/?diemdanh=19FRB4K1E1"):
            grid = qr.matrix(text)
            size, scale, quiet = len(grid), 6, 4
            img = np.full(((size + 2 * quiet) * scale,) * 2, 255, np.uint8)
            for r, row in enumerate(grid):
                for c, dark in enumerate(row):
                    if dark:
                        img[(r + quiet) * scale : (r + quiet + 1) * scale, (c + quiet) * scale : (c + quiet + 1) * scale] = 0
            found = zxingcpp.read_barcodes(img)
            self.assertTrue(found and found[0].text == text, text)


if __name__ == "__main__":
    unittest.main()
