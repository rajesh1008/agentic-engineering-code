# Typed bitemporal graph memory

Python 3.10+, standard library only. Run `python graph_memory.py`, then `python -m unittest -v`; compare stdout to `expected_output.txt`. See Chapter 7, Temporal graphs: preserving meaning across connected facts.

Objectives: model typed domain relations, distinguish valid and recorded times, reject invalid assertions, traverse only authorised endpoints, return evidence, abstain on conflicts or limits, fuse supplied rankings. The fixture uses invented Kestrel entities and integer days. The graph projects approved evidence; it does not grant tool access. No real model, embedding index, database, concurrency or authentication is implemented. Grants and trusted sources must come from a trusted caller. RRF assumes input rankings are already scoped; no access control is applied by RRF itself.

Architecture: immutable records -> shape/interval checks -> scoped temporal projection -> conflict checks -> bounded typed traversal -> evidence IDs. Fusion is a separate operation over pre-filtered lists. Expected outputs show historical and corrected owner, capability evidence and fusion. Troubleshoot missing paths by checking the two time cutoffs and scope of both endpoints. If a budget is exceeded, shorten the predicate sequence or scope; never bypass policy.

Exercise: extend the path oracle to check that every dependency has an owner. Add a regression test for an unresolved branch. Production work includes transactional versions, physical deletion, trusted extraction, storage-level authorisation, indexes, query deadlines and independent security testing. These are not delivered by this teaching fixture.
