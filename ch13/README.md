# Chapter 13: Optimising and Evolving the Harness

Standard library only, Python 3.10+. Everything is synthetic and deterministic: Kestrel Ledger, its controls, tickets,
traces and incidents are fictional, and "m2" is a fictional model release. No model is called. harness_mini.py is a
miniature model of a harness (guides reduce the chance of a defect; sensors and gates catch it with a fixed recall; a
human reviewer catches some of the rest), with random draws hashed per (task, defect kind, control) so that two
configurations see the same luck. Every number printed illustrates a method, not a measurement.

    python3 -m unittest -v test_harness   # Listing 13.1: tests for the loop machinery (LOOP_V1=1 for the June version)
    python3 ablate.py                     # Listing 13.2: leave-one-out + pairs on two model versions (writes ablation_out.json)
    python3 make_traces.py                # writes fixture/traces_july.jsonl (120 seeded sessions)
    python3 mine_traces.py                # Listing 13.3: classify failures, assign repair, write inbox/ candidates
    python3 evolve.py                     # Listing 13.4: reflect vs rewrite vs gated, judged on held-out (writes evolve_out.json)

Files
- loop.py            a small agent loop: routing, bounds, loop breaker, structured output, verification, resume
- test_harness.py    ten unittest tests with a ScriptedModel at the seam
- harness_mini.py    controls, tasks, evaluate(); the 17 controls are in kestrel_controls()
- ablate.py          verdict rules are in verdict(); argue with the rule, not the result
- make_traces.py     the trace generator (plants known failure shapes among clean sessions)
- mine_traces.py     the miner; rule of three; writes inbox/*.md
- evolve.py          three optimisers; the gated one refuses evaluator edits and locked controls
- expected/          the outputs printed in the book


Chapter 13 paired workload replay: see ch13/optimisation_lab/README.md from repository root. Synthetic virtual timing and costs; no production actions.

Chapter 13 measured scheduling, reversible local candidate lifecycle and contextual-bandit evaluation: see ch13/rollout_lab/README.md from repository root. Synthetic read-only fixtures, actual local elapsed time, no provider or production rollout.
