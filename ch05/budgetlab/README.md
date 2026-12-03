# Lab 5B — The mathematics of the context budget (Chapter 5)

Book sections: Chapter 5, "Foundations: why context behaves like a budget", "The mathematics of the context budget"
(Listings 5.5 and 5.6, Figures 5.4–5.6, Tables 5.1–5.3) and "When the budget fails: failure scenarios" (Table 5.4).

## Learning objectives
- Derive the **quadratic input bill** of a session, C(T) = F·T + g·T(T − 1)/2, and see why phases with resets divide
  its second term.
- Bill a recorded session with and without a warm **prefix cache**, and show that the cached bill tends to the read
  multiplier for long, stable sessions.
- Derive when a **compaction pays back** its cache miss: h* = ⌊((ρw − ρr)S + σ) / (ρr(W − S))⌋ + 1 calls.
- Use a stylized softmax to see **dilution**: the margin a rule needs grows like ln n (ln 2 per doubling), and saying
  a rule twice buys back about ln 2.
- Compute the **survival** of rules under repeated compaction, r^(m·k), and why pinning sets r = 1.
- Choose a task's working set as a **0/1 knapsack**: relevance-first vs Dantzig's value-per-token greedy vs the
  half-optimum fix vs the exact dynamic-programming optimum.
- Score retrieval by **facts covered** (a monotone submodular function): top-k by score vs MMR vs coverage-greedy;
  pick the retrieval depth k* from a geometric rank model.

## Prerequisites and installation
Python 3.10+. The lab itself is standard library only. The tests need `pytest` and `hypothesis`:

    python3 -m venv .venv && . .venv/bin/activate && pip install pytest hypothesis

The lab reads `../tom_session.jsonl`, the chapter's synthetic session (regenerate with `python3 ../make_trajectory.py`).

## Architecture
| File | Role |
|---|---|
| `budget_math.py` | Closed forms: quadratic bill, cached bill, session billing with rewrites, compaction cost and break-even, softmax dilution, Scalable-Softmax-style weight, survival, retrieval depth |
| `selector.py` | Working-set selection: exact knapsack (DP), brute force (tests), greedy by relevance, Dantzig greedy, modified greedy; coverage function, coverage-greedy per token, top-k, MMR |
| `budgetlab.py` | Runs everything on Tom's session and the illustrative KES-436 items and retrieval chunks; prints the output quoted in the book |
| `test_budgetlab.py` | 21 tests: closed forms vs sums, break-even exactness (Hypothesis), DP vs brute force, the half-optimum guarantee, submodularity, simulation of survival, output vs `expected_output.txt` |
| `expected_output.txt` | The verified output |

## Run
    python3 budgetlab.py              # compare with expected_output.txt
    python3 -m pytest -q              # 21 tests

## Expected output
`expected_output.txt`. Everything is deterministic.

## Step-by-step
1. Run `budgetlab.py` and read section 1. Tom's 212 calls read 21.07M input tokens; the fixed load alone is 31 percent.
   With a warm cache the bill is 12 percent of that, but the softmax still reads every token.
2. Section 2: the turn-152 compaction (179,925 → 56,728 tokens per call) pays back its cache miss in 6 calls with a
   free summary, 7 with a summary call, 11 with 1-hour cache writes, and immediately without a cache.
3. Section 3: at margin 8 the relevant token's weight falls from 0.75 among 1,000 tokens to 0.015 among 200,000.
4. Section 4: two rules at keep rate 0.6 both survive one compaction 36 percent of the time; three compactions, 5 percent.
5. Section 5: for KES-436, relevance-first scores 54, value-per-token 57, the optimum 60. Read which items the optimum
   leaves out.
6. Section 6: top-k by score covers 8 of 12 fact-weight units with a redundant copy; MMR 11; coverage-greedy 12.
7. Section 7: a weaker retriever justifies a larger k (4, 7 and 12 for q = 0.6, 0.35, 0.15).

## Configuration
`RHO_WRITE`, `RHO_READ` in `budget_math.py`; `KES436_ITEMS`, `KES436_BUDGET`, `FACTS`, `CHUNKS`,
`RETRIEVAL_BUDGET` in `budgetlab.py`; the DP unit (`unit=100` tokens) in `selector.knapsack_dp`.

## Failure scenarios to try
- `summary_call=W` (an uncached read of the whole window to write the summary): compaction gets expensive with a cache.
- Set `RHO_READ = 0.05`: the break-even roughly doubles, because the per-call saving halves.
- Give two chunks identical fact sets and different scores: coverage-greedy takes only one; top-k takes both.
- Make one item cost more than the budget: every selector must skip it (the tests check this implicitly).
- Set every keep rate to 1.0: the survival argument disappears, which is what a pinned rule is.

## Troubleshooting
- `FileNotFoundError: ../tom_session.jsonl`: run `python3 make_trajectory.py` in `ch05/` first.
- Different numbers in section 1 or 2: `tom_session.jsonl` was regenerated with changed `TOOLS` ranges; restore it
  (`git checkout`) or regenerate with the defaults.
- Hypothesis is slow on first run: it builds its example database; later runs are faster.

## Exercises
See "Exercises: the budget by hand" in Chapter 5 and "Try It Yourself" items 7 to 11.

## Production limitations
These are models with stated assumptions. The softmax model has one relevant token and equal distractors; real
models have many heads, layers and learned positional effects, so it gives the **direction** of dilution, not a token
budget. Cache prices, lifetimes and minimum cacheable lengths are vendor-specific and change; check your provider's
documentation. The item values and fact weights for KES-436 are illustrative judgments (Kestrel is fictional). The
coverage-greedy with a token budget is a heuristic; the 1 − 1/e guarantee in the chapter is for a count limit.

## Security considerations
No network, no model calls, no file writes. The lab reads one local JSONL file.
