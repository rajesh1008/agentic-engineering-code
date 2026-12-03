"""Finite-state teaching model: two competing ledger postings, one unit each.
No network, real money, solver or LLM. Every transition is explicit and finite.
"""
from dataclasses import dataclass, replace
from collections import deque
import json
from pathlib import Path

@dataclass(frozen=True)
class Op:
    phase: str = 'new'
    approval: int = -1
    effects: int = 0
    stale_commit: bool = False

@dataclass(frozen=True)
class State:
    epoch: int = 0
    ops: tuple = (Op(), Op())

ACTIVE = frozenset({'reserved', 'sent', 'unknown', 'verified'})
TERMINAL = frozenset({'verified', 'cancelled'})

def used(s):
    return sum(o.phase in ACTIVE for o in s.ops)

def update(s, i, **changes):
    ops = list(s.ops)
    ops[i] = replace(ops[i], **changes)
    return replace(s, ops=tuple(ops))

def successors(s, mutant='safe', capacity=1):
    if s.epoch == 0:
        yield 'revoke', replace(s, epoch=1)
    for i, o in enumerate(s.ops):
        def step(name, **changes):
            return f'{i}:{name}', update(s, i, **changes)
        if o.phase == 'new':
            yield step('approve', phase='approved', approval=s.epoch)
        if o.phase == 'approved' and o.approval == s.epoch:
            if used(s) < capacity or mutant == 'overbook':
                yield step('reserve', phase='reserved')
        if o.phase in {'new','approved','reserved'}:
            yield step('cancel', phase='cancelled')
        if o.phase == 'reserved' and o.approval == s.epoch:
            yield step('dispatch', phase='sent')
        if o.phase in {'sent','unknown'}:
            # Receiver is assumed to enforce idempotency and recheck the epoch
            # atomically with its effect. Unknown means acknowledgement was lost.
            if (o.approval == s.epoch or mutant == 'stale') and (o.effects == 0 or (mutant == 'duplicate' and o.effects == 1)):
                yield step('commit', effects=o.effects+1, stale_commit=o.stale_commit or o.approval != s.epoch)
            if o.phase == 'sent':
                yield step('lose_ack', phase='unknown')
            if o.effects == 1 or mutant == 'false_success':
                yield step('verify', phase='verified')
            # No automatic cancellation or redispatch after uncertain delivery.

def violations(s, capacity=1):
    # Written as state predicates, not by invoking transition guards.
    result=[]
    if sum(o.phase in ('reserved','sent','unknown','verified') for o in s.ops) > capacity:
        result.append('R-BUDGET')
    if any(o.effects not in (0,1) for o in s.ops):
        result.append('R-ONCE')
    if any(o.stale_commit for o in s.ops):
        result.append('R-AUTH')
    if any(o.phase == 'verified' and o.effects != 1 for o in s.ops):
        result.append('R-VERIFY')
    if any(o.phase == 'cancelled' and o.effects != 0 for o in s.ops):
        result.append('R-CANCEL')
    return result

def explore(mutant='safe', capacity=1):
    start=State(); parents={start:None}; todo=deque([start]); edges=0
    first={}; blocked=0
    def trace(s):
        result=[]
        while parents[s] is not None:
            s, action=parents[s]; result.append(action)
        return list(reversed(result))
    while todo:
        s=todo.popleft()
        for key in violations(s,capacity):
            first.setdefault(key,trace(s))
        outgoing=list(successors(s,mutant,capacity)); edges+=len(outgoing)
        if not outgoing and any(o.phase not in TERMINAL for o in s.ops):
            blocked+=1
        for action,nxt in outgoing:
            if nxt not in parents:
                parents[nxt]=(s,action); todo.append(nxt)
    return {'states':len(parents),'edges':edges,'violations':first,'blocked_nonterminal':blocked}

def replay(actions, mutant='safe', capacity=1):
    state=State()
    for action in actions:
        options=dict(successors(state,mutant,capacity))
        if action not in options: raise ValueError(f'Illegal transition: {action}')
        state=options[action]
    return state

def traceability(path=Path(__file__).with_name('requirements.json')):
    data=json.loads(path.read_text()); ids=[x['id'] for x in data['requirements']]
    if len(ids)!=len(set(ids)): raise ValueError('duplicate requirement')
    expected={'R-BUDGET','R-ONCE','R-AUTH','R-VERIFY','R-CANCEL'}
    if set(ids)!=expected: raise ValueError('missing or unknown requirement')
    if any(not x.get('owner') or not x.get('predicate') or not x.get('tests') for x in data['requirements']):
        raise ValueError('incomplete requirement')
    return data

def report():
    return {'capacity_1':explore(),'capacity_2':explore(capacity=2),
            'mutants':{m:explore(m) for m in ('overbook','duplicate','stale','false_success')}}
if __name__=='__main__':
    traceability(); print(json.dumps(report(),indent=2,sort_keys=True))
