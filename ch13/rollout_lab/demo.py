"""Run real read fixtures, then feed independently validated observations to the local controller."""
import asyncio
import json
import tempfile
from pathlib import Path
from scheduling import Case, measure
from lifecycle import Controller, digest, BASELINE, CANDIDATE, INVENTORY

# Separate from scheduling benchmark; fixture inventory remains fixed.
CASE_IDS={"a":0,"b":1,"c":2,"d":3,"e":4}

async def observe(controller, fault=False):
    s=controller.snapshot()
    labels=list(INVENTORY[s['stage']])
    cases=[Case(CASE_IDS[k],0,(.001,.002),'wrong' if fault else '') for k in labels]
    run=await measure(cases,parallel=True)
    by_id={r['id']:r for r in run['rows']}
    # Only include independently verified results, never accept an assertion of completion.
    obs=[{'id':k,'value':list(by_id[CASE_IDS[k]]['value'])} for k in labels
         if by_id[CASE_IDS[k]]['status']=='verified']
    return {**{k:s[k] for k in ('stage','epoch','candidate','policy')},'observations':obs}

async def demonstration():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'control.db'; c=Controller(p)
        stages=[c.snapshot()['stage']]
        stages.append(c.evaluate(await observe(c)))
        stages.append(c.evaluate(await observe(c)))
        ticket=c.route()
        stages.append(c.evaluate(await observe(c, fault=True)))
        c=Controller(p)
        return {'stages':stages, 'baseline_restored':c.route()[0]==digest(BASELINE),
                'candidate_was_active':ticket[0]==digest(CANDIDATE),
                'old_result_accepted':c.accept(ticket), 'epoch':c.snapshot()['epoch']}

if __name__=='__main__': print(json.dumps(asyncio.run(demonstration()),indent=2,sort_keys=True))
