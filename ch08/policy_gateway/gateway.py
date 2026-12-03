"""Offline policy decision and bounded dispatch example, not a network MCP implementation."""
from dataclasses import dataclass
from collections import Counter
import hashlib, json

@dataclass(frozen=True)
class Identity:
    subject: str
    tenant: str
    client: str
    audience: str
    scopes: frozenset
    expires: int
    epoch: int

@dataclass(frozen=True)
class Tool:
    name: str
    revision: str
    scope: str
    effect: str

class Denied(Exception): pass

class Gateway:
    def __init__(self, tenant_rows, grants, epoch=1, limit=4):
        self.rows = dict(tenant_rows)
        self.grants = frozenset(grants)
        self.epoch = epoch
        self.limit = limit
        self.counts = Counter()
        self.audit = []
        self.results = {}
        self.tools = {'read_ticket':Tool('read_ticket','1','ticket:read','read'),
                      'close_ticket':Tool('close_ticket','1','ticket:close','write')}
    def _check(self, ident, now, version, name):
        if version not in {'2025-11-25','2026-07-28'}: raise Denied('version')
        if ident.audience != 'kestrel-gateway' or now >= ident.expires: raise Denied('credential')
        if ident.epoch != self.epoch: raise Denied('epoch')
        t = self.tools.get(name)
        if not t or t.scope not in ident.scopes or (ident.tenant,ident.subject,ident.client,t.name) not in self.grants: raise Denied('policy')
        return t
    def catalogue(self, ident, now, version):
        visible=[]
        for name in sorted(self.tools):
            try: visible.append(self._check(ident,now,version,name))
            except Denied: pass
        return visible
    def call(self, ident, now, version, name, revision, args, operation=None, approval=None):
        # The identity and approval are supplied by trusted infrastructure, not model JSON.
        outcome='denied'
        try:
            t=self._check(ident,now,version,name)
            if revision != t.revision: raise Denied('catalogue changed')
            if type(args) is not dict or set(args) != {'ticket'} or type(args['ticket']) is not str or not args['ticket'] or len(args['ticket'])>64: raise Denied('schema')
            target=(ident.tenant,args['ticket'])
            if target not in self.rows: raise Denied('not available')
            bucket=(ident.tenant,ident.subject,now//60)
            if self.counts[bucket]>=self.limit: raise Denied('quota')
            self.counts[bucket]+=1
            digest=hashlib.sha256(json.dumps([ident.tenant,ident.subject,ident.client,name,revision,args],sort_keys=True,separators=(',',':')).encode()).hexdigest()
            if t.effect=='write':
                if not isinstance(operation,str) or not operation or len(operation)>64: raise Denied('operation required')
                # Approval object is assumed authenticated and independently issued.
                if approval != (digest,self.epoch): raise Denied('approval')
                key=(ident.tenant,ident.subject,ident.client,operation)
                if key in self.results:
                    old,result=self.results[key]
                    if old!=digest: raise Denied('operation conflict')
                    outcome='replay'; return result
                self.rows[target]='closed'
                self.results[key]=(digest,'closed')
            outcome='ok'; return self.rows[target]
        finally:
            self.audit.append((ident.tenant,ident.subject,ident.client,name,outcome))
