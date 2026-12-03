import tempfile,json
from pathlib import Path
from coordination import Board,ROLES

def run():
    outcomes={}
    for scenario in ['complete','missing','wrong','expired_retry','conflict','revision','cancel']:
        with tempfile.TemporaryDirectory() as d:
            b=Board(Path(d)/'board.sqlite');b.create('A','D',5)
            truth={('A','D',1):{'invoice':(125000,'i1'),'bank':(123750,'b1'),'rule':(1250,'r1')}}
            for f,(v,e) in truth[('A','D',1)].items():
                if scenario=='missing' and f=='rule':continue
                t=b.claim('A','D',f,ROLES[f],1)
                if f=='bank' and scenario=='expired_retry':
                    t2=b.claim('A','D',f,ROLES[f],6);assert b.submit(t,t.worker,7,v,e)=='DENY';t=t2
                if f=='bank' and scenario=='revision':
                    b.revise('A','D');assert b.submit(t,t.worker,2,v,e)=='DENY';break
                if f=='bank' and scenario=='cancel':
                    b.cancel('A','D');assert b.submit(t,t.worker,2,v,e)=='DENY';break
                assert b.submit(t,t.worker,7 if f=='bank' and scenario=='expired_retry' else 2,v+(1 if f=='bank' and scenario=='wrong' else 0),e)=='ACCEPTED'
                if f=='bank' and scenario=='conflict':
                    assert b.submit(t,t.worker,3,v+1,e)=='CONFLICT';break
            outcomes[scenario]={'outcome':b.close('A','D',truth),'budget_left':b.snapshot('A','D')['budget'],'events':b.events('A','D')}
    return outcomes
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
