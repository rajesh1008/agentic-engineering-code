"""Automated test suite for Chapter 20 Statistical Agent Evaluation Framework.

Run: python3 -m unittest -v test_stat_eval
"""
from __future__ import annotations

import unittest

from stat_eval import (
    bayesian_prob_b_gt_a,
    cohens_kappa,
    compute_ch20_math_examples,
    evaluate_release_gate,
    factorial_model_harness_attribution,
    holm_bonferroni,
    mcnemar_exact_p,
    paired_bootstrap_ci,
    pass_at_k,
    pass_pow_k,
    sample_size_two_proportions,
)


class TestStatEvalLab(unittest.TestCase):
    def test_01_pass_at_k_vs_pass_pow_k_exact_combinatorics(self):
        self.assertAlmostEqual(pass_at_k(10, 7, 3), 1.0 - 1.0 / 120.0, places=6)
        self.assertAlmostEqual(pass_pow_k(10, 7, 3), 35.0 / 120.0, places=6)
        self.assertEqual(pass_at_k(5, 5, 3), 1.0)
        self.assertEqual(pass_pow_k(5, 2, 3), 0.0)

    def test_02_paired_bootstrap_and_mcnemar_detect_real_improvement(self):
        # 50 frozen tasks: baseline passes 30, candidate fixes 12 baseline failures and breaks 1 => +22pp
        base = [1] * 30 + [0] * 20
        cand = [1] * 29 + [0] + [1] * 12 + [0] * 8
        b, c, p = mcnemar_exact_p(base, cand)
        self.assertEqual((b, c), (12, 1))
        self.assertLess(p, 0.005)
        pt, lo, hi = paired_bootstrap_ci(base, cand)
        self.assertAlmostEqual(pt, 0.22, places=6)
        self.assertGreater(lo, 0.05)
        self.assertLess(hi, 0.40)

    def test_03_cohens_kappa_and_holm_bonferroni_multiple_comparisons(self):
        ra = [1] * 12 + [0] * 4 + [1, 1, 0, 0]
        rb = [1] * 12 + [0] * 4 + [0, 0, 1, 1]
        # Po = 0.80, Pa1 = 0.70, Pb1 = 0.70 => Pe = 0.49 + 0.09 = 0.58 => kappa = 0.22 / 0.42 = 0.523810
        self.assertAlmostEqual(cohens_kappa(ra, rb), 0.22 / 0.42, places=6)

        hb = holm_bonferroni({"h_harness": 0.004, "h_prompt": 0.03, "h_noise": 0.045}, alpha=0.05)
        # 0.004 <= 0.05/3 (0.0167) -> True; 0.03 > 0.05/2 (0.025) -> False; 0.045 -> False
        self.assertEqual(hb, {"h_harness": True, "h_prompt": False, "h_noise": False})

    def test_04_bayesian_posterior_and_power_sample_size(self):
        prob = bayesian_prob_b_gt_a(succ_a=30, n_a=50, succ_b=41, n_b=50)
        self.assertGreater(prob, 0.98)
        n = sample_size_two_proportions(0.70, 0.75)
        self.assertEqual(n, 1251)

    def test_05_model_vs_harness_factorial_attribution(self):
        fac = factorial_model_harness_attribution(0.52, 0.60, 0.74, 0.82)
        self.assertAlmostEqual(fac["model_main_effect"], 0.08, places=6)
        self.assertAlmostEqual(fac["harness_main_effect"], 0.22, places=6)
        self.assertAlmostEqual(fac["interaction"], 0.0, places=6)

    def test_06_release_gate_promotes_improvement_and_blocks_regression_or_cost(self):
        ds = [f"KES-EVAL-{i:03d}" for i in range(50)]
        base = [1] * 30 + [0] * 20
        good = [1] * 29 + [0] + [1] * 12 + [0] * 8
        dec_ok = evaluate_release_gate(ds, base, good, [80] * 50)
        self.assertTrue(dec_ok.promote)

        # Cost explosion blocks promotion even when pass rate improves!
        dec_cost = evaluate_release_gate(ds, base, good, [400] * 50, max_cost_per_verified_pence=150.0)
        self.assertFalse(dec_cost.promote)
        self.assertTrue(any(r.startswith("cost_per_verified_exceeded") for r in dec_cost.reasons))

        # Regression blocks promotion!
        worse = [1] * 20 + [0] * 30
        dec_reg = evaluate_release_gate(ds, base, worse, [80] * 50)
        self.assertFalse(dec_reg.promote)
        self.assertTrue(any(r.startswith("bootstrap_ci_below_floor") for r in dec_reg.reasons))

    def test_07_ch20_math_examples_match_text(self):
        m = compute_ch20_math_examples()
        self.assertAlmostEqual(m["pass_at_3_n10_c7"], 0.991667, places=6)
        self.assertAlmostEqual(m["pass_pow_3_n10_c7"], 0.291667, places=6)
        self.assertEqual(m["sample_size_70_vs_75"], 1251.0)
        self.assertAlmostEqual(m["cohens_kappa_example"], 0.523810, places=6)


if __name__ == "__main__":
    unittest.main()
