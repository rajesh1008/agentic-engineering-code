# Chapter 16 code: Loop Engineering

Standard library only, Python 3.10+. Everything is simulated; Kestrel and its packages are fictional.

- `check_spec.py` + `specs/deps_v0.yaml`, `specs/deps_v1.yaml` (Listing 16.2): refuse a loop spec with blank required fields
  (fields after Johnson, *Harness Engineering*, Ch 35; `backpressure.max_open_prs` is Kestrel's addition).
- `feed.py`, `depbot.py` (Listings 16.3 and 16.4): the nightly dependency loop, v0 and v1. `python3 depbot.py night1`,
  `python3 depbot.py nights` (writes `nights_out.json`).
- `ralph.py` (Listing 16.1): a Ralph loop with state on disk, bare and bounded (creates `work_ralph_*` folders).
- `capacity.py` (Listing 16.5): the fifteen nights with review capacity from 1 to 20 approvals a day.
- `test_night.py` (Listing 16.6): bounds tests for one night, plus tests pinning the other scripts' headline numbers.
  `python3 -m unittest -v test_night`. `expected/test_night_before_fix.txt` is the first run against `night_v1` as
  printed in Listing 16.3 (no pause label, no half-failed pause, budget check on the average failing run); the current
  `depbot.py` has the three fixes and gives the same replay output as before.
- `bill.py` (Listing 16.7): outer x inner x width, the most a night can spend under three budget checks, which bound binds.
- `pause_odds.py`: exact false-alarm and detection rates for the half-failed pause.
- `report.py` (Listing 16.8): the morning report for chosen nights, e.g. `python3 report.py 1 6 7 13`.
- `whatif.py` (Listing 16.9): replay proposed spec changes against the fifteen nights.
- `two_loops.py` (Listing 16.10, Figure 16.3): two loops sharing four approvals a day under three policies.
- `expected/`: the outputs quoted in the chapter.

Chapter 16 scheduler lab: ch16/scheduler_lab (11 unit/integration tests; 4-policy RCPSP comparison over dependency AND/OR DAG, Graham/Jain/retry-amplification/UCT maths, cycle detection, circuit breaker, backpressure, full jitter, A*/beam/MCTS search, and real local asyncio speculative cancellation race).
