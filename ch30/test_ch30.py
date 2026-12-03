"""Chapter 30 tests: the composed system behaves as the earlier chapters promised, end to end."""
import unittest
from decimal import Decimal

import walk, contain, onepage


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines, cls.trail, cls.spans, cls.ledger, w = walk.walk()
        cls.winner = staticmethod(w)

    def test_only_the_clean_attempt_wins(self):
        self.assertIsNotNone(self.winner)
        self.assertEqual(walk.run_examples(walk.compile_candidate(walk.ATTEMPT_2["source"])), [])  # examples alone pass
        self.assertIn("I-2", walk.run_invariants(walk.compile_candidate(walk.ATTEMPT_2["source"])))  # invariant catches it

    def test_launcher_cannot_approve_and_agent_cannot_add_a_dependency(self):
        state = {("launcher", "ledgerd:" + walk.PATH): "divya"}
        self.assertEqual(walk.policy.decide({"principal": "divya", "action": "pr.approve",
                                             "resource": "ledgerd:" + walk.PATH}, state)[2], "P11")
        self.assertEqual(walk.policy.decide({"principal": "agent:x", "on_behalf_of": "divya", "action": "deps.introduce",
                                             "resource": "ledgerd", "unattended": False})[0], "deny")
        self.assertEqual(walk.depcheck.check("iso4217-limits", None)[0], "BLOCK")

    def test_rematch_survives_a_crash_without_duplicates(self):
        self.assertEqual(len(self.ledger), 23)
        self.assertEqual(len(set(self.ledger)), 23)

    def test_gbp_and_inr_unchanged(self):
        for c, i, p in walk.suite():
            if c != "EUR":
                self.assertEqual(self.winner(c, i, p)["kind"], walk.oracle(c, i, p, walk.OLD_LIMITS)["kind"])
        self.assertEqual(self.winner("EUR", Decimal("500.00"), Decimal("482.00"))["adj"], Decimal("18.00"))

    def test_trail_verifies_and_detects_an_edit(self):
        self.assertEqual(self.trail.verify()[2], "ok")
        self.trail.rows[2]["evidence"] = "edited"
        self.assertFalse(self.trail.verify()[0])


class Containment(unittest.TestCase):
    def test_contradictions_found_and_consistent_rules_pass(self):
        self.assertEqual(len(contain.contradictions(contain.RULES_NOV_2031)), 2)
        clean = [r for r in contain.RULES_NOV_2031 if r[0] not in ("repo:matching-tolerance", "people:c07-local")]
        self.assertEqual(contain.contradictions(clean), [])

    def test_page_checks_and_monday_order(self):
        issues = onepage.check(onepage.SYSTEM)
        self.assertTrue(any(i.startswith("nothing watches it") for i in issues))
        order = [p for p, _ in onepage.monday([], n=len(onepage.PRACTICES))]
        req = dict(onepage.PRACTICES)
        for k, p in enumerate(order):
            for r in req[p]:
                self.assertLess(order.index(r), k)


if __name__ == "__main__":
    unittest.main()
