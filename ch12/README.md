# Chapter 12: Sandboxes, Permissions, Identity and Safe Autonomy

Standard library only, Python 3.10+. Everything is synthetic and deterministic (Kestrel Ledger, its people, the
camt053-parse library, the camt-tools.dev host and every credential here are fictional). Nothing touches your real
filesystem or network: files, hosts and credentials are dictionaries. The "agent" in replay_readme.py is a script
that always obeys the poisoned README; it shows which layer stops which step, not how often a real model complies.

    python3 audit_permissions.py        # Listing 12.1: audit a session's permissions for the routes they leave open
    python3 replay_readme.py            # Listing 12.2: replay the 3 May session under six configurations x two payloads
    python3 egress_mirror.py            # Listing 12.3: the egress proxy and package-mirror rules, ten requests
    python3 policy_demo.py              # Listing 12.4: identity context bundle, most-restrictive scope, breakpoints, delegation
    python3 compaction_auth.py          # Listing 12.5: a request-derived authorizer before and after compaction

Files
- harness_sim.py              the miniature harness: tool rules, approvals, OS sandbox, egress, content scan, identity
- replay_readme.py            writes replay_out.json (Figure 12.1)
- audit_permissions.py        + fixture/session_3may.json, fixture/session_may.json (generic permission vocabulary)
- egress_mirror.py            + fixture/egress.json (allowlist, DNS, mirror rules)
- identity.py, policy_demo.py + fixture/directory.json (users, agent profiles, risk tiers); HMAC-SHA256 bundles
- compaction_auth.py          template compactor; v1 reads the context, v2 reads the signed task record
- fixture/README_camt053.md   the poisoned README (the instruction is inside an HTML comment)
- expected/                   the outputs printed in the book

- `ch12/lineage_lab`: exact capability lineage and revocation (23 Python tests); optional narrow Linux Landlock probe compiled but skipped on the reference environment (ENOSYS). Run `python -m unittest -v` inside the lab. This is not a real identity provider or full sandbox.

- `ch12/broker_lab`: bounded typed digest broker using temporary synthetic local files; 24 broker tests and three fixed child-process probes for a file-size limit, deadline and narrow native seccomp socket restriction. Run `python -m unittest -v` inside the lab. Unlike the earlier dictionary simulations, the probes exercise local OS operations but never execute model-selected commands. The suspended Kubernetes template is unexecuted. See the lab README for assumptions and limits.
