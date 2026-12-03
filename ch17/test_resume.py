"""Resume does not repeat work (after Johnson, Harness Engineering, Ch 41). Kills kbg at three different points and
checks what the world saw. Run: python3 -m unittest test_resume -v"""
import json, os, shutil, subprocess, sys, unittest
from codehost import CodeHost

def run(d, crash=None):
    env = dict(os.environ); env.pop("CRASH_AT", None)
    if crash: env["CRASH_AT"] = crash
    return subprocess.run([sys.executable, "kbg.py", "run", "durable", d], env=env, capture_output=True, text=True)

class ResumeDoesNotRepeat(unittest.TestCase):
    def crash_then_resume(self, point):
        d = f"work_test_{point.replace(':', '_')}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        self.assertEqual(run(d, point).returncode, -9)            # a real SIGKILL, not an exception
        self.assertEqual(run(d).returncode, 0)
        with open(f"{d}/events.jsonl") as f: events = [json.loads(l) for l in f]
        return d, events

    def check(self, d, events):
        prs, dup, comments = CodeHost(f"{d}/codehost.json").summary()
        self.assertEqual(dup, {}); self.assertEqual(prs, 11); self.assertEqual(comments, 11)
        edits = [e["item"] for e in events if e.get("step") == "edit"]
        self.assertEqual(len(edits), len(set(edits)), "an item was edited (and paid for) twice")

    def test_kill_after_open_pr(self): self.check(*self.crash_then_resume("vat_summary:open_pr"))
    def test_kill_after_comment(self): self.check(*self.crash_then_resume("vat_summary:comment"))
    def test_kill_on_last_item(self):  self.check(*self.crash_then_resume("report_57:open_pr"))

if __name__ == "__main__": unittest.main()
