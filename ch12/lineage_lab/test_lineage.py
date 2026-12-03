import unittest
from lineage import *

class LineageTests(unittest.TestCase):
    def setUp(self):
        self.a, self.r, self.c, self.l = fixture()
    def call(self, grant=None, actor='verifier', tenant='A', task='review', right=READ):
        return self.a.effect((grant or self.l).key, actor, tenant, task, right)
    def test_allow(self):
        self.assertTrue(self.call()); self.assertEqual(len(self.a.effects), 1)
    def test_child_cannot_write(self):
        self.assertFalse(self.call(right=WRITE)); self.assertEqual(self.a.effects, [])
    def test_audience(self): self.assertFalse(self.call(right=WRONG_AUD))
    def test_other_resource(self): self.assertFalse(self.call(right=OTHER))
    def test_tenant(self): self.assertFalse(self.call(tenant='B'))
    def test_task(self): self.assertFalse(self.call(task='other'))
    def test_wrong_actor(self): self.assertFalse(self.call(actor='worker'))
    def test_expiry(self): self.a.tick(50); self.assertFalse(self.call())
    def test_root_revoke(self): self.a.revoke(self.r.key); self.assertFalse(self.call())
    def test_child_revoke(self): self.a.revoke(self.c.key); self.assertFalse(self.call())
    def test_halt(self): self.a.halt('A'); self.assertFalse(self.call())
    def test_user_change(self): self.a.set_user('operator','A',()); self.assertFalse(self.call())
    def test_parent_worker_change(self): self.a.set_worker('orchestrator','A',()); self.assertFalse(self.call())
    def test_leaf_worker_change(self): self.a.set_worker('verifier','A',()); self.assertFalse(self.call())
    def test_no_widening(self):
        with self.assertRaises(Denied): self.a.delegate(self.c.key,'worker','verifier',{WRITE},49)
    def test_no_extended_expiry(self):
        with self.assertRaises(Denied): self.a.delegate(self.c.key,'worker','verifier',{READ},71)
    def test_edge(self):
        with self.assertRaises(Denied): self.a.delegate(self.r.key,'orchestrator','verifier',{READ},49)
    def test_edge_revocation(self):
        self.a.set_delegates('orchestrator', ())
        self.assertFalse(self.call())
    def test_revoked_delegation(self):
        self.a.revoke(self.r.key)
        with self.assertRaises(Denied): self.a.delegate(self.c.key,'worker','verifier',{READ},49)
    def test_clock(self):
        self.a.tick(10)
        with self.assertRaises(ValueError): self.a.tick(9)
    def test_unknown(self): self.assertFalse(self.a.effect(999,'verifier','A','review',READ))
    def test_no_remint_after_halt(self):
        self.a.halt('A')
        with self.assertRaises(Denied): self.a.mint('orchestrator','operator','A','review',{READ},100)
    def test_finite_matrix(self):
        for actor in ('verifier','worker'):
            for tenant in ('A','B'):
                for task in ('review','other'):
                    for right in (READ, WRITE, OTHER, WRONG_AUD):
                        expected = (actor,tenant,task,right)==('verifier','A','review',READ)
                        self.assertEqual(self.call(actor=actor,tenant=tenant,task=task,right=right),expected)
        self.assertEqual(len(self.a.effects),1)

if __name__=='__main__': unittest.main()
