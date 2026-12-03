"""Chapter 28 Enterprise Governance & Composable Agent Estate Control Plane Laboratory.

Implements:
- Risk-classified agent registry (LOW / LIMITED / HIGH / PROHIBITED) with mandatory accountable owner.
- Dual-approval change management for HIGH-risk agents & instant revocation.
- Tamper-evident hash-chained audit evidence log verifying complete lineage.
- Ownership transfer workflow (prohibits orphaned active agents).

Offline, deterministic, Python 3.10+ stdlib only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from hashlib import sha256
import json
from typing import Any


class RiskTier(str, Enum):
    LOW = "LOW"
    LIMITED = "LIMITED"
    HIGH = "HIGH"
    PROHIBITED = "PROHIBITED"


@dataclass
class AgentRecord:
    agent_id: str
    owner: str
    risk_tier: RiskTier
    capabilities: frozenset[str]
    status: str = "ACTIVE"  # ACTIVE, REVOKED, DECOMMISSIONED
    version: int = 1


class GovernanceControlPlane:
    def __init__(self) -> None:
        self.registry: dict[str, AgentRecord] = {}
        self.audit_log: list[dict[str, Any]] = []

    def _record_audit(self, event: str, details: dict[str, Any]) -> None:
        prev_hash = self.audit_log[-1]["entry_hash"] if self.audit_log else "0" * 64
        body = {"seq": len(self.audit_log) + 1, "event": event, "details": details, "prev_hash": prev_hash}
        h = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.audit_log.append({**body, "entry_hash": h})

    def register(
        self,
        agent_id: str,
        owner: str,
        risk_tier: RiskTier,
        capabilities: frozenset[str],
        approvers: list[str],
    ) -> tuple[bool, str]:
        if not owner.strip():
            return False, "missing_accountable_owner"
        if risk_tier == RiskTier.PROHIBITED:
            self._record_audit("registration_blocked_prohibited", {"agent_id": agent_id})
            return False, "prohibited_risk_tier"
        distinct_approvers = {a for a in approvers if a and a != owner}
        if risk_tier == RiskTier.HIGH and len(distinct_approvers) < 2:
            return False, "high_risk_requires_two_independent_approvers"
        self.registry[agent_id] = AgentRecord(agent_id, owner, risk_tier, capabilities)
        self._record_audit("agent_registered", {"agent_id": agent_id, "owner": owner, "risk_tier": risk_tier.value})
        return True, "registered"

    def transfer_ownership(self, agent_id: str, new_owner: str, approved_by: str) -> tuple[bool, str]:
        rec = self.registry.get(agent_id)
        if not rec or rec.status != "ACTIVE":
            return False, "agent_not_active"
        if not new_owner.strip() or not approved_by.strip():
            return False, "invalid_transfer_metadata"
        old = rec.owner
        rec.owner = new_owner
        self._record_audit("ownership_transferred", {"agent_id": agent_id, "from": old, "to": new_owner, "approved_by": approved_by})
        return True, "transferred"

    def revoke(self, agent_id: str, actor: str, reason: str) -> bool:
        rec = self.registry.get(agent_id)
        if not rec:
            return False
        rec.status = "REVOKED"
        self._record_audit("agent_revoked", {"agent_id": agent_id, "actor": actor, "reason": reason})
        return True

    def verify_audit_chain(self) -> bool:
        prev = "0" * 64
        for entry in self.audit_log:
            if entry["prev_hash"] != prev:
                return False
            body = {k: entry[k] for k in ("seq", "event", "details", "prev_hash")}
            expected = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if entry["entry_hash"] != expected:
                return False
            prev = expected
        return True
