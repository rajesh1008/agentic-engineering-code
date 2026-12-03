"""python3 -m unittest test_evalkit -v"""
import unittest
import evalkit
import world


class EvalkitTests(unittest.TestCase):
    def test_pass_at_k_and_pass_hat_k_agree_at_k1(self):
        self.assertAlmostEqual(evalkit.pass_at_k(5, 3, 1), 0.6)
        self.assertAlmostEqual(evalkit.pass_hat_k(5, 3, 1), 0.6)

    def test_pass_hat_k_needs_every_draw(self):
        self.assertEqual(evalkit.pass_hat_k(5, 4, 5), 0.0)
        self.assertEqual(evalkit.pass_hat_k(5, 5, 5), 1.0)
        self.assertEqual(evalkit.pass_at_k(5, 1, 5), 1.0)

    def test_large_n_pass_hat_k_approaches_p_to_the_k(self):
        # 75% per trial, three trials: about 42% (the Anthropic example)
        self.assertAlmostEqual(evalkit.pass_hat_k(4000, 3000, 3), 0.75 ** 3, places=3)

    def test_wilson_never_leaves_unit_interval(self):
        lo, hi = evalkit.wilson(30, 30)
        self.assertTrue(0.88 < lo < 0.89 and hi == 1.0)

    def test_mcnemar_and_kappa(self):
        self.assertEqual(evalkit.mcnemar_exact(0, 0), 1.0)
        self.assertLess(evalkit.mcnemar_exact(0, 10), 0.01)
        always = [("PASS", "PASS")] * 78 + [("PASS", "FAIL")] * 22
        self.assertEqual(evalkit.cohen_kappa(always, ["PASS", "FAIL"]), 0.0)

    def test_reference_importer_reconciles_every_statement(self):
        for st in world.statements():
            self.assertEqual(world.check(st, world.BANKS[st["bank"]]), [], st["id"])

    def test_swapped_dates_are_seen_by_the_period_check(self):
        import recon_catch
        sets = recon_catch.scope_sets(world.statements())
        m = [x for x in recon_catch.mutants() if x[0] == "swap_dm_fallback" and x[1] == "pennant"][0]
        self.assertTrue(recon_catch.killed("pennant", m[2], sets["scoped"]["pennant"]))

    def test_ablation_true_effects_and_slice(self):
        import rule_lift
        ts = rule_lift.latent(rule_lift.tickets())
        self.assertAlmostEqual(rule_lift.true_lift(ts, "L1 read the separator from the header"), 0.0)
        self.assertLess(rule_lift.true_lift(ts, "L4 (27 Feb wording) instead of L4n"), 0)
        self.assertEqual(sum("yyyymmdd" in t["feats"] for t in ts), 4)

    def test_set_health_partitions(self):
        import set_health
        out, gaps = set_health.health(set_health.task_set())
        flagged = set(sum(out.values(), []))
        self.assertEqual(83 - len(flagged), 45)
        self.assertIn("multi-currency", gaps)
        self.assertEqual(len(out["leaked into skill examples"]), 6)

    def test_ab_sample_size(self):
        import ab_power
        self.assertEqual(ab_power.n_per_arm(0.62, 0.03), 4105)
        self.assertGreater(ab_power.n_per_arm(0.62, 0.015), 4 * 4000)

    def test_router_fix_covers_every_branch(self):
        import harness_checks as hc
        self.assertEqual([hc.route(s) for _, s, _ in hc.CASES], [w for _, _, w in hc.CASES])
        self.assertEqual(sum(hc.route_v1(s) != w for _, s, w in hc.CASES), 5)

    def test_cost_frontier_tokens_are_a_small_share(self):
        import cost_frontier as cf
        import importer_eval as ie
        saved = dict(world.BANKS)
        self.addCleanup(lambda: (world.BANKS.clear(), world.BANKS.update(saved)))
        tasks = ie.make_tasks()
        rec = cf.attempts(tasks)
        r1 = cf.run_policy(cf.POLICIES["current x1"], tasks, rec)
        self.assertAlmostEqual(r1["resolved"], 0.75)
        self.assertLess(r1["token"] / r1["per_ticket"], 0.05)
        r3 = cf.run_policy(cf.POLICIES["candidate x3"], tasks, rec)
        self.assertGreater(r3["resolved"], r1["resolved"])


if __name__ == "__main__":
    unittest.main()
