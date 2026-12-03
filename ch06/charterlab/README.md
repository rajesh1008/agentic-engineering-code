# Lab 6B — The mathematics of the charter (Chapter 6)

Book sections: Chapter 6, "Foundations: why a charter works, and when it cannot", "The mathematics of the charter"
(Listings 6.10 and 6.11, Figures 6.5–6.7, Tables 6.1–6.3) and "When the charter fails: failure scenarios" (Table 6.4).

## Learning objectives
- Price the **always-on tier**: F·T tokens per session uncached, F(ρw + ρr(T − 1)) with a warm cache, and see that
  caching changes the price of a long instruction file but not its share of attention.
- Derive the **progressive-disclosure break-even**: a skill should stay out of the always-on file whenever its
  activation probability p is below p* = 1 − m/b (metadata m tokens, body b tokens).
- Use a stylized **instruction-density** model, a(N) = a0·e^(−N/N0), anchored at one published point, to see why the
  probability that all K must-hold rules hold, a(N)^K, is the number that limits a file's length.
- Derive the **square-root audit cadence** τ* ≈ √(2A / (c·L·λ)) for keeping a charter true, the exact optimum, the
  stale fraction left by imperfect audits, and what a CI check on code changes does to the hazard.
- Resolve a **cascade** formally: more specific wins, locks travel, ties are reported (never broken by file order),
  numeric rules are intervals (refines, widens, contradicts), and copies are checked against the version they came
  from (drift).
- Evaluate a **skill router as a classifier**: correct rate with a Wilson interval, miss / wrong / false-fire rates,
  per-skill precision and recall on a held-out set, and why description pairs grow as n(n − 1)/2.

## Prerequisites and installation
Python 3.10+. The lab itself is standard library only. The tests need `pytest` and `hypothesis`:

    python3 -m venv .venv && . .venv/bin/activate && pip install pytest hypothesis

The lab imports the chapter's router (`../skill_loader.py`) and reads `../skills/` and `../charter_dec/`.

## Architecture
| File | Role |
|---|---|
| `charter_math.py` | Closed forms: always-on bill (uncached and cached), disclosure expectation and break-even, stylized adherence, staleness average, audit cadence (square-root law and exact optimum), residual after imperfect audits, CI-adjusted hazard, description-pair growth, routing cost, Wilson interval |
| `cascade.py` | A formal cascade: `Rule`, `specificity`, `resolve` (locks, specificity, layer, ties, intervals, drift), `missing_declarations` |
| `router_eval.py` | The router as a classifier: twenty held-out requests (illustrative), confusion metrics, pairwise description overlap |
| `charterlab.py` | Runs everything on the chapter's fixtures and the illustrative Kestrel inputs; prints the output quoted in the book |
| `test_charterlab.py` | 19 tests: closed forms vs sums and enumeration, break-even exactness (Hypothesis), the N0 maximum, the time average by integration, the cadence optimum (Hypothesis), the residual fixed point by iteration and simulation, collision formulas by simulation, order-free cascade resolution and lock precedence (Hypothesis), interval classification, the Kestrel findings, router-metric consistency, output vs `expected_output.txt` |
| `expected_output.txt` | The verified output |

## Run
    python3 charterlab.py             # compare with expected_output.txt
    python3 -m pytest -q              # 19 tests

## Expected output
`expected_output.txt`. Everything is deterministic.

## Step-by-step
1. Section 1. At an illustrative 120 calls per session and 60 sessions a week, the November file is read 116.37M
   times a week uncached (12.75M uncached-equivalents cached); the 775-token December root, 5.58M (0.61M). The ratio
   of the two is 20.9 either way.
2. Section 2. Each December skill's activation rate on the twelve tasks is far below its break-even p*
   (0.60 to 0.91), so every one belongs behind progressive disclosure; expected skill tokens fall 68 percent.
3. Section 3. With the stylized adherence curve anchored at 0.68 for 500 instructions, three must-hold rules all hold
   with probability 0.87 at 48 instructions and 0.51 at 289. Ten must-hold rules cannot reach 0.9 at any length:
   that is the argument for hooks and gates.
4. Section 4. The cadence that minimizes audit cost plus stale-line cost is 0.67 weeks for a 903-line file and
   2.54 weeks for the December charter; a CI check on code changes stretches it to about four weeks, which is why a
   monthly read-through is defensible. A 50 percent recall audit leaves 1.7 percent of lines stale just after it.
5. Section 5. The cascade for three paths: the locked dependency rule holds against the importer rule; the coverage
   floor holds against a local 60 percent and is refined to 85 and 95; the matching copy of the rounding rule is
   flagged as drift from v1.1; two hypothetical same-depth importer rules are reported as ambiguous, not settled by
   file order; `deploy_target` is missing.
6. Section 6. The router that is 12 of 12 on the tasks its descriptions were written against is 16 of 20 (Wilson
   0.58–0.92) on fresh phrasing; `write-migration` has recall 0.00 on the held-out set.
7. Section 7. Seven descriptions form 21 pairs, none with word overlap of 0.10 or more; at 50 skills there are
   1,225 pairs, and even a 0.5 percent chance per pair makes at least one overlap near certain.

## Configuration
`CALLS`, `SESSIONS_PER_WEEK`, `A0`, the anchor in `N0`, `AUDIT_MIN`, `STALE_MIN`, `LAM`, `CODE_SHARE`, `CI_RECALL`
and `kestrel_rules()` in `charterlab.py`; `RHO_WRITE`, `RHO_READ` in `charter_math.py`; `HELD_OUT` in
`router_eval.py`; the router itself in `../skill_loader.py`.

## Failure scenarios to try
- Add `"migration column index backfill drop"` words to the `write-migration` description in `../skills/` and rerun
  section 6: recall rises, and check that no other skill's precision falls.
- Set `LAM = 0.05`: the cadence shortens by √5, and the November file becomes impossible to keep true.
- Give `L1` (the personal file) `lock=True`: the outermost lock still wins, because locks travel inward only.
- Change `P2`'s provenance to `kestrel-charter@1.3.0`: the drift note disappears, but the copy still displaces the
  company rule on its path, which is the subtler failure.
- Set `CI_RECALL = 0`: the audit cadence falls back to the calendar-only optimum.

## Troubleshooting
- `ModuleNotFoundError: skill_loader`: run from `ch06/charterlab/` so the parent folder is on the path.
- Different numbers in section 2 or 6: `../skills/` was edited; restore it (`git checkout`) to reproduce the book.
- Hypothesis is slow on the first run while it builds its example database.

## Exercises
See "Exercises: the charter by hand" in Chapter 6 and "Try It Yourself" items 7 to 11.

## Production limitations
These are models with stated assumptions. The adherence curve is stylized and anchored at a single published
benchmark point (keyword inclusion in report writing), not fitted to coding agents. The staleness hazard, audit
cost and stale-line cost are illustrative inputs; measure your own from the charter's git history and incident log.
The router is a word-overlap stand-in for a model's judgement, so its held-out misses are a lower bound on what a
description gives a model to work with, not a prediction of a model's routing accuracy. Kestrel is fictional.

## Security considerations
No network, no model calls, no file writes. The lab reads local fixture files only.
