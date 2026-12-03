"""Explicit platform-dependent probe; never use actual secrets or untrusted code."""
import pathlib, shutil, subprocess, sys, tempfile, unittest

class KernelTests(unittest.TestCase):
    def test_landlock_file_access(self):
        if sys.platform != 'linux' or not shutil.which('cc'):
            self.skipTest('Linux C compiler unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp)
            binary = p/'probe'
            build = subprocess.run(['cc','-Wall','-Wextra','-Werror',str(pathlib.Path(__file__).with_name('landlock_probe.c')), '-o',str(binary)],capture_output=True,text=True,timeout=20)
            if build.returncode:
                self.fail('compiler or header failure: '+build.stderr)
            allow, outside = p/'allowed.txt',p/'outside.txt'
            allow.write_text('SYNTHETIC ALLOWED'); outside.write_text('SYNTHETIC OUTSIDE')
            result = subprocess.run([str(binary),str(allow),str(outside)],capture_output=True,text=True,timeout=5,env={'PATH':'/usr/bin:/bin'})
            print(result.stdout+result.stderr, end='')
            if result.returncode == 77:
                self.skipTest('Landlock ABI unavailable: '+result.stderr)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('read_allowed=1 read_outside=0 write_allowed=0 write_outside=0',result.stdout)
            self.assertEqual(allow.read_text(),'SYNTHETIC ALLOWED')
            self.assertEqual(outside.read_text(),'SYNTHETIC OUTSIDE')
