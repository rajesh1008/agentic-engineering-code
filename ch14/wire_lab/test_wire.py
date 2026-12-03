import unittest, concurrent.futures, threading, json, http.client
from wire import server,request

TRUTH={'case':'invoice-1','revision':1,'invoice_minor':125000,'bank_minor':123750,'charge_minor':1250}
def params(v='1.0',mid='m1'):
    m={'messageId':mid,'role':'ROLE_USER' if v=='1.0' else 'user','parts':[{'data':{'operation':'read-evidence','case':'invoice-1','revision':1}}]}
    if v=='0.3': m['kind']='message';m['parts'][0]['kind']='data'
    return {'message':m,'configuration':{'returnImmediately':True} if v=='1.0' else {'blocking':False}}
def verify(t):
    # Independent business oracle; completed status alone is insufficient.
    try:
        if t['status']['state'] not in ('TASK_STATE_COMPLETED','completed'): return False
        parts=t['artifacts'][0]['parts']
        return len(t['artifacts'])==1 and len(parts)==1 and parts[0]['data']==TRUTH and all(type(parts[0]['data'][k]) is int for k in ('revision','invoice_minor','bank_minor','charge_minor'))
    except (KeyError,IndexError,TypeError): return False

class TestWire(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.cm=server();cls.s=cls.cm.__enter__()
    @classmethod
    def tearDownClass(cls): cls.cm.__exit__(None,None,None)
    def setUp(self): self.mid=self._testMethodName
    def rpc(self,method,p,version='1.0',token='fixture-a',rid=7):
        c,r=request(self.s,method,p,version,token,rid)
        try:
            j=json.loads(r.read()); self.assertEqual(r.status,200); self.assertEqual(j['id'],rid);return j
        finally:c.close()
    def submit(self,v='1.0',mid=None,token='fixture-a'):
        j=self.rpc('SendMessage' if v=='1.0' else 'message/send',params(v,mid or self.mid),v,token)['result'];return j['task'] if v=='1.0' else j
    def test_01_current(self): self.assertEqual(self.submit()['status']['state'],'TASK_STATE_WORKING')
    def test_02_legacy(self): self.assertEqual(self.submit('0.3')['kind'],'task')
    def test_03_default_legacy(self): self.assertIn('kind',self.rpc('message/send',params('0.3',self.mid),None)['result'])
    def test_04_wrong_version(self): self.assertEqual(self.rpc('SendMessage',params(mid=self.mid),'9.0')['error']['code'],-32009)
    def test_05_mixed_method(self): self.assertEqual(self.rpc('message/send',params(mid=self.mid))['error']['code'],-32601)
    def test_06_mixed_part(self):
        p=params(mid=self.mid);p['message']['parts'][0]['kind']='data';self.assertEqual(self.rpc('SendMessage',p)['error']['code'],-32602)
    def test_07_replay(self): self.assertEqual(self.submit()['id'],self.submit()['id'])
    def test_08_cross_version_replay(self): self.assertEqual(self.submit()['id'],self.submit('0.3')['id'])
    def test_09_tenant_scope(self):
        t=self.submit();self.assertEqual(self.rpc('GetTask',{'id':t['id']},token='fixture-b')['error']['code'],-32001);self.assertNotEqual(t['id'],self.submit(token='fixture-b')['id'])
    def test_10_cancel(self):
        t=self.submit();self.assertEqual(self.rpc('CancelTask',{'id':t['id']})['result']['status']['state'],'TASK_STATE_CANCELED');self.assertFalse(self.s.store.finish('tenant-a',t['id'],TRUTH))
    def test_11_complete(self):
        t=self.submit();self.assertTrue(self.s.store.finish('tenant-a',t['id'],TRUTH));self.assertTrue(verify(self.rpc('GetTask',{'id':t['id']})['result']));self.assertEqual(self.rpc('CancelTask',{'id':t['id']})['error']['code'],-32002)
    def test_12_wrong_artifact(self):
        t=self.submit();self.s.store.finish('tenant-a',t['id'],dict(TRUTH,bank_minor=0));self.assertFalse(verify(self.rpc('GetTask',{'id':t['id']})['result']))
    def test_13_terminal_subscription(self):
        t=self.submit();self.s.store.finish('tenant-a',t['id'],TRUTH);self.assertEqual(self.rpc('SubscribeToTask',{'id':t['id']})['error']['code'],-32004)
    def check_stream(self,v,send=False):
        if send: m='SendStreamingMessage' if v=='1.0' else 'message/stream';p=params(v,self.mid)
        else: t=self.submit(v);m='SubscribeToTask' if v=='1.0' else 'tasks/resubscribe';p={'id':t['id']}
        c,r=request(self.s,m,p,v)
        try:
            self.assertEqual(r.getheader('Content-Type'),'text/event-stream')
            def frame():
                line=r.readline();self.assertTrue(line.startswith(b'data: '));self.assertEqual(r.readline(),b'\n');j=json.loads(line[6:]);self.assertEqual(j['id'],7);return j['result']['task'] if v=='1.0' else j['result']
            a=frame();self.assertFalse(verify(a));self.s.store.finish('tenant-a',a['id'],TRUTH);b=frame();self.assertTrue(verify(b));self.assertEqual(a['id'],b['id']);self.assertEqual(r.read(),b'')
        finally:c.close()
    def test_14_stream_current(self): self.check_stream('1.0',True)
    def test_15_stream_legacy(self): self.check_stream('0.3',True)
    def test_16_subscribe_current(self): self.check_stream('1.0')
    def test_17_subscribe_legacy(self): self.check_stream('0.3')
    def test_18_concurrent_duplicate(self):
        with concurrent.futures.ThreadPoolExecutor(6) as e: ids=list(e.map(lambda _:self.submit()['id'],range(6)))
        self.assertEqual(len(set(ids)),1)
    def test_19_cancel_race(self):
        t=self.submit();b=threading.Barrier(2)
        def finish(): b.wait();return self.s.store.finish('tenant-a',t['id'],TRUTH)
        def cancel(): b.wait();return self.rpc('CancelTask',{'id':t['id']})
        with concurrent.futures.ThreadPoolExecutor(2) as e:
            f=e.submit(finish);g=e.submit(cancel);won=f.result();j=g.result()
        self.assertEqual(won,'error' in j); self.assertEqual(verify(self.rpc('GetTask',{'id':t['id']})['result']),won)
    def test_20_reject_effect(self):
        p=params(mid=self.mid);p['message']['parts'][0]['data']['operation']='post';self.assertEqual(self.rpc('SendMessage',p)['error']['code'],-32602)
    def test_21_bad_token(self):
        c,r=request(self.s,'GetTask',{'id':'x'},token='bad');self.assertEqual(r.status,401);r.read();c.close()
    def test_22_duplicate_json(self):
        c=http.client.HTTPConnection('127.0.0.1',self.s.server_port,timeout=4);c.request('POST','/rpc',b'{"id":1,"id":2}',{'Content-Type':'application/json','Authorization':'Bearer fixture-a'});r=c.getresponse();self.assertEqual(json.loads(r.read())['error']['code'],-32700);c.close()
    def test_23_completed_replay(self):
        t=self.submit();self.s.store.finish('tenant-a',t['id'],TRUTH);self.assertTrue(verify(self.submit()))
    def test_24_disconnect_reconcile(self):
        c,r=request(self.s,'SendStreamingMessage',params(mid=self.mid));a=json.loads(r.readline()[6:])['result']['task'];c.close();r.close();self.s.store.finish('tenant-a',a['id'],TRUTH);self.assertTrue(verify(self.rpc('GetTask',{'id':a['id']})['result']))
    def test_25_cancel_stream(self):
        t=self.submit();c,r=request(self.s,'SubscribeToTask',{'id':t['id']});r.readline();r.readline();self.rpc('CancelTask',{'id':t['id']});j=json.loads(r.readline()[6:]);self.assertEqual(j['result']['task']['status']['state'],'TASK_STATE_CANCELED');r.read();c.close()
    def test_26_bool_revision(self):
        p=params(mid=self.mid);p['message']['parts'][0]['data']['revision']=True;self.assertEqual(self.rpc('SendMessage',p)['error']['code'],-32602)

    def test_27_conflicting_replay(self):
        t=self.submit();p=params(mid=self.mid);p['message']['parts'][0]['data']['revision']=2
        self.assertEqual(self.rpc('SendMessage',p)['error']['code'],-32602)
        self.assertEqual(self.submit()['id'],t['id'])
    def test_28_blocking(self):
        p=params(mid=self.mid);p['configuration']={}
        with concurrent.futures.ThreadPoolExecutor(1) as e:
            f=e.submit(self.rpc,'SendMessage',p)
            with self.s.store.cv:
                self.assertTrue(self.s.store.cv.wait_for(lambda:('tenant-a',self.mid) in self.s.store.messages,timeout=1))
                tid=self.s.store.messages[('tenant-a',self.mid)][1]
            self.assertFalse(f.done());self.s.store.finish('tenant-a',tid,TRUTH)
            self.assertTrue(verify(f.result()['result']['task']))

if __name__=='__main__': unittest.main()
