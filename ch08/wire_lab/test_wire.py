import subprocess
import sys
import unittest
from pathlib import Path
from wire import *


def call(i=3,modern=True):
    return req(i,'tools/call',{'name':'ledger_fixture_total','arguments':{}},modern=modern)


def exchange(messages,legacy=False):
    program=Path(__file__).with_name('wire.py')
    args=[sys.executable,str(program)]+(['--legacy'] if legacy else [])
    raw=b''.join(encode(m)+b'\n' for m in messages)
    p=subprocess.run(args,input=raw,capture_output=True,timeout=5,check=True)
    return [decode(line) for line in p.stdout.splitlines()]


class WireTests(unittest.TestCase):
    def test_modern_discovery(self):
        out=exchange([req(1,'server/discover')])[0]['result']
        self.assertEqual(out['supportedVersions'],[MODERN]); self.assertEqual(out['resultType'],'complete')
    def test_modern_independent_call(self):
        self.assertEqual(validated_total(exchange([call()])[0],3),125)
    def test_modern_version_error(self):
        r=exchange([req(1,'server/discover',version='1900-01-01')])[0]
        self.assertEqual(r['error']['code'],-32022); self.assertEqual(r['error']['data']['supported'],[MODERN])
    def test_missing_metadata(self):
        self.assertEqual(exchange([req(1,'tools/list',modern=False)])[0]['error']['code'],-32602)
    def test_missing_capabilities(self):
        m=call(); del m['params']['_meta'][CAP]
        self.assertEqual(exchange([m])[0]['error']['code'],-32602)
    def test_legacy_gate(self):
        self.assertIn('error',exchange([call(modern=False)],True)[0])
    def test_legacy_handshake(self):
        init=req(1,'initialize',{'protocolVersion':LEGACY,'capabilities':{},'clientInfo':{'name':'test','version':'1'}},modern=False)
        notification={'jsonrpc':'2.0','method':'notifications/initialized'}
        out=exchange([req(0,'server/discover'),init,notification,call(modern=False)],True)
        self.assertEqual(len(out),3); self.assertEqual(out[1]['result']['protocolVersion'],LEGACY)
        self.assertEqual(validated_total(out[2],3,False),125)
    def test_legacy_not_ready(self):
        init=req(1,'initialize',{'protocolVersion':LEGACY,'capabilities':{},'clientInfo':{}},modern=False)
        self.assertIn('error',exchange([init,call(modern=False)],True)[1])
    def test_notification_has_no_reply(self):
        self.assertEqual(exchange([{'jsonrpc':'2.0','method':'notifications/cancelled','params':{'requestId':1}}]),[])
    def test_invalid_tool(self):
        m=call();m['params']['name']='unknown'; self.assertEqual(Fixture().handle(m)['error']['code'],-32602)
    def test_execution_error(self):
        m=call();m['params']['arguments']={'wrong':1};f=Fixture();self.assertTrue(f.handle(m)['result']['isError']);self.assertEqual(f.calls,0)
    def test_duplicate_member(self):
        with self.assertRaises(ValueError):decode(b'{"id":1,"id":2}')
    def test_nonfinite(self):
        for raw in [b'{"a":NaN}', b'{"a":1e400}']:
            with self.assertRaises(ValueError):decode(raw)
    def test_size_limit(self):
        with self.assertRaises(ValueError):decode(b' '* (MAX_FRAME+1))
    def test_unknown_method(self):
        self.assertEqual(Fixture().handle(req(2,'unknown'))['error']['code'],-32601)
    def test_output_type(self):
        for wrong in [True,'125',125.0,None]:
            m=Fixture().handle(call());m['result']['structuredContent']['total_pence']=wrong
            with self.assertRaises(ValueError):validated_total(m,3)
    def test_response_id(self):
        with self.assertRaises(ValueError):validated_total(Fixture().handle(call()),4)
    def test_output_error(self):
        m=Fixture().handle(call());m['result']['isError']=True
        with self.assertRaises(ValueError):validated_total(m,3)
    def test_incomplete_result(self):
        m=Fixture().handle(call());m['result']['resultType']='input_required'
        with self.assertRaises(ValueError):validated_total(m,3)
    def test_invalid_jsonrpc_id(self):
        m=call();m['id']=True;self.assertEqual(Fixture().handle(m)['error']['code'],-32600)


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.h={'MCP-Protocol-Version':MODERN,'Mcp-Method':'tools/call','Mcp-Name':TOOL['name']}
    def test_valid_headers(self):
        status,r=http_decision(self.h,encode(call()));self.assertEqual(status,200);self.assertEqual(validated_total(r,3),125)
    def test_header_body_name_mismatch(self):
        self.h['Mcp-Name']='different';status,r=http_decision(self.h,encode(call()));self.assertEqual((status,r['error']['code']),(400,-32020))
    def test_missing_header(self):
        del self.h['Mcp-Method'];self.assertEqual(http_decision(self.h,encode(call()))[0],400)
    def test_unsupported_version(self):
        m=call();m['params']['_meta'][V]='1900-01-01';self.h['MCP-Protocol-Version']='1900-01-01';status,r=http_decision(self.h,encode(m));self.assertEqual((status,r['error']['code']),(400,-32022))
    def test_origin_rejected(self):
        self.h['Origin']='https://untrusted.example';self.assertEqual(http_decision(self.h,encode(call()))[0],403)
    def test_header_names_case_insensitive(self):
        self.assertEqual(http_decision({k.swapcase():v for k,v in self.h.items()},encode(call()))[0],200)
    def test_unknown_method(self):
        self.h['Mcp-Method']='unknown';self.assertEqual(http_decision(self.h,encode(req(9,'unknown')))[0],404)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.t=Tracker();self.t.start(1,'p',0)
    def test_progress_renews_idle(self):
        self.assertTrue(self.t.progress('p',1,4));self.assertEqual(self.t.expire(8),[]);self.assertEqual(len(self.t.expire(9)),1)
    def test_hard_deadline(self):
        for n in range(1,5): self.assertTrue(self.t.progress('p',n,n*4))
        self.assertEqual(len(self.t.expire(20)),1)
    def test_unknown_token(self): self.assertFalse(self.t.progress('other',1,1))
    def test_duplicate_progress(self):
        self.assertTrue(self.t.progress('p',1,1));self.assertFalse(self.t.progress('p',1,2))
    def test_cancel_then_late_response(self):
        self.assertEqual(self.t.cancel(1)['params']['requestId'],1);self.assertFalse(self.t.accept(result(1,{})));self.assertIsNone(self.t.cancel(1))
    def test_no_active_token_reuse(self):
        with self.assertRaises(ValueError):self.t.start(2,'p',1)
    def test_response_then_cancel(self):
        self.assertTrue(self.t.accept(result(1,{})));self.assertIsNone(self.t.cancel(1));self.assertFalse(self.t.progress('p',1,2))
    def test_no_retired_id_reuse(self):
        self.t.cancel(1)
        with self.assertRaises(ValueError):self.t.start(1,'q',1)
    def test_late_progress_does_not_revive(self):
        self.assertFalse(self.t.progress('p',2,6));self.assertEqual(len(self.t.expire(6)),1)
    def test_bad_response(self):
        self.assertFalse(self.t.accept({'jsonrpc':'2.0','id':1,'result':{},'error':{}}));self.assertIn(1,self.t.active)

if __name__=='__main__':unittest.main()
