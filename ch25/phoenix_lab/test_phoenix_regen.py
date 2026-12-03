"""Automated tests for Chapter 25 Technology Homeostasis & Phoenix Regeneration Lab.

Run: python3 -m unittest -v test_phoenix_regen
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from phoenix_regen import (
    InMemoryInvoiceStoreV1,
    SqliteInvoiceStoreV2,
    homeostasis_drift_trajectory,
    phoenix_regenerate_and_verify,
)


COMMANDS = [
    ("create", ("INV-1", 1000)),
    ("create", ("INV-2", 2500)),
    ("create", ("INV-1", 1000)),   # duplicate -> ValueError in both
    ("create", ("INV-3", -50)),    # invalid -> ValueError in both
    ("mark_paid", ("INV-1",)),     # True in both
    ("mark_paid", ("INV-1",)),     # double pay -> False in both
    ("mark_paid", ("INV-999",)),   # missing -> False in both
]


class TestPhoenixRegenLab(unittest.TestCase):
    def test_01_valid_phoenix_regeneration_passes_differential_and_checksum_gate(self):
        with TemporaryDirectory() as tmp:
            v1 = InMemoryInvoiceStoreV1()
            v2 = SqliteInvoiceStoreV2(Path(tmp) / "v2.db", inject_bug=False)
            admitted, rep = phoenix_regenerate_and_verify(v1, v2, COMMANDS)
            self.assertTrue(admitted, rep)
            self.assertEqual(rep["v1_digest"], rep["v2_digest"])

    def test_02_defective_regeneration_rejected_by_differential_oracle(self):
        with TemporaryDirectory() as tmp:
            v1 = InMemoryInvoiceStoreV1()
            v2 = SqliteInvoiceStoreV2(Path(tmp) / "v2_bug.db", inject_bug=True)
            admitted, rep = phoenix_regenerate_and_verify(v1, v2, COMMANDS)
            self.assertFalse(admitted)
            self.assertTrue(any("mark_paid('INV-1',)" in d for d in rep["divergences"]))

    def test_03_homeostasis_control_stability_and_overcorrection_oscillation(self):
        # Stable gain kp=0.5 with drift=4.0/sprint converges smoothly to steady-state e* = 4.0 / 0.5 = 8.0
        stable, traj, steady = homeostasis_drift_trajectory(initial_debt=40.0, kp=0.5, drift_per_step=4.0, steps=12)
        self.assertTrue(stable)
        self.assertAlmostEqual(steady, 8.0, places=4)
        self.assertLess(abs(traj[-1] - 8.0), 0.05)

        # Over-aggressive regeneration gain kp=2.2 violates |1 - kp| < 1 and diverges explosively!
        stable_bad, traj_bad, _ = homeostasis_drift_trajectory(initial_debt=10.0, kp=2.2, drift_per_step=1.0, steps=10)
        self.assertFalse(stable_bad)
        self.assertGreater(abs(traj_bad[-1]), 50.0)


if __name__ == "__main__":
    unittest.main()
