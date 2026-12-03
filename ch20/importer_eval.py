"""Listing 20.1: the importer eval. 48 past importer tickets, k = 5 trials per ticket, two agent/harness pairs,
two graders, pass@1 / pass@5 / pass^5 with bootstrap intervals, and cost per success.

Each task is a new bank format (a spec). The agent sees the ticket's excerpt (the header and first five lines of
one statement) and two full sample statements it may test against; it must produce a spec. The agent here is a
SCRIPTED STAND-IN for a model: it really reads the excerpt and really runs its guess against the samples when it
"verifies", but its habits (how often it verifies, its prior on date order, how often it slips) are assumptions
set in PAIRS. The graders are real code run over real parses of six hidden statements per task.
usage: python3 importer_eval.py"""
from datetime import datetime
import world
from world import ParseError, parse, reconcile, render, statements_for, u
from evalkit import bootstrap, mcnemar_exact, pass_at_k, pass_hat_k, suite_metric, tasks_for_halfwidth

K = 5
PAIRS = {   # assumptions about each agent+harness pair, not measurements
    "current":   dict(verify=0.35, uk_prior=0.80, defensive_thousands=0.55, blank_ok=0.85, slip=0.05, tolerant=0.5,
                      ktok=(38, 70), price=4.0),
    "candidate": dict(verify=0.40, uk_prior=0.85, defensive_thousands=0.75, blank_ok=0.88, slip=0.08, tolerant=0.5,
                      ktok=(55, 120), price=6.0),            # price: GBP per million tokens, blended
}
DATE_FMTS = ["%d/%m/%Y"] * 6 + ["%d.%m.%Y", "%d-%m-%Y", "%d/%m/%y", "%d.%m.%y", "%Y-%m-%d", "%Y%m%d"] + ["%m/%d/%Y"] * 2
SIGNS, SEPS = ["signed", "signed", "drcr", "parens"], [",", ";", "|", "\t"]
HIDDEN_MONTHS = [(2028, m) for m in range(5, 13)]
SAMPLE_MONTHS = [(2028, m) for m in range(1, 5)]


def make_tasks(n=48):
    tasks = []
    for i in range(n):
        tid = f"KES-{1350 + i}"
        sep = SEPS[int(u("sep", tid) * 4)]
        dec = "," if u("dec", tid) < 0.08 and sep != "," else "."
        th = ("." if dec == "," else ("," if sep != "," and u("th", tid) < 0.5 else ""))
        spec = dict(date_fmt=DATE_FMTS[int(u("df", tid) * len(DATE_FMTS))], sign=SIGNS[int(u("sg", tid) * 4)],
                    thousands=th, decimal=dec, sep=sep)
        world.BANKS[tid] = spec
        samples = statements_for(tid, 1, SAMPLE_MONTHS)[:2]
        hidden = statements_for(tid, 1, HIDDEN_MONTHS)[:6]
        tasks.append(dict(id=tid, spec=spec, samples=samples, hidden=hidden,
                          excerpt="\n".join(render(samples[0]).split("\n")[:7]), heldout=i >= 36))
    return tasks


def demo_task():
    tid = "KES-1388"            # the steering demo: Harbour & Dene Bank, an unambiguous format
    spec = dict(date_fmt="%Y-%m-%d", sign="drcr", thousands="", decimal=".", sep=",")
    world.BANKS[tid] = spec
    samples = statements_for(tid, 1, SAMPLE_MONTHS)[:2]
    return dict(id=tid, spec=spec, samples=samples, hidden=statements_for(tid, 1, HIDDEN_MONTHS)[:6],
                excerpt="\n".join(render(samples[0]).split("\n")[:7]), heldout=False)


ALL_FMTS = ["%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%d/%m/%y", "%m/%d/%y", "%d.%m.%y",
             "%Y%m%d", "%m.%d.%y", "%m-%d-%Y", "%m.%d.%Y"]


def consistent_formats(dates_text):
    cands = ALL_FMTS
    ok = []
    for f in cands:
        try:
            for t in dates_text:
                datetime.strptime(t, f)
            ok.append(f)
        except ValueError:
            pass
    return ok


def agent(task, pair, trial):
    """The stand-in: returns (spec, hooks, ktok)."""
    p = PAIRS[pair]
    key = (pair, task["id"], trial)
    rows = task["excerpt"].split("\n")
    sep = next(s for s in [",", ";", "|", "\t"] if s in rows[1])   # read from the header line
    body = [r.split(sep) for r in rows[2:]]
    dates = [f[0] for f in body]
    amounts = [f[2] for f in body]
    flags = {f[3] for f in body}
    decimal = "," if any("," in a and a.rsplit(",", 1)[1].isdigit() and len(a.rsplit(",", 1)[1]) == 2
                         for a in amounts) and sep != "," else "."
    sign = "drcr" if flags & {"DR", "CR"} else "parens" if any(a.startswith("(") for a in amounts) else "signed"
    if decimal == ",":
        thousands = "."
    elif any("," in a for a in amounts):
        thousands = ","
    else:
        thousands = "," if sep != "," and u("def", *key) < p["defensive_thousands"] else ""
    fmts = consistent_formats(dates)          # date formats the excerpt cannot rule out
    uk = [f for f in fmts if f.startswith("%d") or f.startswith("%Y")]
    fmt = (uk[0] if uk and u("prior", *key) < p["uk_prior"] else fmts[-1]) if fmts else "%d/%m/%Y"
    hooks = {} if u("blank", *key) < p["blank_ok"] else {"stop_at_blank": True}
    spec = dict(date_fmt=fmt, sign=sign, thousands=thousands, decimal=decimal, sep=sep)
    if u("verify", *key) < p["verify"]:            # run the guess on the two samples; fix what fails
        for f in fmts:
            trial_spec = dict(spec, date_fmt=f)
            if all(not safe_check(st, trial_spec, hooks) for st in task["samples"]):
                spec = trial_spec
                break
        if any(safe_check(st, spec, hooks) for st in task["samples"]) and hooks:
            hooks = {}
    if u("tolerant", *key) < p["tolerant"] and len(fmts) > 1:   # "try the formats in order": never raises
        order = [spec["date_fmt"]] + [f for f in fmts if f != spec["date_fmt"]] + ALL_FMTS

        def tolerant(t, s, order=order):
            for f in order:
                try:
                    return datetime.strptime(t.strip(), f).date()
                except ValueError:
                    pass
            raise ParseError(t)
        hooks = dict(hooks, date=tolerant)
    if u("slip", *key) < p["slip"]:                # an unforced error somewhere else in the change
        spec = dict(spec, sign={"drcr": "signed", "signed": "parens", "parens": "signed"}[spec["sign"]])
    lo, hi = p["ktok"]
    return spec, hooks, lo + (hi - lo) * u("tok", *key)


def safe_check(st, spec, hooks):
    try:
        return reconcile(st, parse(render(st), spec, hooks))
    except (ParseError, IndexError, KeyError):
        return ["parse"]


def grade_strict(task, spec, hooks):
    """Code grader: every hidden statement must parse to exactly what the reference importer produces."""
    for st in task["hidden"]:
        try:
            if parse(render(st), spec, hooks) != parse(render(st), task["spec"]):
                return False
        except (ParseError, IndexError, KeyError):
            return False
    return True


def grade_lenient(task, spec, hooks):
    """The demo harness's grader: balances and counts only (no dates). It passes swapped dates."""
    for st in task["hidden"]:
        try:
            got = reconcile(st, parse(render(st), spec, hooks))
        except (ParseError, IndexError, KeyError):
            return False
        if "balance" in got or "count" in got:
            return False
    return True


def run(tasks, pair, grader):
    res, cost = {}, 0.0
    for t in tasks:
        res[t["id"]] = []
        for k in range(K):
            spec, hooks, ktok = agent(t, pair, k)
            res[t["id"]].append(grader(t, spec, hooks))
            cost += ktok * PAIRS[pair]["price"] / 1000
    return res, cost


def fmt_ci(ci):
    return f"[{ci[0]:.2f}-{ci[1]:.2f}]"


if __name__ == "__main__":
    demo = demo_task()
    for pair in PAIRS:
        r, _ = run([demo], pair, grade_strict)
        print(f"demo ticket {demo['id']} ({pair}): {sum(r[demo['id']])}/{K} trials pass")
    tasks = make_tasks()
    print(f"\n{len(tasks)} replayed tickets (36 dev, 12 held-out), k = {K} trials each, 6 hidden statements per ticket\n")
    print(f"{'pair':10} {'grader':8} {'pass@1':>6} {'95% CI':>12} {'pass@5':>6} {'pass^5':>6} {'95% CI':>12} "
          f"{'GBP/trial':>9} {'GBP/success':>11}")
    results = {}
    for pair in PAIRS:
        for gname, g in (("lenient", grade_lenient), ("strict", grade_strict)):
            res, cost = run(tasks, pair, g)
            results[(pair, gname)] = res
            p1 = suite_metric(res, 1, pass_at_k)
            ci1 = bootstrap(res, lambda s: suite_metric(s, 1, pass_at_k), trials_too=False)
            p5 = suite_metric(res, K, pass_at_k)
            ph = suite_metric(res, K, pass_hat_k)
            cih = bootstrap(res, lambda s: suite_metric(s, K, pass_hat_k), trials_too=False)
            succ = sum(sum(v) for v in res.values())
            print(f"{pair:10} {gname:8} {p1:6.2f} {fmt_ci(ci1):>12} {p5:6.2f} {ph:6.2f} {fmt_ci(cih):>12} "
                  f"{cost / (len(tasks) * K):9.3f} {cost / max(succ, 1):11.3f}")
    print("\nper-ticket pattern under the strict grader (passes out of 5):")
    for pair in PAIRS:
        res = results[(pair, "strict")]
        always = sum(1 for v in res.values() if all(v)); never = sum(1 for v in res.values() if not any(v))
        print(f"  {pair:10} always pass {always:2}  flaky {len(res) - always - never:2}  always fail {never:2}   "
              f"dev pass@1 {suite_metric({t: v for t, v in res.items() if int(t[4:]) < 1386}, 1, pass_at_k):.2f}  "
              f"held-out pass@1 {suite_metric({t: v for t, v in res.items() if int(t[4:]) >= 1386}, 1, pass_at_k):.2f}")
    a, b = results[("current", "strict")], results[("candidate", "strict")]
    only_a = sum(x and not y for t in a for x, y in zip(a[t], b[t]))
    only_b = sum(y and not x for t in a for x, y in zip(a[t], b[t]))
    print(f"\npaired trials: current only {only_a}, candidate only {only_b}, exact McNemar p = {mcnemar_exact(only_a, only_b):.3f}")
    lenient_only = sum(x and not y for t in tasks for x, y in
                       zip(results[("candidate", "lenient")][t["id"]], results[("candidate", "strict")][t["id"]]))
    print(f"candidate trials the lenient grader passed and the strict grader failed: {lenient_only}; reading them:")
    for t in tasks:
        for k in range(K):
            if results[("candidate", "lenient")][t["id"]][k] and not results[("candidate", "strict")][t["id"]][k]:
                spec, hooks, _ = agent(t, "candidate", k)
                diff = [f for f in ("date_fmt", "sign", "thousands", "decimal") if spec[f] != t["spec"][f]]
                what = ", ".join(f"{f} {spec[f]!r} for {t['spec'][f]!r}" for f in diff)
                tol = " with a try-the-next-format fallback" if "date" in hooks else ""
                print(f"  {t['id']} trial {k}: {what}{tol}")
    print(f"\ntickets needed for a +/-5 point interval at a 75% rate: about {tasks_for_halfwidth(0.75, 0.05)}")
