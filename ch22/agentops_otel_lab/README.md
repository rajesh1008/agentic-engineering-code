# Chapter 22 Observability, AgentOps and SRE Laboratory (`ch22/agentops_otel_lab`)

Runs a local multi-component loopback HTTP system (Orchestrator, InstrumentedToolService, LocalOtlpCollector) demonstrating W3C TraceContext propagation, GenAI span attributes, privacy-aware PII redaction, controlled 503 outage causal reconstruction, and Google SRE multi-window 14.4x error-budget burn-rate alerting.

```bash
python3 -m unittest -v test_agentops_otel
```
