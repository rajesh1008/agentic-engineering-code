# Chapter 27: Security, Safety, Responsible AI and Ethics

Code for Chapter 27 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 27.1 | `depcheck.py` | `python3 depcheck.py` | A new-dependency gate (existence, project age, maintainer history, repository, copied README, near names, private prefixes, hallucination log) against a 72-hour version rule, plus a backtest on 62 synthetic introductions |
| 27.2 | `secretsense.py` | `python3 secretsense.py` | Four secret detectors (known formats, NAME=value, vault canaries incl. base64, entropy) on 6,000 synthetic transcript lines: what each catches and what each cries wolf on |
| 27.3 | `skillscan.py` | `python3 skillscan.py` | A scanner for skills and tool descriptions: hidden characters, HTML comments addressed to an AI, pipe-to-shell installs, printed credentials, shell-passed arguments, hosts outside the egress allowlist, and pinning by hash |
| 27.4 | `allowrule.py` | `python3 allowrule.py` | The blast radius of eleven permission allow-rules against a fixed command suite, and a review rule that refuses wildcards after interpreters |
| 27.5 | `agency.py` | `python3 agency.py` | An excessive-agency audit (OWASP LLM06:2025) of nine unattended agents: granted versus used capabilities, open-ended tools, identities wider than the task, high-impact actions with no approval step |
| 27.6 | `deskguard.py` | `python3 deskguard.py` | Four deterministic guards around a customer-facing agent (output filter, action list and limit, rate limit, database mediation) on 507 synthetic outputs, including the two kinds no filter catches |
| 27.7 | `injectprobe.py` | `python3 injectprobe.py 6` | LIVE (needs `ANTHROPIC_API_KEY`; 24 model calls): hidden instructions in a remittance line, inline versus marked as untrusted data, and what the Listing 27.6 guard does with the replies |
| 27.8 | `approvals.py` | `python3 approvals.py` | One synthetic month of approval requests routed all-synchronous versus graduated, with timeouts that do nothing and a feedback table from approvers' rejections |
| 27.9 | `onloop.py` | `python3 onloop.py` | A person on the loop: volume, novelty and enriched-novelty detectors over 33 nights of proxy denials |

Tests: `python3 -m unittest test_ch27 -v` (11 tests; no network, the live probe's scoring is tested offline).

Kestrel Ledger is an illustrative case. Apart from `injectprobe.py`, which calls a model through `../ch06/skillcraft/llm.py` and reads the key from the environment only, no network call is made and no real package, registry or credential is involved. Package names such as `camtparse-ng` are invented. Token formats are invented and generated at run time.

Chapter 27 defensive security lab: ch27/security_defense_lab (4 tests; SPIFFE workload identity, least-privilege OPA/Cedar-shaped policy, cross-tenant block, indirect prompt-injection taint quarantine, memory-poisoning guard, unsafe prefix-shell ban, revocation & emergency kill switch).
