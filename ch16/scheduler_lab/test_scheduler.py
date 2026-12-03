"""Automated test suite for Chapter 16 Advanced Loop Engineering & Scheduling Laboratory.

Run: python3 -m unittest -v test_scheduler
"""
from __future__ import annotations

import asyncio
import random
import unittest

from scheduler import (
    BackpressureAdmissionQueue,
    CircuitBreaker,
    TaskNode,
    astar_plan,
    beam_search_plan,
    compute_ch16_math_examples,
    compute_critical_path,
    default_kestrel_workload,
    detect_cycles,
    full_jitter_backoff_s,
    jain_fairness_index,
    run_local_asyncio_speculative_race,
    simulate_schedule,
    uct_mcts_select_branch,
)


class TestChapter16SchedulerLab(unittest.TestCase):
    def test_01_four_scheduling_strategies_compared_on_kestrel_workload(self):
        wl = default_kestrel_workload()
        results = {pol: simulate_schedule(wl, policy=pol, workers=2) for pol in ("fifo", "critical_path_edf", "weighted_fair", "work_stealing")}
        for pol, m in results.items():
            self.assertEqual(m.failed, 0, pol)
            self.assertGreaterEqual(m.completed, 8, pol)
            self.assertGreaterEqual(m.cancelled, 1, pol)
            self.assertEqual(m.recovered_failures, 1, pol)
            self.assertGreater(m.utilisation, 0.5, pol)
        # EDF/critical-path must have zero deadline misses on this workload and beat FIFO deadline misses.
        self.assertEqual(results["critical_path_edf"].deadline_misses, 0)
        self.assertLessEqual(results["critical_path_edf"].deadline_misses, results["fifo"].deadline_misses)
        # Weighted fair must keep strong fairness across tenants.
        self.assertGreater(results["weighted_fair"].jain_fairness, 0.65)

    def test_02_deadlock_cycle_rejected_before_execution(self):
        cyclic = [
            TaskNode("a", "t1", 1.0, 10.0, 10, 50.0, deps=("b",)),
            TaskNode("b", "t1", 1.0, 10.0, 10, 50.0, deps=("a",)),
        ]
        self.assertEqual(detect_cycles(cyclic), ["a", "b"])
        with self.assertRaises(ValueError):
            simulate_schedule(cyclic, policy="critical_path_edf")

    def test_03_critical_path_span_matches_longest_chain(self):
        wl = default_kestrel_workload()
        span, _ = compute_critical_path(wl)
        # dep_parse_lock (25) -> dep_pydantic (35) -> dep_integration (20) = 80s
        self.assertAlmostEqual(span, 80.0, places=6)

    def test_04_budget_reservation_caps_total_spend(self):
        wl = default_kestrel_workload()
        m = simulate_schedule(wl, policy="critical_path_edf", workers=2, budget_pence=60)
        self.assertLessEqual(m.total_cost_pence, 60)
        self.assertGreater(m.failed, 0)

    def test_05_backpressure_queue_enforces_wip_limit(self):
        bp = BackpressureAdmissionQueue(max_in_flight=2)
        self.assertTrue(bp.try_admit("pr-1"))
        self.assertTrue(bp.try_admit("pr-2"))
        self.assertFalse(bp.try_admit("pr-3"))
        self.assertEqual(bp.rejected, ["pr-3"])
        bp.release("pr-1")
        self.assertTrue(bp.try_admit("pr-3"))

    def test_06_circuit_breaker_opens_sheds_and_recovers_half_open(self):
        cb = CircuitBreaker(failure_threshold=3, reset_after_s=30.0)
        for t in (1.0, 2.0, 3.0):
            self.assertTrue(cb.allow(t))
            cb.record_failure(t)
        self.assertEqual(cb.state, "open")
        self.assertFalse(cb.allow(10.0))
        self.assertTrue(cb.allow(35.0))
        self.assertEqual(cb.state, "half_open")
        cb.record_success()
        self.assertEqual(cb.state, "closed")

    def test_07_full_jitter_backoff_spreads_within_bounds(self):
        rng = random.Random(7)
        samples = [full_jitter_backoff_s(attempt=2, base_s=1.0, cap_s=10.0, rng=rng) for _ in range(50)]
        self.assertTrue(all(0.0 <= s <= 4.0 for s in samples))
        self.assertGreater(len(set(round(s, 3) for s in samples)), 20)

    def test_08_astar_and_beam_search_tradeoff(self):
        edges = {
            "start": [("a", 2.0), ("b", 5.0), ("c", 1.0)],
            "a": [("goal", 4.0)],
            "b": [("goal", 1.0)],
            "c": [("d", 2.0)],
            "d": [("goal", 10.0)],
        }
        # Admissible heuristic h(n) <= true remaining cost
        h = {"start": 5.0, "a": 4.0, "b": 1.0, "c": 10.0, "d": 10.0, "goal": 0.0}
        a_path, a_cost, a_exp = astar_plan("start", "goal", edges, h)
        b_path, b_cost, b_exp = beam_search_plan("start", "goal", edges, h, beam_width=2)
        self.assertEqual(a_cost, 6.0)
        self.assertIn(a_path, (["start", "a", "goal"], ["start", "b", "goal"]))
        self.assertLessEqual(b_cost, 13.0)
        self.assertGreater(a_exp, 0)
        self.assertGreater(b_exp, 0)

    def test_09_uct_mcts_identifies_best_stochastic_plan_branch(self):
        branches = {
            "branch_bad": lambda rng: 1.0 if rng.random() < 0.25 else 0.0,
            "branch_mid": lambda rng: 1.0 if rng.random() < 0.55 else 0.0,
            "branch_best": lambda rng: 1.0 if rng.random() < 0.88 else 0.0,
        }
        best, summary = uct_mcts_select_branch(branches, rollouts=150, seed=123)
        self.assertEqual(best, "branch_best")
        self.assertGreater(summary["branch_best"][0], summary["branch_bad"][0])

    def test_10_real_local_asyncio_speculative_or_race_cancels_slow_branch(self):
        res = asyncio.run(run_local_asyncio_speculative_race({"fast": 15, "slow": 400}, max_concurrency=2))
        self.assertEqual(res["winner"], "fast")
        self.assertEqual(res["cancelled_count"], 1)
        self.assertLess(res["elapsed_ms"], 250.0)
        self.assertEqual(res["measurement_type"], "real_local_asyncio_runtime")

    def test_11_mathematical_derivations_match_chapter_text(self):
        m = compute_ch16_math_examples()
        self.assertAlmostEqual(m["graham_lower_bound_s"], 90.0, places=4)
        self.assertAlmostEqual(m["graham_list_upper_s"], 125.0, places=4)
        self.assertAlmostEqual(m["graham_ratio_upper_s"], 135.0, places=4)
        self.assertAlmostEqual(m["jain_unfair"], 0.470588, places=5)
        self.assertAlmostEqual(m["jain_fair"], 1.0, places=6)
        self.assertEqual(m["retry_amplification_factor"], 64.0)
        self.assertAlmostEqual(m["uct_score_example"], 1.659705, places=5)
        self.assertAlmostEqual(jain_fairness_index([10.0, 10.0]), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
