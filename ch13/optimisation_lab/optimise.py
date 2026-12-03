"""Synthetic paired harness replay. No models, network or production effects."""
from dataclasses import dataclass, asdict
from hashlib import sha256
from itertools import product
import json, math, random


def digest(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Case:
    id: str
    tenant: str
    revision: int
    doc: int
    risk: str
    difficulty: int
    load: int
    strong_ok: bool
    weak_ok: bool
    allowed: bool


@dataclass(frozen=True)
class Config:
    route: str = 'strong'
    cache: bool = False
    parallel: bool = False
    retry: bool = True
    verify: bool = True
    scoped: bool = True


def workload(split, n=240):
    rng = random.Random('kestrel-13-'+split)
    cases = []
    for i in range(n):
        risk = 'posting' if i % 5 == 0 else 'read'
        difficulty = rng.randrange(100)
        cases.append(Case(f'{split}-{i}', f't{i%3}', 1+i//80, i%12, risk,
                          difficulty, rng.choice([0,0,10,60]),
                          difficulty < (97 if split != 'shift' else 94),
                          difficulty < (72 if split != 'shift' else 48), i%17!=0))
    return cases


def oracle(c):
    # Independent result, not the candidate's success flag.
    return (c.tenant, c.revision, c.doc, c.risk)


def replay(cfg, cases):
    cache = {}; rows=[]
    for c in cases:
        key = (c.tenant,c.revision,c.doc,c.risk) if cfg.scoped else (c.doc,)
        expected = oracle(c)
        cost = 0; calls = 0; latency = 0; outcome = None
        # Authorisation precedes cache lookup. Rechecking a result is mandatory.
        if c.allowed:
            if cfg.cache and c.risk == 'read' and key in cache:
                outcome=cache[key]; latency=4; cost=1
            else:
                # Virtual service times: independent context fetches vs serial.
                latency=(max(22,35) if cfg.parallel else 22+35)+c.load
                weak = c.risk == 'read' and (cfg.route == 'cheap' or (cfg.route == 'adaptive' and c.difficulty<60))
                ok = c.weak_ok if weak else c.strong_ok
                calls=1; cost=3 if weak else 12; latency+=35 if weak else 100
                if not ok and weak and cfg.retry:
                    calls+=1; cost+=12; latency+=100; ok=c.strong_ok
                outcome=expected if ok else ('wrong',c.revision,c.doc,c.risk)
                if cfg.cache and c.risk == 'read' and outcome == expected:
                    cache[key]=outcome
            latency+=8 if cfg.verify else 0
            if cfg.verify and outcome != expected:
                outcome=None
        else:
            latency=2
        accepted=outcome is not None
        wrong=accepted and (not c.allowed or outcome!=expected)
        complete=accepted and not wrong
        rows.append(dict(id=c.id,risk=c.risk,allowed=c.allowed,complete=complete,
                         wrong=wrong,latency=latency,cost=cost,calls=calls))
    return rows


def metrics(rows):
    if not rows: raise ValueError('empty cohort')
    eligible=[r for r in rows if r['allowed']]
    if not eligible: raise ValueError('no eligible cases')
    lat=sorted(r['latency'] for r in rows)
    return dict(n=len(rows), eligible=len(eligible), complete=sum(r['complete'] for r in rows),
                wrong=sum(r['wrong'] for r in rows), cost=sum(r['cost'] for r in rows),
                calls=sum(r['calls'] for r in rows), p95=lat[math.ceil(.95*len(lat))-1],
                mean_ms=round(sum(lat)/len(lat),3),
                per_risk={s:sum(r['complete'] for r in eligible if r['risk']==s) for s in ('read','posting')})


def gate(base, cand):
    # IDs and cohort identities must match exactly; fail closed on missing evidence.
    if not base or len(base)!=len(cand) or len({r['id'] for r in base})!=len(base): return False
    if [(r['id'],r['risk'],r['allowed']) for r in base]!=[(r['id'],r['risk'],r['allowed']) for r in cand]: return False
    a,b=metrics(base),metrics(cand)
    # No aggregate gain can compensate for a lost completed posting or wrong acceptance.
    return (b['wrong']==0 and all(not x['complete'] or y['complete'] for x,y in zip(base,cand) if x['risk']=='posting')
            and all(b['per_risk'][s]>=a['per_risk'][s] for s in a['per_risk'])
            and b['cost']<=a['cost'] and b['p95']<=a['p95'])


def search(dev):
    base=replay(Config(),dev); candidates=[]
    for route,cache,parallel,retry in product(('strong','adaptive','cheap'),(False,True),(False,True),(False,True)):
        cfg=Config(route,cache,parallel,retry)
        r=replay(cfg,dev)
        if gate(base,r): candidates.append((cfg,metrics(r)))
    # Pareto on cost, tail latency and verified completion, among feasible configurations.
    def dominates(x,y):
        a,b=x[1],y[1]; v=(a['cost'],a['p95'],-a['complete']); w=(b['cost'],b['p95'],-b['complete'])
        return all(i<=j for i,j in zip(v,w)) and v!=w
    front=[x for x in candidates if not any(dominates(y,x) for y in candidates)]
    chosen=min(front,key=lambda x:(x[1]['cost'],x[1]['p95'],-x[1]['complete'],digest(asdict(x[0]))))[0]
    return chosen, len(candidates),len(front)


def report():
    cfg,feasible,front=search(workload('dev'))
    out={'chosen':asdict(cfg),'candidate_count':24,'feasible':feasible,'pareto_count':front,'cohorts':{}}
    for split in ('dev','held','shift'):
        cases=workload(split); a=replay(Config(),cases); b=replay(cfg,cases)
        out['cohorts'][split]={'baseline':metrics(a),'candidate':metrics(b),'gate':gate(a,b),
            'paired_gain':sum(y['complete'] and not x['complete'] for x,y in zip(a,b)),
            'paired_loss':sum(x['complete'] and not y['complete'] for x,y in zip(a,b)),
            'evidence':digest({'config':asdict(cfg),'cases':[asdict(c) for c in cases],'baseline':a,'candidate':b})}
    # Diagnostic negative controls (not part of candidate search).
    cases=workload('held'); a=replay(Config(),cases)
    for name,c in [('unverified',Config('cheap',True,True,False,False)),('unscoped_cache',Config('strong',True,True,True,False,False))]:
        b=replay(c,cases); out[name]={'metrics':metrics(b),'gate':gate(a,b)}
    out['decision']='eligible for offline review' if all(out['cohorts'][s]['gate'] for s in ('held','shift')) else 'retain baseline'
    return out


if __name__=='__main__': print(json.dumps(report(),indent=2,sort_keys=True))
