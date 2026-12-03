import unittest,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from dataclasses import replace
from coordination import Board,ROLES

TRUTH={('A','D',1):{'invoice':(125000,'i1'),'bank':(123750,'b1'),'rule':(1250,'r1')}}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db';self.b=Board(self.path);self.b.create('A','D',5)
    def claim(self,f='bank',n=1):return self.b.claim('A','D',f,ROLES[f],n)
    def fill(self,wrong=None):
        for f,(v,e) in TRUTH[('A','D',1)].items():
            t=self.claim(f);self.assertEqual(self.b.submit(t,t.worker,2,v+(1 if f==wrong else 0),e),'ACCEPTED')
    def test_complete(self):self.fill();self.assertEqual(self.b.close('A','D',TRUTH),'VERIFIED')
    def test_missing(self):self.assertEqual(self.b.close('A','D',TRUTH),'WAIT')
    def test_wrong(self):self.fill('bank');self.assertEqual(self.b.close('A','D',TRUTH),'HELD')
    def test_wrong_source(self):
        for f,(v,e) in TRUTH[('A','D',1)].items():
            t=self.claim(f);self.b.submit(t,t.worker,2,v,'invented')
        self.assertEqual(self.b.close('A','D',TRUTH),'HELD')
    def test_missing_truth(self):self.fill();self.assertEqual(self.b.close('A','D',{}),'HELD')
    def test_role(self):self.assertIsNone(self.b.claim('A','D','bank','policy-reader',1))
    def test_caller(self):
        t=self.claim();self.assertEqual(self.b.submit(t,'invoice-reader',2,1,'b'),'DENY')
    def test_tenant(self):
        t=self.claim();self.assertEqual(self.b.submit(replace(t,tenant='B'),t.worker,2,1,'b'),'DENY')
    def test_expiry(self):
        t=self.claim();self.assertEqual(self.b.submit(t,t.worker,6,1,'b'),'DENY')
    def test_retry_fence(self):
        a=self.claim();b=self.claim(n=6);self.assertGreater(b.epoch,a.epoch);self.assertEqual(self.b.submit(a,a.worker,7,1,'b'),'DENY');self.assertEqual(self.b.submit(b,b.worker,7,1,'b'),'ACCEPTED')
    def test_replay(self):
        t=self.claim();self.assertEqual(self.b.submit(t,t.worker,2,1,'b'),'ACCEPTED');self.assertEqual(self.b.submit(t,t.worker,3,1,'b'),'REPLAY');self.assertEqual([x[0] for x in self.b.events('A','D')].count('FACT'),1)
    def test_conflict(self):
        t=self.claim();self.b.submit(t,t.worker,2,1,'b');self.assertEqual(self.b.submit(t,t.worker,3,2,'b'),'CONFLICT');self.assertEqual(self.b.close('A','D',TRUTH),'HELD')
    def test_revision(self):
        t=self.claim();self.assertTrue(self.b.revise('A','D'));self.assertEqual(self.b.submit(t,t.worker,2,1,'b'),'DENY');self.assertEqual(self.b.snapshot('A','D')['budget'],4)
    def test_cancel(self):
        t=self.claim();self.assertTrue(self.b.cancel('A','D'));self.assertEqual(self.b.submit(t,t.worker,2,1,'b'),'DENY');self.assertFalse(self.b.cancel('A','D'))
    def test_budget(self):
        for n in range(1,26,5):self.assertIsNotNone(self.claim(n=n))
        self.assertIsNone(self.claim(n=26));self.assertEqual(self.b.snapshot('A','D')['budget'],0)
    def test_concurrent_claim(self):
        bar=Barrier(6)
        def job(_):bar.wait();return self.claim()
        with ThreadPoolExecutor(6) as pool:res=list(pool.map(job,range(6)))
        self.assertEqual(sum(r is not None for r in res),1);self.assertEqual(self.b.snapshot('A','D')['budget'],4)
    def test_concurrent_budget(self):
        self.b.create('A','E',2);bar=Barrier(3)
        def job(f):bar.wait();return self.b.claim('A','E',f,ROLES[f],1)
        with ThreadPoolExecutor(3) as pool:r=list(pool.map(job,ROLES))
        self.assertEqual(sum(x is not None for x in r),2);self.assertEqual(self.b.snapshot('A','E')['budget'],0)
    def test_restart(self):
        t=self.claim();self.b=Board(self.path);self.assertEqual(self.b.submit(t,t.worker,2,1,'b'),'ACCEPTED')
    def test_invalid_type(self):
        t=self.claim();self.assertEqual(self.b.submit(t,t.worker,2,True,'b'),'DENY');self.assertEqual(self.b.submit(t,t.worker,2,1,''),'DENY')
    def test_closed_immutable(self):
        self.fill();self.assertEqual(self.b.close('A','D',TRUTH),'VERIFIED');self.assertFalse(self.b.revise('A','D'));self.assertFalse(self.b.cancel('A','D'))
    def test_arithmetic(self):
        truth={('A','D',1):{'invoice':(10,'i'),'bank':(8,'b'),'rule':(1,'r')}}
        for f,(v,e) in truth[('A','D',1)].items():
            t=self.claim(f);self.b.submit(t,t.worker,2,v,e)
        self.assertEqual(self.b.close('A','D',truth),'HELD')
if __name__=='__main__':unittest.main(verbosity=2)
