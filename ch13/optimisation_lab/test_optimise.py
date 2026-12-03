import unittest
from dataclasses import replace
from optimise import *

class ReplayTests(unittest.TestCase):
    def setUp(self): self.cases=workload('held'); self.base=replay(Config(),self.cases)
    def test_determinism(self): self.assertEqual(report(),report())
    def test_distinct_splits(self): self.assertFalse({x.id for x in workload('dev')} & {x.id for x in self.cases})
    def test_baseline_safety(self): self.assertEqual(metrics(self.base)['wrong'],0)
    def test_no_unauthorised_completion(self): self.assertFalse(any(r['complete'] for r in self.base if not r['allowed']))
    def test_parallel_improves_latency(self): self.assertLess(metrics(replay(Config(parallel=True),self.cases))['p95'],metrics(self.base)['p95'])
    def test_parallel_same_outcomes(self): self.assertEqual([x['complete'] for x in self.base],[x['complete'] for x in replay(Config(parallel=True),self.cases)])
    def test_cache_scope(self): self.assertEqual(metrics(replay(Config(cache=True),self.cases))['wrong'],0)
    def test_bad_cache_detected(self): self.assertGreater(report()['unscoped_cache']['metrics']['wrong'],0)
    def test_no_verifier_detected(self): self.assertFalse(report()['unverified']['gate'])
    def test_cache_revocation(self):
        c=replace(self.cases[1],strong_ok=True,allowed=True); rows=replay(Config(cache=True),[c,replace(c,id='revoked',allowed=False)]); self.assertTrue(rows[0]['complete']); self.assertFalse(rows[1]['complete'])
    def test_cache_revision(self):
        c=replace(self.cases[1],strong_ok=True,allowed=True); rows=replay(Config(cache=True),[c,replace(c,id='new',revision=99,strong_ok=False)]); self.assertFalse(rows[1]['complete'])
    def test_missing_evidence(self): self.assertFalse(gate(self.base,self.base[:-1]))
    def test_wrong_order(self): self.assertFalse(gate(self.base,list(reversed(self.base))))
    def test_wrong_acceptance(self): self.assertFalse(gate(self.base,[dict(r,wrong=True) if i==0 else r for i,r in enumerate(self.base)]))
    def test_posting_loss(self):
        i=next(i for i,r in enumerate(self.base) if r['risk']=='posting' and r['complete']); changed=[dict(r,complete=False) if j==i else r for j,r in enumerate(self.base)]; self.assertFalse(gate(self.base,changed))
    def test_no_extra_cost(self): self.assertFalse(gate(self.base,[dict(r,cost=r['cost']+1) for r in self.base]))
    def test_search_feasible(self):
        dev=workload('dev'); c,n,p=search(dev); self.assertTrue(gate(replay(Config(),dev),replay(c,dev))); self.assertGreaterEqual(n,p)
    def test_posting_never_cached_or_routed_cheap(self):
        c=replace(self.cases[0],allowed=True,strong_ok=True,weak_ok=True)
        rows=replay(Config('cheap',True,True,True),[c,replace(c,id='second')]); self.assertEqual([r['cost'] for r in rows],[12,12])
    def test_no_empty_metrics(self):
        with self.assertRaises(ValueError): metrics([])
    def test_digest_bound(self): self.assertNotEqual(digest(asdict(Config())),digest(asdict(Config(cache=True))))

if __name__=='__main__': unittest.main()
