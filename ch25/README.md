# Chapter 25: Technology Homeostasis and Phoenix Architectures

Code for Chapter 25 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 25.1 | `drift.py`, `releases.json`, `inventory.json` | `python3 drift.py` | ledgerd's Django against the supported line, month by month: releases behind, months out of support, removals waiting |
| 25.2 | `ladder.py` | `python3 ladder.py` | 21 removals classified on Ford's two axes (revision, transformation, rewriting, translation); one jump versus eight rungs |
| 25.3 | `codemod.py`, `sample_ledgerd/` | `cp -r sample_ledgerd work_sample && python3 codemod.py work_sample --write` | A narrow, idempotent codemod for `django.utils.functional.cached_property`; flags what it will not edit |
| 25.4 | `links.py`, `backtest_links.py` | `python3 backtest_links.py` | Unit tests pass on both releases; a backtest of 1,260 issued links finds the default-algorithm change |
| 25.5 | `characterize.py` | `python3 characterize.py` | Golden exports recorded on the release being left; the 5.0 aggregate default found as one column, one value |
| 25.6 | `regenerate.py` (live) | `python3 regenerate.py 3` | Regenerates the signing module from three specifications with a model (needs `ANTHROPIC_API_KEY`; uses `../ch06/skillcraft/llm.py`) and backtests every result against 300 issued links |
| 25.7 | `seams.py` | `python3 seams.py` | How many distributed removals six seams would have made local |
| 25.8 | `deadletter.py` | `python3 deadletter.py` | Replays the 90/180-day dead-letter rule over 2028-2030 (synthetic items plus the three Django items) |
| 25.9 | `horizon.py` | `python3 horizon.py` | The support-horizon fitness function on three dates (Python and Django support dates) |
| 25.10 | `warngate.py` | `python3 warngate.py` | Deprecation warnings as errors with a named, dated allow-list |
| 25.11 | `cadence.py` | `python3 cadence.py` | Three upgrade policies over the same releases: same rungs, different exposure |

Tests: `python3 -m unittest test_ch25 -v` (13 tests; none calls a model).

Support dates in `releases.json` come from the Django download page and removals in `inventory.json` from Django's deprecation timeline (both fetched 30 November 2026; releases after that date are the published roadmap). Fixer names come from the django-upgrade 1.33.0 documentation. Call-site counts are an illustrative inventory of Kestrel's `ledgerd`; `links.py` is a model of a salted HMAC helper, not Django's code. Kestrel Ledger is an illustrative case. Only `regenerate.py` calls a model; its quoted output is in `expected/regenerate.txt` and a new run will differ.

Chapter 25 Phoenix regeneration lab: ch25/phoenix_lab (3 tests; differential semantic equivalence + SHA-256 state reconciliation across dict V1 and SQLite V2 backends, and discrete-time homeostasis feedback stability |1 - K_p| < 1).
