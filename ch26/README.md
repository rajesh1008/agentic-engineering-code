# Chapter 26: Buy, Build or Grow: Model Routing, SLMs and Token FinOps

Code for Chapter 26 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| (all) | `prices.py` | (imported) | Three invented model tiers in GBP per million tokens; cache write 1.25x and read 0.1x base input |
| 26.1 | `ledger.py` | `python3 ledger.py` | A synthetic month of Kestrel's model calls joined to units of work: cost by workload, per unit, cache share, residual against the invoice |
| 26.2 | `router.py` | `python3 router.py` | Six routing policies for an eight-step dispute workflow on 2,000 synthetic disputes: correctness, cost, silent failures, escalations |
| 26.3 | `cachecost.py` | `python3 cachecost.py` | One 30-turn session priced under six cache and routing arrangements (stable prefix, timestamp, parked, switching, delegation) |
| 26.4 | `slm_shadow.py` | `python3 slm_shadow.py` | A shadow evaluation of a small model on the extraction step against thresholds written in advance, plus self-hosting break-even |
| 26.5 | `budget_guard.py` | `python3 budget_guard.py` | Per-item ceilings that throw (GBP, tokens, minutes, attempts) and a gateway workload budget that alerts, degrades and refuses |

Tests: `python3 -m unittest test_ch26 -v` (6 tests).

Kestrel Ledger is an illustrative case. No model is called. Prices, success rates, validator recall and small-model accuracies are assumptions stated in the code. The cache multipliers match one provider's documentation fetched on 1 December 2026.

More labs:

| Listing | File | Run | What it shows |
|---|---|---|---|
| 26.6 | `procure.py` | `python3 procure.py` | Procurement matrix with a measured-evidence column and the weight change needed to flip the winner |
| 26.7 | `forecast.py` | `python3 forecast.py` | Forecast from units of work vs the invoice trend; committed-spend offers simulated (price cut, vendor move) |
| 26.8 | `distil.py` | `python3 distil.py` | Two-year cost of owning a distilled extraction model vs consuming a managed small tier |
| 26.9 | `latency.py` | `python3 latency.py` | Latency percentiles, cost and wrong answers for four routing policies on a user-facing step |
| 26.10 | `sessions.py` | `python3 sessions.py` | Concentration of interactive session spend and a soft cap with hand-off |

Tests: `python3 -m unittest test_ch26 -v` (11 tests). All inputs to the new scripts are illustrative.

Chapter 26 inference & FinOps lab: ch26/inference_finops_lab (4 tests; exact 70B GQA KV-cache 40.0 GiB sizing, FP16/INT4 VRAM, £8.25 verified-task unit economics, 25% self-host break-even utilisation and budget-aware model routing).
