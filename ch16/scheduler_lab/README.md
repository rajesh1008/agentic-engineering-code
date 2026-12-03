# Chapter 16 Advanced Loop Engineering & Scheduling Laboratory (`ch16/scheduler_lab`)

## Learning objectives

- Schedule dependency-aware AND/OR task graphs under bounded workers, budgets and deadlines (RCPSP).
- Compare FIFO, Critical-Path + EDF, Weighted Fair, and Work-Stealing policies quantitatively on makespan, queueing delay, throughput, utilisation, cost, deadline misses, Jain fairness, failure recovery and cancellation.
- Implement deadlock cycle detection, backpressure WIP admission, circuit breakers, full-jitter exponential backoff, A*, beam search and UCT MCTS.
- Separate deterministic discrete-event scheduling simulation from real local `asyncio` structured-concurrency runtime measurements.

## Problem statement

Single-queue nightly loops fail when concurrent upgrades compete for shared lockfiles, senior review slots, worker pools and downstream API rate limits. This laboratory implements a resource-constrained dependency scheduler and resilience control plane so engineers can measure policy trade-offs before deploying autonomous outer loops.

## Architecture & prerequisites

- Python 3.10+ standard library only (`asyncio`, `collections`, `dataclasses`, `heapq`, `math`, `random`, `time`, `unittest`).
- Tested on Python 3.15.2 (macOS) with zero external packages.

## Setup and execution

Run from `agentic-engineering-code/ch16/scheduler_lab/`:

```bash
python3 scheduler.py
python3 -m unittest -v test_scheduler
```

## Independent acceptance predicates & demonstrated failure cases

- Cyclic dependency graphs raise `ValueError` before execution (`test_02`).
- Budget reservation caps total spend strictly at or below `budget_pence` (`test_04`).
- Backpressure rejects admissions past `max_in_flight` (`test_05`).
- Circuit breaker opens at threshold, sheds load while open, and probes in `half_open` (`test_06`).
- Real local `asyncio` speculative OR-race cancels the slower branch immediately upon first completion (`test_10`).

## Production limitations and security considerations

- The 4-policy comparison is a deterministic discrete-event simulation; only `run_local_asyncio_speculative_race` measures real wall-clock `asyncio` cancellation timing on the local host.
- Production distributed work-stealing and multi-tenant quotas require persistent queues and authenticated tenant identities (Chapters 17, 18 and 23).

## Relevant book-section references

- Chapter 16, *Plan graphs, search and resource-constrained scheduling* (`EPUB/text/ch022.xhtml`).
