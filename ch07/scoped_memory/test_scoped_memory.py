import unittest
from dataclasses import replace
from scoped_memory import Claim, Principal, Result, allowed, retrieve, fixtures

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.p, self.claims, self.trust = fixtures()

    def read(self, day=31, known=30, claims=None):
        return retrieve(self.p, self.claims if claims is None else claims,
                        "settlement", day, known, self.trust)

    def test_before_change(self):
        self.assertEqual(self.read(30).value, "7820")

    def test_boundary(self):
        self.assertEqual(self.read().value, "7821")

    def test_not_yet_known(self):
        self.assertEqual(self.read(31, 19), Result("ABSTAIN"))

    def test_other_tenant(self):
        self.assertFalse(allowed(self.p, self.claims[2]))

    def test_private(self):
        self.assertFalse(allowed(self.p, self.claims[3]))

    def test_unapproved_only(self):
        self.assertEqual(self.read(claims=[self.claims[-1]]), Result("ABSTAIN"))

    def test_unauthorised_team(self):
        other = Principal("Kestrel", "sam", frozenset({"marketing"}))
        self.assertEqual(retrieve(other, self.claims, "settlement", 31, 30, self.trust),
                         Result("ABSTAIN"))

    def test_conflicting_approved_claims(self):
        conflicting = replace(self.claims[1], value="8811", source="ADR-1")
        self.assertEqual(self.read(claims=self.claims+[conflicting]), Result("CONFLICT"))

    def test_revocation(self):
        self.assertEqual(self.read(claims=[replace(self.claims[1], revoked=True)]),
                         Result("ABSTAIN"))

    def test_noninterference(self):
        baseline = self.read(claims=self.claims[:2])
        self.assertEqual(baseline, self.read())

    def test_untrusted_source(self):
        self.assertEqual(self.read(claims=[replace(self.claims[1], source="unknown")]),
                         Result("ABSTAIN"))

    def test_agreement(self):
        agreeing = replace(self.claims[1], source="ADR-1")
        result = self.read(claims=self.claims+[agreeing])
        self.assertEqual(result.evidence, ("ADR-1", "ADR-2"))

if __name__ == "__main__":
    unittest.main()
