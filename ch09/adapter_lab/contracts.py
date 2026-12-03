"""Narrow offline conformance fixture, not a vendor protocol or a security sandbox."""
from dataclasses import dataclass
from hashlib import sha256
import json
import sys
from pathlib import Path

# In the companion repository the independently tested kernel is a sibling.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'kernel_lab'))
from kernel import Intent, Harness, Ledger, validate

class Hold(ValueError):
    """A closed decision, never an instruction to retry or fall back."""

@dataclass(frozen=True)
class Block:
    key: str
    tenant: str
    epoch: int
    kind: str
    body: str
    priority: int = 0

@dataclass(frozen=True)
class Context:
    blocks: tuple
    units: int
    digest: str
    tools: tuple

@dataclass(frozen=True)
class Plugin:
    name: str
    revision: str
    requires: tuple = ()
    tools: frozenset = frozenset()


def assemble(blocks, tenant, epoch, capacity, output, tools):
    """Trusted metadata is assigned by the host, not inferred from content.
    Byte units are a conservative fixture metric, NOT real provider tokens.
    """
    if any(type(n) is not int or n < 0 for n in (capacity, output)) or output > capacity:
        raise Hold('invalid budget')
    scoped = [b for b in blocks if b.tenant == tenant and b.epoch == epoch]
    if len({b.key for b in scoped}) != len(scoped):
        raise Hold('duplicate evidence identity')
    if any(b.kind not in {'policy','intent','evidence'} for b in scoped):
        raise Hold('unknown block kind')
    pinned = sorted((b for b in scoped if b.kind != 'evidence'), key=lambda b:(b.kind,b.key))
    if [b.kind for b in pinned] != ['intent','policy']:
        raise Hold('missing or ambiguous trusted contract')
    def serial(bs):
        return json.dumps({'blocks':[b.__dict__ for b in bs], 'tools':sorted(tools)},
                          sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    if len(serial(pinned)) > capacity-output:
        raise Hold('mandatory context does not fit')
    selected = pinned.copy()
    for b in sorted((b for b in scoped if b.kind=='evidence'),key=lambda b:(-b.priority,b.key)):
        if len(serial(selected+[b])) <= capacity-output:
            selected.append(b)
    encoded=serial(selected)
    return Context(tuple(selected),len(encoded),sha256(encoded).hexdigest(),tuple(sorted(tools)))


def resolve(plugins, pins, grants):
    """Manifest-only resolver: no execution of untrusted plugin code."""
    by={p.name:p for p in plugins}
    if len(by)!=len(plugins) or set(by)!=set(pins):
        raise Hold('manifest inventory mismatch')
    seen,active,ordered=set(),set(),[]
    def visit(name):
        if name in active: raise Hold('dependency cycle')
        if name in seen: return
        if name not in by: raise Hold('missing dependency')
        p=by[name]
        if p.revision!=pins[name] or not p.tools <= grants:
            raise Hold('revision or capability denied')
        active.add(name)
        for dep in sorted(p.requires): visit(dep)
        active.remove(name);seen.add(name);ordered.append(p)
    for name in sorted(by): visit(name)
    return tuple(ordered)


@dataclass(frozen=True)
class Narrow:
    name: str
    allowed: frozenset


def intercept(grants, rules):
    """Declarative middleware can only narrow the registry; it cannot execute tools."""
    effective=frozenset(grants); trail=[]
    for rule in rules:
        if not isinstance(rule,Narrow): raise Hold('unknown middleware')
        effective=effective & rule.allowed
        trail.append((rule.name,tuple(sorted(effective))))
    return effective,tuple(trail)


class PipelinePort:
    """Composition exercise: real earlier kernel, simulated provider wire events."""
    capabilities=frozenset({'single-typed-action'})
    reservation=4
    def __init__(self,dialect,blocks,plugins,pins,grants,rules,capacity=1500):
        self.name='pipeline-'+dialect;self.wire=WirePort(dialect)
        self.blocks=tuple(blocks);self.plugins=tuple(plugins);self.pins=dict(pins)
        self.grants=frozenset(grants);self.rules=tuple(rules);self.capacity=capacity
        self.context=None;self.trail=()
    def propose(self,intent):
        plugins=resolve(self.plugins,self.pins,self.grants)
        requested=frozenset(t for plugin in plugins for t in plugin.tools)
        effective,self.trail=intercept(self.grants & requested,self.rules)
        self.context=assemble(self.blocks,intent.tenant,intent.epoch,self.capacity,100,effective)
        if intent.action['tool'] not in effective: raise Hold('no admissible tool')
        return self.wire.propose(intent)


def strict_json(text):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d: raise Hold('duplicate JSON key')
            d[k]=v
        return d
    try:
        return json.loads(text,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(Hold('nonfinite')))
    except (ValueError,RecursionError) as e:
        raise Hold('invalid JSON') from e


def normalise(events, dialect, request, ceiling=4096):
    """Two deliberately invented wire shapes. Consume a complete bounded stream."""
    if dialect not in ('flat','nested') or type(ceiling) is not int or not 0<ceiling<=65536:
        raise Hold('unsupported adapter')
    chunks=[]; count=0; terminal=None
    for n,event in enumerate(events):
        if n>=128 or terminal is not None or type(event) is not dict:
            raise Hold('invalid event sequence')
        if dialect=='flat':
            if set(event)!={'request','kind','payload'}: raise Hold('unexpected envelope')
            req,kind,payload=event['request'],event['kind'],event['payload']
        else:
            if set(event)!={'correlation','event'} or type(event['event']) is not dict or set(event['event'])!={'type','data'}:
                raise Hold('unexpected envelope')
            req,kind,payload=event['correlation'],event['event']['type'],event['event']['data']
        if req!=request or type(payload) is not str: raise Hold('correlation or payload')
        if kind=='delta':
            count+=len(payload.encode('utf-8'))
            if count>ceiling: raise Hold('oversized stream')
            chunks.append(payload)
        elif kind in ('complete','refused','truncated') and payload=='': terminal=kind
        else: raise Hold('unexpected event kind')
    if terminal!='complete': raise Hold('no complete proposal')
    out=strict_json(''.join(chunks))
    if type(out) is not dict: raise Hold('not an object')
    return out


def grammar_words():
    """Finite language for a toy action family; includes unauthorised candidates."""
    return tuple(json.dumps({'tool':'adjustment','invoice':i,'pence':p},separators=(',',':'))
                 for i in ('INV-42','INV-99') for p in (1250,9999))


def decode(scores, language, max_chars=128):
    """Character-token greedy mask. EOS is represented by the empty string.
    Production BPE token/byte grammar integration is deliberately not simulated.
    """
    prefix=''
    for step in range(max_chars+1):
        candidates={w[len(prefix):len(prefix)+1] for w in language if w.startswith(prefix)}
        if not candidates: raise Hold('grammar dead end')
        logits=scores(prefix)
        legal=[c for c in candidates if c in logits]
        if not legal: raise Hold('no available legal token')
        c=max(legal,key=lambda c:(logits[c],c))
        if c=='': return prefix
        if step==max_chars: break
        prefix+=c
    raise Hold('generation limit')


def fixture_events(proposal, dialect, request):
    raw=json.dumps(proposal,separators=(',',':'))
    for kind,payload in [('delta',raw[:12]),('delta',raw[12:]),('complete','')]:
        yield ({'request':request,'kind':kind,'payload':payload} if dialect=='flat'
               else {'correlation':request,'event':{'type':kind,'data':payload}})

class WirePort:
    capabilities=frozenset({'single-typed-action'})
    reservation=4
    def __init__(self,dialect,proposal=None):
        self.name='fixture-'+dialect;self.dialect=dialect;self.proposal=proposal
    def propose(self,intent):
        return normalise(fixture_events(intent.action if self.proposal is None else self.proposal,
                                        self.dialect,intent.key),self.dialect,intent.key)


def guarded(intent, proposal, tools, current_epoch, approval):
    # Host-only inputs; a middleware plugin cannot override this terminal check.
    if current_epoch!=intent.epoch or approval!=intent.approval or not validate(intent,proposal):
        raise Hold('policy or immutable intent mismatch')
    if proposal['tool'] not in tools: raise Hold('tool absent from negotiated registry')
    return proposal.copy()


def main():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        p=Path(tmp); ledger=Ledger(p/'ledger.db'); ledger.policy('Kestrel',1)
        h=Harness(p/'journal.db',ledger)
        for dialect in ('flat','nested'):
            i=Intent('Kestrel',dialect,'INV-42',1250,4,1)
            print(dialect,h.plan(i,WirePort(dialect)),h.dispatch(i,i.approval))
        i=Intent('Kestrel','wrong','INV-42',1250,4,1)
        wrong={'tool':'adjustment','invoice':'INV-99','pence':9999}
        print('wrong but well-formed',h.plan(i,WirePort('nested',wrong)))
        print('ledger rows',ledger.count())
        language=grammar_words(); target=language[-1]
        raw=decode(lambda prefix:{'!':100, target[len(prefix):len(prefix)+1]:10},language)
        print('masked output belongs to language',raw in language)
        print('business authorisation',validate(i,strict_json(raw)))

if __name__=='__main__':main()
