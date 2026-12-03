import unittest, io, contextlib
import prices, ledger, router, cachecost, slm_shadow, budget_guard

class Ch26(unittest.TestCase):
    def test_cache_multipliers(self):
        self.assertAlmostEqual(prices.call_cost("large", 0, 0, cache_read=1_000_000), 0.40)
        self.assertAlmostEqual(prices.call_cost("large", 0, 0, cache_write=1_000_000), 5.00)
    def test_ledger_reconciles_with_residual(self):
        with contextlib.redirect_stdout(io.StringIO()):
            by, tracked, invoice = ledger.report(ledger.simulate())
        self.assertLess((invoice - tracked) / invoice, 0.05)
        self.assertEqual(len(by), len(ledger.WORKLOADS))
    def test_ladder_beats_static_table_on_correctness(self):
        t = router.run("static table"); l = router.run("table + ladder", ladder=True)
        self.assertGreater(l["ok"], t["ok"] + 0.10)
    def test_timestamp_in_prefix_costs_more_than_no_cache(self):
        self.assertGreater(cachecost.session("timestamp in prefix")[0], cachecost.session("no cache")[0])
    def test_slice_floor_blocks_adoption(self):
        d = slm_shadow.decide(slm_shadow.shadow())
        self.assertTrue(d["checks"]["overall accuracy >= 95% of baseline"])
        self.assertFalse(d["checks"]["no slice more than 3 points below baseline"])
    def test_budget_throws(self):
        b = budget_guard.ItemBudget(gbp=1.0)
        b.spend(gbp=0.6)
        with self.assertRaises(budget_guard.BudgetExceeded):
            b.spend(gbp=0.5)

    def test_procurement_winner_and_flip(self):
        import procure
        self.assertEqual(max(procure.OPTIONS, key=lambda o: procure.total(o, procure.CRITERIA)), "desk (build, running)")
        w, win = procure.flip_point(procure.CRITERIA, "price")
        self.assertEqual(win, "vendor assistant (buy)"); self.assertGreater(w, 0.40)
    def test_unit_forecast_reconciles_and_trend_diverges(self):
        import forecast
        nov = forecast.OTHER_GBP + sum(forecast.NOV_UNITS[k] * forecast.UNIT_GBP[k] for k in forecast.UNIT_GBP)
        self.assertLess(abs(nov - forecast.INVOICE[-1]), 5)
        self.assertGreater(forecast.by_units(4)[-1] - forecast.trend(4)[-1], 3000)
    def test_distillation_needs_large_volume(self):
        import distil
        build, run, _ = distil.distil(distil.NOW_CALLS)
        self.assertGreater(build + run, distil.consume(distil.NOW_CALLS * 20))
    def test_ladder_trades_tail_latency_for_correctness(self):
        import latency, random
        def p95(policy):
            rnd = random.Random(2030)
            return latency.pct([latency.explanation(rnd, policy)[0] for _ in range(5000)], .95)
        self.assertGreater(p95("table + ladder"), p95("table"))
        self.assertLess(p95("table + ladder"), p95("all large"))
    def test_session_tail_and_cap(self):
        import sessions
        s = sorted(sessions.month(), key=lambda x: -x["gbp"]); total = sum(x["gbp"] for x in s)
        self.assertGreater(sum(x["gbp"] for x in s[:len(s) // 5]) / total, 0.45)
        self.assertLess(sessions.capped(s), total)

if __name__ == "__main__":
    unittest.main()
