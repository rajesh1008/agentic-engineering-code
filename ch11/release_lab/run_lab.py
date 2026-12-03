"""Trusted local runner: executes named suites, authenticates their canonical result log.
No external deployment, no real signing authority; the generated test key is ephemeral.
"""
import io
import json
import secrets
import unittest
from pathlib import Path
from evidence import canonical, digest, sign, verify, REQUIRED, POLICY, SUITE

GROUPS={
    'consumer-contract':['test_consumer_create_and_lookup','test_exact_replay','test_conflicting_replay','test_cross_tenant','test_unauthenticated','test_stale_and_revocation'],
    'state-model':['test_state_model'],
    'concurrent-replay':['test_parallel_replay','test_parallel_conflict'],
    'lost-ack':['test_rollback_then_retry','test_lost_ack_reconcile'],
    'parser-negative':['test_parser_negative','test_seeded_invalid_bytes'],
}


def run():
    results={};counts={};loader=unittest.TestLoader()
    assert set(GROUPS)==REQUIRED
    for group,names in GROUPS.items():
        suite=loader.loadTestsFromNames(['test_release.PostingTests.'+n for n in names])
        r=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        counts[group]={'executed':r.testsRun,'expected':len(names),'failures':len(r.failures),'errors':len(r.errors),'skipped':len(r.skipped),'expected_failures':len(r.expectedFailures),'unexpected_successes':len(r.unexpectedSuccesses)}
        results[group]='pass' if r.wasSuccessful() and not r.skipped and not r.expectedFailures and r.testsRun==len(names) else 'fail'
    artifact=Path(__file__).with_name('posting.py').read_bytes()
    log=canonical(counts);secret=secrets.token_bytes(32);trust={'independent-ci':secret};now=1000
    statement={'issuer':'independent-ci','subject':digest(artifact),'suite':SUITE,'policy':POLICY,
               'challenge':'release-42','issued':now,'results':results,'log_digest':digest(log)}
    tag=sign(statement,secret)
    accepted=verify(artifact,statement,tag,trust,'release-42',now,log)
    result={'groups':counts,'release_allowed':accepted,
            'changed_candidate_allowed':verify(artifact+b'changed',statement,tag,trust,'release-42',now,log),
            'changed_log_allowed':verify(artifact,statement,tag,trust,'release-42',now,log+b'changed'),
            'old_challenge_allowed':verify(artifact,statement,tag,trust,'release-43',now,log),
            'subject_sha256':statement['subject']}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if accepted and not any(result[k] for k in ('changed_candidate_allowed','changed_log_allowed','old_challenge_allowed')) else 1


if __name__=='__main__': raise SystemExit(run())
