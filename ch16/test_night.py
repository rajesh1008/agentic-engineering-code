"""Bounds tests for one night of Kestrel's v1 dependency loop (Chapter 16).

Chapter 15 tested the bounds of one agent run. These test the night: what stops the
loop when every run fails, when reviewers are behind, when an item keeps failing,
when the same release is delivered twice, and when someone adds the pause label.
Each test hands night_v1 a feed built to go wrong in one way.  Run: python3 -m unittest -v test_night
"""
import unittest
import depbot
from depbot import Repo, night_v1


def rel(pkg, kind="patch", how="ok", night=1, age_h=200, security=False):
    return {"pkg": pkg, "ver": "1.0.1", "kind": kind, "how": how, "night": night,
            "age_h": age_h, "security": security}


def run_night(feed, repo=None, state=None, night=1, **kw):
    repo, state, log = repo or Repo(), {} if state is None else state, {}
    night_v1(feed, repo, state, night, log, **kw)
    return repo, state, log


class NightBounds(unittest.TestCase):
    def test_budget_is_checked_before_the_run_that_could_cross_it(self):
        feed = [rel(f"p{i}", how="poison") for i in range(20)]          # every run fails at its bound
        _, _, log = run_night(feed)
        self.assertLessEqual(log["cost"], depbot.NIGHT_BUDGET)
        self.assertTrue(log.get("budget_stop") or log.get("paused"))

    def test_budget_check_assumes_the_worst_run_not_the_average(self):
        real = depbot.agent_run
        depbot.agent_run = lambda rel, night, attempt: (True, 3.80)     # passing runs near the per-run ceiling
        try:
            _, _, log = run_night([rel(f"p{i}") for i in range(8)])
        finally:
            depbot.agent_run = real
        self.assertLessEqual(log["cost"], depbot.NIGHT_BUDGET)

    def test_half_the_runs_failing_pauses_the_loop(self):
        feed = [rel(f"ok{i}") for i in range(2)] + [rel(f"bad{i}", how="poison") for i in range(10)]
        _, _, log = run_night(feed)
        self.assertTrue(log.get("paused"), "more than half failed: the loop should label itself paused")
        self.assertLess(log["runs"], 12)

    def test_pause_label_stops_before_any_run(self):
        _, _, log = run_night([rel("p1"), rel("p2")], paused=lambda: True)
        self.assertEqual((log["runs"], log["cost"]), (0, 0))

    def test_backpressure_at_two_open_prs_means_no_new_runs(self):
        repo = Repo()
        repo.open_pr([rel("a")], "batch"); repo.open_pr([rel("b", kind="major")], "major")
        _, _, log = run_night([rel("c"), rel("d")], repo=repo)
        self.assertEqual(log["runs"], 0)
        self.assertTrue(log.get("backpressure"))

    def test_item_goes_to_dead_letter_after_three_attempts(self):
        state, repo = {}, Repo()
        for night in (1, 2, 3, 4):
            run_night([rel("stuck", how="poison")], repo=repo, state=state, night=night)
        self.assertEqual(state["stuck@1.0.1"], {"attempts": 3, "status": "dead"})

    def test_redelivered_release_is_not_run_twice(self):
        state, repo = {}, Repo()
        run_night([rel("dup")], repo=repo, state=state)
        _, _, log = run_night([rel("dup"), rel("dup")], repo=repo, state=state, night=2)
        self.assertEqual(log["runs"], 0)

    def test_mirror_hold_keeps_fresh_releases_out(self):
        _, _, log = run_night([rel("fresh", age_h=10)])
        self.assertEqual(log["runs"], 0)


class Bill(unittest.TestCase):
    def test_reserving_ceiling_and_integration_run_holds_the_budget(self):
        import bill
        self.assertAlmostEqual(bill.adversarial_night(depbot.RUN_CEILING + depbot.INTEGRATION_COST),
                               depbot.NIGHT_BUDGET)
        self.assertGreater(bill.adversarial_night(depbot.FAIL_COST), depbot.NIGHT_BUDGET)


class TwoLoops(unittest.TestCase):
    def test_superseding_docs_pr_wastes_no_approvals(self):
        import two_loops
        r = two_loops.simulate(two_loops.POLICIES["budgets + one docs PR, updated"])
        self.assertEqual(r["approvals on stale docs PRs"], 0)
        shared = two_loops.simulate(two_loops.POLICIES["shared queue, oldest first"])
        self.assertLess(shared["deps PRs merged"], r["deps PRs merged"])


class Capacity(unittest.TestCase):
    def test_more_reviewers_do_not_rescue_v0(self):
        import capacity
        self.assertEqual({capacity.run("v0", s)["merged"] for s in (2, 5, 20)}, {15})

    def test_v1_keeps_up_at_two_approvals_a_day(self):
        import capacity
        self.assertEqual(capacity.run("v1", 2)["merged"], 68)


class Report(unittest.TestCase):
    def test_night_one_report_matches_the_restart(self):
        import report
        for args in report.replay(1):
            text = report.report(*args)
        self.assertIn("still to do after tonight 28", text)
        self.assertIn("cost £5.80 of £15.00", text)


class WhatIf(unittest.TestCase):
    def test_replay_restores_the_constants(self):
        import whatif
        before = (depbot.BATCH_MAX, depbot.WIP_CAP, depbot.NIGHT_BUDGET)
        whatif.replay({"BATCH_MAX": 12, "WIP_CAP": 3, "NIGHT_BUDGET": 10.0})
        self.assertEqual((depbot.BATCH_MAX, depbot.WIP_CAP, depbot.NIGHT_BUDGET), before)

    def test_bigger_batches_buy_one_package(self):
        import whatif
        self.assertEqual(whatif.replay({"BATCH_MAX": 12})["merged"] - whatif.replay({})["merged"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
