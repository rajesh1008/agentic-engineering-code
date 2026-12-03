"""Synthetic, offline comparison. Not a model-quality or security benchmark."""
from dataclasses import dataclass, replace
from collections import Counter
from math import sqrt
import re

@dataclass(frozen=True)
class Fact:
    id: str
    tenant: str
    scope: str
    subject: str
    predicate: str
    object: str
    text: str
    current: bool = True
    approved: bool = True

@dataclass(frozen=True)
class Closure:
    """Separately approved inventory of all direct dependencies at a revision.
    An absent, outdated or unauthorised inventory cannot certify completeness.
    """
    tenant: str
    scope: str
    seed: str
    revision: int
    dependencies: tuple[str, ...]
    approved: bool = True

@dataclass(frozen=True)
class Case:
    name: str
    query: str
    tenant: str
    scopes: frozenset[str]
    seed: str
    revision: int
    facts: tuple[Fact, ...]
    closure: Closure | None
    gold: tuple[str, ...] | None  # independently specified fixture oracle
    owners: tuple[tuple[str, str], ...] | None


def eligible(c):
    return tuple(f for f in c.facts if f.tenant == c.tenant and
                 f.scope in c.scopes and f.current and f.approved)


def certify(c, retrieved):
    """Return only authorised, complete claims; no partial result on failure.
    The closure is independent of the ranked evidence and is assumed validated
    by a trusted caller. Check the full eligible snapshot for contradictions.
    In a real system the snapshot and closure must share an authenticated epoch.
    """
    m = c.closure
    if (m is None or not m.approved or m.tenant != c.tenant or
        m.scope not in c.scopes or m.seed != c.seed or m.revision != c.revision or
        not m.dependencies or len(set(m.dependencies)) != len(m.dependencies)):
        return None
    pool = eligible(c)
    if len({f.id for f in pool}) != len(pool):
        return None
    picked = set(retrieved)
    deps = tuple(f for f in pool if f.subject == c.seed and f.predicate == 'depends_on')
    if {f.object for f in deps} != set(m.dependencies):
        return None
    answer = []
    for d in sorted(m.dependencies):
        if not any(f.object == d and f.id in picked for f in deps):
            return None
        owners = tuple(f for f in pool if f.subject == d and f.predicate == 'owned_by')
        names = {f.object for f in owners}
        if len(names) != 1 or not any(f.id in picked for f in owners):
            return None
        answer.append((d, next(iter(names))))
    return tuple(answer)

ALIASES = {'maintainer':'owner','maintainers':'owner','custodian':'owner',
           'ownership':'owner','owned':'owner','owns':'owner',
           'requires':'dependency','needs':'dependency','dependencies':'dependency',
           'depends':'dependency','upstream':'dependency','responsible':'owner'}

def terms(text, proxy=False):
    ts = re.findall(r'[a-z0-9]+', text.lower())
    return Counter(ALIASES.get(t,t) if proxy else t for t in ts)


def cosine(a,b):
    den = sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
    return sum(v*b.get(k,0) for k,v in a.items())/den if den else 0.0


def text_rank(c,proxy=False):
    q=terms(c.query,proxy)
    return [f.id for f in sorted(eligible(c),key=lambda f:(-cosine(q,terms(f.text,proxy)),f.id))]


def fused(c):
    ranks=[text_rank(c),text_rank(c,True)]
    scores=Counter()
    for rank in ranks:
        for i,k in enumerate(rank,1): scores[k]+=1/(60+i)
    return sorted(scores,key=lambda k:(-scores[k],k))


def graph_rank(c):
    pool=eligible(c)
    deps=sorted((f for f in pool if f.subject==c.seed and f.predicate=='depends_on'),key=lambda f:f.id)
    ids=[f.id for f in deps]
    targets={f.object for f in deps}
    ids += sorted(f.id for f in pool if f.subject in targets and f.predicate=='owned_by')
    return ids

METHODS={'lexical':text_rank,'synonym_proxy':lambda c:text_rank(c,True),
         'fused_rrf':fused,'graph':graph_rank}


def fixtures():
    result=[]
    for i in range(8):
        seed=f'importer{i}'; a=f'ledger{i}'; b=f'queue{i}'
        q = f'{seed} ' + ('dependency owner' if i%2==0 else 'upstream maintainer')
        deps = (a,b) if i%3==0 else (a,)
        fs=[Fact('d1','K','payments',seed,'depends_on',a,f'{seed} requires {a}'),
            Fact('o1','K','payments',a,'owned_by','core',f'{a} custodian core')]
        gold=['d1','o1']; owners=[(a,'core')]
        if b in deps:
            fs += [Fact('d2','K','payments',seed,'depends_on',b,f'{seed} needs {b}'),
                   Fact('o2','K','payments',b,'owned_by','ops',f'{b} owner ops')]
            gold += ['d2','o2']; owners += [(b,'ops')]
        # Same-tenant irrelevant text competes for ranking; hidden/cross-tenant
        # records never enter candidate generation. Stale facts also excluded.
        fs += [Fact(f'n{j}','K','payments',f'unrelated{j}','note','none',
                    f'{seed} dependency owner upstream maintainer note {j}') for j in range(i%4)]
        fs += [Fact('secret','K','private',a,'owned_by','secret',q),
               Fact('other','Other','payments',a,'owned_by','other',q),
               Fact('old','K','payments',a,'owned_by','retired',q,current=False)]
        m=Closure('K','payments',seed,7,deps)
        result.append(Case(f'answer-{i}',q,'K',frozenset({'payments'}),seed,7,tuple(fs),m,tuple(gold),tuple(sorted(owners))))
    base=result[0]
    def bad(name,**kw): return replace(base,name=name,gold=None,owners=None,**kw)
    result += [bad('missing-owner',facts=tuple(f for f in base.facts if f.id!='o2')),
               bad('missing-dependency',facts=tuple(f for f in base.facts if f.id!='d2')),
               bad('no-inventory',closure=None),
               bad('stale-inventory',closure=replace(base.closure,revision=6)),
               bad('unapproved-inventory',closure=replace(base.closure,approved=False)),
               bad('hidden-required-owner',facts=tuple(replace(f,scope='private') if f.id=='o2' else f for f in base.facts)),
               bad('conflicting-owner',facts=base.facts+(replace(base.facts[1],id='conflict',object='other-team'),)),
               bad('extra-dependency',facts=base.facts+(replace(base.facts[0],id='unexpected',object='new-service'),))]
    return result


def evaluate(method,k=4):
    if k<1: raise ValueError('positive budget required')
    rows=[]
    for c in fixtures():
        ids=METHODS[method](c)[:k]
        visible={f.id:f for f in eligible(c)}
        answer=certify(c,ids)
        gold=set(c.gold or ())
        rows.append(dict(name=c.name,answerable=c.gold is not None,answer=answer,
            correct=answer==c.owners,covered=bool(gold) and gold<=set(ids),
            recall=len(gold & set(ids))/len(gold) if gold else None,
            disclosure=sum(x not in visible for x in ids),
            evidence_words=sum(len(visible[x].text.split()) for x in ids if x in visible)))
    return rows


def report(k=4):
    print('Synthetic fixture; 8 answerable + 8 must-abstain; edge budget',k)
    print('method            recall complete correct-answer false-answer valid-abstain leaks mean-words')
    for m in METHODS:
        r=evaluate(m,k); pos=[x for x in r if x['answerable']]; neg=[x for x in r if not x['answerable']]
        print(f'{m:17} {sum(x["recall"] for x in pos)/len(pos):.3f} {sum(x["covered"] for x in pos):8} {sum(x["correct"] for x in pos):14} {sum(x["answer"] is not None and not x["correct"] for x in r):12} {sum(x["correct"] for x in neg):13} {sum(x["disclosure"] for x in r):5} {sum(x["evidence_words"] for x in r)/len(r):10.2f}')

if __name__=='__main__': report(4); report(2)
