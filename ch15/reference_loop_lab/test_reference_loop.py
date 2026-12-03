"""Comprehensive automated test suite for the Chapter 15 Reference Loop Laboratory.

Covers every required scenario from the Definitive Agentic Engineering Handbook commission:
 1. Successful termination integrated with Chapter 9 SQLite Harness + Ledger.
 2. False completion (proving repeated successful intermediate tool calls != task completion).
 3. Repeated ineffective actions (non-progress detection -> nudge -> graceful stop).
 4. Oscillation between two plans (A->B->A->B) and three plans (A->B->C->A->B->C).
 5. Stale observations (out-of-band environment epoch change blocking stale mutation/commit).
 6. Invalid model proposals (schema enforcement before dispatch + invalid-proposal cap).
 7. Retryable transient failures (bounded exponential backoff -> recovery, and retry exhaustion).
 8. Non-retryable permanent failures (immediate halt with zero wasted retries).
 9. Exhausted budgets (step, token, cost pence checked strictly before calls; ranking descent).
10. Expired deadlines (end-to-end deadline propagation with drain margin).
11. Cancellation (cooperative cancellation before model call and immediately before ledger commit).
12. Uncertain business effects (Chapter 9 InjectedCrash after_effect -> reconciled VERIFIED_DONE;
    InjectedCrash before_effect -> UNKNOWN_EFFECT_HELD with zero blind retries).
13. Independent completion verification, abstention, escalation, and weakened-oracle negative control.
14. Adaptive reasoning budget tier selection as belief entropy and resource margins tighten.
15. Programmatic verification of all Chapter 15 mathematical derivations.

Run: python3 -m unittest -v test_reference_loop
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import sys
import unittest

from math_verify import compute_all_examples
from reference_loop import (
    CancellationToken,
    Disposition,
    FailureClass,
    LoopConfig,
    LoopEnvironment,
    MonotonicClock,
    ReasoningTier,
    ReferenceLoopController,
    ResourceBudget,
    _has_plan_oscillation,
    belief_entropy,
    select_reasoning_tier,
    validate_proposal,
)

# Import Chapter 9 kernel components directly to test genuine cross-chapter integration.
_CH09_KERNEL_DIR = Path(__file__).resolve().parents[2] / "ch09" / "kernel_lab"
if str(_CH09_KERNEL_DIR) not in sys.path:
    sys.path.insert(0, str(_CH09_KERNEL_DIR))

from kernel import FlatPort, Harness, InjectedCrash, Intent, Ledger  # type: ignore  # noqa: E402


class ScriptedPolicy:
    """Deterministic scripted model policy returning pre-planned proposals."""

    def __init__(self, script: list[Any], tokens: int = 500, cost_pence: int = 5, call_ms: int = 120):
        self.script = list(script)
        self.tokens = tokens
        self.cost_pence = cost_pence
        self.call_ms = call_ms
        self.idx = 0
        self.seen_views: list[dict] = []

    def propose(self, view: dict):
        self.seen_views.append(view)
        if self.idx < len(self.script):
            item = self.script[self.idx]
            self.idx += 1
        else:
            item = self.script[-1]
        if callable(item):
            prop = item(view)
        else:
            prop = item
        return prop, self.tokens, self.cost_pence, self.call_ms


def make_harness_env(tmp_dir: str, task_id: str = "KES-912", **env_kwargs):
    p = Path(tmp_dir)
    ledger = Ledger(p / "ledger.db")
    ledger.policy("Kestrel", 1, enabled=True)
    harness = Harness(p / "harness.db", ledger)
    intent = Intent("Kestrel", task_id, "INV-912", 1250, 4, 1)
    env = LoopEnvironment(intent=intent, harness=harness, ledger=ledger, port=FlatPort(), **env_kwargs)
    return env, harness, ledger, intent


class TestReferenceLoopScenarios(unittest.TestCase):
    def test_01_successful_termination_integrated_with_ch09_kernel(self):
        with TemporaryDirectory() as tmp:
            env, harness, ledger, intent = make_harness_env(tmp, "KES-912-OK")
            policy = ScriptedPolicy(
                [
                    {"action": "inspect", "args": {"target": "importers/dates.py"}},
                    {"action": "apply_plan", "args": {"plan_id": "p_fix", "patch": "fix_all+migration", "observed_epoch": 1}},
                    {"action": "run_check", "args": {"suite": "contract"}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                    {"action": "complete", "args": {"summary": "fix, migration and ledger adjustment verified"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.VERIFIED_DONE)
            self.assertTrue(res.verdict.passed)
            self.assertTrue(res.verdict.ledger_verified)
            self.assertEqual(ledger.count(), 1)
            self.assertEqual(harness.state(intent.key)[0], "VERIFIED")
            # Well-founded ranking tuple strictly descended at every iteration.
            for prev, nxt in zip(res.ranking_history, res.ranking_history[1:]):
                self.assertLess(nxt, prev)

    def test_02_false_completion_proves_intermediate_tool_success_is_not_done(self):
        with TemporaryDirectory() as tmp:
            # Requires migration + ledger effect; model passes unit tests & 3 intermediate tools then claims done.
            env, _, ledger, _ = make_harness_env(tmp, "KES-921-FALSE-DONE", requires_migration=True, requires_ledger_effect=True)
            policy = ScriptedPolicy(
                [
                    {"action": "inspect", "args": {"target": "models/invoice.py"}},
                    {"action": "apply_plan", "args": {"plan_id": "p_field_only", "patch": "fix_unit", "observed_epoch": 1}},
                    {"action": "run_check", "args": {"suite": "unit"}},
                    {"action": "complete", "args": {"summary": "unit tests are green, done"}},
                    {"action": "complete", "args": {"summary": "still looks done to me"}},
                    {"action": "complete", "args": {"summary": "definitely done"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), config=LoopConfig(max_false_completions=2))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_FALSE_COMPLETION)
            self.assertFalse(res.verdict.passed)
            self.assertIn("migration_present", res.verdict.missing_predicates)
            self.assertIn("authoritative_ledger_effect", res.verdict.missing_predicates)
            # All 3 intermediate tool calls succeeded, yet task completion is False!
            self.assertEqual(res.intermediate_tool_successes, 3)
            self.assertEqual(ledger.count(), 0)

    def test_03_repeated_ineffective_actions_detected_and_stopped(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-REPEAT")
            policy = ScriptedPolicy([{"action": "inspect", "args": {"target": "importers/dates.py"}}])
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=15), config=LoopConfig(max_ineffective_repeats=2))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_NONPROGRESS)
            self.assertEqual(res.replan_nudges, 2)
            self.assertLess(res.steps, 15)

    def test_04_oscillation_between_two_plans(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-OSC-2")
            policy = ScriptedPolicy(
                [
                    {"action": "apply_plan", "args": {"plan_id": "bst_fix", "patch": "variant_bst", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "ist_fix", "patch": "variant_ist", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "bst_fix", "patch": "variant_bst", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "ist_fix", "patch": "variant_ist", "observed_epoch": 1}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=12))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_OSCILLATION)
            self.assertEqual(res.steps, 4)

    def test_05_oscillation_between_three_plans(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-OSC-3")
            policy = ScriptedPolicy(
                [
                    {"action": "apply_plan", "args": {"plan_id": "plan_a", "patch": "variant_a", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "plan_b", "patch": "variant_b", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "plan_c", "patch": "variant_c", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "plan_a", "patch": "variant_a", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "plan_b", "patch": "variant_b", "observed_epoch": 1}},
                    {"action": "apply_plan", "args": {"plan_id": "plan_c", "patch": "variant_c", "observed_epoch": 1}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=12))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_OSCILLATION)
            self.assertEqual(res.steps, 6)
            self.assertTrue(_has_plan_oscillation(["a", "b", "c", "a", "b", "c"], 2))
            self.assertFalse(_has_plan_oscillation(["a", "a", "a", "a"], 2))

    def test_06_stale_observations_block_commit_until_refreshed_or_stopped(self):
        with TemporaryDirectory() as tmp:
            # Environment epoch bumps from 1 -> 2 at step 2; model proposes commit on stale epoch 1,
            # receives stale rejection, refreshes via inspect, and commits on epoch 2.
            env, _, ledger, _ = make_harness_env(
                tmp, "KES-STALE-RECOVER", requires_migration=False, external_epoch_bump_on_step=2
            )
            policy = ScriptedPolicy(
                [
                    {"action": "inspect", "args": {"target": "importers/dates.py"}},
                    {"action": "apply_plan", "args": {"plan_id": "p_fix", "patch": "fix_all", "observed_epoch": 1}},
                    {"action": "inspect", "args": {"target": "importers/dates.py"}},
                    {"action": "apply_plan", "args": {"plan_id": "p_fix", "patch": "fix_all", "observed_epoch": 2}},
                    {"action": "commit_effect", "args": {"observed_epoch": 2}},
                    {"action": "complete", "args": {"summary": "refreshed after epoch bump and verified"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.VERIFIED_DONE)
            self.assertEqual(ledger.count(), 1)

        with TemporaryDirectory() as tmp:
            # Negative case: stubborn model keeps submitting stale epoch 1 -> halted without ledger commit.
            env, _, ledger, _ = make_harness_env(tmp, "KES-STALE-HALT", external_epoch_bump_on_step=2)
            policy = ScriptedPolicy(
                [
                    {"action": "inspect", "args": {"target": "importers/dates.py"}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.FAILED_NONRETRYABLE)
            self.assertEqual(ledger.count(), 0)

    def test_07_invalid_model_proposals_rejected_before_dispatch(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-INVALID")
            policy = ScriptedPolicy(
                [
                    {"action": "shell_exec", "args": {"cmd": "rm -rf /"}},  # unknown tool
                    {"action": "apply_plan", "args": {"plan_id": "p1", "patch": "x", "observed_epoch": "1"}},  # wrong type
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), config=LoopConfig(max_invalid_proposals=2))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_INVALID_PROPOSALS)
            self.assertEqual(env.tool_call_count, 0)
            ok, _ = validate_proposal("not a dict")
            self.assertFalse(ok)

    def test_08_retryable_transient_failures_recover_and_exhaust_cleanly(self):
        with TemporaryDirectory() as tmp:
            # Recovers on 3rd attempt (2 transient failures <= max_transient_retries=2).
            env, _, ledger, _ = make_harness_env(
                tmp, "KES-RETRY-OK", requires_migration=False, transient_failures_before_ok=2
            )
            policy = ScriptedPolicy(
                [
                    {"action": "inspect", "args": {"target": "importers/dates.py"}},
                    {"action": "apply_plan", "args": {"plan_id": "p1", "patch": "fix_all", "observed_epoch": 1}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                    {"action": "complete", "args": {"summary": "recovered after transient outage"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), config=LoopConfig(max_transient_retries=2))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.VERIFIED_DONE)
            self.assertEqual(res.retries_used, 2)
            self.assertEqual(ledger.count(), 1)

        with TemporaryDirectory() as tmp:
            # 3 transient failures > max_transient_retries=2 -> FAILED_RETRIES_EXHAUSTED.
            env, _, ledger, _ = make_harness_env(tmp, "KES-RETRY-EXH", transient_failures_before_ok=3)
            policy = ScriptedPolicy([{"action": "inspect", "args": {"target": "importers/dates.py"}}])
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), config=LoopConfig(max_transient_retries=2))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.FAILED_RETRIES_EXHAUSTED)
            self.assertEqual(res.retries_used, 2)
            self.assertEqual(ledger.count(), 0)

    def test_09_non_retryable_permanent_failure_stops_immediately(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-PERM", permanent_error_on_target="secrets/prod.key")
            policy = ScriptedPolicy([{"action": "inspect", "args": {"target": "secrets/prod.key"}}])
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), config=LoopConfig(max_transient_retries=3))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.FAILED_NONRETRYABLE)
            self.assertEqual(res.retries_used, 0)
            self.assertEqual(env.tool_call_count, 1)

    def test_10_exhausted_budgets_checked_before_call_with_zero_overshoot(self):
        # Step budget
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-BUD-STEP")
            policy = ScriptedPolicy([{"action": "run_check", "args": {"suite": "unit"}}], tokens=200, cost_pence=2)
            ctrl = ReferenceLoopController(
                env, ResourceBudget(max_steps=2), config=LoopConfig(est_tokens_per_call=200, est_cost_pence_per_call=2, max_ineffective_repeats=10)
            )
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_BUDGET)
            self.assertEqual(res.steps, 2)
            self.assertIn("step budget", res.reason)

        # Token budget checked before call
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-BUD-TOK")
            policy = ScriptedPolicy([{"action": "run_check", "args": {"suite": "unit"}}], tokens=400, cost_pence=2)
            ctrl = ReferenceLoopController(
                env,
                ResourceBudget(max_steps=10, max_tokens=900),
                config=LoopConfig(est_tokens_per_call=400, est_cost_pence_per_call=2, max_ineffective_repeats=10),
            )
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_BUDGET)
            self.assertLessEqual(res.tokens_used, 900)
            self.assertIn("token budget", res.reason)

        # Cost budget in integer pence checked before call
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-BUD-COST")
            policy = ScriptedPolicy([{"action": "run_check", "args": {"suite": "unit"}}], tokens=200, cost_pence=45)
            ctrl = ReferenceLoopController(
                env,
                ResourceBudget(max_steps=10, max_cost_pence=100),
                config=LoopConfig(est_tokens_per_call=200, est_cost_pence_per_call=45, max_ineffective_repeats=10),
            )
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_BUDGET)
            self.assertLessEqual(res.cost_pence_used, 100)
            self.assertIn("cost budget", res.reason)

    def test_11_expired_deadline_respects_drain_margin(self):
        with TemporaryDirectory() as tmp:
            env, _, _, _ = make_harness_env(tmp, "KES-DEADLINE")
            clock = MonotonicClock(now_ms=0)
            # Deadline 2,500ms, drain margin 1,000ms => effective window 1,500ms.
            # Each step takes 600ms model + 120ms tool = 720ms => 2 steps = 1,440ms, 3rd refused (60ms < 100ms min).
            policy = ScriptedPolicy([{"action": "run_check", "args": {"suite": "unit"}}], call_ms=600)
            ctrl = ReferenceLoopController(
                env,
                ResourceBudget(max_steps=20, deadline_ms=2_500, drain_margin_ms=1_000),
                clock=clock,
                config=LoopConfig(min_model_call_ms=100, max_ineffective_repeats=10),
            )
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.STOPPED_DEADLINE)
            self.assertLessEqual(res.elapsed_ms, 2_500 - 1_000)
            self.assertEqual(res.steps, 2)

    def test_12_cancellation_prevents_external_effect_commit(self):
        with TemporaryDirectory() as tmp:
            env, _, ledger, _ = make_harness_env(tmp, "KES-CANCEL", requires_migration=False)
            token = CancellationToken()

            def hook(step: int, phase: str):
                if step == 2 and phase == "pre_tool":
                    token.cancel("operator_aborted_before_ledger_write")

            policy = ScriptedPolicy(
                [
                    {"action": "apply_plan", "args": {"plan_id": "p1", "patch": "fix_all", "observed_epoch": 1}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10), cancel_token=token, on_step_hook=hook)
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.CANCELLED)
            self.assertEqual(ledger.count(), 0)

    def test_13_uncertain_business_effect_after_commit_reconciles_without_duplicate(self):
        with TemporaryDirectory() as tmp:
            def crash_after_effect(stage: str):
                if stage == "after_effect":
                    raise InjectedCrash("after_effect")

            env, harness, ledger, intent = make_harness_env(
                tmp, "KES-CRASH-AFTER", requires_migration=False, commit_fault=crash_after_effect
            )
            policy = ScriptedPolicy(
                [
                    {"action": "apply_plan", "args": {"plan_id": "p1", "patch": "fix_all", "observed_epoch": 1}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                    {"action": "complete", "args": {"summary": "reconciled via ledger after crash"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.VERIFIED_DONE)
            self.assertEqual(ledger.count(), 1)
            self.assertEqual(harness.state(intent.key)[0], "VERIFIED")

    def test_14_uncertain_business_effect_before_commit_holds_instead_of_blind_retry(self):
        with TemporaryDirectory() as tmp:
            def crash_before_effect(stage: str):
                if stage == "before_effect":
                    raise InjectedCrash("before_effect")

            env, harness, ledger, intent = make_harness_env(
                tmp, "KES-CRASH-BEFORE", requires_migration=False, commit_fault=crash_before_effect
            )
            policy = ScriptedPolicy(
                [
                    {"action": "apply_plan", "args": {"plan_id": "p1", "patch": "fix_all", "observed_epoch": 1}},
                    {"action": "commit_effect", "args": {"observed_epoch": 1}},
                    {"action": "complete", "args": {"summary": "should never reach here"}},
                ]
            )
            ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=10))
            res = ctrl.run(policy)
            self.assertEqual(res.disposition, Disposition.UNKNOWN_EFFECT_HELD)
            self.assertEqual(ledger.count(), 0)
            self.assertEqual(harness.state(intent.key)[0], "DISPATCHING")
            self.assertEqual(res.retries_used, 0)

    def test_15_abstention_and_escalation_dispositions(self):
        with TemporaryDirectory() as tmp:
            env, _, ledger, _ = make_harness_env(tmp, "KES-ABSTAIN")
            policy = ScriptedPolicy([{"action": "abstain", "args": {"reason": "specification ambiguous on multi-invoice cash conservation"}}])
            res = ReferenceLoopController(env, ResourceBudget(max_steps=5)).run(policy)
            self.assertEqual(res.disposition, Disposition.ABSTAINED)
            self.assertEqual(ledger.count(), 0)

        with TemporaryDirectory() as tmp:
            env, _, ledger, _ = make_harness_env(tmp, "KES-ESC")
            policy = ScriptedPolicy([{"action": "escalate", "args": {"owner": "platform-security", "reason": "egress host requires allowlist"}}])
            res = ReferenceLoopController(env, ResourceBudget(max_steps=5)).run(policy)
            self.assertEqual(res.disposition, Disposition.ESCALATED)
            self.assertIn("platform-security", res.reason)
            self.assertEqual(ledger.count(), 0)

    def test_16_negative_control_weakened_verifier_misses_missing_effect(self):
        """Proves why trusting intermediate tool success fails compared to the independent oracle."""
        with TemporaryDirectory() as tmp:
            env, _, ledger, _ = make_harness_env(tmp, "KES-NEG-ORACLE", requires_migration=True, requires_ledger_effect=True)
            env.execute_tool("inspect", {"target": "models/invoice.py"}, remaining_ms=5000)
            env.execute_tool("apply_plan", {"plan_id": "p1", "patch": "fix_unit", "observed_epoch": 1}, remaining_ms=5000)
            chk = env.execute_tool("run_check", {"suite": "unit"}, remaining_ms=5000)

            # Weakened oracle checks only that all intermediate tool calls returned ok and unit suite passed:
            weak_oracle_says_done = chk.ok and chk.data.get("passed") is True and env.intermediate_tool_successes == 3
            independent_verdict = env.independent_verify()
            self.assertTrue(weak_oracle_says_done)
            self.assertFalse(independent_verdict.passed)
            self.assertEqual(ledger.count(), 0)

    def test_17_adaptive_reasoning_budget_tiering(self):
        b = ResourceBudget(max_steps=10, deadline_ms=10_000, drain_margin_ms=1_000)
        self.assertEqual(select_reasoning_tier(b, now_ms=0, entropy_bits=2.0, unresolved_failures=2), ReasoningTier.HIGH)
        self.assertEqual(select_reasoning_tier(b, now_ms=0, entropy_bits=0.8, unresolved_failures=1), ReasoningTier.MEDIUM)
        # Tightening remaining steps to 20% forces VERIFY_ONLY regardless of entropy.
        b.steps_used = 8
        self.assertEqual(select_reasoning_tier(b, now_ms=0, entropy_bits=2.0, unresolved_failures=2), ReasoningTier.VERIFY_ONLY)
        self.assertAlmostEqual(belief_entropy({"a": 0.25, "b": 0.25, "c": 0.25, "d": 0.25}), 2.0, places=6)

    def test_18_mathematical_derivations_match_chapter_text(self):
        m = compute_all_examples()
        self.assertAlmostEqual(m["prior_entropy_bits"], 2.0, places=6)
        self.assertAlmostEqual(m["eig_truncated_bits"], 0.0, places=6)
        self.assertAlmostEqual(m["eig_coarse_bits"], 1.0, places=6)
        self.assertAlmostEqual(m["eig_digested_bits"], 2.0, places=6)
        self.assertAlmostEqual(m["post_after_5_tool_successes"], 0.5, places=6)
        self.assertAlmostEqual(m["post_after_repeated_same_suite"], 0.5, places=6)
        self.assertAlmostEqual(m["post_after_independent_oracle"], 0.98, places=6)
        self.assertEqual(m["effective_window_s"], 1440.0)
        self.assertEqual(m["max_full_cycles_before_drain"], 32.0)
        self.assertAlmostEqual(m["p_duplicate_blind_retry"], 0.315, places=6)


if __name__ == "__main__":
    unittest.main()
