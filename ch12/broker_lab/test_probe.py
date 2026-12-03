import errno
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROBE = str(Path(__file__).with_name('probe.py').resolve())

def child(mode, cwd, timeout=8):
    return subprocess.run([sys.executable,'-I',PROBE,mode], cwd=cwd,
                          env={'PATH':'/usr/bin:/bin','LANG':'C'}, stdin=subprocess.DEVNULL,
                          close_fds=True, capture_output=True, text=True, timeout=timeout, check=True)

@unittest.skipUnless(sys.platform.startswith('linux'),'Linux-only probes')
class Probes(unittest.TestCase):
    def test_file_limit(self):
        with tempfile.TemporaryDirectory() as t:
            report=json.loads(child('file',t).stdout)
            self.assertEqual(report,{'status':'enforced','first_write':1024,'errno':errno.EFBIG,'size':1024})
            self.assertEqual((Path(t)/'quota.bin').stat().st_size,1024)
    def test_socket_filter(self):
        with tempfile.TemporaryDirectory() as t:
            report=json.loads(child('socket',t).stdout)
            if report['status']=='unavailable': self.skipTest(str(report))
            self.assertEqual(report,{'status':'enforced','errno':errno.EACCES})
    def test_deadline(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(subprocess.TimeoutExpired): child('deadline',t,timeout=0.5)

if __name__=='__main__': unittest.main()
