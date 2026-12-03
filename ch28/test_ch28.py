import unittest
from datetime import date
import rulepack, auditlog, policy, auditpack


class Ch28(unittest.TestCase):
    def test_locked_org_rule_cannot_be_weakened(self):
        _, refused, _ = rulepack.resolve("kflow", "3.1.0")
        self.assertEqual([r for r, _ in refused], ["no-verify"])

    def test_policy_at_date_pinned_vs_inferred(self):
        self.assertEqual(rulepack.policy_at("ledgerd", date(2030, 3, 14)), ("2.9.0", "inferred from charter history (unpinned)"))
        self.assertEqual(rulepack.policy_at("ledgerd", date(2031, 2, 12))[1], "pinned")

    def test_upgrade_never_touches_project_files_and_stops_on_customisation(self):
        r = rulepack.upgrade("3.0.0", "3.1.0", {"money-two-approvals": "edited locally"})
        self.assertEqual(r["conflict"], ["money-two-approvals"])
        self.assertEqual(r["project_files_touched"], 0)

    def test_chain_detects_edit_and_rehash(self):
        t = auditlog.kes_2741()
        self.assertTrue(t.verify()[0])
        t.rows[5]["actor"] = "anjali"
        self.assertEqual(t.verify()[1], 6)
        for i in range(5, len(t.rows)):
            t.rows[i]["prev"] = t.rows[i - 1]["hash"]; t.rows[i]["hash"] = auditlog.row_hash(t.rows[i])
        self.assertFalse(t.verify()[0])

    def test_policy_suite_and_sod_across_conversations(self):
        self.assertEqual(policy.run_tests(), (10, 10))
        state = {("initiator", "payables:C1:w1"): "C1:u1"}
        req = {"principal": "agent:desk:1", "on_behalf_of": "C1:u1", "action": "payrun.approve", "resource": "payables:C1:w1"}
        self.assertEqual(policy.decide(req, state)[0], "deny")
        runs, naive, keyed, single, missed = policy.sod_scan(policy.desk_events())
        self.assertGreater(keyed, naive)

    def test_audit_reconstruction_improves_but_reviewers_cannot_be_invented(self):
        cs = auditpack.changes()
        before, after = auditpack.table(cs, False), auditpack.table(cs, True)
        self.assertLess(after["policy version"]["none"], before["policy version"]["none"])
        self.assertEqual(after["reviewers"], before["reviewers"])


if __name__ == "__main__":
    unittest.main()
