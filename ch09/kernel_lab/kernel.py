"""A one-operation reference harness. Offline; SQLite and scripted model ports."""
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from hashlib import sha256
from pathlib import Path
import json
import sqlite3
from typing import Protocol


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Intent:
    tenant: str
    task: str
    invoice: str
    pence: int
    max_units: int
    epoch: int
    def __post_init__(self):
        if not all(type(v) is str and 0 < len(v) <= 100 for v in (self.tenant, self.task, self.invoice)):
            raise ValueError('invalid identity')
        if type(self.pence) is not int or self.pence <= 0:
            raise ValueError('invalid amount')
        if type(self.max_units) is not int or self.max_units < 0 or type(self.epoch) is not int:
            raise ValueError('invalid budget or epoch')
    @property
    def key(self):
        return digest([self.tenant, self.task, 'adjustment-v1'])
    @property
    def action(self):
        return {'tool':'adjustment', 'invoice':self.invoice, 'pence':self.pence}
    @property
    def approval(self):
        return digest({'intent':asdict(self), 'action':self.action})


class Port(Protocol):
    name: str
    capabilities: frozenset[str]
    reservation: int
    def propose(self, intent: Intent) -> dict: ...


class FlatPort:
    name = 'flat-fixture'
    capabilities = frozenset({'single-typed-action'})
    reservation = 3
    def propose(self, intent):
        return intent.action.copy()


class NestedPort:
    name = 'nested-fixture'
    capabilities = frozenset({'single-typed-action'})
    reservation = 4
    def propose(self, intent):
        # Illustrates normalisation at the adapter, not a real provider API.
        raw = {'type':'call', 'function':{'name':'adjustment', 'arguments':canonical({'invoice':intent.invoice,'pence':intent.pence})}}
        f = raw['function']
        return {'tool':f['name'], **json.loads(f['arguments'])}


class Rejected(Exception):
    pass


class InjectedCrash(Exception):
    pass


def validate(intent, proposal):
    return (type(proposal) is dict and set(proposal) == {'tool','invoice','pence'}
            and type(proposal['tool']) is str and type(proposal['invoice']) is str
            and type(proposal['pence']) is int and proposal == intent.action)


@contextmanager
def transaction(path):
    conn = sqlite3.connect(path, isolation_level=None, timeout=2)
    try:
        conn.execute('PRAGMA synchronous=FULL')
        conn.execute('BEGIN IMMEDIATE')
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


class Ledger:
    """Separate DB is the external effect boundary. Simulated current policy is checked atomically."""
    def __init__(self, path):
        self.path = path
        with transaction(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS policy(tenant TEXT PRIMARY KEY, epoch INTEGER, enabled INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS effects(k TEXT PRIMARY KEY, tenant TEXT, invoice TEXT, pence INTEGER, body TEXT)')
    def policy(self, tenant, epoch, enabled=True):
        with transaction(self.path) as db:
            db.execute('INSERT INTO policy VALUES(?,?,?) ON CONFLICT(tenant) DO UPDATE SET epoch=excluded.epoch,enabled=excluded.enabled',(tenant,epoch,int(enabled)))
    def effect(self, intent, approval):
        if approval != intent.approval:
            raise Rejected('approval mismatch')
        with transaction(self.path) as db:
            current = db.execute('SELECT epoch,enabled FROM policy WHERE tenant=?',(intent.tenant,)).fetchone()
            if current != (intent.epoch,1):
                raise Rejected('policy changed')
            row = db.execute('SELECT body FROM effects WHERE k=?',(intent.key,)).fetchone()
            body = digest(asdict(intent))
            if row and row[0] != body:
                raise Rejected('idempotency conflict')
            if not row:
                db.execute('INSERT INTO effects VALUES(?,?,?,?,?)',(intent.key,intent.tenant,intent.invoice,intent.pence,body))
        return {'accepted':True}  # not proof of effect; verify by independent query
    def read(self, key):
        with transaction(self.path) as db:
            return db.execute('SELECT tenant,invoice,pence,body FROM effects WHERE k=?',(key,)).fetchone()
    def count(self):
        with transaction(self.path) as db:
            return db.execute('SELECT count(*) FROM effects').fetchone()[0]


class Harness:
    def __init__(self, path, ledger):
        self.path, self.ledger = path, ledger
        with transaction(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS runs(k TEXT PRIMARY KEY, body TEXT, state TEXT, reserved INTEGER, adapter TEXT, proposal TEXT, reason TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, k TEXT, state TEXT, reason TEXT)')
    def _event(self, db, key, state, reason):
        db.execute('INSERT INTO events(k,state,reason) VALUES(?,?,?)',(key,state,reason))
    def _change(self, key, before, after, reason, proposal=None):
        with transaction(self.path) as db:
            n = db.execute('UPDATE runs SET state=?,reason=?,proposal=COALESCE(?,proposal) WHERE k=? AND state=?', (after,reason,proposal,key,before)).rowcount
            if n:
                self._event(db,key,after,reason)
            return bool(n)
    def state(self, key):
        with transaction(self.path) as db:
            row = db.execute('SELECT state,reserved,adapter,reason FROM runs WHERE k=?',(key,)).fetchone()
            return row
    def history(self, key):
        with transaction(self.path) as db:
            return db.execute('SELECT state,reason FROM events WHERE k=? ORDER BY seq',(key,)).fetchall()
    def _bound(self, intent):
        with transaction(self.path) as db:
            row=db.execute('SELECT body,state,proposal FROM runs WHERE k=?',(intent.key,)).fetchone()
        if row and row[0] != digest(asdict(intent)):
            raise Rejected('intent changed under same operation identity')
        return row
    def plan(self, intent, port, fault=lambda stage: None):
        # Claim a single paid model attempt in the same transaction as its reservation.
        with transaction(self.path) as db:
            existing=db.execute('SELECT body,state FROM runs WHERE k=?',(intent.key,)).fetchone()
            if existing:
                if existing[0] != digest(asdict(intent)):
                    raise Rejected('intent changed')
                return existing[1]
            cap = port.reservation
            allowed = ('single-typed-action' in port.capabilities and type(cap) is int and 0 <= cap <= intent.max_units)
            state, reason = ('PLANNING','reserved') if allowed else ('HELD','capability_or_budget')
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?)',(intent.key,digest(asdict(intent)),state,cap if allowed else 0,port.name,None,reason))
            self._event(db,intent.key,state,reason)
        if not allowed:
            return state
        fault('after_reserve')
        try:
            proposal = port.propose(intent)
        except Exception:
            self._change(intent.key,'PLANNING','HELD','model_outcome_unknown')
            return 'HELD'
        fault('after_model')
        if not validate(intent, proposal):
            self._change(intent.key,'PLANNING','HELD','invalid_proposal')
            return 'HELD'
        self._change(intent.key,'PLANNING','PROPOSED','validated',canonical(proposal))
        return self.state(intent.key)[0]
    def dispatch(self, intent, approval, fault=lambda stage: None):
        row = self._bound(intent)
        if not row or row[1] != 'PROPOSED':
            return row[1] if row else 'MISSING'
        if approval != intent.approval or not validate(intent,json.loads(row[2])):
            return 'APPROVAL_REQUIRED'
        if not self._change(intent.key,'PROPOSED','DISPATCHING','claimed'):
            return self.state(intent.key)[0]
        fault('before_effect')
        try:
            self.ledger.effect(intent,approval)
        except Rejected:
            self._change(intent.key,'DISPATCHING','HELD','effect_rejected')
            return 'HELD'
        fault('after_effect')
        return self.reconcile(intent)
    def reconcile(self, intent):
        row = self._bound(intent)
        if not row:
            return 'MISSING'
        if row[1] != 'DISPATCHING':
            return row[1]
        proof = self.ledger.read(intent.key)
        exact = (intent.tenant,intent.invoice,intent.pence,digest(asdict(intent)))
        # Never dispatch again from an uncertain state. Absence isn't proof of no future commit.
        if proof == exact:
            self._change(intent.key,'DISPATCHING','VERIFIED','ledger_match')
            return self.state(intent.key)[0]
        return 'UNKNOWN' if proof is None else 'CONFLICT'


def main():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        p=Path(tmp); ledger=Ledger(p/'ledger.db'); ledger.policy('Kestrel',1)
        for port in (FlatPort(),NestedPort()):
            i=Intent('Kestrel',port.name,'INV-42',1250,4,1)
            h=Harness(p/'harness.db',ledger)
            h.plan(i,port)
            try:
                def fault(stage):
                    if stage=='after_effect': raise InjectedCrash(stage)
                h.dispatch(i,i.approval,fault)
            except InjectedCrash:
                pass
            h=Harness(p/'harness.db',Ledger(p/'ledger.db'))
            print(port.name, h.state(i.key)[0], '=>', h.reconcile(i), 'reserved',h.state(i.key)[1])
        print('ledger rows:',ledger.count())


if __name__=='__main__':
    main()
