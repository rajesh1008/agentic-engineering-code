"""Automated tests for Chapter 19 Real Ed25519 Supply-Chain & Deployment Admission Lab.

Run: python3 -m unittest -v test_supply_chain
"""
from __future__ import annotations

import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from supply_chain import (
    build_cyclonedx_sbom,
    build_signed_dsse_attestation,
    generate_ed25519_keypair,
    sha256_bytes,
    verify_deployment_admission,
)


def sample_components():
    return [
        {
            "name": "python-dateutil",
            "version": "2.9.0.post0",
            "sha256": sha256_bytes(b"python-dateutil==2.9.0.post0"),
            "licence": "Apache-2.0",
            "vulnerabilities": [],
        },
        {
            "name": "urllib3",
            "version": "2.2.3",
            "sha256": sha256_bytes(b"urllib3==2.2.3"),
            "licence": "MIT",
            "vulnerabilities": [],
        },
    ]


class TestSupplyChainLab(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.builder_id = "https://kestrel.internal/builders/hermetic-ci@v1"
        self.priv, self.pub = generate_ed25519_keypair(self.dir, "trusted")
        self.rogue_priv, _ = generate_ed25519_keypair(self.dir, "rogue")
        self.trusted = {self.builder_id: self.pub}
        self.artefact = b"kestrel-ledger-release-v4.12.0-deterministic-tarball-bytes"
        self.sbom = build_cyclonedx_sbom("kestrel-ledger", "4.12.0", sample_components())
        self.tests = {"unit_suite": "PASS", "contract_oracle": "PASS", "security_negative": "PASS"}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_valid_ed25519_signed_release_passes_admission_gate(self):
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, self.builder_id, 1000, 5000, self.priv
        )
        dec = verify_deployment_admission(self.artefact, self.sbom, env, self.trusted, now_s=2000)
        self.assertTrue(dec.admitted, dec.reasons)
        self.assertEqual(dec.reasons, ())

    def test_02_altered_artefact_rejected(self):
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, self.builder_id, 1000, 5000, self.priv
        )
        tampered = self.artefact + b"X"
        dec = verify_deployment_admission(tampered, self.sbom, env, self.trusted, now_s=2000)
        self.assertFalse(dec.admitted)
        self.assertIn("artefact_digest_mismatch", dec.reasons)

    def test_03_expired_obsolete_attestation_rejected(self):
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, self.builder_id, 1000, 1500, self.priv
        )
        dec = verify_deployment_admission(self.artefact, self.sbom, env, self.trusted, now_s=2000)
        self.assertFalse(dec.admitted)
        self.assertIn("attestation_expired", dec.reasons)

    def test_04_missing_required_independent_test_rejected(self):
        partial_tests = {"unit_suite": "PASS", "contract_oracle": "PASS"}  # missing security_negative
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, partial_tests, self.builder_id, 1000, 5000, self.priv
        )
        dec = verify_deployment_admission(self.artefact, self.sbom, env, self.trusted, now_s=2000)
        self.assertFalse(dec.admitted)
        self.assertIn("missing_or_failed_test:security_negative", dec.reasons)

    def test_05_untrusted_issuer_or_rogue_ed25519_key_rejected(self):
        # Rogue key claiming trusted builder_id -> cryptographic Ed25519 verification fails!
        env_spoof = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, self.builder_id, 1000, 5000, self.rogue_priv
        )
        dec_spoof = verify_deployment_admission(self.artefact, self.sbom, env_spoof, self.trusted, now_s=2000)
        self.assertFalse(dec_spoof.admitted)
        self.assertIn("invalid_ed25519_signature", dec_spoof.reasons)

        # Unknown issuer keyid -> untrusted_issuer!
        env_rogue = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, "https://attacker.example/ci", 1000, 5000, self.rogue_priv
        )
        dec_rogue = verify_deployment_admission(self.artefact, self.sbom, env_rogue, self.trusted, now_s=2000)
        self.assertFalse(dec_rogue.admitted)
        self.assertTrue(any(r.startswith("untrusted_issuer:") for r in dec_rogue.reasons))

    def test_06_corrupted_signature_rejected(self):
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, self.sbom, self.tests, self.builder_id, 1000, 5000, self.priv
        )
        raw_sig = bytearray(base64.b64decode(env["signatures"][0]["sig"]))
        raw_sig[0] ^= 0xFF
        env["signatures"][0]["sig"] = base64.b64encode(bytes(raw_sig)).decode("ascii")
        dec = verify_deployment_admission(self.artefact, self.sbom, env, self.trusted, now_s=2000)
        self.assertFalse(dec.admitted)
        self.assertIn("invalid_ed25519_signature", dec.reasons)

    def test_07_sbom_policy_violations_rejected(self):
        bad_comps = sample_components() + [
            {
                "name": "evil-dep",
                "version": "0.1.0",
                "sha256": "unpinned",
                "licence": "AGPL-3.0-only",
                "vulnerabilities": [{"id": "CVE-2026-99999", "severity": "CRITICAL"}],
            }
        ]
        bad_sbom = build_cyclonedx_sbom("kestrel-ledger", "4.12.0", bad_comps)
        env = build_signed_dsse_attestation(
            "kestrel-ledger-4.12.0.tar.gz", self.artefact, bad_sbom, self.tests, self.builder_id, 1000, 5000, self.priv
        )
        dec = verify_deployment_admission(self.artefact, bad_sbom, env, self.trusted, now_s=2000)
        self.assertFalse(dec.admitted)
        self.assertIn("unpinned_dependency:evil-dep", dec.reasons)
        self.assertIn("disallowed_licence:evil-dep:AGPL-3.0-only", dec.reasons)
        self.assertIn("blocking_cve:evil-dep:CVE-2026-99999", dec.reasons)


if __name__ == "__main__":
    unittest.main()
