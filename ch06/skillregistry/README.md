# Lab 6C: an enterprise skill registry (Chapter 6, AEDM-R05)

Standard library only; tests add `pytest` and `hypothesis`.

    python3 skillreg.py        # deterministic walkthrough; identical to expected_output.txt
    python3 -m pytest -q       # 41 tests

| Module | What it does |
|---|---|
| `ed25519.py` | RFC 8032 Ed25519, after the RFC's reference code. Teaching implementation: slow, not constant-time. Never use it for real keys. |
| `semver.py` | SemVer 2.0.0 precedence; ranges `*`, exact, `^`, `~`, comparator lists. |
| `manifest.py` | Canonical JSON, bundle digests over (path, file hash), signed envelopes. |
| `trust.py` | Publishers (tier, namespaces, k-of-n threshold), keys with expiry, revocation. |
| `scanner.py` | Static scan: override phrases, hidden Unicode, fetch-and-execute, shell construction, secret paths, unknown URLs, long blobs. |
| `stats.py` | Wilson interval, one-sided two-proportion z test, Newcombe hybrid lower bound, sample size, threshold forgery probability, revocation exposure. |
| `policy.py` | Versioned admission policy returning reason codes. |
| `registry.py` | Publish, lifecycle (two-person rule), discovery, compatibility, backtracking resolution, lockfile verification. |
| `fixtures.py` | Kestrel's publishers, keys (fixed seeds), hosts and 16 submissions. Kestrel is fictional; the numbers are illustrative inputs. |

Keys are derived from fixed seeds so the signatures and output are reproducible. Do not reuse this scheme for anything real.
