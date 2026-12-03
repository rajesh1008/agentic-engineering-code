"""Tests for the Chapter 1 foundations lab. Run: python -m pytest -q"""
import math
import pytest
from hypothesis import given, settings, strategies as st
from reliability_foundations import (DifficultyClass, escape, naive_escape, covariance_gap,
    simulate_escape, majority_correct, majority_mixture, autonomy, TaskClass, KESTREL_CLASSES,
    KESTREL_TASKS)

prob = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)

@st.composite
def mixtures(draw, n_verifiers=2):
    k = draw(st.integers(min_value=1, max_value=5))
    raw = [draw(st.floats(min_value=0.01, max_value=1.0)) for _ in range(k)]
    tot = sum(raw)
    return [DifficultyClass(f"c{i}", r / tot, draw(prob), tuple(draw(prob) for _ in range(n_verifiers)))
            for i, r in enumerate(raw)]

def test_kestrel_numbers_match_the_chapter():
    assert escape(KESTREL_CLASSES, [0]) == pytest.approx(0.070)
    assert naive_escape(KESTREL_CLASSES, [0]) == pytest.approx(0.04375)
    assert escape(KESTREL_CLASSES, [1]) == pytest.approx(0.05175)
    assert escape(KESTREL_CLASSES, [0, 1]) == pytest.approx(0.02835)

@settings(max_examples=300, deadline=None)
@given(mixtures())
def test_eckhardt_lee_identity(classes):
    # exact escape = E[e]E[m] + Cov(e, m) for a single verifier
    for v in (0, 1):
        assert escape(classes, [v]) == pytest.approx(naive_escape(classes, [v]) + covariance_gap(classes, v), abs=1e-12)

@settings(max_examples=300, deadline=None)
@given(mixtures())
def test_more_verifiers_never_increase_escape(classes):
    assert escape(classes, [0, 1]) <= escape(classes, [0]) + 1e-12
    assert escape(classes, [0, 1]) <= escape(classes, [1]) + 1e-12

@settings(max_examples=200, deadline=None)
@given(prob, prob, prob)
def test_single_class_is_independent(e, m1, m2):
    c = [DifficultyClass("only", 1.0, e, (m1, m2))]
    assert escape(c, [0, 1]) == pytest.approx(e * m1 * m2)
    assert covariance_gap(c, 0) == pytest.approx(0.0, abs=1e-15)

def test_simulation_agrees_with_closed_form():
    for vs in ([0], [1], [0, 1]):
        exact = escape(KESTREL_CLASSES, vs)
        n = 200_000
        se = math.sqrt(exact * (1 - exact) / n)
        assert abs(simulate_escape(KESTREL_CLASSES, vs, n=n, seed=11) - exact) < 4 * se

@settings(max_examples=300, deadline=None)
@given(st.floats(min_value=0.5, max_value=1.0), st.sampled_from([3, 5, 7]))
def test_majority_helps_independent_voters_above_half(q, k):
    assert majority_correct(q, k) >= q - 1e-12

def test_majority_mixture_below_naive():
    mix = [(0.7, 0.95), (0.3, 0.70)]
    qbar = sum(w * q for w, q in mix)
    assert majority_mixture(mix, 3) < majority_correct(qbar, 3)

def test_all_or_nothing_tasks_make_voting_useless():
    # every voter always right on easy tasks, always wrong on hard ones
    assert majority_mixture([(0.8, 1.0), (0.2, 0.0)], 5) == pytest.approx(0.8)

def test_even_voters_rejected():
    with pytest.raises(ValueError):
        majority_correct(0.9, 4)

def test_bad_weights_rejected():
    with pytest.raises(ValueError):
        escape([DifficultyClass("x", 0.5, 0.1, (0.1,))], [0])

@settings(max_examples=300, deadline=None)
@given(prob, st.floats(min_value=0, max_value=1e6), st.booleans(), st.booleans(), st.booleans(),
       st.floats(min_value=1.0, max_value=100.0))
def test_more_loss_never_means_more_autonomy(p, loss, rev, ver, spec, factor):
    order = ["operator", "collaborator", "consultant", "approver", "observer"]
    a = autonomy(TaskClass("t", p, loss, rev, ver, spec))
    b = autonomy(TaskClass("t", p, loss * factor, rev, ver, spec))
    assert order.index(b) <= order.index(a)

def test_kestrel_task_levels():
    got = {t.name: autonomy(t) for t in KESTREL_TASKS}
    assert got["tests for existing code"] == "observer"
    assert got["importer for a new bank format"] == "observer"
    assert got["ledger schema migration"] == "approver"
    assert got["customer-reported 'odd totals' bug"] == "collaborator"
