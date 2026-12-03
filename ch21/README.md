# Chapter 21 code: Reviewing and Owning Generated Code

Standard library only, Python 3.10+, plus `git` on the PATH. Kestrel, its customers, suppliers and payables
module are fictional. `make_repo.py` builds a small real git repository (`work_payables`, fixed commit dates so
the hashes match) holding a slice of the payables module and two agent pull requests; the labs run real git,
real diffs, the repository's real test suite and real differential probes against it. `review_queue.py` is a
simulation on a SYNTHETIC queue whose defect model is an assumption printed in `ASSUME`.

- `make_repo.py`: branches `main` (three outstanding-balance helpers), `pr-2291` (the tidy consolidation,
  KES-1462) and `pr-2297` (bank-detail-change hold with extra edits, KES-1470).
- `lab.py`: worktrees, suite runner, subprocess probes, the 73 balance cases, the synthetic Monday (38 customers).
- `consolidation_check.py` (Listing 21.1): deleted helper vs its replacement, differential test, caller replay.
- `claims_check.py` (Listing 21.2): a PR description treated as claims (citations, behaviour claims, test counts,
  scope, "least sure about"). Try `python3 claims_check.py prs/pr2291_agent.md pr-2291`.
- `unneeded_hunks.py` (Listing 21.3): revert each hunk alone, rerun the suite, probe behaviour.
- `review_queue.py` (Listing 21.4): review-risk score, ranked queue, four orderings under one budget, plus a null run.
- `review_probe.py` (Listing 21.5, LIVE): the lab's PR #2291 and PR #2297 shown to a small model acting as a reviewer
  agent under nine prompts, six replies each (54 calls). Needs `ANTHROPIC_API_KEY` in the environment, read by
  `llm.py` and never printed or stored; `LAB_MODEL` picks the model (default `claude-haiku-5-5`). Prompts with six
  saved replies are reused; `--fresh` asks again; `--replay` recounts `expected/review_probe.jsonl` with no calls.
- `authz_check.py` (Listing 21.6): generic security patterns and two project rules (tenant scoping, permission on
  POST views) on the views a pull request adds or changes; fixtures in `prs/kes1488/` are parsed, never run. Bandit
  is optional and not needed; its output on the head file is quoted in the chapter.
- `review_drill.py` (Listing 21.7): a SYNTHETIC planted-defect drill log (assumptions in `ASSUME`), Wilson
  intervals, the cost of correlated misses and how many drills a class needs; writes `drill_out.json` for Figure 21.3.
- `python3 -m unittest test_ch21 -v`
- `expected/`: the outputs quoted in the chapter.

Chapter 21 evidence-bound review lab: ch21/review_protocol_lab (5 tests; AST static security audit, architectural fitness functions, mutation kill-rate verification, and explicit blocking on unresolved Kestrel held-cash & multi-invoice domain-owner decisions).
