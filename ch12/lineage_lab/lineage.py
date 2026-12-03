"""Local teaching reference monitor. No external authentication or real credentials."""
from dataclasses import dataclass
from threading import RLock

@dataclass(frozen=True, order=True)
class Right:
    audience: str
    verb: str
    resource: str

@dataclass(frozen=True)
class Grant:
    key: int
    actor: str
    subject: str
    tenant: str
    task: str
    rights: frozenset[Right]
    expiry: int
    parent: int | None
    depth: int

class Denied(Exception):
    pass

class Authority:
    """Only the trusted host may call administrative methods. Actor is a trusted input."""
    def __init__(self, users, workers, delegates, max_depth=4):
        self.users = dict(users)
        self.workers = dict(workers)
        self.delegates = {k: frozenset(v) for k, v in delegates.items()}
        self.grants = {}
        self.revoked = set()
        self.halted = set()
        self.max_depth = max_depth
        self.lock = RLock()
        self.clock = 0
        self.audit = []
        self.effects = []

    def tick(self, now):
        with self.lock:
            if type(now) is not int or now < self.clock:
                raise ValueError('clock regression')
            self.clock = now

    def set_worker(self, actor, tenant, rights):
        with self.lock:
            self.workers[actor, tenant] = frozenset(rights)

    def set_user(self, subject, tenant, rights):
        with self.lock:
            self.users[subject, tenant] = frozenset(rights)

    def set_delegates(self, actor, children):
        with self.lock:
            self.delegates[actor] = frozenset(children)

    def revoke(self, key):
        with self.lock:
            self.revoked.add(key)

    def halt(self, tenant):
        with self.lock:
            self.halted.add(tenant)

    def _store(self, actor, subject, tenant, task, rights, expiry, parent, depth):
        key = len(self.grants) + 1
        g = Grant(key, actor, subject, tenant, task, rights, expiry, parent, depth)
        self.grants[key] = g
        return g

    def _check(self, key, actor):
        g = self.grants.get(key)
        if g is None or g.actor != actor:
            raise Denied('unknown or wrong actor')
        if g.tenant in self.halted:
            raise Denied('tenant halted')
        chain = []
        node = g
        while True:
            if node.key in self.revoked or node.expiry <= self.clock:
                raise Denied('revoked or expired lineage')
            chain.append(node)
            if node.parent is None:
                break
            parent = self.grants[node.parent]
            if node.actor not in self.delegates.get(parent.actor, ()):
                raise Denied('delegation edge revoked')
            node = parent
        rights = self.users.get((g.subject, g.tenant), frozenset())
        for node in chain:
            rights = rights & node.rights & self.workers.get((node.actor, g.tenant), frozenset())
        return g, rights

    def mint(self, actor, subject, tenant, task, rights, expiry):
        with self.lock:
            rights = frozenset(rights)
            allowed = self.users.get((subject, tenant), frozenset()) & self.workers.get((actor, tenant), frozenset())
            if tenant in self.halted or not rights or not rights <= allowed or expiry <= self.clock:
                raise Denied('root grant inadmissible')
            return self._store(actor, subject, tenant, task, rights, expiry, None, 0)

    def delegate(self, key, caller, child_actor, rights, expiry):
        with self.lock:
            parent, allowed = self._check(key, caller)
            rights = frozenset(rights)
            allowed &= self.workers.get((child_actor, parent.tenant), frozenset())
            if child_actor not in self.delegates.get(caller, ()) or parent.depth >= self.max_depth:
                raise Denied('delegation edge or depth')
            if not rights or not rights <= allowed or not self.clock < expiry <= parent.expiry:
                raise Denied('child grant inadmissible')
            return self._store(child_actor, parent.subject, parent.tenant, parent.task, rights, expiry, key, parent.depth + 1)

    def effect(self, key, actor, tenant, task, right):
        """Lock serialises authorisation and a synthetic append; not a remote commit."""
        with self.lock:
            try:
                g, rights = self._check(key, actor)
                if (tenant, task) != (g.tenant, g.task) or right not in rights:
                    raise Denied('task, tenant or right mismatch')
                self.effects.append((key, right))
                outcome = 'allowed'
            except Denied as exc:
                outcome = str(exc)
            self.audit.append((self.clock, key, outcome))
            return outcome == 'allowed'

READ = Right('ledger', 'read', 'invoice-1')
WRITE = Right('ledger', 'adjust', 'invoice-1')
OTHER = Right('ledger', 'read', 'invoice-2')
WRONG_AUD = Right('mail', 'read', 'invoice-1')

def fixture():
    both = frozenset((READ, WRITE))
    auth = Authority({('operator', 'A'): both},
                     {('orchestrator', 'A'): both, ('worker', 'A'): both,
                      ('verifier', 'A'): frozenset((READ,))},
                     {'orchestrator': {'worker'}, 'worker': {'verifier'}})
    root = auth.mint('orchestrator', 'operator', 'A', 'review', both, 100)
    child = auth.delegate(root.key, 'orchestrator', 'worker', {READ}, 70)
    leaf = auth.delegate(child.key, 'worker', 'verifier', {READ}, 50)
    return auth, root, child, leaf
