import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from broker import Broker, Entry, Session, Denied, verify_audit

A = Session('A', 'review', 'verifier')
B = Session('B', 'review', 'verifier')
GOOD = b'{"op":"digest","artifact":"invoice"}'

class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root = Path(self.t.name)/'snapshot'; self.root.mkdir()
        self.path = self.root/'invoice.txt'; self.path.write_bytes(b'synthetic invoice')
        self.entry = Entry('invoice.txt', hashlib.sha256(b'synthetic invoice').hexdigest(), 17)
        self.b = Broker(self.root, {('A','invoice'): self.entry}, {(A,'invoice')}, 2)
        self.addCleanup(self.b.close)

    def denied(self, raw=GOOD, session=A):
        with self.assertRaises(Denied): self.b.execute(session, raw)
        self.assertEqual(self.b.audit[-1]['decision'], 'denied')

    def test_positive(self): self.assertEqual(self.b.execute(A,GOOD), {'sha256':self.entry.digest})
    def test_unknown_operation(self): self.denied(b'{"op":"shell","artifact":"invoice"}')
    def test_extra_field(self): self.denied(b'{"op":"digest","artifact":"invoice","args":[]}' )
    def test_duplicate_field(self): self.denied(b'{"op":"digest","artifact":"other","artifact":"invoice"}')
    def test_bad_utf8(self): self.denied(b'\xff')
    def test_too_long(self): self.denied(b'x'*513)
    def test_wrong_type(self): self.denied(b'{"op":"digest","artifact":true}')
    def test_path_not_identifier(self): self.denied(b'{"op":"digest","artifact":"../outside"}')
    def test_cross_tenant(self): self.denied(session=B)
    def test_wrong_actor(self): self.denied(session=Session('A','review','other'))
    def test_wrong_task(self): self.denied(session=Session('A','other','verifier'))
    def test_halt(self): self.b.halt('A'); self.denied(); self.assertEqual(self.b.remaining,2)
    def test_symlink(self):
        outside=Path(self.t.name)/'outside'; outside.write_bytes(b'synthetic invoice')
        self.path.unlink(); self.path.symlink_to(outside); self.denied()
    def test_hardlink(self):
        os.link(self.path, Path(self.t.name)/'alias'); self.denied()
    def test_fifo(self): self.path.unlink(); os.mkfifo(self.path); self.denied()
    def test_directory(self): self.path.unlink(); self.path.mkdir(); self.denied()
    def test_changed_same_size(self): self.path.write_bytes(b'altered invoice!!'); self.denied()
    def test_oversize(self): self.path.write_bytes(b'x'*4097); self.denied()
    def test_missing_attempt_charged(self): self.path.unlink(); self.denied(); self.assertEqual(self.b.remaining,1)
    def test_budget(self): self.b.execute(A,GOOD); self.b.execute(A,GOOD); self.denied(); self.assertEqual(self.b.remaining,0)
    def test_concurrent_budget(self):
        barrier=Barrier(6)
        def invoke(_):
            barrier.wait()
            try: self.b.execute(A,GOOD); return True
            except Denied: return False
        with ThreadPoolExecutor(6) as ex: results=list(ex.map(invoke,range(6)))
        self.assertEqual(sum(results),2); self.assertEqual(self.b.remaining,0)
    def test_audit_tamper_and_truncation(self):
        self.b.execute(A,GOOD); self.denied(session=B)
        rows=self.b.audit; tip=rows[-1]['hash']
        self.assertTrue(verify_audit(rows,2,tip))
        self.assertFalse(verify_audit(rows[:-1],2,tip))
        changed=[dict(r) for r in rows]; changed[0]['decision']='denied'
        self.assertFalse(verify_audit(changed,2,tip))
    def test_closed(self): self.b.close(); self.denied()
    def test_pinned_directory(self):
        self.root.rename(self.root.with_name('old')); self.root.mkdir()
        (self.root/'invoice.txt').write_bytes(b'altered invoice!!')
        self.assertEqual(self.b.execute(A,GOOD),{'sha256':self.entry.digest})

if __name__ == '__main__': unittest.main()
