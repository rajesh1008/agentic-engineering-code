"""Chapter 1 lab: the same 24 Kestrel tickets handled at five levels of engineering around one scripted model.

  L0 vibe     prompt only, accept whatever comes back if it loads
  L1 prompt   + a task contract (acceptance criteria) in the prompt
  L2 context  + repository rules (what an AGENTS.md would carry)
  L3 harness  + sensors: visible tests and a linter; failures are fed back; up to 3 attempts
  L4 loop     + persisted queue state, an independent checker, a budget, escalation to a human

Grading uses hidden tests and the lint rules, which the agent never sees at L0-L2.
Review minutes use the illustrative per-ticket constants in REVIEW_MIN (see the chapter for why).
"""
import os, re, sys, json, argparse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common.scripted_model import ScriptedModel, View, run_tests
from kestrel_tasks import tickets, LINT_RULES

REVIEW_MIN = {"L0": 12, "L1": 12, "L2": 11, "L3": 7, "L4": 5}   # illustrative human minutes per merged ticket
ESCALATION_MIN = 20                                          # illustrative minutes per escalated ticket
CHECKER = {  # the L4 checker's own cases, written from the contract by a different person; not the hidden tests
    "parse_amount": [(("(12.00)",), -1200)],
    "match_payment": [((500, []), None)],
    "mask_account": [(("123",), "123")],
    "idempotency_key": [(("1", "23", 5), "__differs_from__:12|3|5")],
}

def lint(src):
    return [msg for pat, msg in LINT_RULES.items() if re.search(pat, src)]

def grade(t, cand):
    fails = run_tests(cand.source, t.func, t.visible_tests + t.hidden_tests)
    return not fails and not lint(cand.source)

def kind_of_failure(t, cand, use_lint):
    """What a sensor would report, mapped to the error kind the model can act on."""
    if run_tests(cand.source, t.func, t.visible_tests):
        return cand.kind if cand.kind != "convention" else "convention"
    if use_lint and lint(cand.source):
        return "convention"
    return None

def run_level(level, model, state_path=None, budget_calls=90):
    res = {"merged_ok": 0, "shipped_defects": 0, "escalated": 0, "review_min": 0}
    contract = level in ("L1", "L2", "L3", "L4")
    rules = level in ("L2", "L3", "L4")
    sensors = level in ("L3", "L4")
    state = {}
    if level == "L4" and state_path and os.path.exists(state_path):
        os.remove(state_path)
    for t in tickets():
        view = View(contract=contract, rules=rules)
        attempts = 3 if sensors else 1
        cand, status = None, "merged"
        for a in range(attempts):
            if level == "L4" and model.calls >= budget_calls:
                status = "escalated"; break
            cand = model.complete(t, view, attempt=a)
            if not sensors:
                break
            fk = kind_of_failure(t, cand, use_lint=True)
            if fk is None and level == "L4":
                if run_tests(cand.source, t.func, CHECKER.get(t.func, [])):
                    fk = "hidden"
            if fk is None:
                break
            view.feedback.append(fk)
            if a == attempts - 1:
                status = "escalated" if level == "L4" else "merged"   # L3 has no escalation path: last try ships
        if level == "L4":
            state[t.tid] = {"status": status, "attempts": a + 1, "kind": cand.kind if cand else None}
            with open(state_path, "w") as f:
                json.dump(state, f, indent=1)
        if status == "escalated":
            res["escalated"] += 1; res["review_min"] += ESCALATION_MIN
            continue
        res["review_min"] += REVIEW_MIN[level]
        if grade(t, cand):
            res["merged_ok"] += 1
        else:
            res["shipped_defects"] += 1
    res["calls"], res["tokens"] = model.calls, model.tokens
    return res

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--seeds", type=int, default=0, help="average over seeds 1..N instead of one run")
    a = ap.parse_args()
    if a.seeds:
        return sweep(a.seeds)
    print(f"24 tickets, scripted model seed={a.seed}\n")
    print(f"{'level':<11}{'correct':>8}{'defects':>9}{'escalated':>10}{'calls':>7}{'tokens':>8}{'review min':>11}")
    rows = {}
    for lv, name in [("L0","vibe"),("L1","prompt"),("L2","context"),("L3","harness"),("L4","loop")]:
        r = run_level(lv, ScriptedModel(seed=a.seed), state_path=os.path.join(os.path.dirname(__file__), "loop_state.json"))
        rows[lv] = r
        print(f"{lv+' '+name:<11}{r['merged_ok']:>8}{r['shipped_defects']:>9}{r['escalated']:>10}{r['calls']:>7}{r['tokens']:>8}{r['review_min']:>11}")
    json.dump(rows, open(os.path.join(os.path.dirname(__file__), f"results_seed{a.seed}.json"), "w"), indent=1)

def sweep(n):
    keys = ["merged_ok", "shipped_defects", "escalated", "calls", "tokens", "review_min"]
    print(f"mean over seeds 1..{n} (24 tickets each)\n")
    print(f"{'level':<11}{'correct':>8}{'defects':>9}{'escalated':>10}{'calls':>7}{'tokens':>8}{'review min':>11}")
    for lv, name in [("L0","vibe"),("L1","prompt"),("L2","context"),("L3","harness"),("L4","loop")]:
        tot = dict.fromkeys(keys, 0)
        for s in range(1, n + 1):
            r = run_level(lv, ScriptedModel(seed=s), state_path="/tmp/ae_ch01_state.json")
            for k in keys: tot[k] += r[k]
        m = {k: tot[k] / n for k in keys}
        print(f"{lv+' '+name:<11}{m['merged_ok']:>8.1f}{m['shipped_defects']:>9.1f}{m['escalated']:>10.1f}{m['calls']:>7.1f}{m['tokens']:>8.0f}{m['review_min']:>11.0f}")

if __name__ == "__main__":
    main()
