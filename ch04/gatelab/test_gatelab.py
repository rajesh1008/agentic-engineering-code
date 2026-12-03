"""Tests for the Chapter 4 gate lab. Run: python3 -m pytest -q"""
import math
import random
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

import fixtures
import gates
import importer
import mutate
import spec_math as sm

HERE = Path(__file__).parent
probs = st.floats(min_value=0.01, max_value=1.0, allow_nan=False)


def test_real_importer_passes_every_gate():
    for name, gate in gates.GATES.items():
        assert gates.run_gate(importer, gate) == (True, None), name


def test_importer_matches_oracle_and_rejects_bad_input():
    assert [tuple(t) for t in importer.parse(fixtures.JULY_TEXT)[1]] == fixtures.JULY_TRUTH
    assert [tuple(t) for t in importer.parse(fixtures.LEGACY_TEXT)[1]] == fixtures.LEGACY_TRUTH
    for bad in ("", "Date,Details\n", "Date,Description,Amount\n2025-01-01,x,1.234\n"):
        with pytest.raises(importer.FormatError):
            importer.parse(bad)


@given(st.integers(min_value=-10**12, max_value=10**12), st.booleans())
def test_money_round_trip_property(pence, thousands):
    got = importer.to_pence(fixtures.fmt_money(pence, thousands))
    assert type(got) is int and got == pence


def test_mutation_scores_are_ordered_and_match_the_book():
    src = (HERE / "importer.py").read_text(encoding="utf-8")
    scores = {}
    for name, gate in gates.GATES.items():
        res = mutate.run(src, gate, gates.run_gate)
        scores[name] = (sum(1 for _, k, _ in res if k), len(res))
    assert scores == {"ticket": (13, 35), "contract": (31, 35), "strong": (34, 35), "hardened": (35, 35)}


def test_mutants_are_distinct_and_all_differ_from_the_original():
    src = (HERE / "importer.py").read_text(encoding="utf-8")
    import ast
    original = ast.unparse(ast.parse(src))
    bodies = [body for _, body in mutate.mutants(src)]
    assert len(bodies) == len(set(bodies)) == 35
    assert original not in bodies


def test_gate_catches_a_hand_written_fault():
    broken = (HERE / "importer.py").read_text(encoding="utf-8").replace(
        "to_pence(paid_in) - to_pence(paid_out)", "to_pence(paid_in) + to_pence(paid_out)")
    mod = mutate.load(broken)
    assert gates.run_gate(mod, gates.TICKET_GATE)[0] is True        # "it imports" cannot see it
    assert gates.run_gate(mod, gates.CONTRACT_GATE) == (False, "july_count_and_sum")


def test_plan_questions_matches_brute_force_on_random_cases():
    rng = random.Random(4)
    for _ in range(200):
        n = rng.randint(1, 7)
        pis = [rng.uniform(0.05, 1.0) for _ in range(n)]
        c, h = rng.uniform(1, 100), rng.uniform(0, 80)
        _, total = sm.plan_questions(c, pis, h)
        assert math.isclose(total, sm.brute_force_questions(c, pis, h)[0], rel_tol=1e-9, abs_tol=1e-9)


@given(st.lists(probs, min_size=1, max_size=6), st.floats(0.5, 100), st.integers(0, 5))
def test_value_of_question_is_cost_times_miss(pis, c, i):
    i = i % len(pis)
    after = pis[:i] + [1.0] + pis[i + 1:]
    assert math.isclose(sm.value_of_question(c, pis, i),
                        sm.cost_until_match(c, pis) - sm.cost_until_match(c, after), rel_tol=1e-9, abs_tol=1e-9)


def test_kes412_worked_numbers():
    pis = [0.67, 0.5, 0.6, 0.5, 0.8]
    assert sm.readings([2, 3, 3, 2, 2]) == 72
    assert round(sm.p_match(pis), 4) == 0.0804
    assert round(sm.cost_until_match(45, pis)) == 560
    assert sm.plan_questions(45, pis, 4) == ([1, 3, 2, 0, 4], pytest.approx(65.0))


@given(probs, probs, probs)
def test_bayes_gate_against_enumeration(p, s, d):
    good_pass, bad_pass = p * s, (1 - p) * (1 - d)
    want = bad_pass / (good_pass + bad_pass) if good_pass + bad_pass else 0.0
    assert math.isclose(sm.p_bad_given_pass(p, s, d), want, rel_tol=1e-9, abs_tol=1e-12)


@settings(max_examples=60)
@given(st.floats(0.05, 0.95), st.floats(0.5, 1.0), st.floats(0.0, 0.95), st.integers(1, 8))
def test_retry_until_green_closed_form_vs_simulation(p, s, d, r):
    rng = random.Random(17)
    n, wrong, passed = 4000, 0, 0
    for _ in range(n):
        for _ in range(r):
            good = rng.random() < p
            ok = rng.random() < (s if good else 1 - d)
            if ok:
                passed += 1
                wrong += not good
                break
    pass_any, cond, wrong_end = sm.retry_until_green(p, s, d, r)
    assert abs(passed / n - pass_any) < 0.04
    assert abs(wrong / n - wrong_end) < 0.04
    assert math.isclose(cond, sm.p_bad_given_pass(p, s, d), rel_tol=1e-9, abs_tol=1e-12)


def test_blind_spot_floor():
    assert sm.escape_rate([], 0.15) == 1.0
    assert sm.escape_rate([0.5] * 40, 0.15) == pytest.approx(0.15, abs=1e-9)
    assert sm.escape_rate([0.5, 0.5], 0.0) == 0.25


def test_rule_of_three_and_wilson():
    for n in (30, 100, 1000):
        assert abs(sm.zero_failure_upper(n) - sm.rule_of_three(n)) / sm.rule_of_three(n) < 0.05
    lo, hi = sm.wilson(35, 35)
    assert round(lo, 3) == 0.901 and hi == pytest.approx(1.0)
    lo, hi = sm.wilson(13, 35)
    assert 0.23 < lo < 0.24 and 0.53 < hi < 0.54


@pytest.mark.parametrize("bad", [lambda: sm.p_match([1.2]), lambda: sm.readings([0]),
                                 lambda: sm.wilson(3, 2), lambda: sm.rule_of_three(0),
                                 lambda: sm.escape_rate([0.5], 1.5), lambda: sm.plan_questions(1, [0.5], -1)])
def test_invalid_inputs_raise(bad):
    with pytest.raises(ValueError):
        bad()


def test_honored_peaks_at_n0():
    vals = [sm.honored(n)[0] for n in range(1, 600)]
    assert vals.index(max(vals)) + 1 == 200


def test_script_output_matches_expected_file():
    out = subprocess.run([sys.executable, "gatelab.py"], cwd=HERE, capture_output=True, text=True, check=True).stdout
    assert out == (HERE / "expected_output.txt").read_text(encoding="utf-8")
