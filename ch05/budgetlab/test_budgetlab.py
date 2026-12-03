"""Tests for Lab 5B (Chapter 5). Run: python3 -m pytest -q"""
import math, random, subprocess, sys, os
from hypothesis import given, settings, strategies as st
import budget_math as bm
import selector as sel
import budgetlab

HERE = os.path.dirname(os.path.abspath(__file__))


@given(st.integers(0, 50_000), st.integers(0, 5_000), st.integers(1, 400))
def test_cumulative_input_closed_form(F, g, T):
    assert bm.cumulative_input(F, g, T) == sum(bm.window_at(F, g, t) for t in range(1, T + 1))


@given(st.integers(1, 50_000), st.integers(0, 5_000), st.integers(1, 300))
def test_cached_bill_closed_form(F, g, T):
    assert math.isclose(bm.cached_bill(F, g, T), bm.cached_bill_closed(F, g, T), rel_tol=1e-9, abs_tol=1e-6)


def test_cached_ratio_tends_to_read_price():
    F, g = 30_000, 900
    r = bm.cached_bill(F, g, 2_000) / bm.cumulative_input(F, g, 2_000)
    assert 0.1 < r < 0.105


def test_session_bill_counts_one_rewrite_for_toms_session():
    F, w = budgetlab.windows_from_session(budgetlab.SESSION)
    unc, cac, rew = bm.session_bill(w)
    assert F == 30_500 and len(w) == 212 and rew == 1
    assert cac < 0.15 * unc


def test_session_bill_no_cache_equals_uncached():
    unc, cac, _ = bm.session_bill([100, 200, 50, 400], rho_r=1.0, rho_w=1.0)
    assert unc == 750
    # without a cache, appending still bills every token once per call it is read in:
    assert cac == 100 + (100 + 100) + 50 + (50 + 350)


@given(st.integers(20_000, 200_000), st.integers(1_000, 19_999), st.integers(0, 3_000),
       st.sampled_from([(0.1, 1.25), (0.1, 2.0), (0.05, 1.25), (1.0, 1.0)]), st.floats(0, 30_000))
@settings(max_examples=200)
def test_breakeven_is_exact(W, S, g, prices, sc):
    rr, rw = prices
    h = bm.compaction_breakeven(W, S, rr, rw, sc)
    diff = lambda n: bm.compaction_cost(W, S, g, n, False, rr, rw) - bm.compaction_cost(W, S, g, n, True, rr, rw, sc)
    assert diff(h) > -1e-6
    if h > 1:
        assert diff(h - 1) <= 1e-6


def test_breakeven_g_terms_cancel():
    a = [bm.compaction_cost(150_000, 50_000, g, 9, False) - bm.compaction_cost(150_000, 50_000, g, 9, True)
         for g in (0, 500, 3_000)]
    assert max(a) - min(a) < 1e-6


def test_softmax_margin_inverse():
    for n in (10, 1_000, 200_000):
        for a in (0.1, 0.5, 0.9):
            assert math.isclose(bm.softmax_weight(bm.margin_needed(n, a), n), a, rel_tol=1e-9)


def test_margin_grows_like_log_n():
    d = bm.margin_needed(2 * 10**6, 0.5) - bm.margin_needed(10**6, 0.5)
    assert abs(d - math.log(2)) < 1e-5


def test_softmax_weight_falls_with_n_and_ssmax_does_not():
    ws = [bm.softmax_weight(8, n) for n in (10**3, 10**4, 10**5, 10**6)]
    assert ws == sorted(ws, reverse=True) and ws[-1] < 0.01
    ss = [bm.ssmax_weight(1.2, n) for n in (10**3, 10**4, 10**5, 10**6)]
    assert ss == sorted(ss) and ss[0] > 0.75


def test_survival_matches_simulation():
    rnd = random.Random(5); r, k, m, N = 0.8, 3, 2, 40_000
    both = sum(all(rnd.random() < r for _ in range(m * k)) for _ in range(N)) / N
    assert abs(both - bm.p_all_survive(m, r, k)) < 0.01
    assert math.isclose(bm.expected_lost(2, 0.6, 3), 2 * (1 - 0.216))


def test_optimal_k_is_marginal_rule():
    for q in (0.6, 0.35, 0.15, 0.05):
        k = bm.optimal_k(q, 40, 1)
        marg = lambda j: q * (1 - q) ** (j - 1) * 40
        assert marg(k) >= 1 and marg(k + 1) < 1


def test_p_found_monotone():
    assert [round(bm.p_found(0.35, k), 2) for k in (1, 3, 8)] == [0.35, 0.73, 0.97]


items_st = st.lists(st.tuples(st.integers(1, 30), st.integers(0, 50)), min_size=1, max_size=9)


@given(items_st, st.integers(1, 80))
@settings(max_examples=150)
def test_dp_equals_brute_force(raw, budget):
    items = [(f"i{k}", t * 100, v) for k, (t, v) in enumerate(raw)]
    assert sel.knapsack_dp(items, budget * 100)[0] == sel.brute_force(items, budget * 100)[0]


@given(items_st, st.integers(1, 80))
@settings(max_examples=150)
def test_modified_greedy_half_approximation(raw, budget):
    items = [(f"i{k}", t * 100, v) for k, (t, v) in enumerate(raw)]
    opt = sel.brute_force(items, budget * 100)[0]
    assert sel.modified_greedy(items, budget * 100)[0] >= opt / 2


def test_plain_greedy_can_be_arbitrarily_bad():
    items = [("small", 100, 2), ("big", 10_000, 99)]
    assert sel.greedy_density(items, 10_000)[0] == 2
    assert sel.modified_greedy(items, 10_000)[0] == 99


def test_kes436_numbers():
    v_rel = sel.greedy_by_relevance(budgetlab.KES436_ITEMS, budgetlab.KES436_BUDGET)[0]
    v_den = sel.greedy_density(budgetlab.KES436_ITEMS, budgetlab.KES436_BUDGET)[0]
    v_opt, chosen = sel.knapsack_dp(budgetlab.KES436_ITEMS, budgetlab.KES436_BUDGET)
    assert (v_rel, v_den, v_opt) == (54, 57, 60)
    assert "AGENTS.md (all 540 lines)" not in chosen and "rules/money.md (scoped)" in chosen


@given(st.lists(st.frozensets(st.sampled_from("ABCDEFG"), max_size=4), min_size=2, max_size=6))
def test_coverage_is_monotone_submodular(sets):
    covers = {i: s for i, s in enumerate(sets)}; w = {f: 1 for f in "ABCDEFG"}
    n = len(sets); A = list(range(n // 2)); B = list(range(n - 1)); x = n - 1
    f = lambda S: sel.coverage(S, covers, w)
    assert f(B) >= f(A)                                   # A is a subset of B
    assert f(A + [x]) - f(A) >= f(B + [x]) - f(B)        # diminishing returns


def test_retrieval_section_orders_strategies():
    C = budgetlab.CHUNKS; tok = {c: v[0] for c, v in C.items()}; sc = {c: v[1] for c, v in C.items()}
    cov = {c: v[2] for c, v in C.items()}
    top = sel.top_k_by_score(list(C), sc, tok, budgetlab.RETRIEVAL_BUDGET)
    v_cov, ch = sel.coverage_greedy(list(C), cov, budgetlab.FACTS, tok, budgetlab.RETRIEVAL_BUDGET)
    assert sel.coverage(top, cov, budgetlab.FACTS) == 8 and v_cov == 12
    assert sum(tok[c] for c in ch) <= budgetlab.RETRIEVAL_BUDGET


def test_mmr_lambda_one_is_relevance_order():
    C = budgetlab.CHUNKS; tok = {c: v[0] for c, v in C.items()}; sc = {c: v[1] for c, v in C.items()}
    assert sel.mmr(list(C), sc, lambda a, b: 1.0, tok, 10**6, lam=1.0) == sorted(C, key=lambda c: -sc[c])


def test_lab_output_matches_expected():
    out = subprocess.run([sys.executable, "budgetlab.py"], cwd=HERE, capture_output=True, text=True, check=True).stdout
    assert out == open(os.path.join(HERE, "expected_output.txt"), encoding="utf-8").read()
