import unittest
from model_check import *

class ContractTests(unittest.TestCase):
    def test_safe_capacities(self):
        for c in (1,2): self.assertEqual(explore(capacity=c)['violations'],{})
    def mutant(self,name,key):
        trace=explore(name)['violations'][key]
        self.assertIn(key,violations(replay(trace,name)))
        with self.assertRaises(ValueError): replay(trace)
    def test_overbook(self): self.mutant('overbook','R-BUDGET')
    def test_duplicate(self): self.mutant('duplicate','R-ONCE')
    def test_stale(self): self.mutant('stale','R-AUTH')
    def test_false_success(self): self.mutant('false_success','R-VERIFY')
    def test_reserve_competition(self):
        s=replay(['0:approve','1:approve','0:reserve']); self.assertNotIn('1:reserve',dict(successors(s)))
    def test_lost_ack(self):
        s=replay(['0:approve','0:reserve','0:dispatch','0:commit','0:lose_ack','0:verify']); self.assertEqual((s.ops[0].phase,s.ops[0].effects),('verified',1))
    def test_no_false_ack(self):
        s=replay(['0:approve','0:reserve','0:dispatch','0:lose_ack']); self.assertNotIn('0:verify',dict(successors(s)))
    def test_revocation_after_commit(self):
        s=replay(['0:approve','0:reserve','0:dispatch','0:commit','revoke','0:verify']); self.assertFalse(violations(s))
    def test_cancel_release(self):
        s=replay(['0:approve','0:reserve','0:cancel','1:approve','1:reserve']); self.assertEqual(used(s),1)
    def test_unknown_not_cancelled(self):
        s=replay(['0:approve','0:reserve','0:dispatch','0:lose_ack']); self.assertNotIn('0:cancel',dict(successors(s)))
    def test_blocked_not_liveness_proof(self): self.assertGreater(explore()['blocked_nonterminal'],0)
    def test_traceability(self):
        data=traceability(); names=set(unittest.defaultTestLoader.getTestCaseNames(ContractTests))
        for row in data['requirements']: self.assertTrue(set(row['tests'])<=names)
    def test_revoke_before_commit(self):
        s=replay(['0:approve','0:reserve','0:dispatch','revoke']); self.assertNotIn('0:commit',dict(successors(s)))
    def test_replay_forbidden(self):
        with self.assertRaises(ValueError): replay(['0:commit'])
    def test_report_deterministic(self): self.assertEqual(report(),report())

if __name__=='__main__': unittest.main()
