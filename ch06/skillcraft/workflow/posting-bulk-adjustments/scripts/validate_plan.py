"""Validate a bulk-adjustment plan against the ledger before anything is posted. Exit 1 on any error."""
import json, sys
from decimal import Decimal, InvalidOperation
REASONS = {"WRITE_OFF", "REMATCH", "FEE_CORRECTION"}

def validate(plan, ledger):
    errors, seen, total = [], set(), Decimal("0")
    for i, a in enumerate(plan.get("adjustments", []), 1):
        where = f"#{i} {a.get('key', '?')}"
        if a.get("key") in seen: errors.append(f"{where}: duplicate idempotency key")
        seen.add(a.get("key"))
        inv = ledger["invoices"].get(a.get("invoice"))
        if inv is None: errors.append(f"{where}: invoice {a.get('invoice')} does not exist"); continue
        if a.get("reason") not in REASONS: errors.append(f"{where}: unknown reason {a.get('reason')!r}")
        if not isinstance(a.get("amount"), str): errors.append(f"{where}: amount must be a decimal string, got {a.get('amount')!r}"); continue
        try: amt = Decimal(a["amount"])
        except InvalidOperation: errors.append(f"{where}: amount {a['amount']!r} is not a number"); continue
        already = a.get("key") in ledger.get("posted_keys", [])   # re-runs must not fail on their own postings
        if a.get("reason") == "WRITE_OFF" and not already and amt > Decimal(inv["open"]):
            errors.append(f"{where}: write-off {amt} exceeds open balance {inv['open']}")
        total += amt
    if total != Decimal(plan.get("expected_total", "0")):
        errors.append(f"batch total {total} != expected_total {plan.get('expected_total')}")
    return errors

if __name__ == "__main__":
    errs = validate(json.load(open(sys.argv[1])), json.load(open(sys.argv[2])))
    print("\n".join(errs) if errs else "OK")
    sys.exit(1 if errs else 0)
