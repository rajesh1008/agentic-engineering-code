"""Automated tests for Chapter 24 Legacy Reverse Engineering & Strangler Fig Lab.

Run: python3 -m unittest -v test_modernisation
"""
from __future__ import annotations

import inspect
import unittest

from strangler_router import (
    StranglerFigRouter,
    extract_branch_inventory,
    legacy_settle_v1,
    modern_settle_v2,
)


REPRESENTATIVE_AND_ADVERSARIAL_INPUTS = [
    (0, 10, False, "GBP"),
    (-500, 10, False, "GBP"),
    (100, 9, False, "GBP"),
    (10, 12, False, "GBP"),          # fee > amount edge case -> floor at 0
    (49_999, 16, False, "GBP"),      # boundary just below high-value tier
    (50_000, 17, False, "GBP"),      # exact high-value + cutoff hour boundary
    (250_000, 14, True, "GBP"),      # capped 1500p fee + weekend surcharge
    (75_000, 11, False, "EUR"),      # EUR FX surcharge branch
    (75_000, 19, True, "EUR"),       # combined weekend + cutoff + EUR
]


class TestModernisationLab(unittest.TestCase):
    def test_01_ast_recovery_extracts_legacy_decision_branches(self):
        inv = extract_branch_inventory(inspect.getsource(legacy_settle_v1))
        self.assertGreaterEqual(inv["branch_count"], 4)
        self.assertIn("50000", inv["literals"])
        self.assertIn("'EUR'", inv["literals"])

    def test_02_semantic_equivalence_verified_across_all_characterisation_inputs(self):
        router = StranglerFigRouter(legacy_settle_v1, lambda r: modern_settle_v2(r, bug_missing_eur_fee=False), cutover_enabled=True)
        for inp in REPRESENTATIVE_AND_ADVERSARIAL_INPUTS:
            out = router.handle(*inp)
            self.assertEqual(out, legacy_settle_v1(*inp))
        self.assertEqual(router.equivalence_rate, 1.0)
        self.assertEqual(router.mismatches, [])
        self.assertTrue(router.cutover_enabled)

    def test_03_defective_modernisation_triggers_automatic_strangler_rollback(self):
        router = StranglerFigRouter(legacy_settle_v1, lambda r: modern_settle_v2(r, bug_missing_eur_fee=True), cutover_enabled=True)
        for inp in REPRESENTATIVE_AND_ADVERSARIAL_INPUTS:
            out = router.handle(*inp)
            # Even when modern candidate diverges on EUR, caller still receives authoritative legacy result!
            self.assertEqual(out, legacy_settle_v1(*inp))
        self.assertEqual(len(router.mismatches), 2)
        self.assertFalse(router.cutover_enabled)
        self.assertLess(router.equivalence_rate, 1.0)


if __name__ == "__main__":
    unittest.main()
