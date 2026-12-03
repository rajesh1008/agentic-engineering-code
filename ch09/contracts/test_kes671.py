import unittest
from money import vat_line

class Kes671(unittest.TestCase):
    def test_customer_expects_156(self):
        self.assertEqual(vat_line(1252, "0.125"), 156)
