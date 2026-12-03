# Chapter 15: The Agent Loop from First Principles

Standard library only, Python 3.10+. Everything is synthetic and deterministic: Kestrel Ledger, its tickets
(KES-912, KES-915, KES-921) and their test suites are fictional, and no model is called. The 'model' in the labs is a
scripted policy (tasks.py) that decides only from what the harness lets it see, with fixed rules and hashed draws, so
the effect of each harness control is visible and reproducible. Durations, token sizes, prices (£2.40 per million
input tokens, £12 per million output) and probabilities are assumptions written into the code. Every number printed
illustrates a method, not a measurement.

    python3 minimal_loop.py   # Listing 15.1: the four-step loop and the five ways one model call can end
    python3 three_tasks.py    # Listing 15.2: three tickets x four harnesses (writes three_tasks_out.json)
    python3 observe_demo.py   # Listing 15.3: what the model sees after one test run, raw versus digested
    python3 dag_or_loop.py    # Listing 15.4: a statement import as composed stages with failure edges

Files
- minimal_loop.py   sampling, parsing, dispatch, observation; classify() for the termination signal
- kloop.py          Budget (checked before the call), RepeatGuard (nudge, then stop), Settings, run_agent()
- tasks.py          three simulated environments and the scripted policy for each
- three_tasks.py    configurations A-D; argue with tasks.py's rules, not with the table
- observe_demo.py   truncation versus a structured digest of the same pytest output
- dag_or_loop.py    reduce over a list of stages; transient / permanent / tolerable failure edges
- expected/         the outputs printed in the book

Chapter 15 reference loop lab: ch15/reference_loop_lab (18 unit/integration tests + math_verify.py; framework-independent loop integrated with ch09/kernel_lab/kernel.py SQLite Harness and Ledger, pre-call ranking bounds, multi-plan oscillation, stale epochs, retry classification, deadline drain margin, cancellation, and uncertain external-effect reconciliation; offline deterministic policies).
