import unittest, hashlib,json
from dataclasses import replace
from gateway import Gateway, Identity,Denied
class Tests(unittest.TestCase):
    def setUp(self):
        self.i=Identity('alice','A','host','kestrel-gateway',frozenset({'ticket:read','ticket:close'}),120,1)
        self.g=Gateway({('A','T1'):'open',('B','T2'):'open',('A','T3'):'open'},[('A','alice','host',n) for n in ('read_ticket','close_ticket')])
    def call(self,**kw):
        d=dict(ident=self.i,now=1,version='2026-07-28',name='read_ticket',revision='1',args={'ticket':'T1'});d.update(kw);return self.g.call(**d)
    def approval(self,ticket='T1'):
        return (hashlib.sha256(json.dumps(['A','alice','host','close_ticket','1',{'ticket':ticket}],sort_keys=True,separators=(',',':')).encode()).hexdigest(),1)
    def close(self,**kw):
        d=dict(name='close_ticket',operation='op1',approval=self.approval());d.update(kw);return self.call(**d)
    def denied(self,**kw):
        with self.assertRaises(Denied):self.call(**kw)
    def test_read(self): self.assertEqual(self.call(),'open')
    def test_legacy(self): self.assertEqual(self.call(version='2025-11-25'),'open')
    def test_unknown_version(self):self.denied(version='unknown')
    def test_audience(self):self.denied(ident=replace(self.i,audience='other'))
    def test_expiry(self):self.denied(now=120)
    def test_epoch(self):self.denied(ident=replace(self.i,epoch=0))
    def test_scope(self):self.denied(ident=replace(self.i,scopes=frozenset()))
    def test_client(self):self.denied(ident=replace(self.i,client='other'))
    def test_cross_tenant(self):self.denied(args={'ticket':'T2'})
    def test_injected_tenant(self):self.denied(args={'ticket':'T1','tenant':'B'})
    def test_bad_type(self):self.denied(args={'ticket':True})
    def test_revision(self):self.denied(revision='old')
    def test_catalogue(self):self.assertEqual([t.name for t in self.g.catalogue(replace(self.i,scopes=frozenset({'ticket:read'})),1,'2026-07-28')],['read_ticket'])
    def test_write_no_approval(self):self.denied(name='close_ticket',operation='op1')
    def test_replay(self):self.assertEqual(self.close(),'closed');self.assertEqual(self.close(),'closed');self.assertEqual(len(self.g.results),1);self.assertEqual(self.g.audit[-1][-1],'replay')
    def test_conflict(self):
        self.close()
        with self.assertRaises(Denied):self.close(args={'ticket':'T3'},approval=self.approval('T3'))
        self.assertEqual(self.g.rows['A','T3'],'open')
    def test_wrong_target_approval(self):
        with self.assertRaises(Denied):self.close(args={'ticket':'T3'})
    def test_quota(self):
        for _ in range(4): self.call()
        self.denied();self.assertEqual(self.call(now=61),'open')
    def test_audit_no_payload(self):self.call();self.assertNotIn('T1',str(self.g.audit))
    def test_recheck_after_revocation(self):
        self.close();self.g.epoch=2
        with self.assertRaises(Denied):self.close()
if __name__=='__main__':unittest.main()
