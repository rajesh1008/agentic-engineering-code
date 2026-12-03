import unittest
from money import vat_total

class Kes662(unittest.TestCase):          # acceptance test that ships with the contract
    def test_vat_total_is_sum_of_lines(self):
        self.assertEqual(vat_total([1252, 1252], "0.125"), 314)   # 157 + 157, not VAT on 2504p (313)
