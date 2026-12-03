"""Automated tests for Chapter 21 Reviewing, Verifying and Owning Generated Code Lab.

Run: python3 -m unittest -v test_review_protocol
"""
from __future__ import annotations

import unittest

from review_protocol import (
    HeldCashOwnerPolicy,
    MultiInvoiceOwnerPolicy,
    architectural_fitness_check,
    evaluate_kestrel_held_payment,
    evaluate_mutation_kill_rate,
    review_gate_decision,
    static_ast_audit,
)


class TestReviewProtocolLab(unittest.TestCase):
    def test_01_ast_audit_catches_defects_despite_confident_agent_explanation(self):
        defective_src = (
            "import subprocess\n"
            "import billing_internal\n"
            "def run_query(db, inv):\n"
            "    try:\n"
            "        db.execute(f'SELECT * FROM invoices WHERE id={inv}')\n"
            "        subprocess.run('echo ok', shell=True)\n"
            "    except:\n"
            "        pass\n"
        )
        ok, blocks = review_gate_decision(
            source=defective_src,
            agent_self_explanation="All edge cases verified, zero security issues, ready to merge!",
            forbidden_imports={"billing_internal"},
            mutation_kill_rate=0.95,
        )
        self.assertFalse(ok)
        joined = " | ".join(blocks)
        self.assertIn("sql_injection", joined)
        self.assertIn("command_injection_surface", joined)
        self.assertIn("swallowed_error", joined)
        self.assertIn("architecture_boundary_violation", joined)

    def test_02_mutation_testing_exposes_weak_agent_generated_tests(self):
        # Real function: net_balance(gross, fee) = gross - fee (non-negative floor 0)
        mutants = {
            "m_add_instead_of_sub": lambda g, f: g + f,
            "m_ignore_fee": lambda g, f: g,
            "m_return_zero": lambda g, f: 0,
            "m_off_by_one": lambda g, f: max(0, g - f - 1),
        }
        # Weak agent-generated test only asserts type/non-negativity!
        weak_test = lambda fn: fn(100, 10) >= 0
        rate_weak, surv_weak = evaluate_mutation_kill_rate(weak_test, mutants)
        self.assertEqual(rate_weak, 0.0)
        self.assertEqual(len(surv_weak), 4)

        # Independent oracle test checks exact arithmetic and boundary behaviour!
        strong_test = lambda fn: fn(100, 10) == 90 and fn(5, 10) == 0
        rate_strong, surv_strong = evaluate_mutation_kill_rate(strong_test, mutants)
        self.assertEqual(rate_strong, 1.0)
        self.assertEqual(surv_strong, [])

    def test_03_unresolved_kestrel_domain_decisions_block_instead_of_guessing(self):
        # Held-cash conservation unresolved -> MUST BLOCK
        r1 = evaluate_kestrel_held_payment(
            5000, ["INV-1"], HeldCashOwnerPolicy.UNRESOLVED, MultiInvoiceOwnerPolicy.REJECT_AMBIGUOUS
        )
        self.assertEqual(r1["status"], "BLOCKED_UNRESOLVED_DOMAIN_DECISION")
        self.assertEqual(r1["decision"], "held_cash_conservation")

        # Multi-invoice allocation unresolved -> MUST BLOCK when >1 invoice referenced
        r2 = evaluate_kestrel_held_payment(
            5000, ["INV-1", "INV-2"], HeldCashOwnerPolicy.SUSPENSE_CONSERVATION, MultiInvoiceOwnerPolicy.UNRESOLVED
        )
        self.assertEqual(r2["status"], "BLOCKED_UNRESOLVED_DOMAIN_DECISION")
        self.assertEqual(r2["decision"], "multi_invoice_allocation")

    def test_04_conditional_owner_policies_verified_explicitly(self):
        # Option A: Suspense conservation preserves sum(postings) == 0 with held_suspense == 5000
        a = evaluate_kestrel_held_payment(
            5000, ["INV-1"], HeldCashOwnerPolicy.SUSPENSE_CONSERVATION, MultiInvoiceOwnerPolicy.REJECT_AMBIGUOUS
        )
        self.assertEqual(a["status"], "HELD_IN_SUSPENSE")
        self.assertEqual(sum(p["pence"] for p in a["postings"]), 0)
        self.assertEqual(a["held_suspense_pence"], 5000)

        # Option B: Zero ledger effects until release
        b = evaluate_kestrel_held_payment(
            5000, ["INV-1"], HeldCashOwnerPolicy.ZERO_EFFECTS_UNTIL_RELEASE, MultiInvoiceOwnerPolicy.REJECT_AMBIGUOUS
        )
        self.assertEqual(b["status"], "HELD_ZERO_LEDGER_EFFECT")
        self.assertEqual(b["postings"], [])

        # Multi-invoice Option A: Reject ambiguous
        m_rej = evaluate_kestrel_held_payment(
            5000, ["INV-1", "INV-2"], HeldCashOwnerPolicy.SUSPENSE_CONSERVATION, MultiInvoiceOwnerPolicy.REJECT_AMBIGUOUS
        )
        self.assertEqual(m_rej["status"], "REJECTED_MULTI_INVOICE")

    def test_05_clean_code_with_resolved_decisions_passes_gate(self):
        clean_src = "def net_balance(gross: int, fee: int) -> int:\n    return max(0, gross - fee)\n"
        self.assertEqual(static_ast_audit(clean_src), [])
        self.assertEqual(architectural_fitness_check(clean_src, {"billing_internal"}), [])
        ok, blocks = review_gate_decision(clean_src, "", {"billing_internal"}, mutation_kill_rate=1.0)
        self.assertTrue(ok)
        self.assertEqual(blocks, [])
        # Even clean code MUST be blocked if an unresolved owner decision remains!
        ok2, blocks2 = review_gate_decision(
            clean_src, "", {"billing_internal"}, mutation_kill_rate=1.0, unresolved_domain_decisions=["held_cash_conservation"]
        )
        self.assertFalse(ok2)
        self.assertIn("unresolved_owner_decision:held_cash_conservation", blocks2)


if __name__ == "__main__":
    unittest.main()
