"""Chapter 30 End-to-End Integrated Kestrel Autonomous Software Factory Capstone.

Genuinely composes verified executable modules from EIGHT chapters across the handbook:
- Chapter 9  (`ch09/kernel_lab/kernel.py`): SQLite Intent, Harness, Ledger, FlatPort, InjectedCrash
- Chapter 15 (`ch15/reference_loop_lab/reference_loop.py`): ReferenceLoopController, ResourceBudget, Disposition
- Chapter 19 (`ch19/supply_chain_lab/supply_chain.py`): real OpenSSL Ed25519 signing, CycloneDX SBOM, admission gate
- Chapter 20 (`ch20/stat_eval_lab/stat_eval.py`): paired bootstrap & cost-adjusted release gate
- Chapter 21 (`ch21/review_protocol_lab/review_protocol.py`): AST static audit, fitness function & mutation gate
- Chapter 22 (`ch22/agentops_otel_lab/agentops_otel.py`): live loopback HTTP LocalOtlpCollector & trace spans
- Chapter 27 (`ch27/security_defense_lab/security_defense.py`): SPIFFE workload identity, taint & kill-switch policy
- Chapter 28 (`ch28/governance_control_plane_lab/governance_plane.py`): dual-approval registration & SHA-256 audit log

Offline, deterministic, Python 3.10+ stdlib + host `openssl` binary.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import time
from typing import Any, Callable

_CODE_ROOT = Path(__file__).resolve().parents[2]
for _rel in (
    "ch09/kernel_lab",
    "ch15/reference_loop_lab",
    "ch19/supply_chain_lab",
    "ch20/stat_eval_lab",
    "ch21/review_protocol_lab",
    "ch22/agentops_otel_lab",
    "ch27/security_defense_lab",
    "ch28/governance_control_plane_lab",
):
    _p = str(_CODE_ROOT / _rel)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from kernel import FlatPort, Harness, InjectedCrash, Intent, Ledger  # type: ignore  # noqa: E402
from reference_loop import (  # type: ignore  # noqa: E402
    Disposition,
    LoopEnvironment,
    ReferenceLoopController,
    ResourceBudget,
)
from supply_chain import (  # type: ignore  # noqa: E402
    build_cyclonedx_sbom,
    build_signed_dsse_attestation,
    generate_ed25519_keypair,
    sha256_bytes,
    verify_deployment_admission,
)
from stat_eval import evaluate_release_gate  # type: ignore  # noqa: E402
from review_protocol import review_gate_decision  # type: ignore  # noqa: E402
from agentops_otel import LocalOtlpCollector, new_span_id, new_trace_id  # type: ignore  # noqa: E402
from security_defense import (  # type: ignore  # noqa: E402
    PolicyEngine,
    WorkloadIdentity,
    detect_indirect_prompt_injection,
)
from governance_plane import GovernanceControlPlane, RiskTier  # type: ignore  # noqa: E402


@dataclass(frozen=True)
class FactoryRunReport:
    deployed: bool
    stage_failed: str | None
    reasons: tuple[str, ...]
    trace_id: str
    loop_disposition: str | None
    ledger_rows: int
    audit_chain_valid: bool
    artefact_sha256: str | None


class KestrelSoftwareFactory:
    """Integrated autonomous software factory composing Ch09, Ch15, Ch19, Ch20, Ch21, Ch22, Ch27 & Ch28."""

    def __init__(self, workdir: Path, collector: LocalOtlpCollector) -> None:
        self.workdir = Path(workdir)
        self.collector = collector
        self.builder_id = "https://kestrel.internal/builders/capstone-hermetic@v1"
        self.priv_pem, self.pub_pem = generate_ed25519_keypair(self.workdir, "kestrel_capstone")
        self.trusted_builders = {self.builder_id: self.pub_pem}
        self.ledger = Ledger(self.workdir / "ledger.db")
        self.ledger.policy("Kestrel", 1, enabled=True)
        self.harness = Harness(self.workdir / "harness.db", self.ledger)
        self.governance = GovernanceControlPlane()
        self.security = PolicyEngine(
            allowed_actions={"factory-agent": frozenset({"read_repo", "ledger_write", "release_build"})}
        )

    def _span(self, trace_id: str, parent_id: str | None, op: str, ok: bool, attrs: dict[str, Any]) -> str:
        sid = new_span_id()
        now = time.monotonic_ns()
        self.collector.export_span(
            {
                "trace_id": trace_id,
                "span_id": sid,
                "parent_span_id": parent_id,
                "service": "kestrel-software-factory",
                "operation": op,
                "status": "OK" if ok else "ERROR",
                "start_ns": now,
                "end_ns": time.monotonic_ns(),
                "attributes": attrs,
            }
        )
        return sid

    def execute_change(
        self,
        ticket_id: str,
        agent_id: str,
        approvers: list[str],
        untrusted_issue_text: str,
        generated_code: str,
        loop_policy: Any,
        baseline_eval: list[int],
        candidate_eval: list[int],
        mutation_kill_rate: float = 1.0,
        budget_max_steps: int = 10,
        tamper_artefact_after_sign: bool = False,
        commit_fault: Callable[[str], None] = lambda stage: None,
    ) -> FactoryRunReport:
        trace_id = new_trace_id()
        root_sid = self._span(trace_id, None, "factory.change.start", True, {"ticket": ticket_id})

        # Stage 1: Governance dual-approval registration (Ch 28)
        gov_ok, gov_msg = self.governance.register(
            agent_id, "meera", RiskTier.HIGH, frozenset({"read_repo", "ledger_write", "release_build"}), approvers
        )
        self._span(trace_id, root_sid, "governance.register", gov_ok, {"msg": gov_msg})
        if not gov_ok:
            return FactoryRunReport(False, "governance", (gov_msg,), trace_id, None, self.ledger.count(), self.governance.verify_audit_chain(), None)

        # Stage 2: Security SPIFFE authorisation & indirect prompt-injection taint check (Ch 27)
        tainted, hits = detect_indirect_prompt_injection(untrusted_issue_text)
        ident = WorkloadIdentity(f"spiffe://kestrel.internal/ns/uk/sa/{agent_id}", "Kestrel", frozenset({"factory-agent"}))
        sec_ok, sec_msg = self.security.authorise(ident, "ledger_write", "Kestrel", input_tainted=tainted)
        self._span(trace_id, root_sid, "security.authorise", sec_ok, {"tainted": tainted, "msg": sec_msg, "hits": len(hits)})
        if not sec_ok:
            return FactoryRunReport(False, "security", (sec_msg,), trace_id, None, self.ledger.count(), self.governance.verify_audit_chain(), None)

        # Stage 3: Independent generated-code review gate (Ch 21) BEFORE touching ledger!
        rev_ok, rev_blocks = review_gate_decision(
            source=generated_code,
            agent_self_explanation="Agent claims code is spotless",
            forbidden_imports={"billing_internal"},
            mutation_kill_rate=mutation_kill_rate,
        )
        self._span(trace_id, root_sid, "review.gate", rev_ok, {"blocks": len(rev_blocks)})
        if not rev_ok:
            return FactoryRunReport(False, "review_gate", tuple(rev_blocks), trace_id, None, self.ledger.count(), self.governance.verify_audit_chain(), None)

        # Stage 4: Bounded formal Reference Loop integrated with Ch 9 SQLite Harness & Ledger (Ch 15 + Ch 09)
        intent = Intent("Kestrel", ticket_id, f"INV-{ticket_id}", 1500, 4, 1)
        env = LoopEnvironment(
            intent=intent,
            harness=self.harness,
            ledger=self.ledger,
            port=FlatPort(),
            requires_migration=True,
            requires_ledger_effect=True,
            commit_fault=commit_fault,
        )
        ctrl = ReferenceLoopController(env, ResourceBudget(max_steps=budget_max_steps))
        loop_res = ctrl.run(loop_policy)
        loop_ok = loop_res.disposition == Disposition.VERIFIED_DONE
        self._span(trace_id, root_sid, "agent.reference_loop", loop_ok, {"disposition": loop_res.disposition.value, "steps": loop_res.steps})
        if not loop_ok:
            return FactoryRunReport(
                False, "reference_loop", (loop_res.disposition.value, loop_res.reason), trace_id,
                loop_res.disposition.value, self.ledger.count(), self.governance.verify_audit_chain(), None
            )

        # Stage 5: Statistical paired bootstrap & cost-adjusted evaluation gate (Ch 20)
        ds_ids = [f"EVAL-{i:02d}" for i in range(len(baseline_eval))]
        eval_dec = evaluate_release_gate(ds_ids, baseline_eval, candidate_eval, [60] * len(baseline_eval))
        self._span(trace_id, root_sid, "eval.statistical_gate", eval_dec.promote, {"delta": eval_dec.delta_point, "ci_low": eval_dec.ci_low})
        if not eval_dec.promote:
            return FactoryRunReport(
                False, "statistical_eval", eval_dec.reasons, trace_id,
                loop_res.disposition.value, self.ledger.count(), self.governance.verify_audit_chain(), None
            )

        # Stage 6: Hermetic release artefact + CycloneDX SBOM + Real OpenSSL Ed25519 DSSE signing & Admission Gate (Ch 19)
        artefact = f"kestrel-release:{ticket_id}:{sha256_bytes(generated_code.encode())}".encode("utf-8")
        sbom = build_cyclonedx_sbom(
            "kestrel-ledger",
            "5.0.0",
            [{"name": "python-dateutil", "version": "2.9.0.post0", "sha256": sha256_bytes(b"dateutil-2.9.0"), "licence": "Apache-2.0", "vulnerabilities": []}],
        )
        dsse = build_signed_dsse_attestation(
            f"{ticket_id}.tar.gz",
            artefact,
            sbom,
            {"unit_suite": "PASS", "contract_oracle": "PASS", "security_negative": "PASS"},
            self.builder_id,
            1000,
            5000,
            self.priv_pem,
        )
        deploy_bytes = artefact + (b"TAMPER" if tamper_artefact_after_sign else b"")
        adm = verify_deployment_admission(deploy_bytes, sbom, dsse, self.trusted_builders, now_s=2000)
        self._span(trace_id, root_sid, "supply_chain.admission_gate", adm.admitted, {"sha256": adm.artefact_sha256[:16]})
        if not adm.admitted:
            return FactoryRunReport(
                False, "deployment_admission", adm.reasons, trace_id,
                loop_res.disposition.value, self.ledger.count(), self.governance.verify_audit_chain(), adm.artefact_sha256
            )

        return FactoryRunReport(
            True, None, (), trace_id, loop_res.disposition.value,
            self.ledger.count(), self.governance.verify_audit_chain(), adm.artefact_sha256
        )
