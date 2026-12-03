"""Bounded, read-only MCP wire fixtures; not a complete MCP implementation."""
import json
import math
import sys

MODERN = '2026-07-28'
LEGACY = '2025-11-25'
PREFIX = 'io.modelcontextprotocol/'
V = PREFIX + 'protocolVersion'
CAP = PREFIX + 'clientCapabilities'
MAX_FRAME = 16_384
TOOL = {'name': 'ledger_fixture_total', 'description': 'Read a synthetic total in pence.',
        'inputSchema': {'type':'object','properties':{},'additionalProperties':False},
        'outputSchema': {'type':'object','properties':{'total_pence':{'type':'integer'}},
                         'required':['total_pence'],'additionalProperties':False}}


def no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate member')
        out[k] = v
    return out


def reject_constant(_):
    raise ValueError('non-finite JSON constant')


def finite_float(s):
    value = float(s)
    if not math.isfinite(value):
        raise ValueError('non-finite JSON number')
    return value


def decode(raw):
    if len(raw) > MAX_FRAME:
        raise ValueError('frame limit')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=no_duplicates,
                          parse_constant=reject_constant, parse_float=finite_float)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError('invalid JSON') from exc


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def req(i, method, params=None, *, modern=True, version=MODERN):
    p = dict(params or {})
    if modern:
        p['_meta'] = {V:version, CAP:{}, PREFIX+'clientInfo':{'name':'fixture-client','version':'1'}}
    return {'jsonrpc':'2.0','id':i,'method':method,'params':p}


def error(i, code, message, data=None):
    e = {'code':code,'message':message}
    if data is not None:
        e['data'] = data
    return {'jsonrpc':'2.0','id':i,'error':e}


def valid_id(i):
    return type(i) in (int, str)


def result(i, payload):
    return {'jsonrpc':'2.0','id':i,'result':payload}


class Fixture:
    """Two deliberately separate eras; single read-only business tool."""
    def __init__(self, modern=True):
        self.modern = modern
        self.phase = 'new'
        self.calls = 0

    def handle(self, m):
        if not isinstance(m, dict):
            return error(None,-32600,'Invalid request')
        i, method, p = m.get('id'), m.get('method'), m.get('params', {})
        notification = 'id' not in m
        if m.get('jsonrpc') != '2.0' or not isinstance(method,str) or not isinstance(p,dict) or (not notification and not valid_id(i)):
            return None if notification else error(None,-32600,'Invalid request')
        if notification:
            if not self.modern and method == 'notifications/initialized' and self.phase == 'initialised':
                self.phase = 'ready'
            return None
        if self.modern:
            meta = p.get('_meta')
            if not isinstance(meta,dict) or not isinstance(meta.get(V),str) or not isinstance(meta.get(CAP),dict):
                return error(i,-32602,'Missing protocol metadata')
            if meta[V] != MODERN:
                return error(i,-32022,'Unsupported protocol version',{'supported':[MODERN],'requested':meta[V]})
            if method == 'server/discover':
                return result(i,{'resultType':'complete','supportedVersions':[MODERN], 'capabilities':{'tools':{}},
                                 '_meta':{PREFIX+'serverInfo':{'name':'wire-fixture','version':'1'}}})
        else:
            if method == 'initialize' and self.phase == 'new':
                if not isinstance(p.get('protocolVersion'),str) or not isinstance(p.get('capabilities'),dict) or not isinstance(p.get('clientInfo'),dict):
                    return error(i,-32602,'Invalid initialise parameters')
                self.phase = 'initialised'
                return result(i,{'protocolVersion':LEGACY,'capabilities':{'tools':{}},'serverInfo':{'name':'wire-fixture','version':'1'}})
            if method != 'ping' and self.phase != 'ready':
                return error(i,-32601,'Not available before initialisation')
        if method == 'ping':
            return result(i,{})
        if method == 'tools/list':
            payload = {'tools':[TOOL]}
        elif method == 'tools/call':
            if p.get('name') != TOOL['name']:
                return error(i,-32602,'Unknown tool')
            args = p.get('arguments',{})
            if not isinstance(args,dict) or args:
                payload = {'isError':True,'content':[{'type':'text','text':'This fixture takes no arguments.'}]}
            else:
                self.calls += 1
                payload = {'isError':False,'structuredContent':{'total_pence':125},'content':[{'type':'text','text':'{"total_pence":125}'}]}
        else:
            return error(i,-32601,'Method not found')
        if self.modern:
            payload['resultType'] = 'complete'
        return result(i,payload)


def stdio(modern):
    f = Fixture(modern)
    while True:
        raw = sys.stdin.buffer.readline(MAX_FRAME + 1)
        if not raw:
            break
        if len(raw) > MAX_FRAME or not raw.endswith(b'\n'):
            print('Oversized or incomplete frame; closing fixture.',file=sys.stderr)
            break
        try:
            answer = f.handle(decode(raw))
        except ValueError:
            answer = error(None,-32700,'Parse error')
        if answer is not None:
            sys.stdout.buffer.write(encode(answer)+b'\n'); sys.stdout.buffer.flush()


def http_decision(headers, raw):
    """Offline binding decision; exact fixture subset, plain ASCII names only."""
    h = {k.lower():v for k,v in headers.items()}
    if h.get('origin') not in (None,'http://localhost'):
        return 403,error(None,-32600,'Origin rejected')
    try:
        m = decode(raw)
        if not isinstance(m,dict) or not isinstance(m.get('params',{}),dict):
            raise ValueError('shape')
    except ValueError:
        return 400,error(None,-32700,'Invalid body')
    i,p = m.get('id'),m.get('params',{})
    meta = p.get('_meta',{})
    if not isinstance(meta,dict) or not isinstance(meta.get(V),str) or not isinstance(meta.get(CAP),dict):
        return 400,error(i,-32602,'Missing protocol metadata')
    required={'mcp-protocol-version':meta[V], 'mcp-method':m.get('method')}
    if m.get('method') == 'tools/call':
        required['mcp-name']=p.get('name')
    if any(not isinstance(v,str) or not v or h.get(k)!=v for k,v in required.items()):
        return 400,error(i,-32020,'Header mismatch')
    answer = Fixture().handle(m)
    if answer is None:
        return 202,None
    code = answer.get('error',{}).get('code')
    return (404 if code == -32601 else 400 if code in (-32022,-32602,-32600) else 200), answer


def validated_total(message, expected_id, modern=True):
    """Pin the response schema and correlation; never coerce a wrong type."""
    if (not isinstance(message,dict) or message.get('jsonrpc') != '2.0'
        or type(message.get('id')) is not type(expected_id) or message.get('id') != expected_id
        or 'error' in message or not isinstance(message.get('result'),dict)):
        raise ValueError('unusable response envelope')
    p=message['result']
    if modern and p.get('resultType') != 'complete':
        raise ValueError('not a complete result')
    if p.get('isError',False) is not False:
        raise ValueError('tool execution error')
    v=p.get('structuredContent')
    if not isinstance(v,dict) or set(v)!={'total_pence'} or type(v['total_pence']) is not int:
        raise ValueError('output schema violation')
    return v['total_pence']


class Tracker:
    """Deterministic caller state for timeout/progress/cancellation transcript tests."""
    def __init__(self):
        self.active={}; self.tokens={}; self.retired=set()

    def start(self,i,token,now,idle=5,hard=20):
        if not valid_id(i) or not valid_id(token) or i in self.active or i in self.retired or token in self.tokens or not (0<idle<=hard):
            raise ValueError('invalid or reused correlation identity')
        self.active[i]={'token':token,'progress':None,'idle':idle,'expires':now+idle,'hard':now+hard}
        self.tokens[token]=i

    def finish(self,i):
        if i not in self.active:
            return False
        self.tokens.pop(self.active.pop(i)['token']); self.retired.add(i); return True

    def progress(self,token,value,now):
        i=self.tokens.get(token)
        if i is None or type(value) not in (int,float) or (type(value) is float and not math.isfinite(value)) or value<0:
            return False
        p=self.active[i]
        if now>=min(p['expires'],p['hard']) or (p['progress'] is not None and value<=p['progress']):
            return False
        p['progress']=value; p['expires']=min(now+p['idle'],p['hard']); return True

    def cancel(self,i):
        if not self.finish(i):
            return None
        return {'jsonrpc':'2.0','method':'notifications/cancelled','params':{'requestId':i}}

    def expire(self,now):
        return [self.cancel(i) for i,p in list(self.active.items()) if now>=min(p['expires'],p['hard'])]

    def accept(self,message):
        if not isinstance(message,dict) or message.get('jsonrpc')!='2.0' or not valid_id(message.get('id')) or (('result' in message)==('error' in message)):
            return False
        return self.finish(message['id'])


if __name__=='__main__':
    stdio('--legacy' not in sys.argv)
