"""Chapter 21 Reviewing, Verifying and Owning Generated Code Laboratory (`ch21/review_protocol_lab`).

Demonstrates:
1. Why model-generated explanations of their own diffs cannot serve as verification evidence.
2. Layered review protocol combining:
   - AST static/security analysis (catches SQL injection, bare except, unsafe subprocess shell=True).
   - Architectural fitness function (blocks forbidden cross-layer imports e.g. importers -> billing_internal).
   - Targeted mutation testing (kills weak test suites that pass despite sign/boundary flips).
   - Independent domain-decision contract checker explicitly preserving Kestrel's TWO UNRESOLVED
     BUSINESS OWNER DECISIONS from Chapters 10/11 rather than silently inventing business rules:
       * Decision D1 (held_cash_conservation): whether a held positive payment must satisfy
         strict cash conservation (suspense account) OR zero ledger postings until released.
       * Decision D2 (multi_invoice_allocation): whether a payment referencing multiple invoices
         must be rejected, allocated oldest-first, or split pro-rata.
     Unless an explicit owner-signed policy option is bound, the review gate HOLDS the PR!

Offline, deterministic, Python 3.10+ standard library only.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import Enum
from typing import Callable


class HeldCashOwnerPolicy(str, Enum):
    UNRESOLVED = "UNRESOLVED_OWNER_DECISION"
    SUSPENSE_CONSERVATION = "OPTION_A_SUSPENSE_ACCOUNT_CONSERVATION"
    ZERO_EFFECTS_UNTIL_RELEASE = "OPTION_B_ZERO_LEDGER_EFFECTS_UNTIL_RELEASE"


class MultiInvoiceOwnerPolicy(str, Enum):
    UNRESOLVED = "UNRESOLVED_OWNER_DECISION"
    REJECT_AMBIGUOUS = "OPTION_A_REJECT_MULTI_INVOICE"
    FIFO_OLDEST_FIRST = "OPTION_B_ALLOCATE_FIFO_OLDEST_FIRST"


@dataclass(frozen=True)
class ReviewFinding:
    layer: str
    defect_class: str
    detail: str
    blocking: bool = True


def static_ast_audit(source: str) -> list[ReviewFinding]:
    """Deterministic AST audit catching dangerous patterns regardless of glowing PR descriptions."""
    tree = ast.parse(source)
    findings: list[ReviewFinding] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            fname = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
            if fname in ("eval", "exec"):
                findings.append(ReviewFinding("static_ast", "unsafe_dynamic_exec", f"forbidden call to {fname}()"))
            if fname in ("run", "Popen", "call"):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        findings.append(ReviewFinding("static_ast", "command_injection_surface", "subprocess with shell=True"))
            if fname == "execute" and node.args and isinstance(node.args[0], (ast.JoinedStr, ast.BinOp)):
                findings.append(ReviewFinding("static_ast", "sql_injection", "string-interpolated SQL query in execute()"))
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(ReviewFinding("static_ast", "swallowed_error", "bare except: hides contract failures"))
    return findings


def architectural_fitness_check(source: str, forbidden_imports: set[str]) -> list[ReviewFinding]:
    """Architectural fitness function blocking illegal module-boundary coupling."""
    tree = ast.parse(source)
    findings: list[ReviewFinding] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in forbidden_imports:
                    findings.append(ReviewFinding("fitness_function", "architecture_boundary_violation", f"forbidden import {alias.name}"))
        elif isinstance(node, ast.ImportFrom) and node.module in forbidden_imports:
            findings.append(ReviewFinding("fitness_function", "architecture_boundary_violation", f"forbidden from-import {node.module}"))
    return findings


def evaluate_mutation_kill_rate(
    test_fn: Callable[[Callable[[int, int], int]], bool],
    mutants: dict[str, Callable[[int, int], int]],
) -> tuple[float, list[str]]:
    """Run candidate test suite against controlled mutants; surviving mutants expose weak tests."""
    survivors: list[str] = []
    for name, fn in sorted(mutants.items()):
        if test_fn(fn):  # test passed on broken mutant => mutant survived!
            survivors.append(name)
    kill_rate = (len(mutants) - len(survivors)) / max(1, len(mutants))
    return round(kill_rate, 4), survivors


def evaluate_kestrel_held_payment(
    amount_pence: int,
    referenced_invoices: list[str],
    held_policy: HeldCashOwnerPolicy,
    multi_policy: MultiInvoiceOwnerPolicy,
) -> dict:
    """Conditional business-rule evaluator preserving unresolved Chapter 10/11 owner decisions."""
    if amount_pence <= 0:
        raise ValueError("payment amount must be positive")
    if held_policy == HeldCashOwnerPolicy.UNRESOLVED:
        return {"status": "BLOCKED_UNRESOLVED_DOMAIN_DECISION", "decision": "held_cash_conservation"}
    if len(referenced_invoices) > 1 and multi_policy == MultiInvoiceOwnerPolicy.UNRESOLVED:
        return {"status": "BLOCKED_UNRESOLVED_DOMAIN_DECISION", "decision": "multi_invoice_allocation"}

    if len(referenced_invoices) > 1 and multi_policy == MultiInvoiceOwnerPolicy.REJECT_AMBIGUOUS:
        return {"status": "REJECTED_MULTI_INVOICE", "postings": [], "held_suspense_pence": 0}

    if held_policy == HeldCashOwnerPolicy.SUSPENSE_CONSERVATION:
        # Cash conservation holds: cash_in == suspense_held
        return {
            "status": "HELD_IN_SUSPENSE",
            "postings": [{"account": "cash_clearing", "pence": amount_pence}, {"account": "held_suspense", "pence": -amount_pence}],
            "held_suspense_pence": amount_pence,
            "target_invoice": referenced_invoices[0] if referenced_invoices else None,
        }
    # OPTION_B_ZERO_LEDGER_EFFECTS_UNTIL_RELEASE
    return {
        "status": "HELD_ZERO_LEDGER_EFFECT",
        "postings": [],
        "held_suspense_pence": 0,
        "target_invoice": referenced_invoices[0] if referenced_invoices else None,
    }


def review_gate_decision(
    source: str,
    agent_self_explanation: str,
    forbidden_imports: set[str],
    mutation_kill_rate: float,
    min_kill_rate: float = 0.80,
    unresolved_domain_decisions: list[str] | None = None,
) -> tuple[bool, list[str]]:
    """Evidence-bound release review gate: ignores agent prose explanations, checks only deterministic evidence."""
    _ = agent_self_explanation  # Explicitly untrusted prose; never grants approval weight.
    blocks: list[str] = []
    for f in static_ast_audit(source):
        blocks.append(f"{f.layer}:{f.defect_class}:{f.detail}")
    for f in architectural_fitness_check(source, forbidden_imports):
        blocks.append(f"{f.layer}:{f.defect_class}:{f.detail}")
    if mutation_kill_rate < min_kill_rate:
        blocks.append(f"mutation_gate:kill_rate={mutation_kill_rate}<{min_kill_rate}")
    for dec in unresolved_domain_decisions or []:
        blocks.append(f"unresolved_owner_decision:{dec}")
    return len(blocks) == 0, blocks
