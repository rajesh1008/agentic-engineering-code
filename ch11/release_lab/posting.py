"""Loopback-only synthetic posting contract. No real credentials or money."""
import contextlib
import json
import re
import socket
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.client import HTTPConnection

TOKENS = {'test-a': 'a', 'test-b': 'b'}  # test identities, never production auth
MAX_BODY = 512


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate field')
        obj[key] = value
    return obj


def reject_constant(_):
    raise ValueError('nonfinite number')


def parse(raw):
    if len(raw) > MAX_BODY:
        raise ValueError('oversize')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique,
                       parse_constant=reject_constant)
    if (not isinstance(value, dict) or set(value) != {'key', 'amount', 'epoch'}
            or not isinstance(value['key'], str)
            or not re.fullmatch(r'[a-z0-9-]{1,32}', value['key'])
            or type(value['amount']) is not int or not 1 <= value['amount'] <= 1000
            or type(value['epoch']) is not int or not 1 <= value['epoch'] <= 100000):
        raise ValueError('contract')
    return value


class Ledger:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS policy(tenant TEXT PRIMARY KEY, epoch INTEGER, enabled INTEGER);
                CREATE TABLE IF NOT EXISTS effects(tenant TEXT, key TEXT, amount INTEGER, epoch INTEGER,
                    PRIMARY KEY(tenant,key));
                INSERT OR IGNORE INTO policy VALUES('a',1,1),('b',1,1);''')

    @contextlib.contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def policy(self, tenant, epoch, enabled):
        with self.connect() as db:
            db.execute('UPDATE policy SET epoch=?,enabled=? WHERE tenant=?', (epoch, int(enabled), tenant))

    def rows(self):
        with self.connect() as db:
            return db.execute('SELECT tenant,key,amount,epoch FROM effects ORDER BY tenant,key').fetchall()

    def apply(self, tenant, req, fault=None):
        key, amount, epoch = req['key'], req['amount'], req['epoch']
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            current, enabled = db.execute('SELECT epoch,enabled FROM policy WHERE tenant=?', (tenant,)).fetchone()
            if not enabled:
                return 403, {'error': 'denied'}
            previous = db.execute('SELECT amount,epoch FROM effects WHERE tenant=? AND key=?', (tenant,key)).fetchone()
            if previous is not None:
                if previous != (amount,epoch):
                    return 409, {'error': 'key_conflict'}
                return 200, {'key':key,'amount':amount,'epoch':epoch,'state':'committed'}
            if current != epoch:
                return 403, {'error':'stale_epoch'}
            db.execute('INSERT INTO effects VALUES(?,?,?,?)', (tenant,key,amount,epoch))
            if fault == 'rollback':
                raise InterruptedError('injected before commit')
        return 201, {'key':key,'amount':amount,'epoch':epoch,'state':'committed'}

    def lookup(self, tenant, key):
        with self.connect() as db:
            db.execute('BEGIN')
            if not db.execute('SELECT enabled FROM policy WHERE tenant=?',(tenant,)).fetchone()[0]:
                return 403, {'error':'denied'}
            row = db.execute('SELECT amount,epoch FROM effects WHERE tenant=? AND key=?',(tenant,key)).fetchone()
            if row is None:
                return 404, {'error':'not_found'}
            return 200, {'key':key,'amount':row[0],'epoch':row[1],'state':'committed'}


@contextlib.contextmanager
def serve(ledger, fault=None):
    # Fault selection is supplied by the trusted test harness, never a request header.
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def reply(self, status, value):
            raw = json.dumps(value, separators=(',', ':')).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def tenant(self):
            values = self.headers.get_all('Authorization', [])
            return TOKENS.get(values[0][7:]) if len(values) == 1 and values[0].startswith('Bearer ') else None

        def do_POST(self):
            tenant = self.tenant()
            if not tenant:
                return self.reply(401, {'error':'unauthenticated'})
            if self.path != '/v1/postings':
                return self.reply(404, {'error':'not_found'})
            sizes = self.headers.get_all('Content-Length', [])
            if self.headers.get('Transfer-Encoding') is not None or len(sizes)!=1 or not re.fullmatch('[0-9]{1,6}',sizes[0]):
                return self.reply(400, {'error':'framing'})
            size = int(sizes[0])
            if size > MAX_BODY:
                return self.reply(413, {'error':'oversize'})
            if self.headers.get_content_type() != 'application/json':
                return self.reply(415, {'error':'media_type'})
            try:
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError('truncated')
                req = parse(raw)
            except (ValueError, UnicodeError, RecursionError, TimeoutError):
                return self.reply(400, {'error':'invalid_request'})
            try:
                status, body = ledger.apply(tenant, req, fault)
            except InterruptedError:
                return self.reply(503, {'error':'interrupted'})
            except sqlite3.OperationalError:
                return self.reply(503, {'error':'unavailable'})
            if fault == 'lost_ack' and status == 201:
                self.close_connection = True
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            self.reply(status, body)

        def do_GET(self):
            tenant = self.tenant()
            if not tenant:
                return self.reply(401, {'error':'unauthenticated'})
            match = re.fullmatch(r'/v1/postings/([a-z0-9-]{1,32})', self.path)
            if not match:
                return self.reply(404, {'error':'not_found'})
            self.reply(*ledger.lookup(tenant, match[1]))

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval':.02}, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def request(port, token='test-a', req=None, key=None, raw=None, media='application/json'):
    conn = HTTPConnection('127.0.0.1',port,timeout=5)
    try:
        headers={'Authorization':'Bearer '+token,'Content-Type':media}
        if key is not None:
            conn.request('GET','/v1/postings/'+key,headers=headers)
        else:
            conn.request('POST','/v1/postings',body=raw if raw is not None else json.dumps(req).encode(),headers=headers)
        r=conn.getresponse()
        if r.getheader('Content-Type')!='application/json':
            raise ValueError('unexpected media type')
        return r.status,json.loads(r.read())
    finally:
        conn.close()
