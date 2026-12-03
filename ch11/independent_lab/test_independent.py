import json
from pathlib import Path
import unittest
from lab import (Case, all_cases, final, generated_suite, independent_failure,
                 metamorphic, mutant, observed, oracle, properties, report, seeded_cases)

class IndependentTests(unittest.TestCase):
    def test_public_baseline(self):
        self.assertEqual(generated_suite(final),(10,0,0))
    def test_finite_and_seeded_oracle(self):
        self.assertIsNone(independent_failure(final,all_cases()))
    def test_repeatable_seed(self):
        self.assertEqual(list(seeded_cases()),list(seeded_cases()))
    def test_independent_seed(self):
        self.assertNotEqual(list(seeded_cases()),list(seeded_cases(1102)))
    def test_ambiguous_hold(self):
        c=Case((('INV-100',100,'2027-01-01',None),('INV-101',100,'2027-01-02',None)),100)
        self.assertEqual(observed(c),((),(),0,'ambiguous'))
        self.assertTrue(properties(c,observed(c)))
    def test_forged_hold_effect_rejected(self):
        c=Case((('INV-100',100,'2027-01-01',None),),100)
        self.assertFalse(properties(c,((('INV-100',100),),(),0,'ambiguous')))
    def test_empty_invoices(self):
        self.assertEqual(observed(Case((),101)),((),(),101,None))
    def test_ambiguous_reference_excluded(self):
        c=Case((('INV-100',100,'2027-01-01',None),('INV-101',100,'2027-01-02',None)),100,'INV-100 INV-101')
        with self.assertRaises(ValueError): oracle(c)
    def test_reversed_tie(self):
        c=Case((('INV-101',100,'2027-01-01',None),('INV-100',100,'2027-01-01',None)),101)
        self.assertTrue(metamorphic(c))
        self.assertFalse(metamorphic(c,mutant('missing_tie_break')))
    def test_account_allowlist(self):
        c=Case((('INV-100',100,'2027-01-01',None),),99,'INV-100',1)
        self.assertFalse(properties(c,observed(c,mutant('wrong_charge_account'))))
    def test_report_matches_record(self):
        self.assertEqual(json.loads(json.dumps(report())),json.loads(Path(__file__).with_name('expected.json').read_text()))
    def test_mutants_combined(self):
        r=report()
        self.assertEqual(r['public_errors'],0)
        self.assertEqual(r['public_killed'],7)
        self.assertEqual(r['independent_killed'],11)
        self.assertEqual(sum(x['public_failures']>0 or x['independent_witness'] is not None for x in r['mutants']),12)
    def test_survivor_followup(self):
        # Added after the frozen comparison: never retroactively change its score.
        # A gross less than pre-tax is outside the declared valid domain. Instead
        # use gross 2000, pretax 1000, 10% -> 100 minor units tax.
        c=Case((('INV-100',2000,'2027-01-01',1000),),1900,'INV-100',500,10)
        self.assertEqual(observed(c),oracle(c))
        self.assertNotEqual(observed(c,mutant('gross_tax_basis')),oracle(c))

if __name__=='__main__': unittest.main()
