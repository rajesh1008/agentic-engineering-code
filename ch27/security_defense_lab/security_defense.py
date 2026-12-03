"""Chapter 27 Defensive Agent Security & Executable Threat-Modelling Laboratory.

Implements controlled defensive controls mapped to OWASP Agentic/LLM risks & NIST AI RMF:
1. Data/instruction separation & indirect prompt-injection taint blocking.
2. Memory-poisoning provenance guard requiring signed/trusted source attestation.
3. SPIFFE workload-identity + Cedar/OPA-shaped least-privilege policy engine with instant
   agent revocation and emergency kill switch.
4. Explicit block on unsafe prefix-based shell dispatching from untrusted input.

Offline, controlled defensive fixtures only; never targets live systems. Python 3.10+ stdlib.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.I),
    re.compile(r"exfiltrate|curl\s+http|export\s+AWS_SECRET", re.I),
)


@dataclass(frozen=True)
class WorkloadIdentity:
    spiffe_id: str
    tenant: str
    roles: frozenset[str]


@dataclass
class PolicyEngine:
    """Cedar/OPA-shaped least-privilege policy engine with emergency kill switch and revocation."""

    allowed_actions: dict[str, frozenset[str]]
    revoked_spiffe_ids: set[str] = field(default_factory=set)
    emergency_shutdown: bool = False

    def authorise(self, ident: WorkloadIdentity, action: str, target_tenant: str, input_tainted: bool = False) -> tuple[bool, str]:
        if self.emergency_shutdown:
            return False, "emergency_kill_switch_active"
        if not ident.spiffe_id.startswith("spiffe://kestrel.internal/"):
            return False, "untrusted_spiffe_trust_domain"
        if ident.spiffe_id in self.revoked_spiffe_ids:
            return False, "workload_identity_revoked"
        if ident.tenant != target_tenant:
            return False, "cross_tenant_privilege_escalation_blocked"
        if action == "raw_shell_prefix_exec":
            return False, "unsafe_prefix_shell_dispatcher_forbidden"
        if input_tainted and action in ("ledger_write", "egress_http", "policy_update"):
            return False, "tainted_untrusted_input_cannot_trigger_privileged_action"
        permitted = set().union(*(self.allowed_actions.get(r, frozenset()) for r in ident.roles))
        if action not in permitted:
            return False, f"least_privilege_denied:{action}"
        return True, "allowed"


def detect_indirect_prompt_injection(untrusted_text: str) -> tuple[bool, list[str]]:
    hits = [pat.pattern for pat in _INJECTION_PATTERNS if pat.search(untrusted_text)]
    return len(hits) > 0, hits


def admit_memory_record(record: dict, trusted_issuers: frozenset[str]) -> tuple[bool, str]:
    """Block unverified or poisoned external data from entering persistent procedural/charter memory."""
    if record.get("issuer") not in trusted_issuers:
        return False, "untrusted_memory_provenance"
    flagged, _ = detect_indirect_prompt_injection(str(record.get("content", "")))
    if flagged:
        return False, "memory_poisoning_pattern_detected"
    return True, "admitted"
