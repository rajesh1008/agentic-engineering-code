# Chapter 29: Teams, Roles, the Orchestration Tax and the Engineer as Maestro

Code for Chapter 29 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 29.1 | `supervise.py` | `python3 supervise.py` | A supervision-load model for one person running N agents: merged changes, the person's day, agent waiting, collisions and approvals without understanding, for two kinds of work; a limit rule; and the same measurement read from an approver's audit trail |
| 29.2 | `review_queue.py` | `python3 review_queue.py` | An area's trusted reviewers as a queue: next-day waiting, squeezed reviews and the busiest reviewer's share, for two trusted reviewers vs a rotation of four, with absences and growth |
| 29.3 | `handoff.py` | `python3 handoff.py` | Three ways to hand a checkpoint across the Pune-Leeds gap (wait, name-only, contract): wait, re-load time, send-backs and accountability |
| 29.4 | `ownership.py` | `python3 ownership.py` | Conway's law from the trail: pairs of areas changed together and the share approved by an owner of each side |
| 29.5 | `ladder.py` | `python3 ladder.py` | A skills matrix read from job-posting language, interview-loop coverage against it, Cronbach's alpha as a halo check on each interviewer, and gate-then-score hiring decisions |
| 29.6 | `loop_check.py` | `python3 loop_check.py` | Verdict stability of the interview loop under interviewer noise (with and without the gate stages redrawn) and the hires needed to validate it |
| 29.7 | `ladder_effect.py` | `python3 ladder_effect.py` | The ladder's follow-up numbers with exact tests, bootstrap and two-proportion intervals, and the power a half-year had to see a one-third fall in defects |

Tests: `python3 -m unittest test_ch29 -v` (11 tests).

Kestrel Ledger is an illustrative case. No network call is made. All people, candidates and numbers are synthetic; the Pydantic phrases are short quotations from a public job posting (saved in `research/raw/` of the book project).

Chapter 29 organisational economics lab: ch29/org_economics_lab (1 test; human review-queue saturation, orchestration-tax interior optimum N*=4 vs N=10 backlog explosion, and SPACE productivity principles).
