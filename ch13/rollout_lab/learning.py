"""Seeded contextual-bandit evaluation on fictional read-only route outcomes.
Separate fit, evaluation and shift samples. No real provider or online exploration.
"""
import json
import random
from collections import defaultdict

CONTEXTS=('simple','complex')
ACTIONS=('cheap','strong')
COST={'cheap':.15,'strong':.45}


def samples(seed,n,shift=False):
    rng=random.Random(seed)
    probs={'simple':(.96,.99),'complex':(.52,.98)} if not shift else {'simple':(.62,.97),'complex':(.45,.97)}
    for _ in range(n):
        x=rng.choice(CONTEXTS)
        # Shared random number makes potential outcomes paired, not independent.
        u=rng.random()
        outcomes={a:int(u<p) for a,p in zip(ACTIONS,probs[x])}
        # Deliberately confounded logging policy, but known positive propensities.
        pc=.9 if x=='simple' else .2
        a='cheap' if rng.random()<pc else 'strong'
        yield (x,a,pc if a=='cheap' else 1-pc,outcomes[a],outcomes)


def fit(rows):
    counts=defaultdict(lambda:[0,0])
    for x,a,p,y,_ in rows:
        counts[x,a][0]+=y; counts[x,a][1]+=1
    if any(counts[x,a][1]==0 for x in CONTEXTS for a in ACTIONS):
        raise ValueError("missing training stratum")
    # Laplace smoothing; fit only to observed outcome, not simulator truth.
    q={key:(counts[key][0]+1)/(counts[key][1]+2) for key in [(x,a) for x in CONTEXTS for a in ACTIONS]}
    policy={x:max(ACTIONS,key=lambda a:q[x,a]-COST[a]) for x in CONTEXTS}
    return q,policy


def evaluate(rows,q,policy):
    ips=dr=truth=cost=sw=sw2=0
    n=0
    contexts=set(); matches=set()
    for x,a,p,y,potential in rows:
        if not 0<p<=1: raise ValueError('invalid logging propensity')
        target=policy[x]; w=(1/p if target==a else 0)
        contexts.add(x)
        if target==a: matches.add(x)
        ips+=w*y; dr+=q[x,target]+w*(y-q[x,a]); truth+=potential[target]
        cost+=COST[target]; sw+=w; sw2+=w*w; n+=1
    if n==0 or sw2==0 or matches!=contexts: raise ValueError('no evaluation support')
    return {'ips':round(ips/n,6),'dr':round(dr/n,6),'simulator_truth':round(truth/n,6),
            'mean_cost':round(cost/n,6),'ess':round(sw*sw/sw2,2),'n':n}


def experiment():
    q,p=fit(list(samples(1303,2400)))
    result={'policy':p,'q':{f'{x}/{a}':round(v,6) for (x,a),v in q.items()},'cohorts':{}}
    for name,seed,shift in [('fresh',1304,False),('shift',1305,True)]:
        rows=list(samples(seed,2400,shift))
        baseline=evaluate(rows,q,dict.fromkeys(CONTEXTS,'strong'))
        candidate=evaluate(rows,q,p)
        result['cohorts'][name]={'baseline':baseline,'candidate':candidate,
          'simulator_gate':'accept' if candidate['simulator_truth']>=baseline['simulator_truth']-.03 else 'reject'}
    return result

if __name__=='__main__': print(json.dumps(experiment(),indent=2,sort_keys=True))
