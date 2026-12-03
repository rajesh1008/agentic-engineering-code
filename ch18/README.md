# Chapter 18 code: Orchestration Engineering: Workflows, Graphs, State Machines and Sagas

Standard library only, Python 3.10+. Everything is simulated; Kestrel, its customers and Northgate Bank are fictional,
the "model" is scripted, and every price, rate and human-minute figure is an assumption printed with the output.

- `ledger.py`: a sqlite stand-in for the ledger API (idempotency keys, append-only lines, reversals, an email outbox
  with no de-duplication, fault injection via `LEDGER_FAULTS`). `data.py`: deterministic synthetic customers.
- `chain.py`, `chain_demo.py` (Listing 18.1): the May chain, a real SIGKILL during rematch, and the runbook rerun.
- `orch.py`: the orchestrator: reducibility check, checkpoint + events + effects in one sqlite file, saga with a pivot,
  interrupts. `onboard.py`: the v1 onboarding workflow as data, its steps and compensations.
- `graph_check.py` (Listing 18.2), `resume_demo.py` (18.3, real SIGKILL), `saga_demo.py` (18.4),
  `statemachine.py` (18.5), `interrupt_demo.py` (18.6), `scorecard.py` (18.7, offline replay of 40 frozen contracts).
- `python3 -m unittest test_orch -v`: kill at every tenth backfill call and resume; compensation order; reducibility.
- `expected/`: the outputs quoted in the chapter. Run folders start with `work_` and are not in the zip.

Chapter 18 distributed coordination lab: ch18/distributed_coord_lab (6 real loopback HTTP + SQLite fault-injection tests; monotonic fencing tokens blocking stale GC-paused workers, optimistic concurrency control, idempotency deduplication, partition 504 readback reconciliation, HTTP 429 admission/budget backpressure, and quorum intersection maths).
