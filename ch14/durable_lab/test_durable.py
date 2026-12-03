import copy, subprocess, sys, tempfile, unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from durable import *
EXPECTED=[{'invoice':'invoice-1','revision':1},{'amount_minor':1200}]
class Tests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'state.db'
    def tearDown(self):self.tmp.cleanup()
    def frames(self,v='1.0',parts=EXPECTED,cancel=False):
        with server(self.path) as s:
            c,r=request(s,'SendStreamingMessage' if v=='1.0' else 'message/stream',params(version=v),v)
            try:
                first=read_frame(r); self.assertIsNotNone(first)
                if cancel:s.store.cancel('tenant-a','t1')
                else:s.store.finish('tenant-a','t1',parts)
                out=[first]
                while (f:=read_frame(r)) is not None:out.append(f)
                return out
            finally:c.close()
    def test_10(self): self.assertEqual(project(self.frames(),'1.0','t1','c1',7,EXPECTED),'VERIFIED')
    def test_03(self): self.assertEqual(project(self.frames('0.3'),'0.3','t1','c1',7,EXPECTED),'VERIFIED')
    def test_cancel(self):self.assertEqual(project(self.frames(cancel=True),'1.0','t1','c1',7,EXPECTED),'HOLD')
    def test_wrong_evidence(self):self.assertEqual(project(self.frames(parts=[EXPECTED[0],{'amount_minor':999}]),'1.0','t1','c1',7,EXPECTED),'HOLD')
    def test_projection_negatives(self):
        f=self.frames(); cases=[]
        cases.append(f[:-1]);cases.append([f[0],f[2],f[1],f[3]]);cases.append([f[0],f[2],f[3]])
        for key,value in [('taskId','wrong'),('contextId','wrong'),('append',True),('lastChunk',True)]:
            x=copy.deepcopy(f);x[1]['result']['artifactUpdate'][key]=value;cases.append(x)
        x=copy.deepcopy(f);x[2]['id']=8;cases.append(x)
        x=copy.deepcopy(f);x[2]['result']['artifactUpdate']['metadata']['labSeq']=2;cases.append(x)
        for i,x in enumerate(cases):
            with self.subTest(i=i): self.assertEqual(project(x,'1.0','t1','c1',7,EXPECTED),'HOLD')
        self.assertEqual(project([f[0],f[1],f[1],f[2],f[3]],'1.0','t1','c1',7,EXPECTED),'VERIFIED')
    def test_poll_after_restart(self):
        with server(self.path) as s:
            c,r=request(s,'SendStreamingMessage',params());self.assertIsNotNone(read_frame(r));c.close()
            s.store.finish('tenant-a','t1',EXPECTED)
        with server(self.path) as s:
            for v,m in [('1.0','GetTask'),('0.3','tasks/get')]:
                c,r=request(s,m,{'id':'t1'},v)
                try: f=json.loads(r.read())
                finally:c.close()
                self.assertEqual(reconcile_poll(f,v,'t1','c1',7,EXPECTED),'VERIFIED')
                self.assertEqual(reconcile_poll(f,v,'t1','wrong',7,EXPECTED),'HOLD')
    def test_malformed_projection(self):
        f=self.frames();f[1]['result']['artifactUpdate']['metadata']=None
        self.assertEqual(project(f,'1.0','t1','c1',7,EXPECTED),'HOLD')
    def test_restart_process(self):
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('durable.py')),str(self.path)],timeout=10)
        self.assertEqual(p.returncode,17);s=DurableStore(self.path)
        self.assertEqual(s.submit('tenant-a',params(version='0.3'),'0.3'),'t1');self.assertEqual(s.submit('tenant-a',params('m2'),'1.0'),'t2')
        with self.assertRaises(Fault):s.submit('tenant-a',params('m3'),'1.0')
        self.assertEqual(s.incidents('tenant-a'),[('m3','budget exhausted')])
    def test_late_conflict(self):
        s=DurableStore(self.path);tid=s.submit('tenant-a',params(),'1.0');s.finish('tenant-a',tid,EXPECTED)
        with self.assertRaises(Fault):s.submit('tenant-a',params(revision=2),'1.0')
        self.assertEqual(s.snapshot('tenant-a',tid)['state'],'completed');self.assertEqual(s.incidents('tenant-a'),[('m1','conflicting replay')])
    def test_disposition(self):
        self.assertEqual(disposition('VERIFIED',[]),'ACCEPT')
        self.assertEqual(disposition('VERIFIED',['conflicting replay']),'ESCALATE')
        self.assertEqual(disposition('VERIFIED',None),'ESCALATE')
        self.assertEqual(disposition('HOLD',[]),'HOLD')
    def test_concurrent(self):
        s=DurableStore(self.path)
        with ThreadPoolExecutor(6) as ex: ids=list(ex.map(lambda _:s.submit('tenant-a',params(),'1.0'),range(6)))
        self.assertEqual(set(ids),{'t1'});self.assertEqual(s.submit('tenant-a',params('m2'),'1.0'),'t2')
    def test_cross_tenant(self):
        s=DurableStore(self.path);tid=s.submit('tenant-a',params(),'1.0')
        with self.assertRaises(Fault):s.snapshot('tenant-b',tid)
    def test_cancel_durable(self):
        s=DurableStore(self.path);tid=s.submit('tenant-a',params(),'1.0');s.cancel('tenant-a',tid);s=DurableStore(self.path)
        self.assertFalse(s.finish('tenant-a',tid,EXPECTED));self.assertEqual(s.snapshot('tenant-a',tid)['state'],'canceled')
    def test_transaction_rollback(self):
        s=DurableStore(self.path);tid=s.submit('tenant-a',params(),'1.0')
        with self.assertRaises(ValueError):s.finish('tenant-a',tid,[EXPECTED[0],float('nan')])
        self.assertEqual(s.snapshot('tenant-a',tid)['seq'],1);self.assertTrue(s.finish('tenant-a',tid,EXPECTED))
if __name__=='__main__':unittest.main()
