"""Tests for Lab 6B (Chapter 6). Run: python3 -m pytest -q"""
import math, os, random, subprocess, sys, itertools
import pytest
from hypothesis import given, settings, strategies as st
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import charter_math as cm, cascade as cs, router_eval as rv, charterlab as cl
import skill_loader as SL


def test_always_on_closed_forms_match_sums():
    F, T, S = 775, 120, 60
    assert cm.always_on_uncached(F, T, S) == sum(F for _ in range(T)) * S
    per = cm.RHO_WRITE * F + sum(cm.RHO_READ * F for _ in range(T - 1))
    assert math.isclose(cm.always_on_cached(F, T, S), per * S)


@given(st.integers(1, 2000), st.integers(2, 20000), st.floats(0, 1))
def test_breakeven_activation_is_exact(m, b, p):
    if m >= b:
        return
    ps = cm.breakeven_activation(m, b)
    if abs(p - ps) > 1e-9:
        assert (m + p * b < b) == (p < ps)


def test_disclosure_expectation_matches_enumeration():
    meta, bodies, probs = [50, 60, 40], [500, 300, 200], [0.2, 0.5, 0.1]
    # exact expectation over the 2^3 activation patterns
    tot = 0.0
    for pat in itertools.product([0, 1], repeat=3):
        pr = math.prod(p if a else 1 - p for a, p in zip(pat, probs))
        tot += pr * (sum(meta) + sum(b for a, b in zip(pat, bodies) if a))
    assert math.isclose(cm.disclosure_expected(meta, bodies, probs), tot)
    assert cm.paste_all(meta, bodies) == 1000


def test_honored_peaks_at_N0():
    a0, N0 = 0.99, 400
    grid = [cm.honored(N, a0, N0) for N in range(1, 2000)]
    assert grid.index(max(grid)) + 1 == N0
    assert math.isclose(cm.honored(N0, a0, N0), a0 * N0 / math.e)


def test_anchor_reproduces_ifscale_point():
    assert math.isclose(cm.adherence(500, cl.A0, cl.N0), 0.68)


def test_stale_fraction_is_time_average_of_exponential():
    lam, tau, n = 0.03, 6.0, 20000
    integ = sum(1 - math.exp(-lam * (i + 0.5) * tau / n) for i in range(n)) / n
    assert math.isclose(cm.stale_fraction_avg(lam, tau), integ, rel_tol=1e-6)
    assert math.isclose(cm.stale_fraction_avg(1e-4, 1.0), 0.5e-4, rel_tol=1e-3)


@given(st.floats(5, 500), st.floats(1, 100), st.integers(5, 2000), st.floats(1e-4, 0.05))
@settings(max_examples=60, deadline=None)
def test_tau_star_exact_is_a_minimum(A, c, L, lam):
    t = cm.tau_star_exact(A, c, L, lam)
    f = lambda x: cm.cadence_cost(x, A, c, L, lam)
    if 0.1 < t < 500:
        assert f(t) <= f(t * 1.05) + 1e-9 and f(t) <= f(t / 1.05) + 1e-9


def test_square_root_law_is_the_small_hazard_limit():
    A, c, L, lam = 60, 30, 63, 0.001
    assert math.isclose(cm.tau_star_exact(A, c, L, lam), cm.tau_star_approx(A, c, L, lam), rel_tol=0.02)


def test_residual_fixed_point_matches_iteration_and_simulation():
    lam, tau, rec = 0.02, 4.0, 0.5
    s = 0.0
    for _ in range(500):
        s = (1 - rec) * (1 - (1 - s) * math.exp(-lam * tau))
    assert math.isclose(s, cm.residual_after_audit(lam, tau, rec), rel_tol=1e-9)
    rng = random.Random(6); L = 4000; stale = [False] * L; fr = []
    for k in range(60):
        stale = [x or rng.random() < 1 - math.exp(-lam * tau) for x in stale]
        stale = [x and rng.random() >= rec for x in stale]
        if k > 20:
            fr.append(sum(stale) / L)
    assert abs(sum(fr) / len(fr) - cm.residual_after_audit(lam, tau, rec)) < 0.005


def test_ci_hazard():
    assert math.isclose(cm.ci_adjusted_hazard(0.01, 0.8, 0.75), 0.004)


def test_collision_formulas_against_simulation():
    n, q = 20, 0.01
    assert cm.pairs(n) == len(list(itertools.combinations(range(n), 2)))
    rng = random.Random(1); trials = 4000
    hits = sum(any(rng.random() < q for _ in range(cm.pairs(n))) for _ in range(trials)) / trials
    assert abs(hits - cm.p_any_collision(n, q)) < 0.03
    assert math.isclose(cm.expected_collisions(n, q), q * 190)


def test_wilson_known_value():
    lo, hi = cm.wilson(16, 20)
    assert round(lo, 3) == 0.584 and round(hi, 3) == 0.919


def test_specificity():
    assert cs.specificity("**") == 0
    assert cs.specificity("ledgerd/**") == 1
    assert cs.specificity("ledgerd/posting/**") == 2
    assert cs.specificity("ledgerd/money.py") == 2


rule_st = st.builds(cs.Rule, rid=st.sampled_from([f"R{i}" for i in range(12)]),
                    layer=st.sampled_from(list(cs.LAYERS)),
                    paths=st.sampled_from(["**", "ledgerd/**", "ledgerd/importers/**", "ledgerd/posting/**"]),
                    topic=st.sampled_from(["a", "b", "c"]), value=st.sampled_from(["x", "y", "z"]),
                    lock=st.booleans())


@given(st.lists(rule_st, min_size=1, max_size=10, unique_by=lambda r: r.rid), st.randoms())
@settings(max_examples=150, deadline=None)
def test_resolution_is_order_free(rules, rnd):
    path = "ledgerd/importers/x.py"
    a = cs.resolve(rules, path)
    shuffled = list(rules); rnd.shuffle(shuffled)
    b = cs.resolve(shuffled, path)
    assert {t: (w.rid if w else None, n) for t, (w, n) in a.items()} == {t: (w.rid if w else None, n) for t, (w, n) in b.items()}


@given(st.lists(rule_st, min_size=1, max_size=10, unique_by=lambda r: r.rid))
@settings(max_examples=150, deadline=None)
def test_outermost_lock_always_wins(rules):
    path = "ledgerd/posting/p.py"
    for topic, (w, notes) in cs.resolve(rules, path).items():
        live = [r for r in rules if r.topic == topic and cs.applies(r, path)]
        locked = [r for r in live if r.lock]
        if locked:
            outer = min(cs.LAYERS[r.layer] for r in locked)
            assert w.lock and cs.LAYERS[w.layer] == outer
        else:
            ambiguous = any(k == "AMBIGUOUS" for k, _ in notes)
            assert (w is None) == ambiguous


def test_interval_classification():
    R = cs.Rule
    base = [R("O", "company", "**", "cov", (70, 100))]
    res = lambda extra: cs.resolve(base + [extra], "ledgerd/posting/p.py")["cov"]
    w, n = res(R("I", "project", "ledgerd/**", "cov", (85, 100)))
    assert w.rid == "I" and n[0][0] == "REFINES"
    w, n = res(R("I", "project", "ledgerd/**", "cov", (60, 100)))
    assert n[0][0] == "WIDENS"
    w, n = res(R("I", "project", "ledgerd/**", "cov", (10, 50)))
    assert n[0][0] == "CONTRADICTS"


def test_kestrel_cascade_findings():
    out = cs.resolve(cl.kestrel_rules(), "ledgerd/matching/engine.py", {"kestrel-charter": "1.3.0"})
    kinds = {k for _, (w, ns) in out.items() for k, _ in ns}
    assert {"DRIFT", "LOCK HELD", "REFINES", "DISPLACES"} <= kinds
    assert out["dependencies"][0].rid == "C1"
    imp = cs.resolve(cl.kestrel_rules(), "ledgerd/importers/a.py")
    assert imp["statement-encoding"][0] is None
    assert cs.resolve(cl.kestrel_rules(), "ledgerd/posting/p.py")["test-coverage"][0].rid == "S1"


def test_router_metrics_are_consistent():
    skills = SL.load(True)
    for tasks in (SL.TASKS, rv.HELD_OUT):
        m = rv.metrics(rv.evaluate(tasks, skills), sorted(skills))
        assert m["correct"] + m["miss"] + m["wrong"] + m["false"] == m["n"]
        assert m["n_need"] + m["n_none"] == m["n"]
    m = rv.metrics(rv.evaluate(SL.TASKS, skills), sorted(skills))
    assert m["correct"] == 12


def test_output_matches_expected():
    out = subprocess.run([sys.executable, "charterlab.py"], cwd=HERE, capture_output=True, text=True, check=True).stdout
    assert out == open(os.path.join(HERE, "expected_output.txt"), encoding="utf-8").read()
