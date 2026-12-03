# Chapter 9: Anatomy of a Harness

Standard library only, Python 3.10+. Every number these scripts print is produced by the scripts themselves. The
repositories, tasks and contracts are synthetic and fictional (Kestrel Ledger is the book's illustrative company) and
deterministic, so you get the book's output exactly.

    python3 make_fixture.py && python3 harness_map.py          # Listing 9.1: the map on 1 February 2027
    python3 make_fixture.py --after && python3 harness_map.py  # Listing 9.4: after the February changes
    python3 wiring.py                                          # Listing 9.2: cut one arrow, keep every part
    python3 dispatch.py                                        # Listing 9.3: a coding harness with a gate and a cap

Files
- make_fixture.py   writes fixture/: ledgerd (repo layer), kestrel-charter (policy layer), home/ (two personal layers).
                    Only files that carry harness controls are created; source files are stubs.
- harness_map.py    recognises controls by path and marked lines, classifies each by kind (Ford), layer and lever
                    (Johnson), when it runs and whether code or judgement decides; prints the grid and the findings;
                    writes map_out.json (Figure 9.2 draws it).
- wiring.py         five harness parts (governor, gateway, recorder, verifier, orchestrator) around a scripted model;
                    each variant removes one connection.
- dispatch.py       fresh clone per contract, allowlisted shell, typed results, protected tests restored before every
                    check, route() deciding open_pr / retry / give_up, dead-letter queue. The checks really run
                    `python3 -m unittest` in a temporary copy of toyrepo/.
- toyrepo/          the repository dispatch.py clones (money.py and its tests).
- contracts/        the acceptance test that ships with each contract.
- expected/         the outputs printed in the book.

The model in wiring.py and dispatch.py is a deterministic script, not a model. It is written to fail in the ways the
chapter describes, so that the harness's behaviour is visible. To try a real model, replace model() / model_turns()
with calls to your model provider and keep everything else.

**Safety note:** `dispatch.py` is a fixed-script teaching demo, not a sandbox. Do not connect arbitrary model output or untrusted repositories to its prefix-based shell and path handling. See `kernel_lab/README.md` for the new recoverable typed execution fixture.

**Adapter/composition lab:** `adapter_lab/README.md` — run `python -m unittest -v` and `python contracts.py` there. 41 tests exercise the earlier kernel, bounded fixture streams, context assembly, capability narrowing and constrained generation.

- `ch09/framework_lab`: shared eight-case substitution contract; direct runner executed, optional LangGraph/ADK implementations supplied but SDK tests skipped in this environment. See lab README for strict invocation and limitations.
