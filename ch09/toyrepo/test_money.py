import unittest
from money import vat_line

class VatLine(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(vat_line(1000), 200)
    def test_half_rounds_up(self):
        self.assertEqual(vat_line(1252, "0.125"), 157)   # 156.5p -> 157p
    def test_zero(self):
        self.assertEqual(vat_line(0), 0)
