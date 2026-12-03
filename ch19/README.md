# Chapter 19 code: The Software Factory: Operating Models, Dark and Lights-On

Standard library only, Python 3.10+. Everything is simulated: Kestrel, its customers, banks and services are
fictional, no model or network is called, and every rate, duration and price is an assumption printed with the output.

- `factory.py`: shared pieces: a YAML-subset reader, the autonomy ladder as one pure function, approval chains with
  distinct signers and a role floor, gate timeouts that read as denial, and the lights-on merge gates.
- `night.py` + `shadow_night.py` (Listing 19.1): the shadow night of 11-12 October 2028 replayed under Meera's
  "merge when green" plan and under the lights-on gates.
- `policies/*.yaml` + `readiness.py` (Listing 19.2): lights-out readiness policies (after Johnson, Ch 57) checked
  before a process may run unattended.
- `oversight.py` (Listing 19.3): who waits at each step, with and without the brake; approval chains; silence = denial.
- `provenance.py` (Listing 19.4): frozen provenance records in a hash-chained JSONL trail; query; tamper check.
- `coverage.py` (Listing 19.5): claims scored against instruction and gate; imitation surfaces.
- `factory_sim.py` (Listing 19.6): four placements of people on the same 12 weeks of synthetic arrivals (seed 19).
- `python3 -m unittest test_factory -v`: brake, ladder, double-hatting, silence, fail-closed sandbox, shared surface.
- `expected/`: the outputs quoted in the chapter. Run folders start with `work_` and are not in the zip.

Chapter 19 supply-chain integrity lab: ch19/supply_chain_lab (7 real OpenSSL Ed25519 signing/verification tests; CycloneDX 1.5 SBOM policy checks, DSSE in-toto/SLSA-shaped provenance, and independent admission gate rejecting altered artefacts, expired attestations, missing tests, rogue issuers, corrupted signatures and SBOM violations).
