"""Choosing what goes into the window under a token budget (Listing 5.6). Standard library only.

Two models of value:
  additive  - each item has its own value v_i (0/1 knapsack): exact DP, Dantzig's greedy, modified greedy.
  coverage  - items cover facts; a fact counts once however many items carry it (monotone submodular):
              greedy by marginal gain per token, plus the best single item, and MMR-style re-ranking.
"""
from itertools import combinations


def knapsack_dp(items, budget, unit=100):
    """Exact 0/1 knapsack by dynamic programming over budget/unit cells. items: (name, tokens, value)."""
    cap = budget // unit
    w = [-(-t // unit) for _, t, _ in items]                       # round token costs up to whole units
    best = [[0.0] * (cap + 1) for _ in range(len(items) + 1)]
    for i, (_, _, v) in enumerate(items, 1):
        for c in range(cap + 1):
            best[i][c] = best[i - 1][c]
            if w[i - 1] <= c and best[i - 1][c - w[i - 1]] + v > best[i][c]:
                best[i][c] = best[i - 1][c - w[i - 1]] + v
    chosen, c = [], cap
    for i in range(len(items), 0, -1):
        if best[i][c] != best[i - 1][c]:
            chosen.append(items[i - 1][0]); c -= w[i - 1]
    return best[-1][cap], sorted(chosen)


def brute_force(items, budget):
    """Exhaustive search (tests only)."""
    best = (0.0, [])
    for r in range(len(items) + 1):
        for combo in combinations(items, r):
            if sum(t for _, t, _ in combo) <= budget:
                v = sum(x for _, _, x in combo)
                if v > best[0]:
                    best = (v, sorted(n for n, _, _ in combo))
    return best


def greedy_density(items, budget):
    """Dantzig's ordering: take items in decreasing value per token while they fit."""
    used, val, chosen = 0, 0.0, []
    for n, t, v in sorted(items, key=lambda x: x[2] / x[1], reverse=True):
        if used + t <= budget:
            used += t; val += v; chosen.append(n)
    return val, sorted(chosen)


def modified_greedy(items, budget):
    """Best of greedy-by-density and the single most valuable item that fits: always >= OPT / 2."""
    g = greedy_density(items, budget)
    fits = [x for x in items if x[1] <= budget]
    if not fits:
        return g
    top = max(fits, key=lambda x: x[2])
    return g if g[0] >= top[2] else (top[2], [top[0]])


def greedy_by_relevance(items, budget):
    """What most harnesses do: sort by value alone and fill."""
    used, val, chosen = 0, 0.0, []
    for n, t, v in sorted(items, key=lambda x: x[2], reverse=True):
        if used + t <= budget:
            used += t; val += v; chosen.append(n)
    return val, sorted(chosen)


# ---- coverage (submodular) model ----------------------------------------------------------------------------
def coverage(selected, covers, weights):
    """f(S) = total weight of facts covered by at least one selected item."""
    facts = set().union(*(covers[i] for i in selected)) if selected else set()
    return sum(weights[f] for f in facts)


def coverage_greedy(cands, covers, weights, tokens, budget):
    """Greedy by marginal coverage per token, then compare with the best single item (the knapsack fix)."""
    chosen, used = [], 0
    while True:
        base = coverage(chosen, covers, weights); best, best_ratio = None, 0.0
        for c in cands:
            if c in chosen or used + tokens[c] > budget:
                continue
            gain = coverage(chosen + [c], covers, weights) - base
            if gain > 0 and gain / tokens[c] > best_ratio:
                best, best_ratio = c, gain / tokens[c]
        if best is None:
            break
        chosen.append(best); used += tokens[best]
    single = max((c for c in cands if tokens[c] <= budget), key=lambda c: coverage([c], covers, weights), default=None)
    if single is not None and coverage([single], covers, weights) > coverage(chosen, covers, weights):
        chosen = [single]
    return coverage(chosen, covers, weights), chosen


def top_k_by_score(cands, score, tokens, budget):
    """Relevance-only retrieval: highest score first until the budget is spent."""
    chosen, used = [], 0
    for c in sorted(cands, key=lambda c: score[c], reverse=True):
        if used + tokens[c] <= budget:
            chosen.append(c); used += tokens[c]
    return chosen


def mmr(cands, score, sim, tokens, budget, lam=0.5):
    """Maximal Marginal Relevance (Carbonell and Goldstein, 1998): repeatedly take
    argmax  lam * score(c) - (1 - lam) * max_{s in chosen} sim(c, s)."""
    chosen, used = [], 0
    pool = list(cands)
    while pool:
        def mr(c):
            red = max((sim(c, s) for s in chosen), default=0.0)
            return lam * score[c] - (1 - lam) * red
        pool.sort(key=mr, reverse=True)
        c = pool.pop(0)
        if used + tokens[c] <= budget:
            chosen.append(c); used += tokens[c]
    return chosen
