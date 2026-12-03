# Chapter 6: The Charter

Standard library only, Python 3.11+. Every number these scripts print is produced by the scripts themselves. The
900-line instruction file and the miniature repository are synthetic and seeded, so you get the book's numbers exactly.

    python3 make_fixture.py                                   # writes kestrel_repo/ and charter_nov/AGENTS.md (903 lines)
    python3 audit_charter.py charter_nov/AGENTS.md kestrel_repo   # Listing 6.1: stale-instruction detector
    python3 skill_loader.py                                   # Listing 6.2: progressive disclosure and routing
    python3 skill_loader.py --fix-descriptions                #   ... with three descriptions rewritten
    python3 compile_skill.py "Add a parser for the new Lloyds CSV statement format version 2026-11" \
        --touch ledgerd/importers/lloyds_2026_11.py ledgerd/importers/registry.py   # Listing 6.3
    python3 compile_skill.py "Investigate why statement line 88213 was re-paired to a different invoice" \
        --touch ledgerd/matching/engine.py
    cd charterlab && python3 charterlab.py    # Listings 6.10-6.11: the mathematics of the charter (Lab 6B)
    cd charterlab && python3 -m pytest -q     # 19 tests (pytest + hypothesis)
    cd skillregistry && python3 skillreg.py   # Listings 6.13-6.15: an enterprise skill registry (Lab 6C)
    cd skillregistry && python3 -m pytest -q  # 41 tests (pytest + hypothesis)

Folders
- charter_nov/  the November 2026 root file (generated).
- charter_dec/  the December charter: company/ (kestrel-charter v1.3.0, required declarations) and ledgerd/ (48-line
  root AGENTS.md, path-scoped rules/, glossary.md, declarations.json, a personal AGENTS.local.md).
- skills/       seven skills with SKILL.md front matter (name, description) and optional references/. The folder keeps
  the November names and descriptions (including kestrel-helpers) so the routing misses in Listing 6.2 reproduce;
  --fix-descriptions applies the December descriptions.
- expected/     the outputs printed in the book.
- skillregistry/ the enterprise skill registry lab (see its README.md).

The router in skill_loader.py is a word-overlap stand-in for a model's judgement. It is a lower bound: a description it
cannot route is one a model has to guess at. The charter_dec/ files deliberately contain the four problems the
chapter's verification finds; fixing them is step 5 of Try It Yourself.
