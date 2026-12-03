"""Automated tests for Chapter 26 Model Engineering, KV-Cache & AI FinOps Lab.

Run: python3 -m unittest -v test_finops_model
"""
from __future__ import annotations

import unittest

from finops_model import (
    cost_per_verified_task,
    kv_cache_gib,
    model_weights_gib,
    route_model,
    self_host_vs_managed_breakeven_util,
)


class TestFinOpsModelLab(unittest.TestCase):
    def test_01_kv_cache_and_quantisation_vram_exact(self):
        # 70B GQA: L=80, n_kv=8, d_head=128, S=8192, B=16, FP16 (2B) => 40.0 GiB exact!
        kv = kv_cache_gib(num_layers=80, num_kv_heads=8, head_dim=128, seq_len=8192, batch_size=16, bytes_per_elem=2)
        self.assertAlmostEqual(kv, 40.0, places=6)
        # 70B weights: FP16 ~ 149.94 GiB vs INT4 ~ 37.49 GiB (fits on 1x 80GB GPU or 64GB+ Apple Silicon unified memory)
        w16 = model_weights_gib(70.0, 16)
        w4 = model_weights_gib(70.0, 4)
        self.assertGreater(w16, 140.0)
        self.assertLess(w4, 42.0)

    def test_02_cost_per_verified_task_shows_review_and_failure_dominance(self):
        # Illustrative: £0.30 inference + £0.10 infra, 1.5 attempts, £6.00 human review, 0.80 verified rate
        # Total = (0.40 * 1.5 + 6.00) / 0.80 = 6.60 / 0.80 = £8.25 per verified task!
        cpv = cost_per_verified_task(0.30, 0.10, 6.00, 1.5, 0.80)
        self.assertAlmostEqual(cpv, 8.25, places=4)

    def test_03_self_hosted_breakeven_utilisation_sensitivity(self):
        # Illustrative: £3.60/hr GPU delivering 1,000 tok/s peak (3.6M tok/hr) vs £4.00/M managed => u* = 3.60 / (4.00 * 3.6) = 0.25 (25%)
        u = self_host_vs_managed_breakeven_util(3.60, 1000.0, 4.00)
        self.assertAlmostEqual(u, 0.25, places=6)

    def test_04_budget_and_availability_routing_fallback(self):
        self.assertEqual(route_model("high", 200, True).tier, "frontier_reasoning")
        self.assertEqual(route_model("high", 200, False).tier, "mid_tier")
        self.assertEqual(route_model("high", 10, True).tier, "small_local")
        self.assertEqual(route_model("low", 500, True).tier, "small_fast")


if __name__ == "__main__":
    unittest.main()
