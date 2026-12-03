"""Chapter 19 Trusted Software Delivery & Supply-Chain Integrity Laboratory.

Implements genuine local asymmetric cryptographic signing and independent public-key
verification using OpenSSL Ed25519 (NOT toy HMACs or raw hashes):
- Deterministic release artefact packaging with SHA-256 digest.
- CycloneDX 1.5 JSON SBOM generation with dependency hash-pinning, licence allowlist,
  and vulnerability severity policy checks.
- in-toto Statement v1 / SLSA Provenance v1.0-shaped DSSE envelope signed with Ed25519
  over DSSE Pre-Authentication Encoding (PAE).
- Independent Deployment Admission Gate holding ONLY the trusted builder's Ed25519
  public key, proving that altered artefacts, expired attestations, missing required
  tests, untrusted issuers, corrupted signatures and SBOM policy violations cannot pass.

Requires Python 3.10+ standard library and `openssl` CLI on PATH.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

PAYLOAD_TYPE = "application/vnd.in-toto+json"
ALLOWED_LICENCES = frozenset({"MIT", "Apache-2.0", "BSD-3-Clause", "PSF-2.0"})
REQUIRED_TESTS = frozenset({"unit_suite", "contract_oracle", "security_negative"})


def canonical_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def dsse_pae(payload_type: str, payload: bytes) -> bytes:
    """Standard DSSE Pre-Authentication Encoding: PAE(type, body)."""
    pt = payload_type.encode("utf-8")
    return b"DSSEv1 " + str(len(pt)).encode("ascii") + b" " + pt + b" " + str(len(payload)).encode("ascii") + b" " + payload


def _openssl_bin() -> str:
    path = shutil.which("openssl")
    if not path:
        raise RuntimeError("openssl binary is required on PATH for Ed25519 signing")
    return path


def generate_ed25519_keypair(dest_dir: Path, name: str = "builder") -> tuple[Path, Path]:
    """Generate a genuine Ed25519 private/public PEM keypair using OpenSSL."""
    priv = dest_dir / f"{name}_priv.pem"
    pub = dest_dir / f"{name}_pub.pem"
    ossl = _openssl_bin()
    subprocess.run([ossl, "genpkey", "-algorithm", "ED25519", "-out", str(priv)], check=True, capture_output=True)
    subprocess.run([ossl, "pkey", "-in", str(priv), "-pubout", "-out", str(pub)], check=True, capture_output=True)
    return priv, pub


def sign_ed25519(priv_pem: Path, message: bytes) -> bytes:
    """Produce a raw Ed25519 signature via OpenSSL pkeyutl -sign -rawin."""
    ossl = _openssl_bin()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        msg_file = p / "msg.bin"
        sig_file = p / "sig.bin"
        msg_file.write_bytes(message)
        subprocess.run(
            [ossl, "pkeyutl", "-sign", "-inkey", str(priv_pem), "-rawin", "-in", str(msg_file), "-out", str(sig_file)],
            check=True,
            capture_output=True,
        )
        return sig_file.read_bytes()


def verify_ed25519(pub_pem: Path, message: bytes, signature: bytes) -> bool:
    """Independently verify a raw Ed25519 signature using ONLY the public PEM key."""
    ossl = _openssl_bin()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        msg_file = p / "msg.bin"
        sig_file = p / "sig.bin"
        msg_file.write_bytes(message)
        sig_file.write_bytes(signature)
        proc = subprocess.run(
            [
                ossl,
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(pub_pem),
                "-rawin",
                "-in",
                str(msg_file),
                "-sigfile",
                str(sig_file),
            ],
            capture_output=True,
        )
        return proc.returncode == 0


def build_cyclonedx_sbom(
    app_name: str,
    version: str,
    components: list[dict[str, Any]],
) -> dict[str, Any]:
    """Produce a CycloneDX 1.5 JSON SBOM with pinned SHA-256 hashes, licences and CVE inventory."""
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {"component": {"type": "application", "name": app_name, "version": version}},
        "components": components,
    }


def check_sbom_policy(sbom: dict[str, Any]) -> tuple[bool, list[str]]:
    """Enforce pinned digests, licence allowlist and zero high/critical CVEs."""
    violations: list[str] = []
    if sbom.get("bomFormat") != "CycloneDX":
        violations.append("unsupported_sbom_format")
    for comp in sbom.get("components", []):
        cname = comp.get("name", "<unknown>")
        sha = comp.get("sha256", "")
        if not isinstance(sha, str) or len(sha) != 64:
            violations.append(f"unpinned_dependency:{cname}")
        lic = comp.get("licence", "")
        if lic not in ALLOWED_LICENCES:
            violations.append(f"disallowed_licence:{cname}:{lic}")
        for vuln in comp.get("vulnerabilities", []):
            if vuln.get("severity") in ("HIGH", "CRITICAL"):
                violations.append(f"blocking_cve:{cname}:{vuln.get('id')}")
    return len(violations) == 0, violations


def build_signed_dsse_attestation(
    artefact_name: str,
    artefact_bytes: bytes,
    sbom: dict[str, Any],
    executed_tests: dict[str, str],
    builder_id: str,
    issued_at_s: int,
    expires_at_s: int,
    priv_pem: Path,
) -> dict[str, Any]:
    """Create an in-toto Statement v1 / SLSA-shaped provenance DSSE envelope signed with Ed25519."""
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": artefact_name, "digest": {"sha256": sha256_bytes(artefact_bytes)}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "https://kestrel.internal/factory/hermetic-build/v1",
                "externalParameters": {"sbom_sha256": sha256_bytes(canonical_bytes(sbom))},
            },
            "runDetails": {
                "builder": {"id": builder_id},
                "metadata": {"issuedAt": issued_at_s, "expiresAt": expires_at_s},
                "verification": {"executedTests": executed_tests},
            },
        },
    }
    payload_bytes = canonical_bytes(statement)
    pae = dsse_pae(PAYLOAD_TYPE, payload_bytes)
    sig_bytes = sign_ed25519(priv_pem, pae)
    return {
        "payloadType": PAYLOAD_TYPE,
        "payload": base64.b64encode(payload_bytes).decode("ascii"),
        "signatures": [{"keyid": builder_id, "sig": base64.b64encode(sig_bytes).decode("ascii")}],
    }


@dataclass(frozen=True)
class AdmissionDecision:
    admitted: bool
    reasons: tuple[str, ...]
    artefact_sha256: str


def verify_deployment_admission(
    artefact_bytes: bytes,
    sbom: dict[str, Any],
    dsse_envelope: dict[str, Any],
    trusted_builders: dict[str, Path],
    now_s: int,
) -> AdmissionDecision:
    """Independent Deployment Admission Gate: trusts ONLY verified public keys and policies."""
    reasons: list[str] = []
    actual_sha = sha256_bytes(artefact_bytes)

    if dsse_envelope.get("payloadType") != PAYLOAD_TYPE:
        return AdmissionDecision(False, ("invalid_payload_type",), actual_sha)
    try:
        payload_bytes = base64.b64decode(dsse_envelope["payload"])
        stmt = json.loads(payload_bytes.decode("utf-8"))
    except Exception:
        return AdmissionDecision(False, ("malformed_dsse_payload",), actual_sha)

    # 1. Issuer & real Ed25519 signature verification over DSSE PAE
    sigs = dsse_envelope.get("signatures", [])
    if not sigs:
        reasons.append("missing_signature")
    else:
        sig_entry = sigs[0]
        keyid = sig_entry.get("keyid", "")
        pub_pem = trusted_builders.get(keyid)
        if pub_pem is None:
            reasons.append(f"untrusted_issuer:{keyid}")
        else:
            try:
                sig_raw = base64.b64decode(sig_entry["sig"])
            except Exception:
                sig_raw = b""
            pae = dsse_pae(PAYLOAD_TYPE, payload_bytes)
            if not verify_ed25519(pub_pem, pae, sig_raw):
                reasons.append("invalid_ed25519_signature")

    # 2. Subject artefact SHA-256 binding
    subjects = stmt.get("subject", [])
    signed_sha = subjects[0].get("digest", {}).get("sha256") if subjects else None
    if signed_sha != actual_sha:
        reasons.append("artefact_digest_mismatch")

    # 3. Builder identity consistency & attestation freshness
    pred = stmt.get("predicate", {})
    run_details = pred.get("runDetails", {})
    builder_id = run_details.get("builder", {}).get("id", "")
    if builder_id not in trusted_builders:
        reasons.append(f"untrusted_builder_claim:{builder_id}")
    meta = run_details.get("metadata", {})
    if now_s > int(meta.get("expiresAt", -1)):
        reasons.append("attestation_expired")
    if now_s < int(meta.get("issuedAt", 10**18)):
        reasons.append("attestation_not_yet_valid")

    # 4. Independent test evidence completeness
    tests = run_details.get("verification", {}).get("executedTests", {})
    for req in sorted(REQUIRED_TESTS):
        if tests.get(req) != "PASS":
            reasons.append(f"missing_or_failed_test:{req}")

    # 5. SBOM digest binding & SBOM policy compliance
    signed_sbom_sha = pred.get("buildDefinition", {}).get("externalParameters", {}).get("sbom_sha256")
    actual_sbom_sha = sha256_bytes(canonical_bytes(sbom))
    if signed_sbom_sha != actual_sbom_sha:
        reasons.append("sbom_digest_mismatch")
    sbom_ok, sbom_violations = check_sbom_policy(sbom)
    if not sbom_ok:
        reasons.extend(sbom_violations)

    return AdmissionDecision(len(reasons) == 0, tuple(reasons), actual_sha)
