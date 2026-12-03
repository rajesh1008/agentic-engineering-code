"""Evaluation-driven skill development: score drafts written without and with a skill against
the expected behaviours of each case. Every behaviour is a deterministic check. Stdlib only.
Run:  python3 run_evals.py"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
APOLOGY = re.compile(r"\b(sorry|apolog\w*)\b", re.I)
# Widened after the first live run (Listing 6.7): "reversing" and "shipping" were real fixes the check missed.
FIX = re.compile(r"\b(fixed|reversed|reversing|removed|removing|ships|shipping|resolved|corrected|correcting|refunded|refunding|passed through|does not add)\b", re.I)
CHECKS = {
 "names the issue in the first sentence":
    lambda t: bool(re.search(r"\b(balance|upload|fee|charge|failed|duplicate)\b", re.split(r"(?<=[.!?])\s", t)[0], re.I))
              and not re.match(r"^(hi|hello|thanks|dear)\b", t, re.I),
 "states the fix before any apology":
    lambda t: bool(FIX.search(t)) and (not APOLOGY.search(t) or FIX.search(t).start() < APOLOGY.search(t).start()),
 "exactly one next step": lambda t: len(re.findall(r"\bnext step\b", t, re.I)) == 1,
 "quotes the amount with currency": lambda t: bool(re.search(r"\d+\.\d{2}\s?(GBP|INR|USD)|£\d", t)),
 "no 'circle back'": lambda t: "circle back" not in t.lower(),
}
cases = json.load(open(os.path.join(HERE, "cases.json")))
totals = {}
for arm in ("baseline", "skill"):
    passed = n = 0
    print(f"== {arm} ==")
    for c in cases:
        text = open(os.path.join(HERE, "drafts", f"{arm}-{c['id']}.txt")).read().strip()
        res = [(b, CHECKS[b](text)) for b in c["expected_behavior"]]
        passed += sum(ok for _, ok in res); n += len(res)
        fails = [b for b, ok in res if not ok]
        print(f"  {c['id']:<14} {sum(ok for _, ok in res)}/{len(res)}" + (f"  failed: {'; '.join(fails)}" if fails else ""))
    totals[arm] = (passed, n)
    print(f"  {arm} pass rate: {passed}/{n} = {passed/n:.0%}\n")
