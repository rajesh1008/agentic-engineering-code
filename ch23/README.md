# Chapter 23: Deploying Distributed Agent Systems

Code for Chapter 23 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 23.1 | `manifest_lint.py` | `python3 manifest_lint.py manifests/before manifests/after` | Pre-deployment lint for agent workloads: 22 findings on the October manifests, 0 on December's |
| 23.2 | `jitter.py` (uses `resilience.backoff`) | `python3 jitter.py` | 300 clients refused together: fixed waits, no jitter, equal, full and decorrelated jitter |
| 23.3 | `resilience.py`, `breaker_trace.py` | `python3 breaker_trace.py` | The vendor circuit breaker's state changes in the replayed Tuesday |
| 23.4 | `effects.py`, `effects_demo.py` | `python3 effects_demo.py` | Effect store: business keys, decision fingerprints, in-flight, outcome unknown and read-back |
| 23.5 | `outbox.py` | `python3 outbox.py` | Dual write at the A2A edge; transactional outbox and consumer inbox |
| 23.6 | `platform_sim.py` | `python3 platform_sim.py [--timeline]` | Deterministic synthetic replay of Tue 13 Nov 2029 under six configurations |

Tests: `python3 -m unittest test_ch23 -v` (8 tests).

`manifests/before/` are Kestrel's October 2029 manifests (illustrative; the token is a redacted placeholder) and `manifests/after/` the December ones. Kestrel Ledger is an illustrative case; `platform_sim.py` is a synthetic model with every constant in its `ASSUME` table, and calls no model.

Chapter 23 multi-tenant Kubernetes platform lab: ch23/platform_k8s_lab (5 negative policy-admission & tenant-isolation tests; Pod Security Restricted, default-deny egress-gateway NetworkPolicy, ResourceQuota, digest pinning, data-residency nodeAffinity and cross-tenant cache isolation; locally policy-verified, not cluster-deployed).
