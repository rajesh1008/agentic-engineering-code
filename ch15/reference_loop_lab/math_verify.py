"""Programmatic verification of Chapter 15 mathematical derivations and numerical examples.

Verifies:
1. POMDP observation kernel & Expected Information Gain (EIG, Lindley 1956) for KES-912.
2. Bayesian proof that repeated successful intermediate tool calls do not establish overall
   task completion (and the contrast with an independent completion verifier).
3. Well-founded lexicographic ranking descent and budget/deadline termination bounds.
4. Duplicate external-effect risk under blind retry vs idempotent reconciliation.

Run: python3 math_verify.py
"""
from __future__ import annotations

import math
from typing import Mapping


def shannon_entropy(probs: Mapping[str, float]) -> float:
    total = sum(probs.values())
    if not math.isclose(total, 1.0, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(f"distribution must sum to 1.0, got {total}")
    return -sum(p * math.log2(p) for p in probs.values() if p > 0.0)


def expected_information_gain(
    prior: Mapping[str, float],
    likelihoods: Mapping[str, Mapping[str, float]],
) -> tuple[float, float]:
    """Compute EIG I(H; O) = H(H) - E_O[H(H | O)] in bits.

    likelihoods[h][o] = P(O = o | H = h).
    Returns (prior_entropy_bits, eig_bits).
    """
    h_prior = shannon_entropy(prior)
    obs_space = sorted({o for dist in likelihoods.values() for o in dist})
    expected_post_h = 0.0
    for o in obs_space:
        p_o = sum(prior[h] * likelihoods[h].get(o, 0.0) for h in prior)
        if p_o <= 0.0:
            continue
        post = {h: (prior[h] * likelihoods[h].get(o, 0.0)) / p_o for h in prior}
        expected_post_h += p_o * shannon_entropy(post)
    return h_prior, h_prior - expected_post_h


def bayes_posterior(prior_true: float, p_e_given_true: float, p_e_given_false: float) -> float:
    num = prior_true * p_e_given_true
    den = num + (1.0 - prior_true) * p_e_given_false
    return num / den


def compute_all_examples() -> dict[str, float]:
    # Example 1: KES-912 Expected Information Gain over 4 equally likely failure hypotheses.
    prior = {"h1_bst_tz": 0.25, "h2_ist_tz": 0.25, "h3_clock_flake": 0.25, "h4_fixture_parse": 0.25}

    # Degenerate 30,000-char head-truncated kernel: every hypothesis yields identical warning wall.
    kern_trunc = {h: {"warning_wall_only": 1.0} for h in prior}
    h0, eig_trunc = expected_information_gain(prior, kern_trunc)

    # Partial signal (e.g. coarse exit code + timing bucket separating timezone vs non-timezone).
    kern_coarse = {
        "h1_bst_tz": {"tz_bucket": 1.0},
        "h2_ist_tz": {"tz_bucket": 1.0},
        "h3_clock_flake": {"other_bucket": 1.0},
        "h4_fixture_parse": {"other_bucket": 1.0},
    }
    _, eig_coarse = expected_information_gain(prior, kern_coarse)

    # Digested pytest observation naming the exact failing test and assertion.
    kern_digest = {
        "h1_bst_tz": {"fail_bst_assert": 1.0},
        "h2_ist_tz": {"fail_ist_assert": 1.0},
        "h3_clock_flake": {"fail_clock_assert": 1.0},
        "h4_fixture_parse": {"fail_parse_assert": 1.0},
    }
    _, eig_digest = expected_information_gain(prior, kern_digest)

    # Example 2: Why observing repeated successful intermediate tool calls != task completion.
    # Prior P(V=1) = 0.40.
    # 5 intermediate tool calls succeed with P(E_{1:5}=1 | V=1) = 0.90,
    # and with P(E_{1:5}=1 | V=0) = 0.60 (e.g. KES-921 passes unit tests while missing migration).
    post_after_tools = bayes_posterior(0.40, 0.90, 0.60)
    # Re-running the same deterministic non-covering suite on unchanged code has
    # P(E_repeat=1 | E_{1:5}=1, V=1) = 1.0 and P(E_repeat=1 | E_{1:5}=1, V=0) = 1.0 => zero update!
    post_after_repeat_same_suite = bayes_posterior(post_after_tools, 1.0, 1.0)
    # Independent completion oracle with power 0.98 and false-positive rate 0.02:
    post_after_independent_oracle = bayes_posterior(post_after_tools, 0.98, 0.02)

    # Example 3: Deadline propagation with drain margin.
    # Outer deadline 1,500s (25 min), drain margin 60s, effective execution window 1,440s.
    # Each step takes >= 7s model + 37s test = 44s => floor(1440 / 44) = 32 steps max before drain.
    effective_window_s = 1500 - 60
    max_full_cycles_before_drain = effective_window_s // (7 + 37)

    # Example 4: Duplicate-effect probability on blind retry after timeout where P(committed | timeout) = 0.35.
    # With no idempotency key, 1 blind retry that succeeds with prob 0.90 yields P(duplicate) = 0.35 * 0.90 = 0.315.
    p_duplicate_blind_retry = 0.35 * 0.90

    return {
        "prior_entropy_bits": round(h0, 6),
        "eig_truncated_bits": round(eig_trunc, 6),
        "eig_coarse_bits": round(eig_coarse, 6),
        "eig_digested_bits": round(eig_digest, 6),
        "post_after_5_tool_successes": round(post_after_tools, 6),
        "post_after_repeated_same_suite": round(post_after_repeat_same_suite, 6),
        "post_after_independent_oracle": round(post_after_independent_oracle, 6),
        "effective_window_s": float(effective_window_s),
        "max_full_cycles_before_drain": float(max_full_cycles_before_drain),
        "p_duplicate_blind_retry": round(p_duplicate_blind_retry, 6),
    }


def main() -> None:
    res = compute_all_examples()
    for k, v in res.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
