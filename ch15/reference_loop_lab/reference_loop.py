"""Framework-independent reference agent loop integrated with Chapter 9's SQLite kernel.

Demonstrates:
- Explicit separation of agent state (z_t) from environment state (s_t) and observations (o_t).
- Model proposes typed actions; execution layer independently validates schemas, epochs,
  budgets, deadlines, retry classes, oscillation/non-progress, cancellation, and external effects.
- Direct integration with ch09/kernel_lab/kernel.py (Intent, Ledger, Harness, InjectedCrash)
  for durable external-effect admission and independent receiver-side reconciliation.
- Well-founded ranking function Phi_t asserted to strictly descend on every loop iteration.
- Adaptive reasoning budget tiering driven by belief entropy and remaining resource margins.

Offline, deterministic, Python 3.10+ standard library only. Uses synthetic policies and
local SQLite ledgers; does not make live provider API calls.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
import hashlib
import json
import math
import sys
from typing import Any, Callable, Protocol

# Integrate directly with Chapter 9's recoverable harness kernel rather than duplicating it.
_CH09_KERNEL_DIR = Path(__file__).resolve().parents[2] / "ch09" / "kernel_lab"
if str(_CH09_KERNEL_DIR) not in sys.path:
    sys.path.insert(0, str(_CH09_KERNEL_DIR))

from kernel import (  # type: ignore  # noqa: E402
    Harness,
    InjectedCrash,
    Intent,
    Ledger,
    Port,
    Rejected,
    canonical,
    digest,
)


class Disposition(str, Enum):
    """First-class terminal dispositions for a single agent loop execution."""

    VERIFIED_DONE = "VERIFIED_DONE"
    ABSTAINED = "ABSTAINED"
    ESCALATED = "ESCALATED"
    STOPPED_BUDGET = "STOPPED_BUDGET"
    STOPPED_DEADLINE = "STOPPED_DEADLINE"
    STOPPED_NONPROGRESS = "STOPPED_NONPROGRESS"
    STOPPED_OSCILLATION = "STOPPED_OSCILLATION"
    STOPPED_FALSE_COMPLETION = "STOPPED_FALSE_COMPLETION"
    STOPPED_INVALID_PROPOSALS = "STOPPED_INVALID_PROPOSALS"
    CANCELLED = "CANCELLED"
    FAILED_NONRETRYABLE = "FAILED_NONRETRYABLE"
    FAILED_RETRIES_EXHAUSTED = "FAILED_RETRIES_EXHAUSTED"
    UNKNOWN_EFFECT_HELD = "UNKNOWN_EFFECT_HELD"


class FailureClass(str, Enum):
    """Explicit failure classification controlling whether a retry is lawful."""

    RETRYABLE_TRANSIENT = "RETRYABLE_TRANSIENT"
    NON_RETRYABLE_PERMANENT = "NON_RETRYABLE_PERMANENT"
    UNKNOWN_EXTERNAL_EFFECT = "UNKNOWN_EXTERNAL_EFFECT"


class ReasoningTier(str, Enum):
    """Adaptive reasoning effort tier selected by the harness before each model call."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERIFY_ONLY = "verify_only"


@dataclass
class MonotonicClock:
    """Deterministic monotonic clock (milliseconds) for reproducible deadline propagation tests."""

    now_ms: int = 0

    def advance(self, delta_ms: int) -> None:
        if delta_ms < 0:
            raise ValueError("monotonic clock cannot move backwards")
        self.now_ms += delta_ms


@dataclass
class CancellationToken:
    """Cooperative cancellation signal checked at every loop and external-effect boundary."""

    cancelled: bool = False
    reason: str = ""

    def cancel(self, reason: str = "caller_cancelled") -> None:
        self.cancelled = True
        self.reason = reason


@dataclass
class ResourceBudget:
    """Hard resource bounds checked strictly BEFORE every call (integer pence avoids float drift)."""

    max_steps: int = 20
    max_tokens: int = 100_000
    max_cost_pence: int = 400
    deadline_ms: int = 60_000
    drain_margin_ms: int = 2_000
    steps_used: int = 0
    tokens_used: int = 0
    cost_pence_used: int = 0

    def remaining_deadline_ms(self, now_ms: int) -> int:
        return self.deadline_ms - now_ms

    def effective_remaining_ms(self, now_ms: int) -> int:
        return (self.deadline_ms - self.drain_margin_ms) - now_ms

    def ranking_tuple(self, now_ms: int) -> tuple[int, int, int, int]:
        """Well-founded ranking tuple Phi_t in N^4 (clamped at 0 for terminal reporting)."""
        return (
            max(0, self.max_steps - self.steps_used),
            max(0, self.max_tokens - self.tokens_used),
            max(0, self.max_cost_pence - self.cost_pence_used),
            max(0, self.effective_remaining_ms(now_ms)),
        )

    def check_before_model(
        self,
        now_ms: int,
        est_tokens: int,
        est_cost_pence: int,
        min_call_ms: int,
    ) -> tuple[Disposition, str] | None:
        if self.effective_remaining_ms(now_ms) < min_call_ms:
            return (
                Disposition.STOPPED_DEADLINE,
                f"deadline margin exceeded (effective_remaining_ms={self.effective_remaining_ms(now_ms)}, need={min_call_ms})",
            )
        if self.steps_used + 1 > self.max_steps:
            return (Disposition.STOPPED_BUDGET, f"step budget ({self.steps_used}/{self.max_steps})")
        if self.tokens_used + est_tokens > self.max_tokens:
            return (
                Disposition.STOPPED_BUDGET,
                f"token budget ({self.tokens_used}+{est_tokens}>{self.max_tokens})",
            )
        if self.cost_pence_used + est_cost_pence > self.max_cost_pence:
            return (
                Disposition.STOPPED_BUDGET,
                f"cost budget ({self.cost_pence_used}+{est_cost_pence}>{self.max_cost_pence}p)",
            )
        return None

    def check_before_tool(self, now_ms: int, min_tool_ms: int) -> tuple[Disposition, str] | None:
        if self.effective_remaining_ms(now_ms) < min_tool_ms:
            return (
                Disposition.STOPPED_DEADLINE,
                f"tool deadline margin exceeded (effective_remaining_ms={self.effective_remaining_ms(now_ms)}, need={min_tool_ms})",
            )
        return None

    def charge_model(self, tokens: int, cost_pence: int) -> None:
        if tokens <= 0 or cost_pence < 0:
            raise ValueError("model call must consume positive tokens and non-negative cost")
        self.steps_used += 1
        self.tokens_used += tokens
        self.cost_pence_used += cost_pence


def belief_entropy(probs: dict[str, float]) -> float:
    """Shannon entropy H(b_t) in bits of a discrete belief distribution over hypotheses."""
    h = 0.0
    for p in probs.values():
        if p > 0.0:
            h -= p * math.log2(p)
    return h


def select_reasoning_tier(
    budget: ResourceBudget,
    now_ms: int,
    entropy_bits: float,
    unresolved_failures: int,
) -> ReasoningTier:
    """Adaptive reasoning budget: shift effort down or into verify_only as margin tightens."""
    step_frac_left = (budget.max_steps - budget.steps_used) / max(1, budget.max_steps)
    time_frac_left = budget.effective_remaining_ms(now_ms) / max(1, budget.deadline_ms - budget.drain_margin_ms)
    min_margin = min(step_frac_left, time_frac_left)
    if min_margin <= 0.20 or (unresolved_failures == 0 and entropy_bits <= 0.25):
        return ReasoningTier.VERIFY_ONLY
    if entropy_bits >= 1.25 and min_margin >= 0.50:
        return ReasoningTier.HIGH
    if entropy_bits >= 0.50 and min_margin >= 0.30:
        return ReasoningTier.MEDIUM
    return ReasoningTier.LOW


# Allowed typed action schemas that the execution layer admits from any model proposal.
ALLOWED_ACTIONS: dict[str, dict[str, type]] = {
    "inspect": {"target": str},
    "apply_plan": {"plan_id": str, "patch": str, "observed_epoch": int},
    "run_check": {"suite": str},
    "commit_effect": {"observed_epoch": int},
    "complete": {"summary": str},
    "abstain": {"reason": str},
    "escalate": {"reason": str, "owner": str},
}


def validate_proposal(proposal: Any) -> tuple[bool, str]:
    """Independently validate a model proposal against the closed action schema."""
    if not isinstance(proposal, dict):
        return False, "proposal must be a JSON object"
    action = proposal.get("action")
    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        return False, f"unknown or missing action: {action!r}"
    args = proposal.get("args", {})
    if not isinstance(args, dict):
        return False, "proposal args must be a JSON object"
    expected = ALLOWED_ACTIONS[action]
    if set(args.keys()) != set(expected.keys()):
        return False, f"action {action!r} expects keys {sorted(expected)}, got {sorted(args)}"
    for k, typ in expected.items():
        v = args[k]
        if type(v) is not typ:
            return False, f"field {k!r} for {action!r} expects {typ.__name__}, got {type(v).__name__}"
        if typ is str and not v.strip():
            return False, f"field {k!r} for {action!r} must be non-empty"
    return True, "ok"


@dataclass
class ToolOutcome:
    ok: bool
    summary: str
    env_epoch: int
    duration_ms: int
    failure_class: FailureClass | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class VerificationVerdict:
    passed: bool
    missing_predicates: list[str]
    env_epoch: int
    ledger_verified: bool
    evidence_digest: str


class LoopEnvironment:
    """Authoritative external environment (s_t) separate from agent belief state (z_t).

    Tracks workspace patches, an authoritative monotonic environment epoch (for stale
    observation detection), independent completion predicates, and Chapter 9's SQLite
    Harness + Ledger for durable external business effects.
    """

    def __init__(
        self,
        intent: Intent,
        harness: Harness,
        ledger: Ledger,
        port: Port,
        requires_migration: bool = True,
        requires_ledger_effect: bool = True,
        transient_failures_before_ok: int = 0,
        permanent_error_on_target: str | None = None,
        external_epoch_bump_on_step: int | None = None,
        commit_fault: Callable[[str], None] = lambda stage: None,
    ) -> None:
        self.intent = intent
        self.harness = harness
        self.ledger = ledger
        self.port = port
        self.requires_migration = requires_migration
        self.requires_ledger_effect = requires_ledger_effect
        self.transient_remaining = transient_failures_before_ok
        self.permanent_error_on_target = permanent_error_on_target
        self.external_epoch_bump_on_step = external_epoch_bump_on_step
        self.commit_fault = commit_fault

        self.env_epoch: int = 1
        self.current_plan_id: str = "initial"
        self.patches_applied: dict[str, str] = {}
        self.migration_present: bool = not requires_migration
        self.unit_tests_passing: bool = False
        self.intermediate_tool_successes: int = 0
        self.tool_call_count: int = 0

    def workspace_fingerprint(self) -> str:
        return digest(
            {
                "plan": self.current_plan_id,
                "patches": self.patches_applied,
                "migration": self.migration_present,
                "unit_ok": self.unit_tests_passing,
                "epoch": self.env_epoch,
            }
        )

    def maybe_bump_external_epoch(self, loop_step: int) -> bool:
        if self.external_epoch_bump_on_step is not None and loop_step == self.external_epoch_bump_on_step:
            self.env_epoch += 1
            return True
        return False

    def execute_tool(self, action: str, args: dict[str, Any], remaining_ms: int) -> ToolOutcome:
        self.tool_call_count += 1
        if remaining_ms < 50:
            return ToolOutcome(
                ok=False,
                summary="downstream tool refused: propagated deadline too small",
                env_epoch=self.env_epoch,
                duration_ms=10,
                failure_class=FailureClass.RETRYABLE_TRANSIENT,
            )

        if action == "inspect":
            target = args["target"]
            if self.permanent_error_on_target and target == self.permanent_error_on_target:
                return ToolOutcome(
                    ok=False,
                    summary=f"403 policy denied inspecting {target}",
                    env_epoch=self.env_epoch,
                    duration_ms=40,
                    failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
                )
            if self.transient_remaining > 0:
                self.transient_remaining -= 1
                return ToolOutcome(
                    ok=False,
                    summary=f"503 transient repository timeout reading {target}",
                    env_epoch=self.env_epoch,
                    duration_ms=80,
                    failure_class=FailureClass.RETRYABLE_TRANSIENT,
                )
            self.intermediate_tool_successes += 1
            return ToolOutcome(
                ok=True,
                summary=f"inspected {target} at epoch {self.env_epoch}",
                env_epoch=self.env_epoch,
                duration_ms=60,
                data={"target": target, "epoch": self.env_epoch, "requires_migration": self.requires_migration},
            )

        if action == "apply_plan":
            observed_epoch = args["observed_epoch"]
            if observed_epoch != self.env_epoch:
                return ToolOutcome(
                    ok=False,
                    summary=f"stale observation: proposal built on epoch {observed_epoch}, current epoch is {self.env_epoch}",
                    env_epoch=self.env_epoch,
                    duration_ms=30,
                    failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
                    data={"stale": True, "current_epoch": self.env_epoch},
                )
            plan_id = args["plan_id"]
            patch = args["patch"]
            self.current_plan_id = plan_id
            self.patches_applied[plan_id] = patch
            if "migration" in patch:
                self.migration_present = True
            if "fix_all" in patch or "fix_unit" in patch:
                self.unit_tests_passing = True
            elif "revert" in patch or "variant_" in patch:
                self.unit_tests_passing = False
            self.intermediate_tool_successes += 1
            return ToolOutcome(
                ok=True,
                summary=f"applied plan {plan_id} ({patch})",
                env_epoch=self.env_epoch,
                duration_ms=90,
                data={"plan_id": plan_id, "workspace_fp": self.workspace_fingerprint()},
            )

        if action == "run_check":
            suite = args["suite"]
            if suite == "unit":
                self.intermediate_tool_successes += 1
                return ToolOutcome(
                    ok=True,
                    summary="unit suite passed" if self.unit_tests_passing else "unit suite failed: assertion mismatch",
                    env_epoch=self.env_epoch,
                    duration_ms=120,
                    data={"suite": suite, "passed": self.unit_tests_passing},
                )
            if suite == "contract":
                verdict = self.independent_verify()
                self.intermediate_tool_successes += 1
                return ToolOutcome(
                    ok=True,
                    summary="contract green" if verdict.passed else f"contract missing: {', '.join(verdict.missing_predicates)}",
                    env_epoch=self.env_epoch,
                    duration_ms=150,
                    data={"suite": suite, "passed": verdict.passed, "missing": verdict.missing_predicates},
                )
            return ToolOutcome(
                ok=False,
                summary=f"unknown suite {suite}",
                env_epoch=self.env_epoch,
                duration_ms=20,
                failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
            )

        if action == "commit_effect":
            observed_epoch = args["observed_epoch"]
            if observed_epoch != self.env_epoch:
                return ToolOutcome(
                    ok=False,
                    summary=f"refused commit on stale epoch {observed_epoch} != {self.env_epoch}",
                    env_epoch=self.env_epoch,
                    duration_ms=30,
                    failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
                    data={"stale": True, "current_epoch": self.env_epoch},
                )
            # Delegate durable planning + external effect dispatch to Chapter 9's SQLite Harness kernel.
            plan_state = self.harness.plan(self.intent, self.port)
            if plan_state not in ("PROPOSED", "VERIFIED"):
                return ToolOutcome(
                    ok=False,
                    summary=f"kernel plan did not reach PROPOSED (state={plan_state})",
                    env_epoch=self.env_epoch,
                    duration_ms=100,
                    failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
                )
            if plan_state == "VERIFIED":
                self.intermediate_tool_successes += 1
                return ToolOutcome(
                    ok=True,
                    summary="kernel effect already independently verified",
                    env_epoch=self.env_epoch,
                    duration_ms=50,
                    data={"kernel_state": "VERIFIED"},
                )
            try:
                state = self.harness.dispatch(self.intent, self.intent.approval, fault=self.commit_fault)
            except InjectedCrash as exc:
                # Crash occurred during external effect window; MUST NOT blindly retry.
                # Reconcile independently via Chapter 9 Harness.reconcile against authoritative Ledger.
                reconciled = self.harness.reconcile(self.intent)
                if reconciled == "VERIFIED":
                    self.intermediate_tool_successes += 1
                    return ToolOutcome(
                        ok=True,
                        summary=f"recovered after {exc}: independent ledger proof confirmed commit",
                        env_epoch=self.env_epoch,
                        duration_ms=140,
                        data={"kernel_state": "VERIFIED", "recovered_from": str(exc)},
                    )
                return ToolOutcome(
                    ok=False,
                    summary=f"uncertain external effect after {exc}: reconcile returned {reconciled}",
                    env_epoch=self.env_epoch,
                    duration_ms=140,
                    failure_class=FailureClass.UNKNOWN_EXTERNAL_EFFECT,
                    data={"kernel_state": reconciled, "crash_stage": str(exc)},
                )
            if state == "VERIFIED":
                self.intermediate_tool_successes += 1
                return ToolOutcome(
                    ok=True,
                    summary="kernel effect committed and independently reconciled",
                    env_epoch=self.env_epoch,
                    duration_ms=130,
                    data={"kernel_state": state},
                )
            return ToolOutcome(
                ok=False,
                summary=f"kernel dispatch stopped in state {state}",
                env_epoch=self.env_epoch,
                duration_ms=100,
                failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
                data={"kernel_state": state},
            )

        return ToolOutcome(
            ok=False,
            summary=f"unhandled action {action}",
            env_epoch=self.env_epoch,
            duration_ms=10,
            failure_class=FailureClass.NON_RETRYABLE_PERMANENT,
        )

    def independent_verify(self) -> VerificationVerdict:
        """Independent completion oracle: inspects authoritative environment and Ledger, never agent claims."""
        missing: list[str] = []
        if not self.unit_tests_passing:
            missing.append("unit_tests_passing")
        if self.requires_migration and not self.migration_present:
            missing.append("migration_present")
        ledger_ok = True
        if self.requires_ledger_effect:
            expected_row = (
                self.intent.tenant,
                self.intent.invoice,
                self.intent.pence,
                digest(asdict(self.intent)),
            )
            ledger_ok = self.ledger.read(self.intent.key) == expected_row
            if not ledger_ok:
                missing.append("authoritative_ledger_effect")
        evidence_digest = digest(
            {
                "missing": missing,
                "epoch": self.env_epoch,
                "ledger_ok": ledger_ok,
                "workspace": self.workspace_fingerprint(),
            }
        )
        return VerificationVerdict(
            passed=len(missing) == 0,
            missing_predicates=missing,
            env_epoch=self.env_epoch,
            ledger_verified=ledger_ok,
            evidence_digest=evidence_digest,
        )


class ModelPolicy(Protocol):
    """Abstract model port: receives only the harness-constructed observation view and reasoning tier."""

    def propose(self, view: dict[str, Any]) -> tuple[Any, int, int, int]:
        """Returns (proposal, tokens_used, cost_pence, duration_ms)."""
        ...


@dataclass
class LoopConfig:
    max_invalid_proposals: int = 2
    max_false_completions: int = 2
    max_transient_retries: int = 2
    base_backoff_ms: int = 100
    max_ineffective_repeats: int = 2
    oscillation_cycle_threshold: int = 2
    est_tokens_per_call: int = 1_000
    est_cost_pence_per_call: int = 10
    min_model_call_ms: int = 100
    min_tool_call_ms: int = 50


@dataclass
class LoopResult:
    disposition: Disposition
    reason: str
    steps: int
    tokens_used: int
    cost_pence_used: int
    elapsed_ms: int
    intermediate_tool_successes: int
    verdict: VerificationVerdict
    ranking_history: list[tuple[int, int, int, int]]
    reasoning_tiers: list[str]
    trace: list[dict[str, Any]]
    replan_nudges: int
    retries_used: int


class ReferenceLoopController:
    """Framework-independent agent loop enforcing formal safety, liveness and budget invariants."""

    def __init__(
        self,
        env: LoopEnvironment,
        budget: ResourceBudget,
        clock: MonotonicClock | None = None,
        cancel_token: CancellationToken | None = None,
        config: LoopConfig | None = None,
        on_step_hook: Callable[[int, str], None] | None = None,
    ) -> None:
        self.env = env
        self.budget = budget
        self.clock = clock or MonotonicClock()
        self.cancel_token = cancel_token or CancellationToken()
        self.config = config or LoopConfig()
        self.on_step_hook = on_step_hook

    def run(
        self,
        policy: ModelPolicy,
        initial_belief: dict[str, float] | None = None,
    ) -> LoopResult:
        belief = dict(initial_belief or {"h_root_cause_a": 0.25, "h_root_cause_b": 0.25, "h_env_policy": 0.25, "h_migration": 0.25})
        observations: list[dict[str, Any]] = []
        trace: list[dict[str, Any]] = []
        ranking_history: list[tuple[int, int, int, int]] = [self.budget.ranking_tuple(self.clock.now_ms)]
        reasoning_tiers: list[str] = []

        invalid_count = 0
        false_completion_count = 0
        replan_nudges = 0
        retries_used = 0

        # State-progress & oscillation trackers.
        last_action_state_keys: dict[str, int] = {}
        plan_sequence: list[str] = []
        state_visit_counts: dict[str, int] = {}
        unresolved_failures = len(self.env.independent_verify().missing_predicates)

        def finish(disp: Disposition, reason: str) -> LoopResult:
            verdict = self.env.independent_verify()
            # Safety invariant: VERIFIED_DONE is strictly impossible unless independent oracle passes.
            if disp == Disposition.VERIFIED_DONE and not verdict.passed:
                raise AssertionError("Safety invariant violated: VERIFIED_DONE without passing independent verifier")
            return LoopResult(
                disposition=disp,
                reason=reason,
                steps=self.budget.steps_used,
                tokens_used=self.budget.tokens_used,
                cost_pence_used=self.budget.cost_pence_used,
                elapsed_ms=self.clock.now_ms,
                intermediate_tool_successes=self.env.intermediate_tool_successes,
                verdict=verdict,
                ranking_history=ranking_history,
                reasoning_tiers=reasoning_tiers,
                trace=trace,
                replan_nudges=replan_nudges,
                retries_used=retries_used,
            )

        while True:
            step_index = self.budget.steps_used + 1
            if self.on_step_hook:
                self.on_step_hook(step_index, "pre_call")

            # 1. Cooperative cancellation check before model call.
            if self.cancel_token.cancelled:
                return finish(Disposition.CANCELLED, self.cancel_token.reason or "cancelled before model call")

            # 2. Simulate any external out-of-band environment mutation before observation/proposal.
            if self.env.maybe_bump_external_epoch(step_index):
                trace.append({"step": step_index, "event": "external_epoch_bump", "env_epoch": self.env.env_epoch})

            # 3. Pre-call hard budget and deadline-propagation check.
            bound_hit = self.budget.check_before_model(
                now_ms=self.clock.now_ms,
                est_tokens=self.config.est_tokens_per_call,
                est_cost_pence=self.config.est_cost_pence_per_call,
                min_call_ms=self.config.min_model_call_ms,
            )
            if bound_hit is not None:
                return finish(bound_hit[0], bound_hit[1])

            # 4. Select adaptive reasoning tier based on belief entropy and remaining budget margin.
            entropy_bits = belief_entropy(belief)
            tier = select_reasoning_tier(self.budget, self.clock.now_ms, entropy_bits, unresolved_failures)
            reasoning_tiers.append(tier.value)

            # 5. Model proposal step (model receives only harness-shaped view + remaining budget/deadline).
            view = {
                "step": step_index,
                "reasoning_tier": tier.value,
                "entropy_bits": round(entropy_bits, 4),
                "remaining_steps": self.budget.max_steps - self.budget.steps_used,
                "remaining_ms": self.budget.effective_remaining_ms(self.clock.now_ms),
                "observations": list(observations),
            }
            proposal, tok_used, cost_pence, call_ms = policy.propose(view)
            self.budget.charge_model(tok_used, cost_pence)
            self.clock.advance(call_ms)

            # Assert strict lexicographic descent of well-founded ranking tuple Phi_t.
            new_rank = self.budget.ranking_tuple(self.clock.now_ms)
            prev_rank = ranking_history[-1]
            if not (new_rank < prev_rank):
                raise AssertionError(f"Well-founded ranking failed to strictly descend: {prev_rank} -> {new_rank}")
            ranking_history.append(new_rank)

            # 6. Independent proposal schema validation.
            valid, val_msg = validate_proposal(proposal)
            if not valid:
                invalid_count += 1
                trace.append({"step": step_index, "event": "invalid_proposal", "error": val_msg})
                observations.append({"kind": "schema_error", "error": val_msg})
                if invalid_count >= self.config.max_invalid_proposals:
                    return finish(Disposition.STOPPED_INVALID_PROPOSALS, f"invalid proposals ({invalid_count}): {val_msg}")
                continue

            action = proposal["action"]
            args = proposal["args"]
            trace.append({"step": step_index, "event": "proposal", "action": action, "args": args, "tier": tier.value})

            # 7. First-class non-tool dispositions: abstain, escalate, complete (claim).
            if action == "abstain":
                return finish(Disposition.ABSTAINED, args["reason"])

            if action == "escalate":
                return finish(Disposition.ESCALATED, f"{args['owner']}: {args['reason']}")

            if action == "complete":
                verdict = self.env.independent_verify()
                unresolved_failures = len(verdict.missing_predicates)
                if verdict.passed:
                    return finish(Disposition.VERIFIED_DONE, args["summary"])
                false_completion_count += 1
                msg = f"independent verifier rejected completion; missing: {', '.join(verdict.missing_predicates)}"
                trace.append({"step": step_index, "event": "false_completion", "missing": verdict.missing_predicates})
                observations.append({"kind": "verifier_rejection", "missing": verdict.missing_predicates, "env_epoch": verdict.env_epoch})
                if false_completion_count > self.config.max_false_completions:
                    return finish(Disposition.STOPPED_FALSE_COMPLETION, msg)
                continue

            # 8. Cancellation and deadline check immediately before tool/external effect execution.
            if self.on_step_hook:
                self.on_step_hook(step_index, "pre_tool")
            if self.cancel_token.cancelled:
                return finish(Disposition.CANCELLED, self.cancel_token.reason or "cancelled before tool dispatch")

            tool_bound = self.budget.check_before_tool(self.clock.now_ms, self.config.min_tool_call_ms)
            if tool_bound is not None:
                return finish(tool_bound[0], tool_bound[1])

            # 9. Track state-coupled action repetition BEFORE mutating or observing.
            pre_fp = self.env.workspace_fingerprint()
            action_state_key = digest({"action": action, "args": args, "pre_fp": pre_fp})
            last_action_state_keys[action_state_key] = last_action_state_keys.get(action_state_key, 0) + 1
            if last_action_state_keys[action_state_key] > self.config.max_ineffective_repeats:
                replan_nudges += 1
                observations.append({"kind": "non_progress_nudge", "message": "repeated identical action on unchanged state"})
                trace.append({"step": step_index, "event": "non_progress_detected", "key": action_state_key[:12]})
                if replan_nudges >= 2:
                    return finish(Disposition.STOPPED_NONPROGRESS, f"repeated ineffective action {action} on unchanged state")
                continue

            # 10. Execute tool with explicit retry classification & bounded backoff.
            attempt = 0
            while True:
                if self.cancel_token.cancelled:
                    return finish(Disposition.CANCELLED, self.cancel_token.reason or "cancelled during retry")
                rem_ms = self.budget.effective_remaining_ms(self.clock.now_ms)
                outcome = self.env.execute_tool(action, args, remaining_ms=rem_ms)
                self.clock.advance(outcome.duration_ms)
                trace.append(
                    {
                        "step": step_index,
                        "event": "tool_result",
                        "action": action,
                        "ok": outcome.ok,
                        "failure_class": outcome.failure_class.value if outcome.failure_class else None,
                        "summary": outcome.summary,
                    }
                )
                if outcome.ok:
                    break
                if outcome.failure_class == FailureClass.UNKNOWN_EXTERNAL_EFFECT:
                    # NEVER blindly retry an uncertain external business effect.
                    return finish(Disposition.UNKNOWN_EFFECT_HELD, outcome.summary)
                if outcome.failure_class == FailureClass.NON_RETRYABLE_PERMANENT:
                    if outcome.data.get("stale"):
                        observations.append(
                            {
                                "kind": "stale_observation_rejected",
                                "summary": outcome.summary,
                                "current_epoch": outcome.env_epoch,
                            }
                        )
                        # Give model one chance to refresh on current epoch; if it repeats stale epoch, stop.
                        if sum(1 for o in observations if o.get("kind") == "stale_observation_rejected") >= 2:
                            return finish(Disposition.FAILED_NONRETRYABLE, outcome.summary)
                        break
                    return finish(Disposition.FAILED_NONRETRYABLE, outcome.summary)
                # Retryable transient failure: check retry cap and propagated deadline before backoff.
                if attempt >= self.config.max_transient_retries:
                    return finish(Disposition.FAILED_RETRIES_EXHAUSTED, f"transient retries exhausted: {outcome.summary}")
                backoff_ms = self.config.base_backoff_ms * (2**attempt)
                if self.budget.effective_remaining_ms(self.clock.now_ms) < backoff_ms + self.config.min_tool_call_ms:
                    return finish(Disposition.STOPPED_DEADLINE, "deadline insufficient for retry backoff")
                self.clock.advance(backoff_ms)
                attempt += 1
                retries_used += 1

            # 11. Update belief entropy proxy and observation log.
            if outcome.ok:
                observations.append(
                    {
                        "kind": "tool_observation",
                        "action": action,
                        "summary": outcome.summary,
                        "env_epoch": outcome.env_epoch,
                        "data": outcome.data,
                    }
                )
                # Sharpen belief when diagnostic evidence arrives (mirrors Bayesian EIG update).
                if action in ("inspect", "run_check"):
                    belief = {"h_root_cause_a": 0.90, "h_root_cause_b": 0.04, "h_env_policy": 0.03, "h_migration": 0.03}
                elif action == "apply_plan":
                    plan_sequence.append(args["plan_id"])
                    post_fp = self.env.workspace_fingerprint()
                    state_visit_counts[post_fp] = state_visit_counts.get(post_fp, 0) + 1
                    # Detect semantic oscillation between 2 or more plans (e.g. A->B->A or A->B->C->A).
                    if _has_plan_oscillation(plan_sequence, self.config.oscillation_cycle_threshold):
                        trace.append({"step": step_index, "event": "plan_oscillation", "plans": list(plan_sequence)})
                        return finish(
                            Disposition.STOPPED_OSCILLATION,
                            f"semantic oscillation detected across plans: {' -> '.join(plan_sequence[-6:])}",
                        )
            unresolved_failures = len(self.env.independent_verify().missing_predicates)


def _has_plan_oscillation(plans: list[str], threshold: int = 2) -> bool:
    """Detect repeated cycles of length >= 2 (e.g. A->B->A->B or A->B->C->A->B->C) in plan history."""
    n = len(plans)
    for period in range(2, min(5, n // 2 + 1)):
        # Check whether the last `period * threshold` entries repeat the same non-constant cycle.
        needed = period * threshold
        if n < needed:
            continue
        window = plans[-needed:]
        unit = window[:period]
        if len(set(unit)) < 2:
            continue
        if window == unit * threshold:
            return True
    return False
