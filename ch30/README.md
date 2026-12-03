# Chapter 30: Capstone: An Agentic Delivery System, End to End

Code for Chapter 30 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder; the labs import the earlier chapters' code from `../ch04`, `../ch11`, `../ch20`, `../ch22`, `../ch23`, `../ch26`, `../ch27`, `../ch28` and `../ch29` through `kit.py`, so keep the code zip's folder layout. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 30.1 | `walk.py` | `python3 walk.py` | One change (KES-3307, EUR bank charges) through every part of the system: contract lint, charter cascade, personal limit at dispatch, three bounded agent attempts under an item budget with policy, dependency gate, KL007, spec examples and invariants, replay eval with an interval, review with launcher-not-approver, the flag as a reviewed config change, an idempotent rematch that survives a crash, the trace, the cost and a hash-chained trail |
| 30.2 | `contain.py` | `python3 contain.py` | Five years of incidents: what caught each one (gate, sensor, person, outsider), whether a rule already existed, how long promotion took; and a contradiction check on a rule set |
| 30.3 | `onepage.py` | `python3 onepage.py` | The system on one page with owner, watcher and refusal checks, and a Monday plan ordered by prerequisites |
| - | `kit.py` | `python3 kit.py` | The loader and the list of earlier pieces the capstone composes |

Tests: `python3 -m unittest test_ch30 -v` (7 tests).

Kestrel Ledger is an illustrative case. The agent's attempts in `walk.py` are scripted, not a live model; every customer, amount and date is synthetic. No lab makes a network call.

Chapter 30 integrated Kestrel capstone: ch30/kestrel_factory_capstone (7 end-to-end tests directly composing Ch09 SQLite kernel, Ch15 reference loop, Ch19 OpenSSL Ed25519 supply-chain gate, Ch20 statistical eval gate, Ch21 review gate, Ch22 live loopback OTLP collector, Ch27 SPIFFE/taint security plane and Ch28 dual-approval governance plane).
