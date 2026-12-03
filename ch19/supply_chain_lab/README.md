# Chapter 19 Trusted Software Factory Supply-Chain Laboratory (`ch19/supply_chain_lab`)

## Learning objectives

- Generate CycloneDX 1.5 JSON SBOMs with SHA-256 dependency pinning, licence allowlists and CVE severity policies.
- Produce in-toto Statement v1 / SLSA Provenance v1.0-shaped DSSE envelopes signed with **real OpenSSL Ed25519 asymmetric keys**.
- Independently verify release bundles at a Deployment Admission Gate holding only public keys, proving all six required negative controls (altered artefact, expired attestation, missing test, untrusted/rogue issuer, corrupted signature and SBOM policy violations) are rejected.

## Prerequisites & Execution

- Python 3.10+ standard library + `openssl` CLI (verified on macOS Homebrew OpenSSL).
- Run from `agentic-engineering-code/ch19/supply_chain_lab/`:

```bash
python3 -m unittest -v test_supply_chain
```

## Production limitations

- Performs genuine local Ed25519 asymmetric signing/verification via OpenSSL, NOT toy HMACs, but does not run a remote Sigstore Fulcio CA, Rekor transparency log or isolated SLSA Build Level 3 hermetic CI runner; accordingly, this laboratory does NOT claim SLSA Level 3 compliance.
