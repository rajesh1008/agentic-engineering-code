"""Listing 14.2: maker/checker on dispute explanations. 400 drafts from the maker; 120 carry one seeded defect.
Defect kinds and how the maker came to make them:
  misread_fact  - the maker misread a fact (wrong amount or currency); its reasoning states the misreading confidently
  wrong_rule    - right facts, wrong matching rule
  missing_item  - an invoice or payment line left out of the explanation
  unsupported   - a sentence with no evidence behind it ("the customer was told in March")
  arithmetic    - the numbers in the explanation do not add up to the disputed balance
Checker designs:
  same_context  - a second model call that reads the maker's full reasoning and the draft
  independent   - a fresh model call that gets the dispute record and tools, not the maker's reasoning
  det+indep     - deterministic recomputation of the balance first (catches arithmetic and missing items exactly),
                  then the independent checker
  two_samples   - the maker run twice; flag if the drafts disagree (self-consistency)
The scripted detection rates are assumptions stated in DETECT; the point of the lab is the correlation: a checker
that shares the maker's context inherits the maker's misreadings. usage: python3 maker_checker.py"""
import json
from disputes import u

KINDS = ["misread_fact", "wrong_rule", "missing_item", "unsupported", "arithmetic"]
# P(checker flags a defect of this kind). same_context inherits misreadings and is anchored on the maker's rule choice.
DETECT = {
    "same_context": {"misread_fact": .15, "wrong_rule": .45, "missing_item": .55, "unsupported": .60, "arithmetic": .70},
    "independent":  {"misread_fact": .80, "wrong_rule": .75, "missing_item": .65, "unsupported": .70, "arithmetic": .70},
    "det+indep":    {"misread_fact": .80, "wrong_rule": .75, "missing_item": 1.0, "unsupported": .70, "arithmetic": 1.0},
    "two_samples":  {"misread_fact": .35, "wrong_rule": .50, "missing_item": .40, "unsupported": .30, "arithmetic": .45},
}
FALSE_FLAG = {"same_context": .02, "independent": .06, "det+indep": .06, "two_samples": .10}
COST_KTOK = {"same_context": 9.0, "independent": 6.5, "det+indep": 6.6, "two_samples": 12.0}


def drafts(n=400, defects=120):
    out = []
    for i in range(n):
        k = KINDS[i % 5] if i < defects else None
        out.append({"id": f"X-{i:03d}", "defect": k})
    return out


def check(d, design):
    if d["defect"]:
        return u("det", d["id"]) < DETECT[design][d["defect"]]
    return u("ff", d["id"]) < FALSE_FLAG[design]


if __name__ == "__main__":
    ds = drafts()
    nd = sum(1 for d in ds if d["defect"])
    print(f"{len(ds)} drafts, {nd} with one seeded defect ({nd // 5} of each kind)\n")
    hdr = f"{'checker':13} {'escaped':>8} {'escape %':>8} {'false flags':>11} {'ktok/draft':>10}   escaped by kind"
    print(hdr)
    res = {}
    for design in DETECT:
        esc = {k: 0 for k in KINDS}; ff = 0
        for d in ds:
            flagged = check(d, design)
            if d["defect"] and not flagged: esc[d["defect"]] += 1
            if not d["defect"] and flagged: ff += 1
        e = sum(esc.values())
        res[design] = {"escaped": e, "escape_pct": round(100 * e / nd, 1), "false_flags": ff, "by_kind": esc}
        kinds = " ".join(f"{k.split('_')[0][:5]}={v}" for k, v in esc.items())
        print(f"{design:13} {e:>8} {100 * e / nd:>7.1f}% {ff:>11} {COST_KTOK[design]:>10}   {kinds}")
    print("\nno checker: 120 escaped (100.0%)")
    json.dump(res, open("maker_checker_out.json", "w"), indent=1)
