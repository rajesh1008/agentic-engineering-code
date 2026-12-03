# Chapter 20 code: Evaluating Agents and Reading Benchmarks

Standard library only, Python 3.10+. Kestrel, its banks, customers and statements are fictional; the agents, judges,
reviewer and checker are scripted stand-ins (no model or network is called) whose habits and latent rates are
assumptions printed in the code. The graders, estimators and statistics are real. The leaderboard data is real public
data (Terminal-Bench 4.1 at tbench.ai, fetched 30 November 2026).

- `world.py`: twelve synthetic bank formats, 896 statements (Jan 2027 - Jan 2029), the reference importer and the
  reconciliation check (balance, count, dates in period).
- `evalkit.py`: pass@k and pass^k (unbiased estimators), task-level bootstrap intervals, Wilson intervals, exact McNemar,
  Cohen's kappa, a task-count planner.
- `importer_eval.py` (Listing 20.1): 48 replayed importer tickets x 5 trials x 2 agent/harness pairs, a lenient
  (balances-only) and a strict (line-by-line) grader, pass@1/pass@5/pass^5 with intervals, cost per success.
- `judge_calibration.py` (Listing 20.2): two model judges calibrated against two people on 120 dispute-desk drafts.
- `recon_catch.py` (Listing 20.3): mutation testing of the reconciliation attestation (scoped, guided, full).
- `gate_eval.py` (Listing 20.4): the reviewer agent and the dispute desk's checker against labelled corpora, with
  Listing 14.2's assumed rates for comparison.
- `leaderboard.py` + `data/terminal_bench_4_1_snapshot.csv` (Listing 20.5): intervals, ties, cost frontier.
- `rule_lift.py` (Listing 20.6): a charter eval by ablation, removing each line of the importer skill in turn, with an
  A/A noise floor, paired bootstrap intervals, the stand-in's true effects beside the measured ones, and a slice view.
- `set_health.py` (Listing 20.7): a health check for the task set (saturated, never-passing, stale and leaked tickets,
  and features production sees that the set under-samples).
- `ab_power.py` (Listing 20.8): sample size for an online A/B test of a small desk change, and 2,000 simulated
  three-month experiments randomised by dispute and by customer (about 20 seconds).
- `cost_frontier.py` (Listing 20.9): cost per ticket resolved for seven harness policies (1-3 attempts per pair, and a
  cascade) built from Listing 20.1's trials; review, fallback and escape costs are illustrative assumptions.
- `harness_checks.py` (Listing 20.10): routing tests for the importer loop's router (2027 version vs April 2029 fix)
  and a trace scorer (verified, fallback) over Listing 20.1's trials.
- `python3 -m unittest test_evalkit -v`: estimators, intervals, kappa, the reference importer, the period check.
- `expected/`: the outputs quoted in the chapter.

Chapter 20 statistical evaluation lab: ch20/stat_eval_lab (7 tests; unbiased pass@k vs pass^k, paired bootstrap CI, exact McNemar test, Cohen's kappa judge calibration, Holm-Bonferroni correction, Bayesian Beta-Binomial posterior, power sample-size, 2x2 model-vs-harness attribution and cost-adjusted release gate).
