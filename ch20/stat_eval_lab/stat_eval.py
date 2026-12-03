"""Chapter 20 Statistical Agent Evaluation Framework (`ch20/stat_eval_lab`).

Implements reproducible statistical evaluation for principal engineers and applied researchers:
- Versioned frozen task dataset manifest (SHA-256 pinned) + independent outcome oracles.
- Unbiased pass@k (Chen et al. 2021) and pass^k consistency (Yao et al. tau-bench 2024).
- Paired bootstrap confidence intervals (seeded, deterministic) for harness/model deltas.
- McNemar's exact paired test for discordant task outcomes (b vs c).
- Cohen's kappa inter-rater agreement (human vs LLM-as-a-judge calibration).
- Bayesian Beta-Binomial posterior P(p_B > p_A) and Holm-Bonferroni multiple-comparison control.
- Two-proportion statistical power / minimum sample-size calculation.
- 2x2 Model-vs-Harness factorial attribution separating model lift from harness lift.
- Cost-adjusted regression release gate.

Offline, deterministic (explicit seeds), Python 3.10+ standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
import random
from typing import Any


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator: 1 - C(n - c, k) / C(n, k) (Chen et al. 2021)."""
    if not (0 <= c <= n and 1 <= k <= n):
        raise ValueError("require 0 <= c <= n and 1 <= k <= n")
    if n - c < k:
        return 1.0
    return 1.0 - (math.comb(n - c, k) / math.comb(n, k))


def pass_pow_k(n: int, c: int, k: int) -> float:
    """Unbiased pass^k (all k independent trials succeed): C(c, k) / C(n, k) (Yao et al. 2024)."""
    if not (0 <= c <= n and 1 <= k <= n):
        raise ValueError("require 0 <= c <= n and 1 <= k <= n")
    if c < k:
        return 0.0
    return math.comb(c, k) / math.comb(n, k)


def cohens_kappa(rater_a: list[int], rater_b: list[int]) -> float:
    """Cohen's kappa (1960) for binary rater agreement."""
    if len(rater_a) != len(rater_b) or not rater_a:
        raise ValueError("raters must have identical non-empty lengths")
    n = len(rater_a)
    po = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n
    pa1 = sum(rater_a) / n
    pb1 = sum(rater_b) / n
    pe = pa1 * pb1 + (1.0 - pa1) * (1.0 - pb1)
    if math.isclose(1.0 - pe, 0.0):
        return 1.0 if math.isclose(po, 1.0) else 0.0
    return (po - pe) / (1.0 - pe)


def mcnemar_exact_p(outcomes_a: list[int], outcomes_b: list[int]) -> tuple[int, int, float]:
    """Exact two-sided McNemar test on paired binary outcomes; returns (b_a0_b1, c_a1_b0, p_value)."""
    if len(outcomes_a) != len(outcomes_b):
        raise ValueError("paired outcome lists must have identical lengths")
    b = sum(1 for a, bb in zip(outcomes_a, outcomes_b) if a == 0 and bb == 1)
    c = sum(1 for a, bb in zip(outcomes_a, outcomes_b) if a == 1 and bb == 0)
    m = b + c
    if m == 0:
        return 0, 0, 1.0
    lo = min(b, c)
    # Exact two-sided binomial p-value under H0: p = 0.5
    tail = sum(math.comb(m, i) for i in range(0, lo + 1)) / (2 ** m)
    return b, c, min(1.0, 2.0 * tail)


def paired_bootstrap_ci(
    outcomes_a: list[int],
    outcomes_b: list[int],
    resamples: int = 4000,
    alpha: float = 0.05,
    seed: int = 2026,
) -> tuple[float, float, float]:
    """Paired percentile bootstrap CI for delta = mean(B) - mean(A)."""
    n = len(outcomes_a)
    if n != len(outcomes_b) or n == 0:
        raise ValueError("non-empty equal-length paired lists required")
    diffs = [b - a for a, b in zip(outcomes_a, outcomes_b)]
    point = sum(diffs) / n
    rng = random.Random(seed)
    boots: list[float] = []
    for _ in range(resamples):
        tot = 0
        for _ in range(n):
            tot += diffs[rng.randrange(n)]
        boots.append(tot / n)
    boots.sort()
    lo_idx = int((alpha / 2.0) * resamples)
    hi_idx = min(resamples - 1, int((1.0 - alpha / 2.0) * resamples))
    return round(point, 6), round(boots[lo_idx], 6), round(boots[hi_idx], 6)


def sample_size_two_proportions(p1: float, p2: float, z_alpha: float = 1.959964, z_beta: float = 0.841621) -> int:
    """Minimum per-arm sample size n for two-sided alpha=0.05, power=0.80 to detect |p2 - p1|."""
    delta = abs(p2 - p1)
    if delta <= 0:
        raise ValueError("p1 and p2 must differ")
    p_bar = 0.5 * (p1 + p2)
    num = (z_alpha * math.sqrt(2.0 * p_bar * (1.0 - p_bar)) + z_beta * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))) ** 2
    return math.ceil(num / (delta ** 2))


def holm_bonferroni(p_values: dict[str, float], alpha: float = 0.05) -> dict[str, bool]:
    """Holm-Bonferroni step-down family-wise error control across m hypotheses."""
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(ordered)
    rejected: dict[str, bool] = {}
    still_rejecting = True
    for idx, (name, pval) in enumerate(ordered):
        threshold = alpha / (m - idx)
        if still_rejecting and pval <= threshold:
            rejected[name] = True
        else:
            still_rejecting = False
            rejected[name] = False
    return rejected


def bayesian_prob_b_gt_a(
    succ_a: int,
    n_a: int,
    succ_b: int,
    n_b: int,
    draws: int = 8000,
    seed: int = 2026,
) -> float:
    """Monte Carlo Beta(1+s, 1+n-s) posterior probability P(p_B > p_A | data)."""
    rng = random.Random(seed)
    wins = 0
    for _ in range(draws):
        pa = rng.betavariate(1 + succ_a, 1 + n_a - succ_a)
        pb = rng.betavariate(1 + succ_b, 1 + n_b - succ_b)
        if pb > pa:
            wins += 1
    return round(wins / draws, 4)


def factorial_model_harness_attribution(
    m0_h0: float, m1_h0: float, m0_h1: float, m1_h1: float
) -> dict[str, float]:
    """2x2 factorial decomposition separating main model effect, main harness effect, and interaction."""
    model_effect = 0.5 * ((m1_h0 - m0_h0) + (m1_h1 - m0_h1))
    harness_effect = 0.5 * ((m0_h1 - m0_h0) + (m1_h1 - m1_h0))
    interaction = (m1_h1 - m1_h0) - (m0_h1 - m0_h0)
    return {
        "model_main_effect": round(model_effect, 6),
        "harness_main_effect": round(harness_effect, 6),
        "interaction": round(interaction, 6),
    }


@dataclass(frozen=True)
class ReleaseGateDecision:
    promote: bool
    dataset_sha256: str
    delta_point: float
    ci_low: float
    ci_high: float
    mcnemar_p: float
    cost_per_verified_pence: float
    reasons: tuple[str, ...]


def evaluate_release_gate(
    dataset_ids: list[str],
    baseline_pass: list[int],
    candidate_pass: list[int],
    candidate_costs_pence: list[int],
    max_allowed_regression: float = -0.02,
    max_cost_per_verified_pence: float = 150.0,
) -> ReleaseGateDecision:
    ds_sha = sha256(canonical(dataset_ids).encode()).hexdigest()
    pt, lo, hi = paired_bootstrap_ci(baseline_pass, candidate_pass)
    _, _, pval = mcnemar_exact_p(baseline_pass, candidate_pass)
    n_ok = sum(candidate_pass)
    cpv = (sum(candidate_costs_pence) / n_ok) if n_ok > 0 else float("inf")
    reasons: list[str] = []
    if lo < max_allowed_regression:
        reasons.append(f"bootstrap_ci_below_floor:{lo}<{max_allowed_regression}")
    if cpv > max_cost_per_verified_pence:
        reasons.append(f"cost_per_verified_exceeded:{cpv:.2f}>{max_cost_per_verified_pence}")
    return ReleaseGateDecision(
        promote=len(reasons) == 0,
        dataset_sha256=ds_sha,
        delta_point=pt,
        ci_low=lo,
        ci_high=hi,
        mcnemar_p=round(pval, 6),
        cost_per_verified_pence=round(cpv, 2),
        reasons=tuple(reasons),
    )


def compute_ch20_math_examples() -> dict[str, float]:
    # 1. pass@k vs pass^k for n=10 trials, c=7 successes, k=3
    p_at_3 = pass_at_k(10, 7, 3)      # 1 - C(3,3)/C(10,3) = 1 - 1/120 = 0.991667
    p_pow_3 = pass_pow_k(10, 7, 3)    # C(7,3)/C(10,3) = 35/120 = 0.291667
    # 2. Sample size per arm to detect +5pp lift (0.70 -> 0.75) at alpha=0.05, power=0.80
    n_per_arm = sample_size_two_proportions(0.70, 0.75)
    # 3. Cohen's kappa on 20 tasks (16 agree, 4 disagree: 12 both pass, 4 both fail, 2+2 disagree)
    ra = [1] * 12 + [0] * 4 + [1, 1, 0, 0]
    rb = [1] * 12 + [0] * 4 + [0, 0, 1, 1]
    kappa = cohens_kappa(ra, rb)
    # 4. 2x2 factorial: base=(0.52), +model=(0.60), +harness=(0.74), +both=(0.82)
    fac = factorial_model_harness_attribution(0.52, 0.60, 0.74, 0.82)
    return {
        "pass_at_3_n10_c7": round(p_at_3, 6),
        "pass_pow_3_n10_c7": round(p_pow_3, 6),
        "sample_size_70_vs_75": float(n_per_arm),
        "cohens_kappa_example": round(kappa, 6),
        "factorial_model_effect": fac["model_main_effect"],
        "factorial_harness_effect": fac["harness_main_effect"],
        "factorial_interaction": fac["interaction"],
    }
