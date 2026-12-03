# Chapter 24: Legacy Systems: Reverse Engineering with Agents

Code for Chapter 24 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter. Run `python3 replay.py record` first: it writes the golden master to `work_golden/`.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 24.1 | `perline_jan.py`, `replay.py` | `python3 replay.py jan` | The overview-based prototype replayed against the 2016 engine: 48 of 333 sample lines differ, 984 of 5,625 archive lines |
| 24.2 | `cite_check.py`, `reports/` | `python3 cite_check.py` | Checks file:line citations in the February overview (3 of 14 claims verified) and the March recon report |
| 24.3 | `recon_map.py` | `python3 recon_map.py legacy/matching_engine_2016.py` | Deterministic map: functions, callers, module state, constants, flags |
| 24.4 | `mine_audit.py` | `python3 mine_audit.py` | Rules recovered from the decision log, fitted on two years and checked on the third; finds the fossil holiday calendar |
| 24.5 | `coverage_window.py` | `python3 coverage_window.py` | Branch coverage of the legacy engine by sample window |
| 24.6 | `spec.json`, `spec_engine.py`, `replay.py` | `python3 replay.py spec` / `spec-fullcal` | A core generated from the recovered spec: 0 differences; with the full calendar, 8 |
| 24.7 | `mutate_spec.py` | `python3 mutate_spec.py` | Mutates the spec; 10 of 12 mutants killed, 2 tolerance mutants survive |
| 24.8 | `shadow.py`, `order_case.py` | `python3 shadow.py` / `--one-snapshot`; `python3 order_case.py` | v2 in shadow, March-May 2030: each difference explained by a rerun with one known cause removed; cutover eligibility per tenant; the hand-made D-10 ordering case |
| 24.9 | `effects.py`, `posting/` | `python3 effects.py` | Characterising code that writes: a recording seam, scrubbers, commit-boundary comparison of three agent refactors |
| 24.10 | `triage.py` | `python3 triage.py` | Which legacy to read next: pressure x missing understanding x stakes (illustrative inventory) |

Tests: `python3 -m unittest test_ch24 -v` (10 tests).

`legacy/matching_engine_2016.py` is a condensed, illustrative stand-in for Kestrel's 2016 matching core, written for this book. `corpus.py` generates a deterministic synthetic archive (seed 24; 2,926 statements, 5,625 lines, March 2027 to February 2030, 6 tenants). Kestrel Ledger is an illustrative case; no model is called and no real customer data is used.

Chapter 24 modernisation lab: ch24/modernisation_lab (3 tests; AST branch recovery, 9 representative/adversarial characterisation cases, Strangler Fig dual-run equivalence rate and automatic rollback on semantic divergence).
