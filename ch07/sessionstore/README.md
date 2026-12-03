# Chapter 7 mastery lab: a durable session store (AEDM-R06)

Standard library only (Python 3.10+, `sqlite3`); the tests add `pytest` and `hypothesis`.

    python3 sessionlab.py        # deterministic walkthrough; identical to expected_output.txt
    python3 -m pytest -q         # 35 tests, including Hypothesis property tests

| Module | What it does | Production counterpart |
|---|---|---|
| `eventlog.py` | Append-only, SHA-256 hash-chained event log; snapshots; replay through a pure reducer; effect records reserved before an external call and committed with their event in one transaction; a personal-data side table referenced from events | An event store or a durable-workflow engine's history, plus your idempotency layer |
| `facts.py` | Bitemporal fact store: valid time and record time; corrections retract and re-record instead of updating; `as_of(subject, valid_time, record_time)` | A temporal table, or a memory service with explicit validity intervals |
| `gate.py` | The write gate: source trust, provenance that must resolve to a logged event, namespaces, protected subjects that only a named person may change, instruction-like text quarantined | Policy-as-code in front of the memory store |
| `retrieve.py` | BM25 (k1 = 1.2, b = 0.75) and four readers: similarity over an assertion log, similarity plus recency decay, bitemporal resolution, bitemporal resolution with abstention | Your retrieval stack (embeddings, hybrid search) with the same evaluation |
| `handoff.py` | Renders the seven-section handoff from folded state and checks it (sections, commits that exist in the log, vague phrases) | The session-end hook of Chapter 7's progress-file protocol |
| `memmath.py` | Closed forms from the chapter: handoff survival, snapshot interval, duplicate effects and key collisions, staleness and revalidation, decay versus supersession, poisoning exposure, the abstention threshold, the Wilson interval; seeded Monte Carlo checks | Your capacity and risk models |
| `fixtures.py` | Kestrel's KES-640 run, fourteen fact assertions, twenty questions and nine candidate writes | Your real tickets and memory |

Kestrel Ledger is fictional. Every value in `fixtures.py` is an illustrative input chosen to exercise one rule, and every
number the walkthrough prints is produced by running the code on those inputs. BM25 over short fact descriptions is a
stand-in for embedding retrieval; it has the same blindness to time and to absence that the lab is about. Token costs
use the rule of thumb of four characters per token, not a tokenizer. The abstention threshold is chosen on half of
the questions and reported on the other half, and twenty questions are far too few to estimate a real system's
accuracy: the Wilson interval printed with the held-out result says so.
