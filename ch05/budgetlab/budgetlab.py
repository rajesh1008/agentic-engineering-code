"""Lab 5B: the mathematics of the context budget (Chapter 5, Listings 5.5 and 5.6). Standard library only.

Run:  python3 budgetlab.py        (compare with expected_output.txt; everything is deterministic)
Inputs: ../tom_session.jsonl (the chapter's synthetic session; regenerate with ../make_trajectory.py) and the
illustrative Kestrel values below. Kestrel is fictional; none of these numbers is a measurement.
"""
import json, os, sys
import budget_math as bm
import selector as sel

HERE = os.path.dirname(os.path.abspath(__file__))
SESSION = os.path.join(HERE, "..", "tom_session.jsonl")

# KES-436 (illustrative): phase 3 of the Django 4.2 deprecation work, matching/ only.
# (name, tokens, value 0-10 as Anjali scored it for this task). Budget for task material: 24,000 tokens.
KES436_ITEMS = [
    ("rules/money.md (scoped)",          600, 10),
    ("HANDOFF.md from phase 2",         1400,  9),
    ("matching/rematch.py",             4200,  9),
    ("matching/engine.py",              6800,  8),
    ("matching/tolerances.py",          1100,  7),
    ("Django 4.2 deprecation notes",    9000,  7),
    ("AGENTS.md (all 540 lines)",       7400,  6),
    ("tests/matching/test_engine.py",   5600,  6),
    ("AGENTS.md core (120 lines)",      1700,  5),
    ("flaky-tests list",                 300,  4),
    ("wiki: matching tolerances",       2600,  3),
    ("last pytest matching/ output",    3300,  2),
    ("git log matching/ (50 commits)",  2200,  2),
    ("mcp: db-explorer (31 tools)",     6100,  1),
]
KES436_BUDGET = 24_000

# Retrieval for one question (illustrative): "why does test_rematch_tolerance flake, and what is the rule?"
FACTS = {"A": 3, "B": 3, "C": 2, "D": 2, "E": 1, "F": 1}      # fact -> weight
FACT_TEXT = {"A": "tolerance is 1p per line, 5p per batch", "B": "rounding happens before matching",
             "C": "constant lives in tolerances.py", "D": "test seeds random amounts (known flaky)",
             "E": "a 2025 incident changed batch rounding", "F": "rematch re-reads open items"}
CHUNKS = {  # name: (tokens, retriever score, facts carried)
    "wiki: Matching tolerances explained":       (900, 0.91, {"A", "B"}),
    "wiki: Support runbook (copy of tolerances)": (850, 0.88, {"A", "B"}),
    "wiki: Tolerances FAQ (older copy)":          (700, 0.86, {"A"}),
    "code: matching/tolerances.py":               (600, 0.74, {"A", "C"}),
    "AGENTS.md: flaky tests section":             (250, 0.55, {"D"}),
    "wiki: batch-rounding incident note":          (800, 0.52, {"B", "E"}),
    "code: matching/rematch.py (excerpt)":        (700, 0.48, {"C", "F"}),
    "wiki: Matching engine overview":             (1200, 0.45, {"F"}),
}
RETRIEVAL_BUDGET = 2_400


def windows_from_session(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    fixed = sum(rows[0]["parts"].values()); convo = tools = 0; hist = []; out = []
    for r in rows[1:]:
        if r["kind"] in ("user", "assistant"):
            convo += r["tokens"]; hist.append((r["turn"], 0, r["tokens"]))
            if r["kind"] == "assistant":
                out.append(fixed + convo + tools)            # one model call per assistant message
        elif r["kind"] == "tool":
            tools += r["tokens"]; hist.append((r["turn"], 1, r["tokens"]))
        elif r["kind"] == "compact":
            cut = r["turn"] - r["keep_last"]
            convo = sum(h[2] for h in hist if h[0] > cut and h[1] == 0) + r["summary_tokens"]
            tools = sum(h[2] for h in hist if h[0] > cut and h[1] == 1)
            hist = [h for h in hist if h[0] > cut] + [(r["turn"], 0, r["summary_tokens"])]
    return fixed, out


def main():
    print("1. The quadratic bill (Tom's synthetic session, one model call per assistant turn)")
    F, w = windows_from_session(SESSION)
    T = len(w); unc, cac, rew = bm.session_bill(w)
    print(f"   calls {T}; fixed load {F:,}; mean window {unc / T:,.0f} tokens; peak {max(w):,}")
    print(f"   input read over the session: {unc / 1e6:.2f}M tokens uncached")
    print(f"   with a warm prefix cache (read 0.1x, write 1.25x): {cac / 1e6:.2f}M uncached-token equivalents "
          f"({cac / unc:.0%}); history rewrites: {rew}")
    print(f"   the fixed load alone: {F * T / 1e6:.2f}M tokens read ({F * T / unc:.0%} of all input)")
    g = (w[150] - w[0]) / 150
    print(f"   linear model F + g(t-1) with g = {g:,.0f}/call to the compaction: "
          f"sum = {bm.cumulative_input(w[0], g, 151) / 1e6:.2f}M vs actual {sum(w[:151]) / 1e6:.2f}M (calls 1-151)")
    for F2 in (30_500, 13_000):
        print(f"   always-on {F2:>6,} x 200 calls x 12 long sessions a month = {F2 * 200 * 12 / 1e6:,.1f}M tokens read")
    print()

    print("2. When compaction pays (the turn-152 compaction in the same session)")
    i = next(k for k in range(1, T) if w[k] < w[k - 1]); W, S = w[i - 1], w[i]
    print(f"   window before {W:,}; after {S:,}")
    for label, rr, rw, sc in (("warm cache, summary free", 0.1, 1.25, 0.0),
                              ("warm cache, summary = one cached read of W", 0.1, 1.25, 0.1 * W),
                              ("1-hour cache writes (2x), summary = cached read", 0.1, 2.0, 0.1 * W),
                              ("no caching", 1.0, 1.0, 0.0)):
        h = bm.compaction_breakeven(W, S, rr, rw, sc)
        d20 = bm.compaction_cost(W, S, 800, 20, False, rr, rw) - bm.compaction_cost(W, S, 800, 20, True, rr, rw, sc)
        print(f"   {label:<48} break-even after {h} calls; saving over 20 calls {d20:>9,.0f}")
    print()

    print("3. Attention dilution in a stylized softmax (one relevant token, n - 1 equal distractors)")
    print("        n   weight at margin 8   margin for weight 0.5   SSMax-style weight (s = 1, margin 1.2)")
    for n in (1_000, 8_000, 32_000, 128_000, 200_000, 1_000_000):
        print(f"   {n:>9,}   {bm.softmax_weight(8, n):>17.3f}   {bm.margin_needed(n, 0.5):>21.2f}   "
              f"{bm.ssmax_weight(1.2, n):>12.3f}")
    print(f"   doubling n costs ln 2 = {bm.margin_needed(2000, 0.5) - bm.margin_needed(1000, 0.5):.3f} nats of margin")
    print()

    print("4. Survival of rules under repeated compaction (two money rules)")
    print("   keep rate r   1 compaction   2   3   (P both survive)   expected rules lost after 3")
    for r in (0.6, 0.8, 0.95, 1.0):
        ps = "   ".join(f"{bm.p_all_survive(2, r, k):.2f}" for k in (1, 2, 3))
        print(f"   {r:>10.2f}   {ps}                    {bm.expected_lost(2, r, 3):.2f}")
    print()

    print(f"5. What to load for KES-436 (14 candidate items, {KES436_BUDGET:,}-token budget for task material)")
    total = sum(t for _, t, _ in KES436_ITEMS)
    print(f"   everything: {total:,} tokens, value {sum(v for *_, v in KES436_ITEMS)}")
    for label, fn in (("by relevance (value only)", sel.greedy_by_relevance), ("by value per token (Dantzig)",
                      sel.greedy_density), ("modified greedy", sel.modified_greedy)):
        v, ch = fn(KES436_ITEMS, KES436_BUDGET)
        t = sum(x[1] for x in KES436_ITEMS if x[0] in ch)
        print(f"   {label:<30} value {v:>4.0f}  tokens {t:>6,}  items {len(ch)}")
    v, ch = sel.knapsack_dp(KES436_ITEMS, KES436_BUDGET)
    t = sum(x[1] for x in KES436_ITEMS if x[0] in ch)
    print(f"   {'optimum (dynamic programming)':<30} value {v:>4.0f}  tokens {t:>6,}  items {len(ch)}")
    left = [x[0] for x in KES436_ITEMS if x[0] not in ch]
    print("   optimum leaves out: " + "; ".join(left))
    vr, chr_ = sel.greedy_by_relevance(KES436_ITEMS, KES436_BUDGET)
    print("   relevance-only loads but the optimum does not: " + "; ".join(sorted(set(chr_) - set(ch))))
    print()

    print(f"6. Retrieval with redundancy (one question, {RETRIEVAL_BUDGET:,}-token budget, fact weights "
          f"{sum(FACTS.values())} in total)")
    tok = {c: v[0] for c, v in CHUNKS.items()}; score = {c: v[1] for c, v in CHUNKS.items()}
    cov = {c: v[2] for c, v in CHUNKS.items()}
    jac = lambda a, b: len(cov[a] & cov[b]) / len(cov[a] | cov[b])
    for label, chosen in (("top-k by retriever score", sel.top_k_by_score(list(CHUNKS), score, tok, RETRIEVAL_BUDGET)),
                          ("MMR, lambda 0.5", sel.mmr(list(CHUNKS), score, jac, tok, RETRIEVAL_BUDGET, 0.5)),
                          ("coverage greedy per token", sel.coverage_greedy(list(CHUNKS), cov, FACTS, tok,
                                                                            RETRIEVAL_BUDGET)[1])):
        f = sorted(set().union(*(cov[c] for c in chosen)))
        print(f"   {label:<27} covers {sel.coverage(chosen, cov, FACTS):>2}/{sum(FACTS.values())}  "
              f"tokens {sum(tok[c] for c in chosen):>5,}  facts {''.join(f)}")
        for c in chosen:
            print(f"      {c}")
    print()

    print("7. How many chunks to retrieve (rank of the needed chunk geometric with parameter q)")
    print("   q      P(found) at k = 1, 3, 8      k* when a hit is worth 40 chunks of reading")
    for q in (0.6, 0.35, 0.15):
        pf = ", ".join(f"{bm.p_found(q, k):.2f}" for k in (1, 3, 8))
        print(f"   {q:<5}  {pf:<26}  {bm.optimal_k(q, 40, 1)}")


if __name__ == "__main__":
    main()
