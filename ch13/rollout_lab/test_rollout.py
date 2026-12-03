import asyncio
import copy
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from scheduling import Case, cohort, expected, measure, summarise
from lifecycle import Controller, Denied, BASELINE, CANDIDATE, digest, fixture_evidence

class SchedulingTests(unittest.IsolatedAsyncioTestCase):
    async def test_equivalence(self):
        cases=cohort(9,8)
        for parallel in (False,True):
            run=await measure(cases,parallel=parallel,capacity=2)
            self.assertEqual([tuple(r['value']) for r in run['rows']],[expected(c) for c in cases])
            self.assertEqual(summarise(run)['verified'],8)
    async def test_peak(self):
        run=await measure(cohort(2,12),parallel=True,capacity=2)
        self.assertEqual(run['peak'],2)
        self.assertEqual(run['calls'],24)
    async def test_wrong(self):
        for p in (False,True):
            r=await measure([Case(1,0,(.001,.001),'wrong')],parallel=p)
            self.assertEqual(r['rows'][0]['status'],'held')
    async def test_raise(self):
        for p in (False,True):
            r=await measure([Case(1,0,(.001,.1),'raise')],parallel=p)
            self.assertEqual(r['rows'][0]['status'],'held')
    async def test_timeout(self):
        r=await measure([Case(1,0,(.1,.1))],parallel=True,deadline=.005)
        self.assertEqual(r['rows'][0]['status'],'timeout')
        self.assertIsNone(r['rows'][0]['value'])
    async def test_invalid(self):
        with self.assertRaises(ValueError):
            await measure([Case(1,0,(0,0))]*2,parallel=True)

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'state.db'; self.c=Controller(self.path)
    def advance(self):
        return self.c.evaluate(fixture_evidence(self.c.snapshot()))
    def test_route_shadow(self):
        self.assertEqual(self.c.route()[0],digest(BASELINE))
        self.assertEqual(self.c.route(shadow=True)[0],digest(CANDIDATE))
        self.assertFalse(self.c.accept(self.c.route(shadow=True)))
    def test_promote(self):
        self.assertEqual(self.advance(),'canary'); self.assertEqual(self.advance(),'promoted')
        self.assertEqual(self.c.route()[0],digest(CANDIDATE)); self.assertTrue(self.c.accept(self.c.route()))
    def test_restart(self):
        self.advance(); c=Controller(self.path); self.assertEqual(c.snapshot(),self.c.snapshot())
    def test_rollback(self):
        self.advance(); self.advance(); t=self.c.route(); e=fixture_evidence(self.c.snapshot()); e['observations'][0]['value']=[0,0]
        self.assertEqual(self.c.evaluate(e),'rolled_back'); self.assertEqual(self.c.route()[0],digest(BASELINE)); self.assertFalse(self.c.accept(t))
    def test_replay(self):
        e=fixture_evidence(self.c.snapshot()); self.c.evaluate(e)
        with self.assertRaises(Denied): self.c.evaluate(e)
    def test_binding(self):
        for field in ('policy','candidate','stage','epoch'):
            e=fixture_evidence(self.c.snapshot()); e[field]='bad'
            with self.assertRaises(Denied): self.c.evaluate(e)
        self.assertEqual(self.c.snapshot()['epoch'],0)
    def test_missing(self):
        e=fixture_evidence(self.c.snapshot()); e['observations'].pop()
        self.assertEqual(self.c.evaluate(e),'rolled_back')
    def test_duplicate(self):
        e=fixture_evidence(self.c.snapshot()); e['observations'][1]=copy.deepcopy(e['observations'][0])
        self.assertEqual(self.c.evaluate(e),'rolled_back')
    def test_bad_schema(self):
        e=fixture_evidence(self.c.snapshot()); e['observations'][0]['value']=[True,5]
        self.assertEqual(self.c.evaluate(e),'rolled_back')
    def test_halt(self):
        t=self.c.route(); self.assertEqual(self.c.halt(0),'halted'); self.assertFalse(self.c.accept(t))
        with self.assertRaises(Denied): self.c.route()
    def test_stale_watchdog(self):
        self.advance()
        with self.assertRaises(Denied): self.c.halt(0)
    def test_transaction_failure(self):
        e=fixture_evidence(self.c.snapshot())
        with self.assertRaises(RuntimeError): self.c.evaluate(e,fault=True)
        self.assertEqual(Controller(self.path).snapshot()['epoch'],0); self.assertEqual(self.c.evaluate(e),'canary')
    def test_concurrent_evidence(self):
        e=fixture_evidence(self.c.snapshot())
        def invoke(_):
            try: return self.c.evaluate(e)
            except Denied: return 'denied'
        with ThreadPoolExecutor(2) as pool: self.assertCountEqual(pool.map(invoke,range(2)),['canary','denied'])
    def test_terminal(self):
        e=fixture_evidence(self.c.snapshot()); e['observations']=[]; self.c.evaluate(e)
        with self.assertRaises(Denied): self.c.evaluate(e)


class LearningTests(unittest.TestCase):
    def test_fit(self):
        from learning import fit,samples
        q,p=fit(samples(1303,2400)); self.assertEqual(p,{'simple':'cheap','complex':'strong'})
    def test_shift(self):
        from learning import experiment
        self.assertEqual(experiment()['cohorts']['shift']['simulator_gate'],'reject')
    def test_no_support(self):
        from learning import evaluate
        with self.assertRaises(ValueError): evaluate([('simple','cheap',1.,1,{'strong':1})],{('simple','strong'):1.,('simple','cheap'):1.},{'simple':'strong'})
    def test_missing_stratum(self):
        from learning import fit
        with self.assertRaises(ValueError): fit([("simple","cheap",.5,1,{})])
    def test_bad_propensity(self):
        from learning import evaluate
        with self.assertRaises(ValueError): evaluate([('simple','cheap',0.,1,{'cheap':1})],{('simple','cheap'):1.},{'simple':'cheap'})
    def test_hand_calculation(self):
        from learning import evaluate
        rows=[('simple','cheap',.5,1,{'cheap':1}),('simple','strong',.5,1,{'cheap':0})]
        out=evaluate(rows,{('simple','cheap'):.5,('simple','strong'):.5},{'simple':'cheap'})
        self.assertEqual((out['ips'],out['dr'],out['simulator_truth'],out['ess']),(1.,1.,.5,1.))

class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_demo(self):
        from demo import demonstration
        self.assertEqual(await demonstration(), {'stages':['shadow','canary','promoted','rolled_back'], 'baseline_restored':True,'candidate_was_active':True,'old_result_accepted':False,'epoch':3})
if __name__=='__main__': unittest.main()
