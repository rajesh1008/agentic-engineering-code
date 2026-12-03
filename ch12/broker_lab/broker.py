"""Trusted fixture broker: fixed read-only operation, no arbitrary code or network."""
import hashlib
import json
import os
import stat
from dataclasses import dataclass
from threading import RLock

class Denied(Exception):
    pass

@dataclass(frozen=True)
class Session:
    tenant: str
    task: str
    actor: str

@dataclass(frozen=True)
class Entry:
    leaf: str
    digest: str
    size: int

class Broker:
    MAX_REQUEST = 512
    MAX_FILE = 4096
    def __init__(self, root, entries, grants, budget):
        if type(budget) is not int or budget < 0:
            raise ValueError('budget')
        self.root = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.entries = dict(entries) # trusted, operator-provisioned inventory
        self.grants = frozenset(grants)
        self.remaining = budget
        self.halted = set()
        self.lock = RLock()
        self.audit = []

    def close(self):
        with self.lock:
            if self.root is not None:
                os.close(self.root)
                self.root = None

    def halt(self, tenant):
        with self.lock:
            self.halted.add(tenant)

    def _log(self, session, decision):
        # No request bodies or file contents in audit records.
        previous = self.audit[-1]['hash'] if self.audit else '0' * 64
        record = dict(seq=len(self.audit)+1, tenant=session.tenant, task=session.task,
                      actor=session.actor, decision=decision, previous=previous)
        record['hash'] = hashlib.sha256(json.dumps(record, sort_keys=True,
                                                  separators=(',', ':')).encode()).hexdigest()
        self.audit.append(record)

    @staticmethod
    def _unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Denied('duplicate field')
            obj[k] = v
        return obj

    def _request(self, raw):
        if type(raw) is not bytes or len(raw) > self.MAX_REQUEST:
            raise Denied('request size/type')
        try:
            obj = json.loads(raw.decode('utf-8'), object_pairs_hook=self._unique)
        except (ValueError, RecursionError):
            raise Denied('invalid JSON') from None
        if type(obj) is not dict or set(obj) != {'op', 'artifact'}:
            raise Denied('schema')
        if obj['op'] != 'digest' or type(obj['artifact']) is not str:
            raise Denied('operation or identifier')
        return obj['artifact']

    def _read(self, entry):
        # Only a single operator-approved path component under a pinned dirfd.
        if not entry.leaf or entry.leaf in ('.', '..') or '/' in entry.leaf or '\\' in entry.leaf or '\x00' in entry.leaf:
            raise Denied('invalid inventory')
        if type(entry.size) is not int or not 0 <= entry.size <= self.MAX_FILE:
            raise Denied('invalid inventory size')
        fd = os.open(entry.leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                     dir_fd=self.root)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != entry.size:
                raise Denied('file type/link/size')
            data = bytearray()
            while len(data) <= entry.size:
                block = os.read(fd, min(4096, entry.size + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
            after = os.fstat(fd)
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise Denied('file changed')
            digest = hashlib.sha256(data).hexdigest()
            if len(data) != entry.size or digest != entry.digest:
                raise Denied('snapshot mismatch')
            return digest
        finally:
            os.close(fd)

    def execute(self, session, raw):
        # The caller identity comes from the trusted host, never from JSON.
        with self.lock:
            try:
                if self.root is None or session.tenant in self.halted:
                    raise Denied('unavailable or halted')
                artifact = self._request(raw)
                if (session, artifact) not in self.grants:
                    raise Denied('not entitled')
                entry = self.entries.get((session.tenant, artifact))
                if entry is None:
                    raise Denied('unknown artifact')
                if self.remaining == 0:
                    raise Denied('budget exhausted')
                # Nonrefundable attempt reservation limits repeated I/O failures.
                self.remaining -= 1
                digest = self._read(entry)
            except (Denied, OSError, ValueError) as exc:
                self._log(session, 'denied')
                raise Denied('request held') from None
            self._log(session, 'allowed')
            return {'sha256': digest}


def verify_audit(records, expected_count, expected_tip):
    """Compare with a separately trusted checkpoint; this is not a signature."""
    if len(records) != expected_count:
        return False
    previous = '0' * 64
    for i, item in enumerate(records, 1):
        body = dict(item)
        claimed = body.pop('hash', None)
        if body.get('seq') != i or body.get('previous') != previous:
            return False
        if hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest() != claimed:
            return False
        previous = claimed
    return previous == expected_tip
