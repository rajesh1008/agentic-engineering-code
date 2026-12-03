"""Executable policy and syntactic dependency checks. Not runtime isolation."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CHAPTER=ROOT.parent


def decide(request, policy_bytes):
    """Strict schema: all attributes are trusted receiver inputs, not model claims."""
    def unique(pairs):
        value={}
        for key,item in pairs:
            if key in value:
                raise ValueError("duplicate policy key")
            value[key]=item
        return value
    p = json.loads(policy_bytes,object_pairs_hook=unique)
    if type(p) is not dict:
        raise ValueError("invalid policy object")
    if set(p) != {'revision','allow_roles','operation','max_minor_units'} or not (
        type(p['revision']) is str and bool(p['revision']) and
        type(p['allow_roles']) is list and all(type(x) is str for x in p['allow_roles']) and
        type(p['operation']) is str and type(p['max_minor_units']) is int and p['max_minor_units']>0):
        raise ValueError('invalid policy')
    if len(p['allow_roles']) != len(set(p['allow_roles'])):
        raise ValueError('duplicate roles')
    result={'policy_revision':p['revision'],'policy_sha256':hashlib.sha256(policy_bytes).hexdigest(),
            'allow':False,'reason':'invalid-input'}
    schema={'role':str,'operation':str,'tenant':str,'approval_tenant':str,
            'operation_id':str,'approved_operation_id':str,'epoch':int,'approval_epoch':int,
            'amount':int,'approved_amount':int,'consent':bool}
    if type(request) is not dict or set(request)!=set(schema) or any(type(request[k]) is not v for k,v in schema.items()):
        return result
    if any(not request[k] for k,v in schema.items() if v is str) or min(request['epoch'],request['approval_epoch'])<0:
        return result
    checks=(('role',request['role'] in p['allow_roles']),
            ('operation',request['operation']==p['operation']),
            ('tenant',request['tenant']==request['approval_tenant']),
            ('operation-id',request['operation_id']==request['approved_operation_id']),
            ('epoch',request['epoch']==request['approval_epoch']),
            ('amount',0<request['amount']<=p['max_minor_units'] and request['amount']==request['approved_amount']),
            ('consent',request['consent']))
    for reason, ok in checks:
        if not ok:
            return {**result,'reason':reason}
    return {**result,'allow':True,'reason':'permitted'}


def request():
    return dict(role='ledger-approver',operation='post',tenant='T1',approval_tenant='T1',
                operation_id='O1',approved_operation_id='O1',epoch=1,approval_epoch=1,
                amount=100,approved_amount=100,consent=True)


def lint(source, allowed):
    """Check syntactically visible imports and selected obvious dynamic calls."""
    findings=[]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in allowed:
                    findings.append((node.lineno,'import:'+alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in allowed:
                findings.append((node.lineno,'from:'+'.'*node.level+(node.module or '')))
        elif isinstance(node, ast.Call):
            if isinstance(node.func,ast.Name) and node.func.id in {'__import__','eval','exec','compile'}:
                findings.append((node.lineno,'dynamic:'+node.func.id))
            elif isinstance(node.func,ast.Attribute) and node.func.attr=='import_module':
                findings.append((node.lineno,'dynamic:import_module'))
    return sorted(findings)


def check_files(root=CHAPTER):
    # Explicit inventory, not a glob that silently passes on missing files.
    rules={'model.py':{'dataclasses','decimal'},'impl/final.py':{'decimal','model'}}
    results={}
    for name,allowed in rules.items():
        source=(root/name).read_text(encoding='utf-8')
        results[name]=lint(source,allowed)
    return results


def report():
    p=(ROOT/'policy.json').read_bytes()
    cases={'valid':{},'wrong-role':{'role':'viewer'},'wrong-operation':{'operation':'read'},
           'cross-tenant':{'approval_tenant':'T2'},'wrong-id':{'approved_operation_id':'O2'},
           'stale-epoch':{'approval_epoch':0},'unapproved-amount':{'amount':101},
           'over-limit':{'amount':10001,'approved_amount':10001},'no-consent':{'consent':False},
           'bool-amount':{'amount':True,'approved_amount':True}}
    return {'policy_cases':{name:decide({**request(),**changes},p) for name,changes in cases.items()},
            'fitness':check_files(),
            'fitness_mutants':{name:lint(source,{'decimal','model'}) for name,source in {
                'database':'import sqlite3','network':'from socket import socket',
                'relative':'from . import bypass','dynamic':'__import__("sqlite3")'}.items()}}
