import unittest

class Kes668(unittest.TestCase):
    def test_report_uses_pandas(self):
        import importlib.util
        self.assertIsNotNone(importlib.util.find_spec("pandas_not_installed_here"))
