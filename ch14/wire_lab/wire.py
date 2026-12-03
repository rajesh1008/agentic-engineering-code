"""Bounded A2A-shaped loopback teaching subset; not an SDK or conformant server."""
import json, hashlib, threading, time, copy, http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import contextmanager

METHODS={'1.0':dict(send='SendMessage',stream='SendStreamingMessage',get='GetTask',cancel='CancelTask',subscribe='SubscribeToTask'), '0.3':dict(send='message/send',stream='message/stream',get='tasks/get',cancel='tasks/cancel',subscribe='tasks/resubscribe')}
TERMINAL={'completed','canceled','failed','rejected'}
TOKENS={'fixture-a':'tenant-a','fixture-b':'tenant-b'}
class Fault(Exception):
    def __init__(self,code,message): self.code,self.message=code,message

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError('duplicate member')
        d[k]=v
    return d

def decode(b):
    return json.loads(b.decode('utf-8'),object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def state(v,s): return 'TASK_STATE_'+s.replace('-','_').upper() if v=='1.0' else s

def task_view(t,v):
    a={'id':t['id'],'contextId':t['context'],'status':{'state':state(v,t['state'])}}
    if v=='0.3': a['kind']='task'
    if t['state']=='completed':
        p={'data':t['result']}
        if v=='0.3': p['kind']='data'
        a['artifacts']=[{'artifactId':'evidence-'+t['id'],'parts':[p]}]
    return a

class Store:
    def __init__(self):
        self.cv=threading.Condition(); self.tasks={}; self.messages={}; self.next_id=0
    def submit(self,tenant,params,v):
        # Only a new read-only single-part request; continuation deliberately unsupported.
        m=params.get('message'); cfg=params.get('configuration',{})
        if not isinstance(m,dict) or not isinstance(cfg,dict): raise Fault(-32602,'message/configuration')
        if set(params)-{'message','configuration'} or set(m)-{'messageId','role','parts','kind'}: raise Fault(-32602,'unsupported fields')
        if m.get('role')!=('ROLE_USER' if v=='1.0' else 'user') or (v=='0.3' and m.get('kind')!='message') or (v=='1.0' and 'kind' in m): raise Fault(-32602,'role or kind')
        mid=m.get('messageId'); parts=m.get('parts')
        if not isinstance(mid,str) or not 0<len(mid)<=64 or not isinstance(parts,list) or len(parts)!=1 or not isinstance(parts[0],dict): raise Fault(-32602,'message identity or parts')
        p=parts[0]
        if set(p)!=({'data'} if v=='1.0' else {'kind','data'}) or (v=='0.3' and p['kind']!='data'): raise Fault(-32602,'unsupported part')
        d=p['data']
        if not isinstance(d,dict) or set(d)!={'operation','case','revision'} or d['operation']!='read-evidence' or d['case']!='invoice-1' or type(d['revision']) is not int or d['revision'] not in (1,2): raise Fault(-32602,'read-only contract')
        if set(cfg)-({'returnImmediately'} if v=='1.0' else {'blocking'}): raise Fault(-32602,'unsupported configuration')
        if any(type(x) is not bool for x in cfg.values()): raise Fault(-32602,'configuration type')
        fp=hashlib.sha256(canonical(d)).hexdigest(); key=(tenant,mid)
        with self.cv:
            if key in self.messages:
                old,tid=self.messages[key]
                if old!=fp: raise Fault(-32602,'message identity conflict')
                return tid
            self.next_id+=1; tid=f't{self.next_id}'
            self.tasks[tid]={'id':tid,'context':f'c{self.next_id}','tenant':tenant,'state':'working','result':None,'revision':d['revision']}
            self.messages[key]=(fp,tid); self.cv.notify_all(); return tid
    def lookup(self,tenant,tid):
        t=self.tasks.get(tid) if isinstance(tid,str) else None
        if t is None or t['tenant']!=tenant: raise Fault(-32001,'task not found')
        return t
    def snapshot(self,tenant,tid):
        with self.cv: return copy.deepcopy(self.lookup(tenant,tid))
    def finish(self,tenant,tid,result):
        # Test-controller only; never accessible through RPC.
        with self.cv:
            t=self.lookup(tenant,tid)
            if t['state'] in TERMINAL: return False
            t.update(state='completed',result=copy.deepcopy(result)); self.cv.notify_all(); return True
    def cancel(self,tenant,tid):
        with self.cv:
            t=self.lookup(tenant,tid)
            if t['state'] in TERMINAL: raise Fault(-32002,'not cancelable')
            t['state']='canceled'; self.cv.notify_all(); return copy.deepcopy(t)
    def wait(self,tenant,tid):
        with self.cv:
            self.cv.wait_for(lambda:self.lookup(tenant,tid)['state'] in TERMINAL,timeout=2)
            return copy.deepcopy(self.lookup(tenant,tid))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,obj,status=200):
        b=canonical(obj); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        rid=None
        try:
            if self.path!='/rpc': return self.reply({'error':'unknown path'},404)
            auth=self.headers.get('Authorization',''); tenant=TOKENS.get(auth[7:]) if auth.startswith('Bearer ') else None
            if tenant is None: return self.reply({'error':'unauthenticated'},401)
            if self.headers.get_content_type()!='application/json': return self.reply({'error':'media type'},415)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192: return self.reply({'error':'size'},413)
            try: req=decode(self.rfile.read(n))
            except (ValueError,UnicodeError): raise Fault(-32700,'parse error')
            if not isinstance(req,dict) or req.get('jsonrpc')!='2.0' or type(req.get('id')) not in (str,int): raise Fault(-32600,'request shape')
            rid=req['id']; v=self.headers.get('A2A-Version') or '0.3'
            if v not in METHODS: raise Fault(-32009,'unsupported version')
            op=next((k for k,x in METHODS[v].items() if x==req.get('method')),None)
            if op is None: raise Fault(-32601,'unknown method for version')
            p=req.get('params',{}); store=self.server.store
            if not isinstance(p,dict): raise Fault(-32602,'params')
            if op in ('send','stream'):
                tid=store.submit(tenant,p,v); t=store.snapshot(tenant,tid)
                if op=='send':
                    immediate=p.get('configuration',{}).get('returnImmediately',False) if v=='1.0' else not p.get('configuration',{}).get('blocking',True)
                    if not immediate:
                        t=store.wait(tenant,tid)
                        if t['state'] not in TERMINAL: raise Fault(-32603,'fixture deadline; reconcile existing message')
                else: return self.stream(rid,v,tenant,t)
            else:
                if set(p)!={'id'}: raise Fault(-32602,'task parameters')
                tid=p['id']; t=store.cancel(tenant,tid) if op=='cancel' else store.snapshot(tenant,tid)
                if op=='subscribe':
                    if t['state'] in TERMINAL: raise Fault(-32004,'terminal task')
                    return self.stream(rid,v,tenant,t)
            result=task_view(t,v)
            if op=='send' and v=='1.0': result={'task':result}
            self.reply({'jsonrpc':'2.0','id':rid,'result':result})
        except Fault as e:
            self.reply({'jsonrpc':'2.0','id':rid,'error':{'code':e.code,'message':e.message}})
        except (BrokenPipeError,ConnectionResetError): pass
        except (ValueError,TypeError): self.reply({'jsonrpc':'2.0','id':rid,'error':{'code':-32602,'message':'invalid parameters'}})
    def stream(self,rid,v,tenant,t):
        # Real incremental SSE writes; snapshot then terminal snapshot. No cursor replay claim.
        self.send_response(200); self.send_header('Content-Type','text/event-stream'); self.send_header('Cache-Control','no-cache'); self.end_headers()
        def emit(s):
            result=task_view(s,v); result={'task':result} if v=='1.0' else result
            self.wfile.write(b'data: '+canonical({'jsonrpc':'2.0','id':rid,'result':result})+b'\n\n'); self.wfile.flush()
        emit(t)
        if t['state'] not in TERMINAL:
            end=self.server.store.wait(tenant,t['id'])
            if end['state'] in TERMINAL: emit(end)

@contextmanager
def server():
    s=ThreadingHTTPServer(('127.0.0.1',0),Handler); s.store=Store(); t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try: yield s
    finally: s.shutdown();s.server_close();t.join()

# Test client deliberately uses its own explicit method map in test_wire.py.
def request(s,method,params,version='1.0',token='fixture-a',rid=7):
    c=http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=4)
    headers={'Content-Type':'application/json','Authorization':'Bearer '+token}
    if version is not None: headers['A2A-Version']=version
    c.request('POST','/rpc',canonical({'jsonrpc':'2.0','id':rid,'method':method,'params':params}),headers)
    return c,c.getresponse()
