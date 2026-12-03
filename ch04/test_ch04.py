"""Tests for the Chapter 4 labs. Run: python3 -m unittest test_ch04 -v  (no model calls)."""
import json, os, unittest
import contract_lint, plan_check, criteria_shapes, shipped_check, ambiguity_probe
HERE = os.path.dirname(os.path.abspath(__file__))
def read(f):
    with open(os.path.join(HERE, "samples", f)) as fh:
        return fh.read()

class Ch04(unittest.TestCase):
    def test_contract_has_seven_sections(self):
        secs = contract_lint.parse(read("kes412_contract.md"))
        for s in ["outcome", "signal", "scope in", "scope out", "acceptance criteria", "risk surface", "open questions"]:
            self.assertIn(s, secs)
    def test_plan_a_sent_back_plan_b_approved(self):
        self.assertTrue(plan_check.check_plan(read("kes412_contract.md"), read("kes412_plan_a.md")))
        self.assertEqual(plan_check.check_plan(read("kes412_contract.md"), read("kes412_plan_b.md")), [])
    def test_contract_criteria_all_shaped(self):
        crit = contract_lint.parse(read("kes412_contract.md"))["acceptance criteria"]
        self.assertTrue(all(criteria_shapes.shape(c)[0] != "unshaped" for c in crit))
    def test_draft_criteria_unshaped(self):
        crit = contract_lint.parse(read("kes412_draft.md"))["acceptance criteria"]
        self.assertEqual({criteria_shapes.shape(c)[0] for c in crit}, {"unshaped"})
    def test_ears_patterns(self):
        self.assertEqual(criteria_shapes.shape("When x is uploaded, the importer shall return 0 (test_a)")[0], "event")
        self.assertEqual(criteria_shapes.shape("If the log is down, then the importer shall reject it")[0], "unwanted")
        self.assertEqual(criteria_shapes.shape("The check adds less than 50 ms to an upload.")[1], ["where measured"])
    def test_shipped_branch1_fails_on_deleted_legacy_test(self):
        lines = shipped_check.shipped(read("kes412_contract.md"), json.loads(read("pr_branch1.json")))
        self.assertTrue(any(s == "FAIL" and "test_hsbc_legacy" in m for s, m in lines))
    def test_shipped_merged_package_matches(self):
        lines = shipped_check.shipped(read("kes412_contract.md"), json.loads(read("pr_kes412.json")))
        self.assertFalse(any(s == "FAIL" for s, _ in lines))
    def test_probe_scoring_offline(self):
        runs = [ambiguity_probe.parse('{"old_format": "yes", "speed_target": "under 4 seconds", "done_check": 212}')] * 3
        s = ambiguity_probe.score(runs)
        self.assertEqual(s["old_format"][0], 3); self.assertEqual(s["speed_target"][0], 3); self.assertEqual(s["done_check"][0], 3)
        self.assertEqual(s["matching"][0], 0)

if __name__ == "__main__":
    unittest.main()
