# Paired harness replay — Chapter 13

## Objective
Search a finite configuration space on development cases, compare cost, tail latency and verified completion, then freeze the chosen configuration before evaluating a separate cohort and an adverse workload. Learn why a faster candidate can still be unacceptable.

## Run
Python 3.10+, standard library only. From this directory:

    python -m unittest -v test_optimise
    python optimise.py > actual.json
    diff -u expected.json actual.json

The architecture is case generator → immutable config → replay → per-case result and independent expected tuple → metrics and admission predicates. The search evaluates 24 combinations of three routing policies and three switches (cache, parallel fetch and retry). It cannot switch off authorisation, scope or verification. Those switches appear only in deliberate negative controls. The baseline is strong-route, serial, no cache. All candidates retain the strong route for posting and never cache posting outcomes. On read tasks, cheap routing, or a difficulty threshold, may be selected; retry is a single fallback to the strong route. No operation is actually posted.

The expected JSON records 240 deterministic cases per cohort, of which 225 are eligible. The cost unit is invented; time is virtual milliseconds, not observed wall time. The selected dev configuration fails held-out and shift checks; the correct decision is to retain the baseline. No further tuning on the same held-out cases is justified. Exact outputs depend on Python's seeded random generator and this source revision; check Python version and source hashes if a diff appears. Do not overwrite expected results to make a test pass.

## Failure scenarios and exercises
1. Compare the baseline with the predeclared parallel-only configuration. Explain why it preserves all simulated completion outcomes. Do not retrospectively call this a held-out selection.
2. Change the *development* case generator to reduce repeated reads. Which cache configurations become attractive? Set aside a new unseen cohort before searching again.
3. Inspect `unverified` and `unscoped_cache`. Identify the independently counted wrong acceptances that a self-reported success metric would conceal.
4. Derive paired gain and loss counts for a new workload and compute a confidence interval with independent tenant or repository clusters rather than treating cache-linked requests as independent.
5. Design a rollout gate that pins a model/configuration and evidence digest, requires protected evaluation and a fresh challenge, and reconciles in-flight effects on rollback. The included gate does not deploy anything.

## Limitations and security
This is an offline deterministic experiment, not a real routing model, service benchmark, full business ledger, or security boundary. The generator supplies the outcome of both routes; the difficulty feature is perfectly observable. The verifier and outcome generator share a simple expected tuple; they do not constitute an independently implemented business service. Cache reads are immutable within the toy key; production keys need purpose, permissions/epoch, schema, dependencies and provenance, and live authorisation on every access. Production resource contention, billing, retries, real network delays, statistical inference, model drift and distributed canary control are not measured. Evidence hashes bind content but are not signatures and do not establish provenance. No external services or credentials are required. Never wire this fixture to a posting tool. See Chapter 13, “Optimise a workload, not a number”.
