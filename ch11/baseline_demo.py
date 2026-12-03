#!/usr/bin/env python3
"""Listing 11.5: adopt KL007 on a repo that already breaks it, without blocking everyone or forgiving new breaks.
Replays three steps on a temporary copy of the fixture and prints what the gate says at each."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))


def lint(cwd, *args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "lint_posting_api.py"), "--style", "terse", *args],
                       cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.rstrip()


def step(title, cwd, *args):
    rc, out = lint(cwd, *args)
    print(f"== {title}\n$ lint_posting_api.py {' '.join(args)}\n{out}\nexit {rc}\n")


tmp = tempfile.mkdtemp(prefix="kl007b_")
shutil.copytree(os.path.join(HERE, "fixture", "ledgerd"), os.path.join(tmp, "ledgerd"))
step("1. Mon 15 Mar: record what is already there", tmp, "--baseline", "kl007_baseline.txt", "--write-baseline", "ledgerd")
print(open(os.path.join(tmp, "kl007_baseline.txt")).read())
step("2. the gate on an unchanged tree", tmp, "--baseline", "kl007_baseline.txt", "ledgerd")
open(os.path.join(tmp, "ledgerd", "importers", "starling.py"), "w").write(
    'from posting.models import Adjustment\n\n\ndef post_fee(line, inv):\n'
    '    Adjustment.objects.bulk_create([dict(customer_id=inv.customer_id, invoice_no=inv.no, account="7820",\n'
    '                                         amount=line.fee, posted_on=line.date, reason="starling fee")])\n')
step("3. an agent adds importers/starling.py with bulk_create", tmp, "--baseline", "kl007_baseline.txt", "ledgerd")
os.remove(os.path.join(tmp, "ledgerd", "importers", "starling.py"))
src = open(os.path.join(tmp, "ledgerd", "matching", "engine.py")).read()
src = src.replace('''        Adj.objects.create(customer_id=inv.customer_id, invoice_no=inv.no, account="6990",
                           amount=remainder, posted_on=inv.due, reason="rounding write-off")''',
                  '''        return post_adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="6990", amount=remainder,
                               posted_on=inv.due, idempotency_key=f"{run_id}:adj:{line_ref}", reason="rounding write-off")''')
open(os.path.join(tmp, "ledgerd", "matching", "engine.py"), "w").write(src)
step("4. Tom moves the 2019 write-off onto post_adjustment", tmp, "--baseline", "kl007_baseline.txt", "ledgerd")
shutil.rmtree(tmp)
