"""Automated tests for Chapter 29 Organisational Economics & Orchestration Tax Lab.

Run: python3 -m unittest -v test_org_economics
"""
from __future__ import annotations

import unittest

from org_economics import model_orchestration_tax


class TestOrgEconomicsLab(unittest.TestCase):
    def test_01_review_bottleneck_and_orchestration_tax_create_interior_optimum(self):
        pts, best_n = model_orchestration_tax(max_agents=10)
        # At N=4: verified = 4 * 4 * 0.75 = 12.0 == human_review_cap_per_day (exact saturation!)
        self.assertEqual(best_n, 4)
        p4 = pts[3]
        p10 = pts[9]
        self.assertEqual(p4.delivered_prs_per_day, 12.0)
        self.assertEqual(p4.review_queue_growth_per_day, 0.0)
        # Adding agents from 4 -> 10 adds ZERO merged PRs, balloons review queue by 18 PRs/day, and collapses net value!
        self.assertEqual(p10.delivered_prs_per_day, 12.0)
        self.assertEqual(p10.review_queue_growth_per_day, 18.0)
        self.assertLess(p10.net_value_units, p4.net_value_units)


if __name__ == "__main__":
    unittest.main()
