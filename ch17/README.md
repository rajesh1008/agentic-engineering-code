# Chapter 17 code: Long-Running and Background Agents, and Their Cost

Standard library only, Python 3.10+ (`pool.py` also needs `git`). Everything is simulated; Kestrel and its reports are
fictional, and every price and rate is an assumption printed with the output.

- `cost_model.py` (Listing 17.1): sessions vs one long session, best-of-k attempts, review queue vs n agents.
  Writes `cost_out.json` (Figure 17.2).
- `reports.py`, `longrun.py` (Listing 17.2): one long prompt vs an initializer plus one-report coding sessions.
- `codehost.py`, `kbg.py`, `crash_demo.py` (Listing 17.3): naive vs durable background runner; event log + snapshot,
  checkpoint, effect records with idempotency keys, budgets that throw, per-item attribution; a real SIGKILL and resume.
  `python3 -m unittest test_resume -v` proves resume does not repeat work.
- `pool.py` (Listing 17.4): a git worktree pool running four attempts at one hard item and picking the winner by tests.
- `tick.py` (Listing 17.5): the daemon's pure derivation and dedup-keyed dispatch.
- `done_probe.py` (Listing 17.6, live model): fresh sessions shown four bearings packages decide whether a slice is
  finished. Needs `ANTHROPIC_API_KEY`; `llm.py` is the small stdlib client (model from `LAB_MODEL`, default
  `claude-haiku-5-5`). Replies are saved to `expected/done_probe.jsonl`; a second run will differ.
- `pause_resume.py` (Listing 17.7): a run that waits over a weekend for an approval, resumed naively and with
  revalidation (effect hash, fresh credential, re-read of the outside world).
- `cache_probe.py` (Listing 17.8): four live calls showing prompt-cache writes and reads (needs the key; use
  `--no-live` to skip them), then the arithmetic of cache lifetimes against slow tool waits.
- `backpressure.py` (Listing 17.9): two loops sharing one rate-limited account under five client policies.
- `morning_report.py` (Listing 17.10): the morning report built from the event log alone, and a drift rule over
  twelve weeks of cost per item. Writes `drift_out.json` (Figure 17.4).
- `explore.py` (Listing 17.11): an exploratory task under four session policies, and the effect of handoff quality
  (Figure 17.5).
- `python3 -m unittest test_resume test_ch17 -v` runs all the tests; neither file calls a model.
- `expected/`: the outputs quoted in the chapter. Run folders start with `work_` and are not in the zip.

Chapter 17 durable workflow lab: ch17/durable_workflow_lab (6 multi-process unit/integration tests; event-sourced replay determinism, patched() versioning, durable timers/signals/expiry/compensation, transactional outbox/inbox, real OS SIGKILL after Ch09 Ledger commit with independent reconciliation, and unreconcilable-receiver negative control).
