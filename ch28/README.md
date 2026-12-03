# Chapter 28: Governance: The Org Charter, Policy and the Composable Enterprise

Code for Chapter 28 of *Agentic Engineering* by Rajesh Ranjan Mahapatra. Python 3.10+, standard library only. Run everything from this folder. `expected/` holds the outputs quoted in the chapter.

| Listing | File | Run | What it shows |
|---|---|---|---|
| 28.1 | `rulepack.py` | `python3 rulepack.py` | An org charter consumed as a versioned dependency: which release governed a repo on a date (pinned or inferred), cascade resolution where a locked org rule cannot be weakened, the rule of three, and a forward-only upgrade that stops on a customised file |
| 28.2 | `policy.py` | `python3 policy.py` | Policy as code with decision levels L0-L3, deny-overrides, tests shipped with the policy, and segregation of duties keyed on the human principal across conversations |
| 28.3 | `auditlog.py` | `python3 auditlog.py` | A hash-chained audit trail for one agent-assisted change, the evidence pack an outsider reads, and what an edit (and a full re-hash) does to verification against daily anchors |
| 28.4 | `auditpack.py` | `python3 auditpack.py` | A synthetic year of 214 changes to the statement import path through five channels, scored on the auditor's five questions before and after reconstruction, plus the findings the sample raises |

Tests: `python3 -m unittest test_ch28 -v` (6 tests).

Kestrel Ledger is an illustrative case. No network call is made. All people, banks, customers, tickets and numbers are synthetic.

Chapter 28 governance control plane lab: ch28/governance_control_plane_lab (2 tests; EU AI Act/NIST risk classification, prohibited-tier blocking, high-risk dual-approval registration, ownership transfer, instant revocation and tamper-evident SHA-256 audit log).
