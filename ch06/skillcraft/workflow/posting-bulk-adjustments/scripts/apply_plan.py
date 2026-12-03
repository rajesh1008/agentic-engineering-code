"""Apply a validated plan. Idempotent: an adjustment whose key is already posted is skipped."""
import json, os, sys
from decimal import Decimal
sys.path.insert(0, os.path.dirname(__file__))
from validate_plan import validate

plan_path, ledger_path = sys.argv[1], sys.argv[2]
plan, ledger = json.load(open(plan_path)), json.load(open(ledger_path))
errs = validate(plan, ledger)
if errs:
    print(f"refusing to apply: {len(errs)} validation errors"); sys.exit(1)
posted = skipped = 0
for a in plan["adjustments"]:
    if a["key"] in ledger["posted_keys"]:
        skipped += 1; continue
    inv = ledger["invoices"][a["invoice"]]
    inv["open"] = str(Decimal(inv["open"]) - Decimal(a["amount"]))
    ledger["posted_keys"].append(a["key"]); posted += 1
json.dump(ledger, open(ledger_path, "w"), indent=1)
print(f"{posted} posted, {skipped} already posted (skipped)")
