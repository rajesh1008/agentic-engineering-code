# Chapter 20 Statistical Agent Evaluation Laboratory (`ch20/stat_eval_lab`)

Implements unbiased `pass@k` and `pass^k`, paired bootstrap CIs, exact McNemar paired tests, Cohen's kappa judge calibration, Holm–Bonferroni family-wise error control, Bayesian Beta-Binomial posteriors, two-proportion sample-size power calculation, 2×2 model-vs-harness factorial attribution and a cost-adjusted regression release gate.

```bash
python3 -m unittest -v test_stat_eval
```

Offline, deterministic (explicit seeds), Python 3.10+ stdlib only; synthetic binary outcome arrays verify statistical formulas rather than measuring commercial LLM leaderboards.
