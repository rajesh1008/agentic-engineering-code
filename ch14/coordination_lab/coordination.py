"""Trusted local teaching fixture: versioned dispute evidence, never a payment writer."""
from dataclasses import dataclass
import sqlite3
import json
from contextlib import contextmanager

ROLES = {'bank': 'bank-reader', 'invoice': 'invoice-reader', 'rule': 'policy-reader'}
@dataclass(frozen=True)
class Ticket:
    tenant: str
    case: str
    revision: int
    fact: str
    worker: str
    epoch: int
    until: int

class Board:
    def __init__(self, path):
        self.path = path
        with self.tx() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS cases(tenant TEXT, id TEXT, rev INTEGER, budget INTEGER, state TEXT, PRIMARY KEY(tenant,id));
            CREATE TABLE IF NOT EXISTS jobs(tenant TEXT, id TEXT, fact TEXT, epoch INTEGER, worker TEXT, until_tick INTEGER, value INTEGER, evidence TEXT, PRIMARY KEY(tenant,id,fact));
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, tenant TEXT, id TEXT, kind TEXT, detail TEXT);''')
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE');yield db
            if db.in_transaction: db.commit()
        except BaseException:
            if db.in_transaction: db.rollback()
            raise
        finally: db.close()
    def event(self,db,t,c,k,d):
        db.execute('INSERT INTO events(tenant,id,kind,detail) VALUES(?,?,?,?)',(t,c,k,d))
    def create(self,t,c,budget):
        if type(budget) is not int or budget<0: raise ValueError('budget')
        with self.tx() as db:
            db.execute('INSERT INTO cases VALUES(?,?,1,?,?)',(t,c,budget,'OPEN'))
            db.executemany('INSERT INTO jobs VALUES(?,?,?,0,NULL,0,NULL,NULL)',[(t,c,f) for f in ROLES])
    def claim(self,t,c,f,worker,now,ttl=5):
        if ROLES.get(f)!=worker or type(now) is not int or type(ttl) is not int or ttl<=0:return None
        with self.tx() as db:
            case=db.execute('SELECT * FROM cases WHERE tenant=? AND id=?',(t,c)).fetchone()
            j=db.execute('SELECT * FROM jobs WHERE tenant=? AND id=? AND fact=?',(t,c,f)).fetchone()
            if not case or not j or case['state']!='OPEN' or case['budget']==0 or j['value'] is not None or j['until_tick']>now:return None
            epoch=j['epoch']+1
            db.execute('UPDATE jobs SET epoch=?,worker=?,until_tick=? WHERE tenant=? AND id=? AND fact=?',(epoch,worker,now+ttl,t,c,f))
            db.execute('UPDATE cases SET budget=budget-1 WHERE tenant=? AND id=?',(t,c))
            self.event(db,t,c,'CLAIM',f+':'+str(epoch))
            return Ticket(t,c,case['rev'],f,worker,epoch,now+ttl)
    def submit(self,ticket,caller,now,value,evidence):
        # No caller-controlled filesystem paths or commands. Fixture identities are not authentication.
        if not isinstance(ticket,Ticket) or caller!=ticket.worker or type(value) is not int or not 0<=value<=10**9 or not isinstance(evidence,str) or not 0<len(evidence)<=100:return 'DENY'
        t,c,f=ticket.tenant,ticket.case,ticket.fact
        with self.tx() as db:
            case=db.execute('SELECT * FROM cases WHERE tenant=? AND id=?',(t,c)).fetchone()
            j=db.execute('SELECT * FROM jobs WHERE tenant=? AND id=? AND fact=?',(t,c,f)).fetchone()
            if not case or not j or case['rev']!=ticket.revision or j['epoch']!=ticket.epoch or j['worker']!=caller or j['until_tick']!=ticket.until:return 'DENY'
            if j['value'] is not None:
                if (j['value'],j['evidence'])==(value,evidence):return 'REPLAY'
                if case['state']=='OPEN':
                    db.execute("UPDATE cases SET state='HELD' WHERE tenant=? AND id=?",(t,c));self.event(db,t,c,'CONFLICT',f)
                return 'CONFLICT'
            if case['state']!='OPEN' or now>=j['until_tick']:return 'DENY'
            db.execute('UPDATE jobs SET value=?,evidence=? WHERE tenant=? AND id=? AND fact=?',(value,evidence,t,c,f));self.event(db,t,c,'FACT',f)
            return 'ACCEPTED'
    def revise(self,t,c):
        with self.tx() as db:
            n=db.execute("UPDATE cases SET rev=rev+1 WHERE tenant=? AND id=? AND state='OPEN'",(t,c)).rowcount
            if not n:return False
            db.execute('UPDATE jobs SET epoch=epoch+1,worker=NULL,until_tick=0,value=NULL,evidence=NULL WHERE tenant=? AND id=?',(t,c));self.event(db,t,c,'REVISION','');return True
    def cancel(self,t,c):
        with self.tx() as db:
            n=db.execute("UPDATE cases SET state='CANCELED' WHERE tenant=? AND id=? AND state='OPEN'",(t,c)).rowcount
            if n:self.event(db,t,c,'CANCEL','')
            return bool(n)
    def close(self,t,c,truth):
        # truth is a verifier-owned, immutable synthetic source snapshot, not supplied by a worker.
        with self.tx() as db:
            case=db.execute('SELECT * FROM cases WHERE tenant=? AND id=?',(t,c)).fetchone()
            if not case:return 'MISSING'
            if case['state']!='OPEN':return case['state']
            rows=db.execute('SELECT fact,value,evidence FROM jobs WHERE tenant=? AND id=?',(t,c)).fetchall()
            observed={r['fact']:(r['value'],r['evidence']) for r in rows}
            if any(v[0] is None for v in observed.values()):return 'WAIT'
            expected=truth.get((t,c,case['rev']))
            state='VERIFIED' if expected is not None and observed==expected and observed['invoice'][0]-observed['bank'][0]==observed['rule'][0] else 'HELD'
            db.execute('UPDATE cases SET state=? WHERE tenant=? AND id=?',(state,t,c));self.event(db,t,c,state,'');return state
    def snapshot(self,t,c):
        with self.tx() as db:
            r=db.execute('SELECT rev,budget,state FROM cases WHERE tenant=? AND id=?',(t,c)).fetchone()
            return dict(r) if r else None
    def events(self,t,c):
        with self.tx() as db:return [tuple(r) for r in db.execute('SELECT kind,detail FROM events WHERE tenant=? AND id=? ORDER BY seq',(t,c))]
