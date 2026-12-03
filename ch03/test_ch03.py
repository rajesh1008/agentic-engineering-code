import unittest

import amdahl
import board_metrics
import cost_of_delay
import simpson
import variability


class TestAmdahl(unittest.TestCase):
    def test_pipeline_matches_formula(self):
        t0 = amdahl.total(amdahl.STAGES, 1)
        p = sum(h for _, h, f in amdahl.STAGES if f) / t0
        for k in (2, 5, 10, 100):
            self.assertAlmostEqual(t0 / amdahl.total(amdahl.STAGES, k),
                                   amdahl.amdahl(p, k))

    def test_static_view_misses_review(self):
        self.assertEqual(amdahl.halve_each(amdahl.STAGES, 10)[0][0],
                         "wait for release")

    def test_volume_makes_coding_speedup_a_slowdown(self):
        t0 = amdahl.total(amdahl.STAGES, 1)
        t, rho = amdahl.queue_aware(amdahl.STAGES, 10, 2.9)
        self.assertGreater(t, t0)
        self.assertIsNone(amdahl.queue_aware(amdahl.STAGES, 10, 5.0)[0])


class TestVariability(unittest.TestCase):
    def setUp(self):
        self.n = variability.N
        variability.N = 60_000

    def tearDown(self):
        variability.N = self.n

    def test_mm1_matches_theory(self):
        sim, _, _ = variability.simulate(0.8, 1.0)
        self.assertAlmostEqual(sim, 4.0, delta=0.4)   # rho/(1-rho) * tau

    def test_variability_raises_wait_at_same_utilisation(self):
        even = variability.simulate(0.8, 0.25)[0]
        mixed = variability.simulate(0.8, 4.0)[0]
        self.assertGreater(mixed, 3 * even)


class TestSimpson(unittest.TestCase):
    def test_reversal(self):
        out = simpson.report()
        self.assertIn("pooled gap +15.8 pts; agent behind in 3 of 3 areas", out)


class TestCostOfDelay(unittest.TestCase):
    def test_arnold_example(self):
        fifo, _ = cost_of_delay.delay_cost(cost_of_delay.ARNOLD)
        best, _ = cost_of_delay.delay_cost(
            sorted(cost_of_delay.ARNOLD, key=cost_of_delay.cd3, reverse=True))
        self.assertEqual((fifo, best), (69000, 27000))

    def test_cd3_beats_other_orders_on_queue(self):
        jobs = cost_of_delay.kestrel_jobs()
        totals = {k: cost_of_delay.delay_cost(o(jobs), 6.0)[0]
                  for k, o in cost_of_delay.ORDERS.items()}
        self.assertEqual(min(totals, key=totals.get), "CD3 (CoD / duration)")


class TestBoardMetrics(unittest.TestCase):
    def test_littles_law_holds_on_sample(self):
        m = board_metrics.metrics(board_metrics.sample(), 22)
        self.assertAlmostEqual(m["Little's law: L measured"],
                               m["Little's law: lambda x W"], delta=1.0)

    def test_batching_inflates_deploy_failure_rate(self):
        m = board_metrics.metrics(board_metrics.sample(), 22)
        self.assertGreater(m["change fail rate (deploys needing a revert)"],
                           20 * m["revert rate per deployed change"])


if __name__ == "__main__":
    unittest.main()
