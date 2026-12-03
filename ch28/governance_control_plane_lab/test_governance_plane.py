"""Automated tests for Chapter 28 Enterprise Governance Control Plane Lab.

Run: python3 -m unittest -v test_governance_plane
"""
from __future__ import annotations

import unittest

from governance_plane import GovernanceControlPlane, RiskTier


class TestGovernancePlaneLab(unittest.TestCase):
    def test_01_risk_classification_dual_approval_and_prohibited_block(self):
        cp = GovernanceControlPlane()
        ok_p, why_p = cp.register("ag-ban", "meera", RiskTier.PROHIBITED, frozenset({"score"}), ["a", "b"])
        self.assertFalse(ok_p)
        self.assertEqual(why_p, "prohibited_risk_tier")

        ok_h1, why_h1 = cp.register("ag-fin", "meera", RiskTier.HIGH, frozenset({"ledger_write"}), ["meera", "rahul"])
        self.assertFalse(ok_h1)
        self.assertEqual(why_h1, "high_risk_requires_two_independent_approvers")

        ok_h2, _ = cp.register("ag-fin", "meera", RiskTier.HIGH, frozenset({"ledger_write"}), ["rahul", "anjali"])
        self.assertTrue(ok_h2)
        self.assertTrue(cp.verify_audit_chain())

    def test_02_ownership_transfer_revocation_and_tamper_detection(self):
        cp = GovernanceControlPlane()
        cp.register("ag-ops", "tom", RiskTier.LIMITED, frozenset({"read_repo"}), ["rahul"])
        ok_t, _ = cp.transfer_ownership("ag-ops", "divya", "meera")
        self.assertTrue(ok_t)
        self.assertEqual(cp.registry["ag-ops"].owner, "divya")
        self.assertTrue(cp.revoke("ag-ops", "secops", "credential_rotation_failure"))
        self.assertEqual(cp.registry["ag-ops"].status, "REVOKED")
        self.assertTrue(cp.verify_audit_chain())

        # Tampering with an earlier audit log entry breaks the cryptographic hash chain!
        cp.audit_log[0]["details"]["owner"] = "forged"
        self.assertFalse(cp.verify_audit_chain())


if __name__ == "__main__":
    unittest.main()
