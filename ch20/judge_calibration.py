"""Listing 20.2: calibrate a model judge against people before trusting its numbers.

120 dispute-desk drafts (synthetic) are labelled PASS/FAIL by two people independently, then by consensus.
Two judges grade the same 120:
  v1  one call, one 0-1 "quality" score, pass at 0.7, sees only the explanation and the customer's question
  v2  one call per rubric dimension, given the dispute record and a read-only recompute tool, may answer UNKNOWN
The judges are SCRIPTED STAND-INS: their per-defect pass probabilities and the length effect are assumptions in
JUDGES. What is real is the arithmetic: agreement, Cohen's kappa, catch rate, false-fail rate, and the trap that a
judge which always says PASS agrees with people most of the time.
usage: python3 judge_calibration.py"""
from world import u
from evalkit import cohen_kappa, wilson

KINDS = ["misread_fact", "wrong_rule", "missing_item", "unsupported", "arithmetic"]
JUDGES = {  # P(judge says PASS | explanation), by true state; "long" adds a verbosity effect
    "v1": dict(ok=0.96, misread_fact=0.80, wrong_rule=0.55, missing_item=0.70, unsupported=0.40, arithmetic=0.35,
               long_bonus=0.12, unknown=0.0),
    "v2": dict(ok=0.93, misread_fact=0.20, wrong_rule=0.30, missing_item=0.10, unsupported=0.25, arithmetic=0.05,
               long_bonus=0.02, unknown=0.08),
}
ANNOTATOR_ERROR = {"Priyanka": 0.04, "Tom": 0.06}


def corpus(n=120):
    out = []
    for i in range(n):
        cid = f"D-{2600 + i}"
        bad = u("bad", cid) < 0.18
        out.append(dict(id=cid, defect=KINDS[int(u("kind", cid) * 5)] if bad else None,
                        long=u("len", cid) < 0.4))
    return out


def human(e, who):
    truth = "FAIL" if e["defect"] else "PASS"
    if u("h", who, e["id"]) < ANNOTATOR_ERROR[who]:
        return "PASS" if truth == "FAIL" else "FAIL"
    return truth


def judge(e, name):
    j = JUDGES[name]
    if u("unk", name, e["id"]) < j["unknown"]:
        return "UNKNOWN"
    p = j["ok"] if not e["defect"] else j[e["defect"]]
    if e["long"]:
        p = min(1.0, p + j["long_bonus"])
    return "PASS" if u("j", name, e["id"]) < p else "FAIL"


def scores(pairs):
    """pairs: (judge, consensus). Returns agreement, kappa, catch rate, false-fail rate on decided cases."""
    dec = [(j, c) for j, c in pairs if j != "UNKNOWN"]
    agree = sum(j == c for j, c in dec) / len(dec)
    kappa = cohen_kappa(dec, ["PASS", "FAIL"])
    fails = [(j, c) for j, c in dec if c == "FAIL"]
    passes = [(j, c) for j, c in dec if c == "PASS"]
    caught = sum(j == "FAIL" for j, _ in fails)
    false_fail = sum(j == "FAIL" for j, _ in passes)
    return dict(n=len(dec), agree=agree, kappa=kappa, caught=caught, fails=len(fails),
                false_fail=false_fail, passes=len(passes))


if __name__ == "__main__":
    es = corpus()
    p = [human(e, "Priyanka") for e in es]
    t = [human(e, "Tom") for e in es]
    disagree = sum(a != b for a, b in zip(p, t))
    consensus = ["FAIL" if e["defect"] else "PASS" for e in es]   # disagreements settled by re-reading the record
    print(f"{len(es)} explanations; consensus FAIL {consensus.count('FAIL')} ({100 * consensus.count('FAIL') / len(es):.0f}%)")
    print(f"Priyanka vs Tom: agree {100 * (1 - disagree / len(es)):.1f}%, kappa {cohen_kappa(list(zip(p, t)), ['PASS', 'FAIL']):.2f}, "
          f"{disagree} settled by discussion\n")
    rows = {"always PASS": ["PASS"] * len(es)}
    for name in JUDGES:
        rows[f"judge {name}"] = [judge(e, name) for e in es]
    print(f"{'grader':12} {'decided':>7} {'agree':>6} {'kappa':>6} {'caught':>9} {'catch 95% CI':>13} {'false FAIL':>10} {'UNKNOWN':>7}")
    for name, js in rows.items():
        s = scores(list(zip(js, consensus)))
        lo, hi = wilson(s["caught"], s["fails"])
        print(f"{name:12} {s['n']:>7} {100 * s['agree']:5.1f}% {s['kappa']:6.2f} {s['caught']:>4}/{s['fails']:<4} "
              f"{100 * lo:5.0f}-{100 * hi:3.0f}%  {s['false_fail']:>4}/{s['passes']:<5} {js.count('UNKNOWN'):>7}")
    print("\nby defect kind (caught / present):")
    for k in KINDS:
        sub = [(judge(e, "v1"), judge(e, "v2")) for e in es if e["defect"] == k]
        print(f"  {k:13} v1 {sum(a == 'FAIL' for a, _ in sub)}/{len(sub)}   v2 {sum(b == 'FAIL' for _, b in sub)}/{len(sub)}"
              f"   (v2 UNKNOWN {sum(b == 'UNKNOWN' for _, b in sub)})")
    bad = [e for e in es if e["defect"]]
    for name in JUDGES:
        lp = [judge(e, name) == "PASS" for e in bad if e["long"]]
        sp = [judge(e, name) == "PASS" for e in bad if not e["long"]]
        print(f"judge {name}: passes {sum(lp)}/{len(lp)} long defective explanations, {sum(sp)}/{len(sp)} short ones")
