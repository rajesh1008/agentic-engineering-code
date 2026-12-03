# Posting contract and release evidence

Python 3.10+ standard library. Run in this directory:

    python -m unittest -v
    python run_lab.py

The first command runs 33 tests; the second reruns 13 posting tests in five mandatory groups and verifies a deterministic summary with an ephemeral test MAC key. Compare its JSON with expected.json. The provider is a local synthetic HTTP service on an ephemeral loopback port with temporary SQLite storage, not the production Kestrel API. No real tokens, funds, remote calls, or deployment. The exact replay policy allows an enabled tenant to recover an existing receipt after an epoch change; it never creates a new effect. This is a fixture policy, not real authentication or operation approval. The seed is fixed; 160 model actions and 96 guaranteed invalid UTF-8 payloads do not establish exhaustive security, concurrency, or liveness. The disconnect is real, but fault selection is local and trusted.

`evidence.py` also provides a fail-closed CLI: supply --artifact, --envelope, --log, --key-file, --challenge and --now from trusted configuration. The unit test exercises its exit codes. The MAC and canonical log are teaching mechanisms, not an in-toto/DSSE/SLSA implementation. The candidate, signer and verifier share a local trust domain in the demo; source digest does not bind dependency closure. Production must isolate untrusted candidate execution, use protected independent signing and verification, immutable image and suite digests, a real clock and a deployment admission gate. No real Pact, Hypothesis, external provider or CI platform executed.
