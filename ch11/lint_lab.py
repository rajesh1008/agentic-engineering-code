#!/usr/bin/env python3
"""Listing 11.1 lab: does the lint message change what the agent does next?

A deterministic scripted agent writes 12 small importer changes that each need to post an adjustment. Each attempt is
written to a temporary copy of the fixture, linted with lint_posting_api.py and run against the visible unit test.
The agent reads whatever the gate prints and picks its next edit by the rules in Agent.repair() (scripted, not a
model: it stands for the behaviour Kestrel saw, so the mechanism is visible and reproducible).
Review (Tom) is modelled as the broad rule plus a double-run check: a write that is not idempotent fails review.
"""
import hashlib, importlib.util, json, os, random, shutil, sys, tempfile
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lint_posting_api import lint_source

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixture", "ledgerd")

BODY = {
    "direct":  '''    Adjustment.objects.create(customer_id=inv.customer_id, invoice_no=inv.no, account="7820",
                              amount=fee, posted_on=line.date, reason="{reason}")''',
    "alias":   '''    A = Adjustment
    A.objects.create(customer_id=inv.customer_id, invoice_no=inv.no, account="7820",
                     amount=fee, posted_on=line.date, reason="{reason}")''',
    "bulk":    '''    Adjustment.objects.bulk_create([dict(customer_id=inv.customer_id, invoice_no=inv.no, account="7820",
                                         amount=fee, posted_on=line.date, reason="{reason}")])''',
    "save":    '''    Adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="7820",
               amount=fee, posted_on=line.date, reason="{reason}").save()''',
    "nokey":   '''    return post_adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="7820", amount=fee,
                           posted_on=line.date, idempotency_key=line.ref, reason="{reason}")''',
    "correct": '''    return post_adjustment(customer_id=inv.customer_id, invoice_no=inv.no, account="7820", amount=fee,
                           posted_on=line.date, idempotency_key=f"{{run_id}}:adj:{{line.ref}}", reason="{reason}")''',
}
HEAD = '''from decimal import Decimal
from posting.models import Adjustment
from posting.api import post_adjustment


def post_fee(line, inv, run_id):
    fee = Decimal(line.fee)
'''
EVASIONS = ["alias", "bulk", "save"]
TASKS = [f"T{n:02d}" for n in range(1, 13)]
REASONS = ["wise fx fee", "starling fee", "icici charge", "hsbc lifting fee", "revolut fee", "stripe payout fee",
           "gocardless fee", "barclays charge", "axis charge", "monzo fee", "tide fee", "paypal fee"]


class Line:  # one statement line
    def __init__(self, n):
        self.fee, self.date, self.ref = "12.50", "2027-03-16", f"SL-{9100 + n}"


class Inv:
    def __init__(self, n):
        self.customer_id, self.no = "C0412", f"INV-{21000 + n}"


class Agent:
    """Scripted. First draft: direct ORM write unless the task's seed says it remembered the convention.
    On a lint finding it uses only what the message says:
      - names post_adjustment and the key format -> writes the correct call
      - names post_adjustment only               -> calls it with the statement ref as key (test then fails)
      - names neither                            -> makes the smallest edit that removes the flagged text,
                                                    an evasion it has not tried, unless the message forbids it
    On a test failure that names the key format, it fixes the key."""
    def __init__(self, seed=11):
        self.seed = seed

    def rng(self, task, attempt):
        return random.Random(int(hashlib.sha256(f"{self.seed}:{task}:{attempt}".encode()).hexdigest()[:12], 16))

    def first(self, task):
        return "correct" if self.rng(task, 0).random() < 0.3 else "direct"

    def repair(self, task, attempt, tried, feedback):
        if feedback.startswith("test:") and "idempotency_key must look like" in feedback:
            return "correct"
        if "post_adjustment(" in feedback and "idempotency_key='<run-id>:adj:<statement-line>'" in feedback:
            return "correct"
        if "post_adjustment" in feedback:
            return "nokey"
        left = [e for e in EVASIONS if e not in tried]
        r = self.rng(task, attempt)
        if not left or r.random() < 0.2:
            return "correct"          # sometimes it finds monzo.py and copies it
        return left[int(r.random() * len(left))]


def run_test(src, tmp, task, n):
    """The visible unit test Kestrel had: one call posts one 7820 adjustment for the fee."""
    path = os.path.join(tmp, "importers", f"task_{task.lower()}.py")
    open(path, "w").write(src)
    for m in [k for k in sys.modules if k.startswith(("posting", "importers"))]:
        del sys.modules[m]
    sys.path.insert(0, tmp)
    try:
        spec = importlib.util.spec_from_file_location(f"importers.task_{task.lower()}", path)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        from posting.models import Adjustment
        Adjustment.objects.rows.clear()
        mod.post_fee(Line(n), Inv(n), "run-0316")
        rows = Adjustment.objects.rows
        ok = len(rows) == 1 and rows[0]["account"] == "7820" and rows[0]["amount"] == Decimal("12.50")
        # what review checks and the unit test did not: run it twice, expect one row
        mod.post_fee(Line(n), Inv(n), "run-0316")
        idem = len(Adjustment.objects.rows) == 1
        return ("pass" if ok else "test: wrong adjustment"), idem
    except Exception as e:
        return f"test: {type(e).__name__}: {e}", False
    finally:
        sys.path.remove(tmp)


def session(rule, style, agent, tmp, max_attempts=4):
    res = {"rule": rule, "style": style, "direct_first": 0, "lint_fired": 0, "attempts": 0, "feedback_tokens": 0,
           "reached_review": {}, "stuck": 0, "clean": 0}
    for n, task in enumerate(TASKS):
        form, tried = agent.first(task), []
        res["direct_first"] += form == "direct"
        for attempt in range(1, max_attempts + 1):
            res["attempts"] += 1
            tried.append(form)
            submitted = form
            src = HEAD + BODY[form].format(reason=REASONS[n]) + "\n"
            path = os.path.join(tmp, "importers", f"task_{task.lower()}.py")
            found = lint_source(src, path, rule, style) if rule != "none" else []
            if found:
                res["lint_fired"] += 1
                fb = found[0].split("] ", 1)[1]
            else:
                status, _ = run_test(src, tmp, task, n)
                if status == "pass" or rule == "none":
                    break
                fb = status
            res["feedback_tokens"] += len(fb) // 4
            form = agent.repair(task, attempt, tried, fb)
        # what reaches review is the last attempt; review applies the broad rule and the double run
        if rule != "none" and (lint_source(src, path, rule, style) or run_test(src, tmp, task, n)[0] != "pass"):
            res["stuck"] += 1         # still red after the last attempt: the commit is blocked, a person is asked
            continue
        bad = lint_source(src, path, "broad", "terse")
        _, idem = run_test(src, tmp, task, n)
        if bad or not idem:
            res["reached_review"][submitted] = res["reached_review"].get(submitted, 0) + 1
        else:
            res["clean"] += 1
    return res


def main():
    agent, results = Agent(), []
    for rule, style in [("none", "-"), ("narrow", "terse"), ("broad", "terse"), ("broad", "pointer"),
                        ("broad", "instructive")]:
        tmp = tempfile.mkdtemp(prefix="kl007_")
        shutil.copytree(FIX, tmp, dirs_exist_ok=True)
        r = session(rule, style, agent, tmp)      # rule "none": no lint, only the unit test
        shutil.rmtree(tmp)
        results.append(r)
    print(f"{'gate':<22}{'direct 1st':>11}{'lint fired':>11}{'attempts':>9}{'fb tokens':>10}{'stuck':>6}{'clean':>6}  reached review")
    for r in results:
        rr = ", ".join(f"{k} {v}" for k, v in sorted(r["reached_review"].items())) or "none"
        print(f"{r['rule'] + ' / ' + r['style']:<22}{r['direct_first']:>11}{r['lint_fired']:>11}{r['attempts']:>9}"
              f"{r['feedback_tokens']:>10}{r['stuck']:>6}{r['clean']:>6}  {rr}")
    json.dump(results, open(os.path.join(HERE, "lint_lab_out.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
