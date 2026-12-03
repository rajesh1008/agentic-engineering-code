"""Plan-validate-execute, end to end, using the posting-bulk-adjustments skill's own scripts.
Builds a synthetic ledger, feeds the validator a first-draft plan with the mistakes agents make,
then a corrected plan, applies it twice, and shows the second run posts nothing. Stdlib only."""
import json, os, random, shutil, subprocess, sys, tempfile
from decimal import Decimal
SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workflow", "posting-bulk-adjustments", "scripts")

def run(script, *args):
    p = subprocess.run([sys.executable, "-B", os.path.join(SKILL, script), *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip()

rng = random.Random(1231)
invoices = {f"INV-{4000+i}": {"open": f"{Decimal(rng.randint(500, 90000))/100:.2f}"} for i in range(40)}
d = tempfile.mkdtemp()
ledger = os.path.join(d, "ledger.json")
json.dump({"invoices": invoices, "posted_keys": []}, open(ledger, "w"))
ids = sorted(invoices)[:12]
good = [{"key": f"{i}-WRITE_OFF-20261231", "invoice": i, "reason": "WRITE_OFF",
         "amount": f"{min(Decimal(invoices[i]['open']), Decimal('25.00')):.2f}"} for i in ids]
total = sum(Decimal(a["amount"]) for a in good)
draft = [dict(a) for a in good]
draft[3]["amount"] = float(draft[3]["amount"])                     # a float slipped in
draft.append(dict(draft[5]))                                       # same row twice
draft.append({"key": "INV-4099-REMATCH-20261231", "invoice": "INV-4099", "reason": "REMATCH", "amount": "3.10"})
draft.append({"key": "INV-4013-WRITEOFF-20261231", "invoice": "INV-4013", "reason": "WRITEOFF", "amount": "1.00"})
draft[0]["amount"] = "999.99"                                      # more than the open balance
for name, adj in (("draft", draft), ("fixed", good)):
    json.dump({"batch": "MEC-2026-12", "expected_total": f"{total:.2f}", "adjustments": adj},
              open(os.path.join(d, f"{name}.json"), "w"))
print(f"ledger: {len(invoices)} invoices; batch of {len(good)} write-offs, expected_total {total:.2f}\n")
rc, out = run("validate_plan.py", os.path.join(d, "draft.json"), ledger)
print(f"validate draft  -> exit {rc}\n" + "\n".join("   " + l for l in out.splitlines()))
rc, out = run("apply_plan.py", os.path.join(d, "draft.json"), ledger)
print(f"apply draft     -> exit {rc}: {out}")
rc, out = run("validate_plan.py", os.path.join(d, "fixed.json"), ledger)
print(f"validate fixed  -> exit {rc}: {out}")
for n in (1, 2):
    rc, out = run("apply_plan.py", os.path.join(d, "fixed.json"), ledger)
    print(f"apply fixed #{n}  -> exit {rc}: {out}")
shutil.rmtree(d)
