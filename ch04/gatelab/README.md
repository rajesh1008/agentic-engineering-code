# Lab 4G — Measure the definition of done (Chapter 4)

Book sections: Chapter 4, "Foundations: what a specification is", "The mathematics of intent and done"
(Listings 4.7 and 4.8, Figures 4.4–4.6, Tables 4.1–4.3) and "When contracts fail: failure scenarios" (Table 4.4).

## Learning objectives
- Count the readings a vague ticket allows and compute the chance that one agent run matches intent,
  P = ∏ πᵢ, and the expected review cost until a matching branch, c / P.
- Derive the value of settling one decision before a run, (c / P)(1 − πᵢ), and show that asking questions in
  order of increasing πᵢ while the saving exceeds the question's cost is optimal (checked against brute force).
- Use Bayes' rule to say what a passing gate means, P(wrong | pass), and show why retry-until-green turns
  honest failures on hard tasks into wrong merges.
- See why adding checks of the same kind cannot push the escape rate below a shared blind spot.
- **Measure** a done-gate with mutation analysis: seed small faults into the code it judges and count how many the
  gate kills; read the survivors as missing acceptance criteria; report the score with a Wilson interval and use
  the rule of three when nothing survives.

## Prerequisites and installation
Python 3.10+ (uses `ast.unparse`). The lab itself is standard library only. The tests need `pytest` and
`hypothesis`:

    python3 -m venv .venv && . .venv/bin/activate && pip install pytest hypothesis

## Architecture
| File | Role |
|---|---|
| `importer.py` | Toy KES-412 statement importer (2025 and July 2026 HSBC formats, integer pence) — the code under test |
| `fixtures.py` | Deterministic synthetic statements generated from integer pence: an **independent oracle** |
| `gates.py` | Four definitions of done as executable checks: `ticket`, `contract`, `strong`, `hardened` |
| `mutate.py` | Dependency-free mutation tester (relational, arithmetic, logical, unary, constant, statement-deletion operators) |
| `spec_math.py` | The closed forms of the chapter: ambiguity, value of a question, gate Bayes, retry-until-green, blind spots, rule of three, Wilson interval, a stylized instruction-load model |
| `gatelab.py` | Runs everything and prints the output quoted in the book |
| `test_gatelab.py` | 21 tests, including Hypothesis property tests and simulation checks of every closed form |

## Run
    python3 gatelab.py              # compare with expected_output.txt
    python3 -m pytest -q            # 21 tests

## Expected output
`expected_output.txt`. Everything is deterministic (fixed seeds) except the timing in section 7, which prints only
PASS or FAIL against the 4-second criterion.

## Step-by-step
1. Run `gatelab.py` and read section 5. The `ticket` gate ("it imports") kills 13 of 35 mutants; Anjali's
   `contract` gate with stated counts and sums kills 31; the `strong` gate kills 34; the `hardened` gate kills all 35.
2. Read the survivors of the `contract` gate. All four are on **error paths** — deleted `raise` statements and a
   changed decimal-place limit. The contract's criteria described only the happy path.
3. Open `gates.py` and find the checks that killed them (`unknown_header_rejected`, `three_decimals_rejected`).
   Each one is an EARS "unwanted behavior" criterion written as code.
4. The single survivor of the `strong` gate is an empty upload: without its `raise`, the importer crashes with an
   `IndexError` instead of rejecting the file. `empty_file_rejected` is the criterion it points to.
5. Change a number in `KES412_DECISIONS` or the question cost `H_DEAR` and predict, before running, which questions
   `plan_questions` will ask.

## Configuration
`KES412_DECISIONS` (decision, plausible readings, π), `C_RUN`, `H_CHEAP`, `H_DEAR` in `gatelab.py`; fixture sizes
and seeds in `fixtures.py`; mutation operators in `mutate.py` (`CMP_SWAP`, `BIN_SWAP`, `BOOL_SWAP`, `_sites`).

## Failure scenarios to try
- Make the gate compute its expected values with the importer (`len(importer.parse(...))`) instead of the oracle:
  the gate now passes every mutant that changes counts consistently. That is the **self-referential oracle**.
- Delete `three_decimals_rejected` from `STRONG_GATE`: the `constant 2 -> 3` mutant survives again.
- Add a `while` loop to the importer and a mutant that never ends: the 2-second alarm marks it killed (timeout).
- Pass a probability outside [0, 1] or `n = 0` to the math functions: `ValueError`.

## Troubleshooting
- `AttributeError: module 'ast' has no attribute 'unparse'`: use Python 3.9 or later (3.10+ recommended).
- On Windows there is no `SIGALRM`; the timeout is skipped, so avoid mutants that can loop forever.
- A different mutant count means `importer.py` changed; the tests pin the book's 35.

## Exercises
See "Exercises: contracts and gates by hand" in Chapter 4 and "Try It Yourself" items 12 to 16.

## Production limitations
Mutation score measures a gate against **small syntactic faults**; Just and colleagues found such mutants coupled
to most but not all real faults (73 percent in their study), so a high score is evidence, not proof. Equivalent
mutants (changes that cannot alter behavior) inflate the survivor list and need a human or a classifier to rule
out. The π values, minutes and gate catch rates in `gatelab.py` are illustrative, not measurements. For real code
use a maintained tool (mutmut, cosmic-ray, PIT, Stryker) and run it on the changed lines of a pull request.

## Security considerations
`mutate.load` executes generated code with `exec`. That is safe here because the source is this repository's own
importer; never point it at untrusted code outside a sandbox. No network, no file writes, no model calls.
