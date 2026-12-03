# Chapter 22 code: Observability, Telemetry and Agent Operations

Standard library only, Python 3.10+. Kestrel, its dispute desk, customers and vendor are fictional, and every
number these scripts print comes from a SYNTHETIC simulation: no model is called. `desk_sim.py` models the
Chapter 14 desk (principal, three readers, checker) with prompt caching, pagination and an account-wide rate
limit, using the constants in `ASSUME`; every random draw is seeded per dispute, so configurations can be
compared on the same disputes.

- `telemetry.py` (Listing 22.1): an OpenTelemetry-shaped tracer (trace/span IDs, parent, kind, times,
  attributes, events, status), one trace ID per dispute, JSONL exporter. Attribute names follow the
  OpenTelemetry GenAI semantic conventions (`gen_ai.*`, Development status) plus `kestrel.*` where none exist.
- `desk_sim.py`: writes `work_traces/spans.jsonl`, `disputes.csv`, `vendor_usage.csv` for 18 Jun-20 Jul 2029.
- `show_trace.py` (Listing 22.1 output): one session as a tree; `python3 show_trace.py D-4561 --fixed` replays
  the same session with the three causes removed.
- `analyse_traces.py` (Listing 22.2): where the time went (Ch14-era attributes only), then why (full attributes).
- `find_waste.py` (Listing 22.3): prefix churn, pagination thrash, rate-limit contention; owner and first-seen.
- `whatif.py` (Listing 22.4): the fortnight replayed with each cause removed, alone and together.
- `make_exceptions.py` + `monitors.py` (Listing 22.5): alert rules replayed; when each would first have fired.
- `python3 -m unittest test_ch22 -v`
- `expected/`: the outputs quoted in the chapter.

Run order: `python3 desk_sim.py && python3 make_exceptions.py`, then any of the scripts.

Chapter 22 AgentOps OTel lab: ch22/agentops_otel_lab (3 live loopback HTTP tests; W3C traceparent correlation across orchestrator & tool service into local OTLP/JSON collector, PII redaction, controlled 503 outage causal reconstruction, and Google SRE 14.4x multi-window burn-rate alerting).
