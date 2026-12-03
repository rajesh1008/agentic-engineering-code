import concurrent.futures as cf
import http.client
import json
import random
import tempfile
import threading
import subprocess
import sys
import unittest
from pathlib import Path
from posting import Ledger, serve, request
from evidence import REQUIRED, POLICY, SUITE, digest, sign, verify, canonical, expected_log


def req(key='p1',amount=120,epoch=1):
    return dict(key=key,amount=amount,epoch=epoch)


class PostingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger=Ledger(str(Path(self.tmp.name)/'ledger.db'))

    def test_consumer_create_and_lookup(self):
        with serve(self.ledger) as p:
            self.assertEqual(request(p,req=req()),(201,dict(req(),state='committed')))
            self.assertEqual(request(p,key='p1'),(200,dict(req(),state='committed')))
            self.assertEqual(request(p,key='missing'),(404,{'error':'not_found'}))
        self.assertEqual(self.ledger.rows(),[('a','p1',120,1)])

    def test_exact_replay(self):
        with serve(self.ledger) as p:
            self.assertEqual(request(p,req=req())[0],201)
            self.assertEqual(request(p,req=req()),(200,dict(req(),state='committed')))
        self.assertEqual(len(self.ledger.rows()),1)

    def test_conflicting_replay(self):
        with serve(self.ledger) as p:
            request(p,req=req())
            self.assertEqual(request(p,req=req(amount=121)),(409,{'error':'key_conflict'}))
        self.assertEqual(self.ledger.rows(),[('a','p1',120,1)])

    def test_cross_tenant(self):
        with serve(self.ledger) as p:
            request(p,req=req())
            self.assertEqual(request(p,'test-b',key='p1')[0],404)
            self.assertEqual(request(p,'test-b',req=req(amount=3))[0],201)
        self.assertEqual(self.ledger.rows(),[('a','p1',120,1),('b','p1',3,1)])

    def test_unauthenticated(self):
        with serve(self.ledger) as p:
            self.assertEqual(request(p,'bad',req=req())[0],401)
            self.assertEqual(request(p,'bad',key='p1')[0],401)
        self.assertFalse(self.ledger.rows())

    def test_stale_and_revocation(self):
        with serve(self.ledger) as p:
            request(p,req=req())
            self.ledger.policy('a',2,True)
            self.assertEqual(request(p,req=req('p2'))[0],403)
            self.assertEqual(request(p,req=req())[0],200)  # enabled tenant may retrieve original receipt
            self.assertEqual(request(p,req=req('p2',epoch=2))[0],201)
            self.ledger.policy('a',3,False)
            self.assertEqual(request(p,req=req())[0],403)
            self.assertEqual(request(p,key='p1')[0],403)
        self.assertEqual(len(self.ledger.rows()),2)

    def test_rollback_then_retry(self):
        with serve(self.ledger,'rollback') as p:
            self.assertEqual(request(p,req=req())[0],503)
        self.assertFalse(self.ledger.rows())
        with serve(self.ledger) as p:
            self.assertEqual(request(p,req=req())[0],201)

    def test_lost_ack_reconcile(self):
        with serve(self.ledger,'lost_ack') as p:
            with self.assertRaises(http.client.RemoteDisconnected):
                request(p,req=req())
        self.assertEqual(self.ledger.rows(),[('a','p1',120,1)])
        with serve(Ledger(self.ledger.path)) as p:
            self.assertEqual(request(p,key='p1'),(200,dict(req(),state='committed')))
            self.assertEqual(request(p,req=req())[0],200)
        self.assertEqual(len(self.ledger.rows()),1)

    def test_parallel_replay(self):
        with serve(self.ledger) as p, cf.ThreadPoolExecutor(max_workers=6) as ex:
            start=threading.Barrier(6)
            def work(_):
                start.wait(5)
                return request(p,req=req())[0]
            statuses=list(ex.map(work,range(6)))
        self.assertEqual(sorted(statuses),[200]*5+[201])
        self.assertEqual(len(self.ledger.rows()),1)

    def test_parallel_conflict(self):
        with serve(self.ledger) as p, cf.ThreadPoolExecutor(max_workers=2) as ex:
            start=threading.Barrier(2)
            def work(amount):
                start.wait(5)
                return request(p,req=req(amount=amount))[0]
            statuses=list(ex.map(work,[10,20]))
        self.assertEqual(sorted(statuses),[201,409])
        self.assertEqual(len(self.ledger.rows()),1)

    def test_parser_negative(self):
        cases=[b'',b'{',b'\xff',b'[]',b'{"key":"p1","amount":1,"amount":2,"epoch":1}',
               b'{"key":"p1","amount":NaN,"epoch":1}',b'{"key":"p1","amount":true,"epoch":1}',
               b'{"key":"p1","amount":1.0,"epoch":1}',b'{"key":"p1","amount":0,"epoch":1}',
               b'{"key":"p1","amount":1001,"epoch":1}',b'{"key":"p1","amount":1,"epoch":true}',
               b'{"key":"../p1","amount":1,"epoch":1}',b'{"key":"p1","amount":1,"epoch":1,"tenant":"b"}']
        with serve(self.ledger) as p:
            for raw in cases:
                with self.subTest(raw=raw):
                    self.assertEqual(request(p,raw=raw)[0],400)
            self.assertEqual(request(p,raw=b' '*513)[0],413)
            self.assertEqual(request(p,req=req(),media='text/plain')[0],415)
        self.assertFalse(self.ledger.rows())

    def test_seeded_invalid_bytes(self):
        rng=random.Random(20261202)
        with serve(self.ledger) as p:
            for _ in range(96):
                # Invalid UTF-8 prefix guarantees negative oracle independent of parser.
                raw=b'\xff'+rng.randbytes(rng.randrange(0,80))
                self.assertEqual(request(p,raw=raw)[0],400)
        self.assertFalse(self.ledger.rows())

    def test_state_model(self):
        rng=random.Random(314159)
        # Reference projection: pure dictionary and explicit current authorisation.
        model={}; policy={'a':(1,True),'b':(1,True)}
        with serve(self.ledger) as p:
            for _ in range(160):
                t=rng.choice(['a','b']); k=rng.choice(['p1','p2','p3']); action=rng.randrange(5)
                epoch,enabled=policy[t]; old=model.get((t,k))
                if action==0:
                    policy[t]=(epoch+1,not enabled)
                    self.ledger.policy(t,*policy[t]); continue
                if action==1:
                    actual=request(p,'test-'+t,key=k)[0]
                    expected=403 if not enabled else (200 if old else 404)
                else:
                    amount=rng.choice([10,20]); proposed=epoch if action!=2 else max(1,epoch-1)
                    actual=request(p,'test-'+t,req=req(k,amount,proposed))[0]
                    if not enabled: expected=403
                    elif old: expected=200 if old==(amount,proposed) else 409
                    elif proposed!=epoch: expected=403
                    else:
                        expected=201;model[t,k]=(amount,proposed)
                self.assertEqual(actual,expected)
                self.assertEqual(self.ledger.rows(),sorted((t,k,*v) for (t,k),v in model.items()))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.artifact=b'candidate fixture bytes';self.secret=b'test-only-key'
        self.trust={'independent-ci':self.secret};self.now=1000;self.challenge='release-42'
        self.s={'issuer':'independent-ci','subject':digest(self.artifact),'policy':POLICY,'suite':SUITE,
                'challenge':self.challenge,'issued':999,'results':dict.fromkeys(REQUIRED,'pass'),'log_digest':digest(canonical(expected_log()))}

    def check(self,s=None,tag=None,artifact=None):
        s=self.s if s is None else s
        return verify(self.artifact if artifact is None else artifact,s,sign(s,self.secret) if tag is None else tag,self.trust,self.challenge,self.now,canonical(expected_log()))

    def test_valid(self): self.assertTrue(self.check())
    def test_candidate_substitution(self): self.assertFalse(self.check(artifact=b'other'))
    def test_tamper(self):
        tag=sign(self.s,self.secret);self.s['log_digest']=digest(b'tampered');self.assertFalse(self.check(tag=tag))
    def test_missing(self):
        del self.s['results']['lost-ack'];self.assertFalse(self.check())
    def test_skip(self):
        self.s['results']['state-model']='skipped';self.assertFalse(self.check())
    def test_failure(self):
        self.s['results']['state-model']='fail';self.assertFalse(self.check())
    def test_unexpected(self):
        self.s['results']['extra']='pass';self.assertFalse(self.check())
    def test_wrong_policy(self):
        self.s['policy']='older';self.assertFalse(self.check())
    def test_wrong_suite(self):
        self.s['suite']='older';self.assertFalse(self.check())
    def test_wrong_challenge(self):
        self.s['challenge']='previous-release';self.assertFalse(self.check())
    def test_stale(self):
        self.s['issued']=699;self.assertFalse(self.check())
    def test_future(self):
        self.s['issued']=1001;self.assertFalse(self.check())
    def test_unknown_issuer(self):
        self.s['issuer']='candidate';self.assertFalse(self.check())
    def test_wrong_key(self): self.assertFalse(self.check(tag=sign(self.s,b'wrong')))
    def test_invalid_digest(self):
        self.s['log_digest']='not-a-hash';self.assertFalse(self.check())
    def test_malformed(self):
        self.s['results']=None;self.assertFalse(self.check())


    def test_signed_inconsistent_log(self):
        log=expected_log();log['state-model']['skipped']=1;raw=canonical(log)
        self.s['log_digest']=digest(raw)
        self.assertFalse(verify(self.artifact,self.s,sign(self.s,self.secret),self.trust,self.challenge,self.now,raw))

    def test_log_substitution(self):
        self.assertFalse(verify(self.artifact,self.s,sign(self.s,self.secret),self.trust,self.challenge,self.now,b'other log'))

    def test_cli_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'artifact').write_bytes(self.artifact); (p/'key').write_bytes(self.secret); (p/'log').write_bytes(canonical(expected_log()))
            (p/'evidence').write_text(json.dumps({'statement':self.s,'tag':sign(self.s,self.secret)}))
            cmd=[sys.executable,str(Path(__file__).with_name('evidence.py')),'--artifact',str(p/'artifact'),'--key-file',str(p/'key'),
                 '--log',str(p/'log'),'--envelope',str(p/'evidence'),'--challenge',self.challenge,'--now',str(self.now)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            (p/'artifact').write_bytes(b'changed')
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            (p/'evidence').unlink()
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)

    def test_duplicate_envelope(self):
        from evidence import load_envelope
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'evidence';p.write_text('{"statement":{},"statement":{},"tag":"x"}')
            with self.assertRaises(ValueError): load_envelope(p)


if __name__=='__main__': unittest.main()
