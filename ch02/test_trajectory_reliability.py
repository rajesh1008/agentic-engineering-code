"""Tests for the Chapter 2 trajectory-reliability lab. Run: python -m pytest -q"""
import math
import pytest
from hypothesis import given, settings, strategies as st
from trajectory_reliability import (independent_chain, correlated_chain, beta_for, simulate_correlated,
    step_outcomes, chain_outcomes, simulate_chain, expected_steps, simulate_steps, residual_inconsistency)

unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)

@settings(max_examples=300, deadline=None)
@given(st.floats(min_value=0.05, max_value=0.99), st.floats(min_value=0.5, max_value=500), st.integers(1, 60))
def test_jensen_correlation_never_lowers_whole_chain_success(mean, conc, n):
    a, b = beta_for(mean, conc)
    assert correlated_chain(a, b, n) >= independent_chain(mean, n) - 1e-12

def test_beta_first_moment_is_mean():
    a, b = beta_for(0.9, 7)
    assert correlated_chain(a, b, 1) == pytest.approx(0.9)

def test_correlated_matches_simulation():
    a, b = beta_for(0.95, 10)
    exact = correlated_chain(a, b, 20)
    se = math.sqrt(exact * (1 - exact) / 100_000)
    assert abs(simulate_correlated(a, b, 20, trials=100_000, seed=21) - exact) < 4 * se

@settings(max_examples=300, deadline=None)
@given(unit, unit, st.integers(0, 4), unit)
def test_step_outcomes_partition_probability(p, c, r, pr):
    ok, silent, esc = step_outcomes(p, c, r, pr)
    assert min(ok, silent, esc) >= -1e-12
    assert ok + silent + esc == pytest.approx(1.0)

@settings(max_examples=200, deadline=None)
@given(unit, unit, st.integers(0, 3), unit, st.integers(1, 40))
def test_chain_outcomes_partition(p, c, r, pr, n):
    ok, silent, esc = chain_outcomes(p, c, r, n, pr)
    assert ok + silent + esc == pytest.approx(1.0)

def test_no_checker_reduces_to_independent_chain():
    ok, silent, esc = chain_outcomes(0.95, 0.0, 3, 20)
    assert ok == pytest.approx(0.95 ** 20) and esc == 0.0

def test_matches_listing_2_3_checker_column():
    ok, _, _ = chain_outcomes(0.95, 0.8, 1, 20)
    assert ok == pytest.approx(0.785, abs=5e-4)

@settings(max_examples=200, deadline=None)
@given(st.floats(min_value=0.5, max_value=0.999), st.floats(0, 1), st.floats(0, 1), st.integers(1, 30))
def test_better_checker_never_increases_silent_failure(p, c1, c2, n):
    lo, hi = sorted((c1, c2))
    assert chain_outcomes(p, hi, 1, n)[1] <= chain_outcomes(p, lo, 1, n)[1] + 1e-12

def test_contaminated_retries_turn_success_into_escalation_not_silence():
    clean = chain_outcomes(0.95, 0.8, 1, 20, 0.95)
    dirty = chain_outcomes(0.95, 0.8, 1, 20, 0.70)
    assert dirty[0] < clean[0]
    assert dirty[2] > clean[2]
    assert abs(dirty[1] - clean[1]) < 0.01

def test_chain_simulation_agrees():
    exact = chain_outcomes(0.95, 0.8, 1, 20, 0.7)
    sim = simulate_chain(0.95, 0.8, 1, 20, 0.7, trials=60_000, seed=17)
    for e, s in zip(exact, sim):
        assert abs(e - s) < 4 * math.sqrt(max(e * (1 - e), 1e-9) / 60_000) + 1e-3

@settings(max_examples=200, deadline=None)
@given(st.integers(1, 80), st.floats(min_value=0.0, max_value=0.2), st.integers(1, 20))
def test_checkpoints_never_cost_more_than_none(n, h, k):
    assert expected_steps(n, h, k) <= expected_steps(n, h, None) + 1e-9
    assert expected_steps(n, h, 1) <= expected_steps(n, h, k) + 1e-9

def test_expected_steps_worked_example():
    assert expected_steps(50, 0.02, None) == pytest.approx((0.98 ** -50 - 1) / 0.02)
    assert expected_steps(50, 0.02, None) == pytest.approx(87.3, abs=0.05)
    assert abs(simulate_steps(50, 0.02, 5, trials=20_000, seed=4) - expected_steps(50, 0.02, 5)) < 0.3

def test_residual_inconsistency():
    assert residual_inconsistency(0.04, 0.9) == pytest.approx(0.004)
