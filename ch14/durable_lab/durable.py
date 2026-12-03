"""Restricted read-only A2A-shaped teaching lab; not a conformant implementation."""
import contextlib, copy, hashlib, json, sqlite3, sys, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'wire_lab'))
from wire import Store, Handler, Fault, canonical, state, TERMINAL, request

class DurableStore:
    def __init__(self, path, budget=2):
        self.path = str(path)
        with self.tx() as db:
            db.execute('CREATE TABLE IF NOT EXISTS budget (tenant TEXT PRIMARY KEY, remaining INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS task (id INTEGER PRIMARY KEY, tenant TEXT, mid TEXT, fp TEXT, rev INTEGER, status TEXT, UNIQUE(tenant,mid))')
            db.execute('CREATE TABLE IF NOT EXISTS event (tid INTEGER, seq INTEGER, payload TEXT, PRIMARY KEY(tid,seq))')
            db.execute('CREATE TABLE IF NOT EXISTS incident (tenant TEXT, mid TEXT, reason TEXT, UNIQUE(tenant,mid,reason))')
            for tenant in ('tenant-a','tenant-b'):
                db.execute('INSERT OR IGNORE INTO budget VALUES (?,?)',(tenant,budget))
    @contextlib.contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE'); yield db; db.commit()
        except BaseException:
            db.rollback(); raise
        finally: db.close()
    def submit(self,tenant,params,v):
        # Reuse the prior lab's exact input validation, not its transient identity allocation.
        Store().submit(tenant,params,v)
        m=params['message']; d=m['parts'][0]['data']; mid=m['messageId']
        fp=hashlib.sha256(canonical(d)).hexdigest(); fault=None
        with self.tx() as db:
            row=db.execute('SELECT * FROM task WHERE tenant=? AND mid=?',(tenant,mid)).fetchone()
            if row:
                tid=row['id']
                if row['fp']!=fp: fault='conflicting replay'
            elif db.execute('UPDATE budget SET remaining=remaining-1 WHERE tenant=? AND remaining>0',(tenant,)).rowcount!=1:
                tid=None; fault='budget exhausted'
            else:
                tid=db.execute('INSERT INTO task(tenant,mid,fp,rev,status) VALUES (?,?,?,?,?)',(tenant,mid,fp,d['revision'],'working')).lastrowid
                self._event(db,tid,{'kind':'status','state':'working'})
            if fault: db.execute('INSERT OR IGNORE INTO incident VALUES (?,?,?)',(tenant,mid,fault))
        if fault: raise Fault(-32602,fault)
        return f't{tid}'
    def _row(self,db,tenant,tid):
        if not isinstance(tid,str) or not tid.startswith('t') or not tid[1:].isdigit(): raise Fault(-32001,'task not found')
        r=db.execute('SELECT * FROM task WHERE tenant=? AND id=?',(tenant,int(tid[1:]))).fetchone()
        if r is None: raise Fault(-32001,'task not found')
        return r
    def _event(self,db,tid,p):
        seq=db.execute('SELECT COALESCE(MAX(seq),0)+1 FROM event WHERE tid=?',(tid,)).fetchone()[0]
        db.execute('INSERT INTO event VALUES (?,?,?)',(tid,seq,canonical(p).decode()))
    def _events(self,db,tid):
        return [(r['seq'],json.loads(r['payload'])) for r in db.execute('SELECT seq,payload FROM event WHERE tid=? ORDER BY seq',(tid,))]
    def snapshot(self,tenant,tid):
        with self.tx() as db:
            r=self._row(db,tenant,tid); ev=self._events(db,r['id']); parts=[]
            for _,p in ev:
                if p['kind']=='artifact': parts=(parts if p['append'] else [])+[p['data']]
            return dict(id=tid,context=f"c{r['id']}",tenant=tenant,state=r['status'],revision=r['rev'],result=parts,seq=ev[-1][0])
    def events_after(self,tenant,tid,seq):
        with self.tx() as db:
            r=self._row(db,tenant,tid); return [(n,p) for n,p in self._events(db,r['id']) if n>seq]
    def finish(self,tenant,tid,parts):
        # Trusted fixture only, not exposed as an RPC. Commit deltas and terminal state together.
        if not isinstance(parts,list) or len(parts)!=2: raise ValueError('two fixture parts required')
        with self.tx() as db:
            r=self._row(db,tenant,tid)
            if r['status'] in TERMINAL: return False
            for i,p in enumerate(parts): self._event(db,r['id'],dict(kind='artifact',data=p,append=bool(i),last=bool(i)))
            self._event(db,r['id'],{'kind':'status','state':'completed'})
            db.execute("UPDATE task SET status='completed' WHERE id=?",(r['id'],)); return True
    def cancel(self,tenant,tid):
        with self.tx() as db:
            r=self._row(db,tenant,tid)
            if r['status'] in TERMINAL: raise Fault(-32002,'not cancelable')
            self._event(db,r['id'],{'kind':'status','state':'canceled'}); db.execute("UPDATE task SET status='canceled' WHERE id=?",(r['id'],))
        return self.snapshot(tenant,tid)
    def wait(self,tenant,tid):
        end=time.monotonic()+2
        while True:
            t=self.snapshot(tenant,tid)
            if t['state'] in TERMINAL or time.monotonic()>=end: return t
            time.sleep(.01)
    def incidents(self,tenant):
        with self.tx() as db: return [tuple(r) for r in db.execute('SELECT mid,reason FROM incident WHERE tenant=? ORDER BY mid,reason',(tenant,))]

# The lab sequence is an explicit private metadata convention, not an A2A guarantee.
def wrap(v,kind,body):
    if v=='1.0': return {dict(task='task',status='statusUpdate',artifact='artifactUpdate')[kind]:body}
    return {**body,'kind':dict(task='task',status='status-update',artifact='artifact-update')[kind]}
def part(v,data): return {'data':data} if v=='1.0' else {'kind':'data','data':data}
def snapshot_wire(v,t):
    body={'id':t['id'],'contextId':t['context'],'status':{'state':state(v,t['state'])},'metadata':{'labSeq':t['seq']}}
    if t['result']: body['artifacts']=[{'artifactId':'evidence','parts':[part(v,x) for x in t['result']]}]
    return wrap(v,'task',body)
def event_wire(v,t,n,p):
    body={'taskId':t['id'],'contextId':t['context'],'metadata':{'labSeq':n}}
    if p['kind']=='status':
        body['status']={'state':state(v,p['state'])}
        if v=='0.3': body['final']=p['state'] in TERMINAL
    else:
        body.update(artifact={'artifactId':'evidence','parts':[part(v,p['data'])]},append=p['append'],lastChunk=p['last'])
    return wrap(v,p['kind'],body)

class EventHandler(Handler):
    def reply(self,obj,status=200):
        # Align the inherited polling snapshot with the stream's artefact representation.
        if isinstance(obj,dict) and isinstance(obj.get('result'),dict):
            r=obj['result']; t=r.get('task',r)
            if isinstance(t,dict) and 'id' in t and 'contextId' in t and t.get('artifacts'):
                v=self.headers.get('A2A-Version') or '0.3'
                original=t['artifacts'][0]['parts'][0]['data']
                t['artifacts']=[{'artifactId':'evidence','parts':[part(v,x) for x in original]}]
        return super().reply(obj,status)
    def stream(self,rid,v,tenant,t):
        self.send_response(200); self.send_header('Content-Type','text/event-stream');self.end_headers()
        def emit(result):
            self.wfile.write(b'data: '+canonical(dict(jsonrpc='2.0',id=rid,result=result))+b'\n\n');self.wfile.flush()
        emit(snapshot_wire(v,t)); seq=t['seq']; end=time.monotonic()+2
        if t['state'] in TERMINAL: return
        while time.monotonic()<end:
            for n,p in self.server.store.events_after(tenant,t['id'],seq):
                emit(event_wire(v,t,n,p)); seq=n
                if p['kind']=='status' and p['state'] in TERMINAL: return
            time.sleep(.01)

@contextlib.contextmanager
def server(path,budget=2):
    s=ThreadingHTTPServer(('127.0.0.1',0),EventHandler);s.store=DurableStore(path,budget)
    t=threading.Thread(target=s.serve_forever,kwargs={'poll_interval':.02},daemon=True);t.start()
    try: yield s
    finally: s.shutdown();s.server_close();t.join()

# Independent client-side decoder and acceptance predicate. No calls to server helpers.
def project(frames,version,expected_task,expected_context,expected_rid,expected_parts):
    try: return _project(frames,version,expected_task,expected_context,expected_rid,expected_parts)
    except (TypeError,ValueError,KeyError,AttributeError): return 'HOLD'

def _project(frames,version,expected_task,expected_context,expected_rid,expected_parts):
    if version not in ('1.0','0.3'):return 'HOLD' 
    seq=None; chunks=[]; terminal=None; sealed=False; seen={}
    for f in frames:
        if f.get('jsonrpc')!='2.0' or type(f.get('id')) is not type(expected_rid) or f['id']!=expected_rid or 'error' in f: return 'HOLD'
        r=f.get('result',{})
        if not isinstance(r,dict): return 'HOLD'
        if version=='1.0':
            if len(r)!=1:return 'HOLD'
            k,b=next(iter(r.items())); k={'task':'task','statusUpdate':'status','artifactUpdate':'artifact'}.get(k)
        else: b=r;k={'task':'task','status-update':'status','artifact-update':'artifact'}.get(b.get('kind'))
        if not isinstance(b,dict):return 'HOLD'
        if b.get('contextId')!=expected_context or b.get('id' if k=='task' else 'taskId')!=expected_task:return 'HOLD'
        n=b.get('metadata',{}).get('labSeq')
        if type(n) is not int or n<1:return 'HOLD'
        fingerprint=json.dumps(r,sort_keys=True)
        if n in seen:
            if seen[n]!=fingerprint:return 'HOLD'
            continue
        if terminal is not None:return 'HOLD'
        if seq is None:
            if k!='task' or n!=1 or b.get('artifacts'):return 'HOLD' # fresh task only; reconnect uses separate snapshot reconciliation
        elif n!=seq+1 or k=='task':return 'HOLD'
        seen[n]=fingerprint; seq=n
        if k in ('task','status'):
            st=b.get('status',{}).get('state')
            if version=='1.0':
                if not isinstance(st,str) or not st.startswith('TASK_STATE_'):return 'HOLD'
                st=st.removeprefix('TASK_STATE_').lower()
            if k=='task' and st!='working':return 'HOLD'
            if st not in ('working','completed','canceled','failed','rejected'):return 'HOLD'
            if version=='0.3' and k=='status' and b.get('final')!=(st!='working'):return 'HOLD'
            if st!='working':terminal=st
        elif k=='artifact':
            a=b.get('artifact',{}); ps=a.get('parts',[])
            if sealed or a.get('artifactId')!='evidence' or type(b.get('append')) is not bool or type(b.get('lastChunk')) is not bool or b['append']!=bool(chunks) or len(ps)!=1:return 'HOLD'
            if not isinstance(ps[0],dict) or set(ps[0])!=({'data'} if version=='1.0' else {'kind','data'}) or (version=='0.3' and ps[0]['kind']!='data'):return 'HOLD'
            chunks.append(ps[0]['data']); sealed=b['lastChunk']
        else:return 'HOLD'
    return 'VERIFIED' if terminal=='completed' and sealed and chunks==expected_parts else 'HOLD'

def reconcile_poll(frame,version,expected_task,expected_context,expected_rid,expected_parts):
    """Independent narrow terminal snapshot predicate; does not resume partial chunks."""
    try:
        if version not in ('1.0','0.3') or frame['jsonrpc']!='2.0' or type(frame['id']) is not type(expected_rid) or frame['id']!=expected_rid or 'error' in frame:return 'HOLD'
        t=frame['result']
        if t['id']!=expected_task or t['contextId']!=expected_context:return 'HOLD'
        if t['status']['state']!=('TASK_STATE_COMPLETED' if version=='1.0' else 'completed'):return 'HOLD'
        if version=='0.3' and t.get('kind')!='task':return 'HOLD'
        a=t['artifacts']; expected_wire=[{'data':x} if version=='1.0' else {'kind':'data','data':x} for x in expected_parts]
        return 'VERIFIED' if len(a)==1 and a[0]['artifactId']=='evidence' and a[0]['parts']==expected_wire else 'HOLD'
    except (TypeError,ValueError,KeyError,AttributeError):return 'HOLD'

def disposition(verified,incident_reasons):
    # Local decision layer: a remote terminal state is never rewritten by the case owner.
    if incident_reasons is None or incident_reasons:return 'ESCALATE'
    return 'ACCEPT' if verified=='VERIFIED' else 'HOLD'

def params(mid='m1',revision=1,version='1.0'):
    m={'messageId':mid,'role':'ROLE_USER' if version=='1.0' else 'user','parts':[part(version,dict(operation='read-evidence',case='invoice-1',revision=revision))]}
    if version=='0.3': m['kind']='message'
    return {'message':m,'configuration':{'returnImmediately':True} if version=='1.0' else {'blocking':False}}

def read_frame(resp):
    line=resp.readline()
    if not line:return None
    if not line.startswith(b'data: ') or resp.readline()!=b'\n': raise ValueError('fixture framing')
    return json.loads(line[6:])

if __name__=='__main__':
    import os
    s=DurableStore(sys.argv[1]);s.submit('tenant-a',params(),'1.0');os._exit(17)
