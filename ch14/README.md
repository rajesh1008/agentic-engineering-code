# Chapter 14: Multi-Agent Systems, Handoffs and the A2A Protocol

Standard library only, Python 3.10+. Everything is synthetic and deterministic: Kestrel Ledger, its customers,
disputes, tokens and drafts are fictional. No model is called. The handoff and maker/checker labs are miniature
models whose stated probabilities (DROP, DETECT, FALSE_FLAG) are assumptions you are meant to argue with; random draws
are hashed per item so that every design sees the same luck. Every number printed illustrates a method, not a measurement.

    python3 handoff_lab.py     # Listing 14.1: chain vs transcript vs dynamic routing vs coordination state (writes handoff_out.json)
    python3 maker_checker.py   # Listing 14.2: defect escape for four checker designs on 120 seeded defects (writes maker_checker_out.json)
    python3 a2a_mini.py        # Listing 14.3: agent card, bearer auth, task lifecycle, contextId, tenant isolation over localhost HTTP

Files
- disputes.py        synthetic disputes: facts with owning specialists, the deciding rule, mid-thread second questions
- handoff_lab.py     four coordination designs and the error-cascade arithmetic
- maker_checker.py   seeded defects in five kinds; the correlation between maker and same-context checker is the point
- a2a_mini.py        NOT a conformant A2A server: the shape of A2A v1.0 in 200 lines, with an HMAC stand-in for the
                     card's JWS signature. Use the official a2a-sdk for anything real.
- expected/          the outputs printed in the book

Chapter 14 revision-bound blackboard coordination, read-only evidence and independent verification: see ch14/coordination_lab/README.md from repository root. Local SQLite fixture, not a distributed runtime or an A2A implementation.

Chapter 14 remote contract lab: ch14/wire_lab (28 tests; real loopback HTTP/SSE, restricted A2A-shaped fixture, not SDK conformance).

Chapter 14 durable remote evidence: ch14/durable_lab (14 tests; SQLite process restart, real loopback status/artefact SSE and polling, independent projection and escalation fixture; not full A2A conformance).
