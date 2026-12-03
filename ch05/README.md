# Chapter 5: Context Is a Budget

Standard library only, Python 3.11+. Every number these scripts print is produced by the scripts themselves; the
session file and the long-task simulation are synthetic and seeded, so you get the book's numbers exactly.

    python3 make_trajectory.py                 # writes tom_session.jsonl (synthetic 212-turn session)
    python3 token_ledger.py tom_session.jsonl  # Listing 5.1: tokens by tier, utilisation zones, context-rot tells
    python3 preflight.py charter_sep --touch ledgerd/posting/models.py   # Listing 5.2: session-start budget
    python3 preflight.py charter_oct --touch ledgerd/posting/models.py ledgerd/posting/migrations/0035_x.py
    python3 compaction_sim.py                  # Listing 5.3: six context strategies on one long task
    python3 retrieval_eval.py                  # Listing 5.4: fetch strategies scored on recall, precision, tokens
    cd budgetlab && python3 budgetlab.py       # Listings 5.5-5.6: the mathematics of the context budget (Lab 5B)
    cd budgetlab && python3 -m pytest -q       # 21 tests (pytest + hypothesis)

compaction_sim.py rests on assumptions (the RECALL curve and the summariser's keep rates) that are written at the top
of the file. They are inputs, not findings. Change them and watch which conclusions survive.
