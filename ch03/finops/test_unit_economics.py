"""Tests for the Chapter 3 AI FinOps lab. Run: python -m pytest -q (needs pytest, hypothesis)."""
import math
import random
import pytest
from hypothesis import given, settings, strategies as st
from unit_economics import (attempts_series, cost_per_accepted, break_even_q, beta_params,
    p_first_k_fail, posterior_q, cost_per_accepted_beta, optimal_attempts, simulate_beta_retries,
    lognormal_from_median, lognormal_moments, compound_moments, simulate_month, quantile,
    capped_mean, class_report, KESTREL_CLASSES, showback, rebound_spend)

prob = st.floats(min_value=0.01, max_value=0.99)
cost = st.floats(min_value=0.1, max_value=1000)


def brute_cost(c_a, q, r, c_h):
    """Direct sum over outcomes: success on attempt k, or all r fail."""
    total = 0.0
    for k in range(1, r + 1):
        total += (1 - q) ** (k - 1) * q * k * c_a
    return total + (1 - q) ** r * (r * c_a + c_h)


@settings(max_examples=300, deadline=None)
@given(cost, prob, st.integers(0, 12), cost)
def test_closed_form_matches_brute_force(c_a, q, r, c_h):
    assert cost_per_accepted(c_a, q, r, c_h)[0] == pytest.approx(brute_cost(c_a, q, r, c_h), rel=1e-9)


@settings(max_examples=300, deadline=None)
@given(cost, prob, st.integers(1, 12), cost)
def test_retry_cap_never_flips_the_delegation_decision(c_a, q, r, c_h):
    e, _ = cost_per_accepted(c_a, q, r, c_h)
    q_star = break_even_q(c_a, c_h)
    if abs(q - q_star) > 1e-6:
        assert (e < c_h) == (q > q_star)


def test_attempts_series_limits():
    assert attempts_series(0.25, 0) == 0
    assert attempts_series(0.0, 4) == 4
    assert attempts_series(0.5, 60) == pytest.approx(2.0)


@settings(max_examples=200, deadline=None)
@given(prob, st.floats(min_value=0.5, max_value=200), st.integers(0, 20))
def test_beta_survival_is_at_least_independent(mean, conc, k):
    a, b = beta_params(mean, conc)          # Jensen: E[(1-q)^k] >= (1-E[q])^k
    assert p_first_k_fail(a, b, k) >= (1 - mean) ** k - 1e-12


@settings(max_examples=200, deadline=None)
@given(prob, st.floats(min_value=0.5, max_value=200), st.integers(0, 20))
def test_posterior_falls_after_each_failure(mean, conc, k):
    a, b = beta_params(mean, conc)
    assert posterior_q(a, b, k + 1) < posterior_q(a, b, k)


def test_beta_cost_matches_simulation():
    a, b = beta_params(0.35, 2.0)
    for r in (1, 3):
        exact, share = cost_per_accepted_beta(151, a, b, r, 520)
        sim, sim_share = simulate_beta_retries(151, a, b, r, 520, n=200_000, seed=5)
        assert sim == pytest.approx(exact, rel=0.01)
        assert sim_share == pytest.approx(share, abs=0.005)


def test_optimal_attempts_is_optimal_over_r():
    for conc in (2.0, 8.0, 50.0):
        a, b = beta_params(0.35, conc)
        r_star = optimal_attempts(151, a, b, 520)
        costs = [cost_per_accepted_beta(151, a, b, r, 520)[0] for r in range(0, 30)]
        assert costs[r_star] == pytest.approx(min(costs))


def test_correlation_shrinks_the_retry_budget():
    rs = [optimal_attempts(151, *beta_params(0.35, c), 520) for c in (50.0, 8.0, 2.0)]
    assert rs[0] > rs[1] > rs[2] == 1


def test_compound_moments_match_simulation():
    mu, sigma = lognormal_from_median(9.0, 2.5)
    m, v = lognormal_moments(mu, sigma)
    es, vs = compound_moments(420, 420, m, v)
    sim = simulate_month(420, mu, sigma, months=3000, seed=2)
    mean = sum(sim) / len(sim)
    sd = math.sqrt(sum((x - mean) ** 2 for x in sim) / (len(sim) - 1))
    assert mean == pytest.approx(es, rel=0.01)
    assert sd == pytest.approx(math.sqrt(vs), rel=0.06)


def test_overdispersed_volume_dominates_variance():
    mu, sigma = lognormal_from_median(9.0, 2.5)
    m, v = lognormal_moments(mu, sigma)
    _, v_pois = compound_moments(420, 420, m, v)
    _, v_nb = compound_moments(420, 420 + 420 ** 2 / 8, m, v)
    assert v_nb > 20 * v_pois


def test_capped_mean_matches_monte_carlo():
    mu, sigma = lognormal_from_median(9.0, 2.5)
    cap = math.exp(mu + 1.6448536269514722 * sigma)
    exact, hit = capped_mean(mu, sigma, cap)
    rng = random.Random(9)
    xs = [rng.lognormvariate(mu, sigma) for _ in range(300_000)]
    assert sum(min(x, cap) for x in xs) / len(xs) == pytest.approx(exact, rel=0.01)
    assert hit == pytest.approx(0.05, abs=1e-9)


def test_kestrel_classes_are_consistent():
    rows = {tc.name: class_report(tc) for tc in KESTREL_CLASSES}
    assert rows["money path"]["r_star"] == 1
    for d in rows.values():
        assert d["p50_attempt"] < d["p95_attempt"] < d["cap"]
        assert d["month_mean"] < d["month_p95"]
        assert 0 < d["agent_share"] <= 1


def test_showback_allocates_everything():
    alloc, untagged = showback(1100.0, {"a": 600.0, "b": 400.0})
    assert sum(alloc.values()) == pytest.approx(1100.0)
    assert untagged == pytest.approx(100.0)
    with pytest.raises(ValueError):
        showback(900.0, {"a": 600.0, "b": 400.0})


@settings(max_examples=200, deadline=None)
@given(st.floats(min_value=0.01, max_value=0.99), st.floats(min_value=0.0, max_value=3.0))
def test_rebound_direction_follows_elasticity(f, e):
    s = rebound_spend(f, e)
    if e > 1 + 1e-9:
        assert s > 1
    elif e < 1 - 1e-9:
        assert s < 1


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        cost_per_accepted(10, 1.5, 2, 100)
    with pytest.raises(ValueError):
        beta_params(1.0, 5)
    with pytest.raises(ValueError):
        lognormal_from_median(0, 2)
    with pytest.raises(ValueError):
        capped_mean(0.0, 1.0, 0)
    assert quantile([3, 1, 2], 0.5) == 2
