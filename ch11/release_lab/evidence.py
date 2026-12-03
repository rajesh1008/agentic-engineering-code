"""Independent evidence gate teaching fixture; symmetric MAC, NOT SLSA or DSSE."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path

EXPECTED = {'consumer-contract':6,'state-model':1,'concurrent-replay':2,'lost-ack':2,'parser-negative':2}
REQUIRED = set(EXPECTED)


def expected_log():
    return {group: {'executed':n,'expected':n,'failures':0,'errors':0,'skipped':0,'expected_failures':0,'unexpected_successes':0}
            for group,n in EXPECTED.items()}
POLICY = 'release-policy-3'
SUITE = 'posting-suite-1'


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',', ':'),allow_nan=False).encode()


def sign(statement, secret):
    return hmac.new(secret, canonical(statement), hashlib.sha256).hexdigest()


def verify(artifact, statement, tag, trust, challenge, now, log):
    """Trust, challenge, artifact bytes and clock come from the independent verifier."""
    try:
        if set(statement) != {'issuer','subject','policy','suite','challenge','issued','results','log_digest'}:
            return False
        issuer = statement['issuer']
        if issuer not in trust or not hmac.compare_digest(sign(statement,trust[issuer]),tag):
            return False
        if statement['subject'] != digest(artifact) or statement['policy'] != POLICY or statement['suite'] != SUITE:
            return False
        if statement['challenge'] != challenge or type(statement['issued']) is not int or not 0 <= now-statement['issued'] <= 300:
            return False
        if statement['log_digest'] != digest(log) or log != canonical(expected_log()):
            return False
        results = statement['results']
        return isinstance(results,dict) and set(results)==REQUIRED and all(v=='pass' for v in results.values())
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        return False


def load_envelope(path):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            if key in result:
                raise ValueError('duplicate key')
            result[key]=value
        return result
    with open(path,'rb') as f:
        raw=f.read(65537)
    if len(raw)>65536:
        raise ValueError('oversize evidence')
    value=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(value,dict) or set(value)!={'statement','tag'}:
        raise ValueError('invalid envelope')
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('artifact','envelope','log','key-file','challenge'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--now',required=True,type=int,help='trusted test clock; use protected clock in deployment')
    a=p.parse_args()
    try:
        envelope=load_envelope(a.envelope)
        accepted=verify(Path(a.artifact).read_bytes(),envelope['statement'],envelope['tag'],
                        {'independent-ci':Path(a.key_file).read_bytes()},a.challenge,a.now,Path(a.log).read_bytes())
    except (OSError,ValueError,TypeError,RecursionError):
        accepted=False
    print('ALLOW' if accepted else 'DENY')
    return 0 if accepted else 1


if __name__=='__main__':
    raise SystemExit(main())
