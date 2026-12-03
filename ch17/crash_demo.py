"""Listing 17.3 driver: run each runner, SIGKILL it straight after a side effect, resume it, count what the world saw.
Run: python3 crash_demo.py"""
import os, shutil, subprocess, sys, json
from codehost import CodeHost

def go(mode, crash_at):
    d = f"work_kbg_{mode}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    print(f"== {mode}: first run, CRASH_AT={crash_at}")
    env = dict(os.environ, CRASH_AT=crash_at)
    r = subprocess.run([sys.executable, "kbg.py", "run", mode, d], env=env, capture_output=True, text=True)
    print(r.stdout.rstrip()); print(f"  exit code {r.returncode}")
    print(f"== {mode}: resume")
    r = subprocess.run([sys.executable, "kbg.py", "run", mode, d], capture_output=True, text=True)
    print(r.stdout.rstrip())
    prs, dup, comments = CodeHost(f"{d}/codehost.json").summary()
    print(f"  code host: {prs} PRs, duplicates {dup or 'none'}, {comments} ticket comments\n")

if __name__ == "__main__":
    for mode in ("naive", "durable"): go(mode, "vat_summary:open_pr")
