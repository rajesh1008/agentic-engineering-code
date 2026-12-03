import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from kernel import *


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name); self.l=Ledger(self.p/'ledger.db'); self.l.policy('K',1)
        self.h=Harness(self.p/'harness.db',self.l); self.i=Intent('K','T','I',1250,4,1)
    def plan(self, port=None): return self.h.plan(self.i,port or FlatPort())
    def dispatch(self, fault=lambda s: None): return self.h.dispatch(self.i,self.i.approval,fault)
    def fault(self, point):
        def f(s):
            if s==point: raise InjectedCrash(s)
        return f
    def test_flat(self):
        self.assertEqual(self.plan(),'PROPOSED'); self.assertEqual(self.dispatch(),'VERIFIED')
    def test_nested(self):
        self.assertEqual(self.plan(NestedPort()),'PROPOSED'); self.assertEqual(self.dispatch(),'VERIFIED')
    def test_budget(self):
        self.assertEqual(self.h.plan(Intent('K','B','I',1250,2,1),FlatPort()),'HELD')
    def test_capability(self):
        p=FlatPort(); p.capabilities=frozenset(); self.assertEqual(self.plan(p),'HELD')
    def test_invalid_reservation(self):
        p=FlatPort(); p.reservation=True; self.assertEqual(self.plan(p),'HELD')
    def test_wrong_amount(self):
        p=FlatPort(); p.propose=lambda i:{**i.action,'pence':1205}; self.assertEqual(self.plan(p),'HELD')
    def test_extra_fields(self):
        p=FlatPort(); p.propose=lambda i:{**i.action,'tenant':'OTHER'}; self.assertEqual(self.plan(p),'HELD')
    def test_bool_amount(self):
        i=Intent('K','BOOL','I',1,4,1); self.assertFalse(validate(i,{**i.action,'pence':True}))
    def test_float_amount(self):
        self.assertFalse(validate(self.i,{**self.i.action,'pence':1250.0}))
    def test_unapproved(self):
        self.plan(); self.assertEqual(self.h.dispatch(self.i,'bad'),'APPROVAL_REQUIRED'); self.assertEqual(self.l.count(),0)
    def test_revocation(self):
        self.plan(); self.l.policy('K',2,False); self.assertEqual(self.dispatch(),'HELD'); self.assertEqual(self.l.count(),0)
    def test_repeat_plan(self):
        self.plan(); self.assertEqual(self.plan(NestedPort()),'PROPOSED'); self.assertEqual(self.h.state(self.i.key)[2],'flat-fixture')
    def test_repeat_effect(self):
        self.plan(); self.dispatch(); self.assertEqual(self.dispatch(),'VERIFIED'); self.assertEqual(self.l.count(),1)
    def test_intent_change(self):
        self.plan(); other=Intent('K','T','I',999,4,1)
        with self.assertRaises(Rejected): self.h.plan(other,FlatPort())
    def test_isolation(self):
        other=Intent('OTHER','T','I',1250,4,1); self.assertNotEqual(self.i.key,other.key)
        self.assertEqual(self.h.plan(other,FlatPort()),'PROPOSED'); self.assertEqual(self.h.dispatch(other,other.approval),'HELD')
    def test_crash_after_reserve(self):
        with self.assertRaises(InjectedCrash): self.h.plan(self.i,FlatPort(),self.fault('after_reserve'))
        self.assertEqual(self.plan(),'PLANNING'); self.assertEqual(self.h.state(self.i.key)[1],3)
    def test_crash_after_model(self):
        with self.assertRaises(InjectedCrash): self.h.plan(self.i,FlatPort(),self.fault('after_model'))
        self.assertEqual(self.plan(NestedPort()),'PLANNING'); self.assertEqual(self.l.count(),0)
    def test_model_error(self):
        p=FlatPort()
        def fail(i): raise TimeoutError()
        p.propose=fail; self.assertEqual(self.plan(p),'HELD'); self.assertEqual(self.h.state(self.i.key)[1],3)
    def test_before_effect(self):
        self.plan()
        with self.assertRaises(InjectedCrash): self.dispatch(self.fault('before_effect'))
        self.assertEqual(self.h.reconcile(self.i),'UNKNOWN'); self.assertEqual(self.dispatch(),'DISPATCHING'); self.assertEqual(self.l.count(),0)
    def test_after_effect(self):
        self.plan()
        with self.assertRaises(InjectedCrash): self.dispatch(self.fault('after_effect'))
        h=Harness(self.p/'harness.db',Ledger(self.p/'ledger.db'))
        self.assertEqual(h.reconcile(self.i),'VERIFIED'); self.assertEqual(self.l.count(),1)
    def test_real_process_exit(self):
        self.plan(); code='''from kernel import *
import os,sys
from pathlib import Path
p=Path(sys.argv[1]); i=Intent('K','T','I',1250,4,1); h=Harness(p/'harness.db',Ledger(p/'ledger.db'))
h.dispatch(i,i.approval,lambda s: os._exit(73) if s=='after_effect' else None)
'''
        child=subprocess.run([sys.executable,'-c',code,str(self.p)],cwd=Path(__file__).parent,timeout=10)
        self.assertEqual(child.returncode,73); self.assertEqual(self.h.state(self.i.key)[0],'DISPATCHING'); self.assertEqual(self.h.reconcile(self.i),'VERIFIED'); self.assertEqual(self.l.count(),1)
    def test_conflicting_evidence(self):
        self.plan()
        with self.assertRaises(InjectedCrash): self.dispatch(self.fault('after_effect'))
        with transaction(self.l.path) as db: db.execute('UPDATE effects SET pence=1')
        self.assertEqual(self.h.reconcile(self.i),'CONFLICT')
    def test_idempotency_conflict(self):
        self.l.effect(self.i,self.i.approval); other=Intent('K','T','I',100,4,1)
        with self.assertRaises(Rejected): self.l.effect(other,other.approval)
    def test_concurrent_dispatch(self):
        self.plan()
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _:self.dispatch(),range(2)))
        self.assertEqual(self.l.count(),1); self.assertEqual(self.h.reconcile(self.i),'VERIFIED')
        self.assertEqual(sum(s=='DISPATCHING' for s,_ in self.h.history(self.i.key)),1)
    def test_history(self):
        self.plan(); self.dispatch(); self.assertEqual([s for s,_ in self.h.history(self.i.key)],['PLANNING','PROPOSED','DISPATCHING','VERIFIED'])
    def test_invalid_intent(self):
        with self.assertRaises(ValueError): Intent('K','T','I',True,4,1)

if __name__=='__main__': unittest.main()
