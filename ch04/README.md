# Chapter 4: Intent Contracts, Specs and Definitions of Done

Code for Chapter 4 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 4.1 | `contract_lint.py` | `python3 contract_lint.py samples/kes412_ticket.md samples/kes412_draft.md samples/kes412_contract.md` | Scores tickets for the seven sections, falsifiable criteria and tagged claims |
| 4.2 | `plan_check.py` | `python3 plan_check.py` | Checks an agent's plan against its contract, and open contracts against each other |
| 4.3 | `dod_runner.py` | `python3 dod_runner.py` | A definition of done that runs, against three candidate implementations |
| 4.4 | `criteria_shapes.py` | `python3 criteria_shapes.py` | Sorts criteria into runnable shapes (example, threshold, invariance, prohibition, EARS event/unwanted) |
| 4.5 | `ambiguity_probe.py` (live) | `python3 ambiguity_probe.py 3` | Asks a model eight questions about three versions of KES-412 (needs `ANTHROPIC_API_KEY`; uses `../ch06/skillcraft/llm.py`) |
| 4.6 | `shipped_check.py` | `python3 shipped_check.py` | Compares a merged change's record with its contract and prints the evidence block |
| 4.7, 4.8 | `gatelab/` (`spec_math.py`, `mutate.py`, `gates.py`) | `cd gatelab && python3 gatelab.py` | Mastery lab: value of a question, what a passing gate means, and a mutation analysis of four definitions of done for KES-412 (full lab structure in `gatelab/README.md`) |

Tests: `python3 -m unittest test_ch04 -v` (8 tests; none calls a model). Gate lab: `cd gatelab && python3 -m pytest -q` (21 tests; needs `pytest` and `hypothesis`).

Kestrel Ledger is an illustrative case; the tickets, contracts and pull-request records in `samples/` are written for the book. Only `ambiguity_probe.py` calls a model; its quoted output is in `expected/ambiguity_probe.txt` and a new run will differ.
