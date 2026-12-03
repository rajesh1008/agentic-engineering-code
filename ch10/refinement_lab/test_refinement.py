import json
import re
import tempfile
import unittest
from pathlib import Path
import solver, refinement, fitness


@unittest.skipUnless(solver.available(), 'native Z3 library unavailable; solver gate not executed')
class SolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=solver.report()['queries']
    def test_arithmetic_feasible(self):
        self.assertEqual(self.q['arithmetic_feasible']['status'],'sat')
    def test_conservation(self):
        self.assertEqual(self.q['conservation_counterexample']['status'],'unsat')
    def test_no_over_settlement(self):
        self.assertEqual(self.q['over_settlement_counterexample']['status'],'unsat')
    def test_precedence(self):
        self.assertEqual(self.q['precedence_counterexample']['status'],'unsat')
    def test_precedence_mutant_replay(self):
        q=self.q['precedence_mutant'];self.assertEqual(q['status'],'sat')
        values=dict(re.findall(r'\((\w+) (\w+)\)',q['witness']))
        args=tuple(int(values[k]) for k in ('gross','paid','pretax'))+(10 if values['high']=='true' else 2,int(values['limit']))
        expected=refinement.oracle(*args)
        self.assertGreater(expected[3],0)
        self.assertEqual(expected[2],0)
        self.assertEqual(refinement.concrete(*args),expected)
        self.assertLessEqual(expected[3],args[4])
    def test_binding_feasible(self):
        self.assertEqual(self.q['approval_feasible']['status'],'sat')
    def test_binding(self):
        self.assertEqual(self.q['cross_binding_counterexample']['status'],'unsat')
    def test_epoch(self):
        self.assertEqual(self.q['stale_approval_counterexample']['status'],'unsat')
    def test_binding_mutant_replay(self):
        q=self.q['cross_binding_mutant']; self.assertEqual(q['status'],'sat')
        values=dict(re.findall(r'\((\w+) (\w+)\)',q['witness']))
        self.assertNotEqual(values['op'],values['approval_op'])
        self.assertNotEqual(values['tenant'],values['approval_tenant'])
        r={**fitness.request(),'operation_id':values['op'],'approved_operation_id':values['approval_op'],
           'tenant':values['tenant'],'approval_tenant':values['approval_tenant'],'epoch':int(values['epoch']),
           'approval_epoch':int(values['epoch'])}
        self.assertFalse(fitness.decide(r,(fitness.ROOT/'policy.json').read_bytes())['allow'])
    def test_fence(self):
        self.assertEqual(self.q['fence_counterexample']['status'],'unsat')
    def test_lease_only_mutant(self):
        q=self.q['lease_only_mutant'];self.assertEqual(q['status'],'sat')
        values=dict(re.findall(r'\((\w+) (\w+)\)',q['witness']))
        self.assertLess(int(values['worker']),int(values['current']))
        self.assertEqual(values['lease_valid'],'true')


class ConcreteTests(unittest.TestCase):
    def test_finite_refinement(self):
        result=refinement.report()
        self.assertEqual(result['cases'],2432)
        self.assertEqual(result['mismatches'],[])
        self.assertTrue(all(v>0 for v in result['branches'].values()))
    def test_earlier_implementation_is_negative_control(self):
        result=refinement.report()
        self.assertGreater(result['earlier_example_implementation_mismatch_count'],0)
        self.assertNotEqual(result['first_earlier_mismatch']['expected'],result['first_earlier_mismatch']['actual'])
    def test_half_up_and_precedence(self):
        case=(2500,2400,2500,2,100)
        self.assertEqual(refinement.oracle(*case),(2400,0,0,100))
        self.assertEqual(refinement.concrete(*case),(2400,0,0,100))
    def test_overpay(self):
        self.assertEqual(refinement.concrete(100,101,100,None,0),(100,1,0,0))
    def test_charge_at_limit(self):
        self.assertEqual(refinement.concrete(100,99,100,None,1),(99,0,1,0))
    def test_charge_above_limit(self):
        self.assertEqual(refinement.concrete(100,98,100,None,1),(98,0,0,0))


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.p=(fitness.ROOT/'policy.json').read_bytes()
    def evaluate(self, **changes):
        return fitness.decide({**fitness.request(),**changes},self.p)
    def test_permitted(self):
        self.assertTrue(self.evaluate()['allow'])
    def test_negative_cases(self):
        r=fitness.report()['policy_cases']
        self.assertEqual(sum(x['allow'] for x in r.values()),1)
        self.assertEqual(len(r),10)
    def test_missing(self):
        r=fitness.request();del r['approval_epoch']
        self.assertFalse(fitness.decide(r,self.p)['allow'])
    def test_extra(self):
        self.assertFalse(self.evaluate(override=True)['allow'])
    def test_boolean_not_integer(self):
        self.assertFalse(self.evaluate(epoch=True)['allow'])
    def test_wrong_operation(self):
        self.assertFalse(self.evaluate(operation='read')['allow'])
    def test_negative_epoch(self):
        self.assertFalse(self.evaluate(epoch=-1,approval_epoch=-1)['allow'])
    def test_duplicate_policy_keys(self):
        with self.assertRaises(ValueError):
            fitness.decide(fitness.request(),b'{"revision":"one","revision":"two"}')
    def test_invalid_policy(self):
        with self.assertRaises(ValueError):fitness.decide(fitness.request(),b'{}')
    def test_revision_digest(self):
        self.assertNotEqual(self.evaluate()['policy_sha256'],fitness.decide(fitness.request(),self.p+b'\n')['policy_sha256'])


class FitnessTests(unittest.TestCase):
    def test_real_files(self):
        self.assertEqual(fitness.check_files(),{'model.py':[],'impl/final.py':[]})
    def test_mutants(self):
        self.assertTrue(all(fitness.report()['fitness_mutants'].values()))
    def test_missing_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):fitness.check_files(Path(d))
    def test_invalid_syntax_not_pass(self):
        with self.assertRaises(SyntaxError):fitness.lint('def :',set())
    def test_allowed_import(self):
        self.assertEqual(fitness.lint('from decimal import Decimal',{'decimal'}),[])
    def test_disallowed_dotted_import(self):
        self.assertTrue(fitness.lint('import model.bypass',{'model'}))


if __name__=='__main__':unittest.main()
