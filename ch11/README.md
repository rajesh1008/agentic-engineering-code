# Chapter 11: Automated Guardrails, Tests and Gates

Standard library only, Python 3.10+. Everything is synthetic and deterministic (Kestrel Ledger, its code and its
people are fictional). The "agent" in lint_lab.py is a scripted stand-in, not a model: it makes the mechanism visible
and repeatable. hook_timings.log is synthetic (make_timings.py, seeded).

    python3 lint_posting_api.py fixture/ledgerd              # KL007 on the fixture (broad rule, instructive message)
    python3 lint_lab.py                                      # Listing 11.1: five gate settings, 12 scripted tasks
    python3 baseline_demo.py                                 # Listing 11.5: adopt a rule on a repo that already breaks it
    python3 contract_gate.py                                 # Listing 11.3: error contract, tool-safety matrix, approvals
    python3 fitness_demo.py                                  # Listing 11.4: layers and seams, baselined on main
    python3 gate_ladder.py                                   # Listing 11.2: placement, the fast layer, the p95 ratchet

Files
- lint_posting_api.py      KL007: adjustments only through posting.api.post_adjustment(); --rule narrow|broad,
                           --style terse|pointer|instructive, --baseline FILE [--write-baseline] (a ratchet)
- lint_lab.py              scripted agent x gate settings; writes lint_lab_out.json (Figure 11.1)
- fixture/ledgerd/         toy slice of ledgerd: posting/ (models, api, money), matching/, importers/, web/, admin/
- fixture/kestrel-ledger/  toy tool server (5 tools incl. PR #1507's ledger_writeoff_apply) + tool-safety matrix
- fixture/approval-rules.txt, fixture/prs/open_prs.json   two-approval rules and four open PRs
- layers.json, fitness_layers.py, fitness_baseline.txt     the fitness function; writes fitness_out.json (Figure 11.3)
- gates.json, gate_ladder.py, make_timings.py              the ladder; writes ladder_out.json (Figure 11.2)
- kl007_baseline.txt       the two KL007 findings that predate the rule
- selftest_gates.py        plants one violation per kind KL007 claims to catch; runs fitness on an empty tree
- expected/                the outputs printed in the book

- `ch11/independent_lab`: independent integer oracle, finite and seeded multi-invoice properties, 12 fixed mutation negative controls, optional unexecuted Hypothesis example. Run `python -m unittest -v` and `python lab.py` in the lab directory.

- `ch11/release_lab`: loopback HTTP posting contract, SQLite state/concurrency and fault checks, seeded parser-negative corpus and independent MAC-authenticated teaching release gate. Run `python -m unittest -v` and `python run_lab.py` in the lab directory (33 tests). No real production signing or CI deployment.
