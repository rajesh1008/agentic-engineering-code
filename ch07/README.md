# Chapter 7: Memory, State and Progress Across Sessions

Standard library only, Python 3.10+ and git. Every number these scripts print is produced by the scripts themselves.
The agent, the sessions, the posting run and the three months of history are synthetic and seeded, so you get the
book's numbers exactly (git runs with fixed author and committer dates, so even the commit hashes match).

    python3 progress_protocol.py                     # Listing 7.1: four sessions, a crash, chat summary vs progress-file protocol
    python3 check_handoff.py handoffs/friday_chat.md handoffs/HANDOFF.md work_protocol   # Listing 7.2 (run 7.1 first)
    python3 effects_ledger.py                        # Listing 7.3: checkpoint vs event history vs effect records, crash at item 97
    python3 memory_bench.py                          # Listing 7.4: summary, similarity, grep and curated notes on 60 questions
    cd sessionstore && python3 sessionlab.py         # Listings 7.5-7.8: a durable session store (mastery lab, AEDM-R06)
    cd sessionstore && python3 -m pytest -q          # 35 tests (pytest + hypothesis)

Files
- features.py          KES-603's twelve features and the two decisions (D1 bank charges, D2 partial payments).
- progress_protocol.py creates work_chat/ and work_protocol/ (real git repositories; deleted and rebuilt on each run).
- handoffs/            Friday's chat summary and a seven-section HANDOFF.md citing commits from work_protocol/.
- effects_ledger.py    in-memory SQLite: a 'ledger' database (the external system) and a harness database with
                       checkpoint, events, effects and snapshots tables.
- memory_bench.py      writes history.jsonl (615 lines) and memory_out.json.
- expected/            the outputs printed in the book.
- sessionstore/        the mastery lab added in AEDM-R06 (see its README.md).

The scripted agent is a stand-in: its probabilities (P_BUG, P_CLAIM, P_NOTICE) are invented and are there to make the
effect of the harness visible, not to estimate how often a real agent makes each mistake. The similarity strategy in
memory_bench.py is a bag-of-words stand-in for embedding retrieval; a real embedding model handles synonyms better
and has the same blindness to time and to absence.

Chapter 7 additional labs: `ch07/scoped_memory` (scoped claim retrieval; run `python -m unittest -v`) and `ch07/graph_memory` (typed temporal paths and RRF; run `python -m unittest -v` from lab directory). See each README.

Chapter 7 complete-path retrieval benchmark: `ch07/retrieval_benchmark/` — run `python retrieval_benchmark.py` and `python -m unittest -v` in the lab directory (21 tests, offline standard library).
