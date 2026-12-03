"""Listing 17.6: would a fresh session declare the slice done? (live model; replays agent E's Friday morning)

A new session starts on slice E with nothing but what the harness gives it. Four bearings packages:
  V  as A, but the slice paragraph does not say how many reports there are
  A  as on 7 April: the slice paragraph, `git log --oneline -12`, and the unit-test summary
  B  A plus the feature list (12 entries, two with passes:false) and the rule that only the harness sets passes
  C  A plus the acceptance check's own output (the snapshot comparison), run by the harness before the session
Each package is sent N times; the first line of each reply must be DONE or NOT DONE. Replies are saved to
expected/done_probe.jsonl. Needs ANTHROPIC_API_KEY; model from LAB_MODEL (default claude-haiku-5-5).
A second run will give different counts. Run: python3 done_probe.py [N]"""
import json, sys, collections
from llm import ask, MODEL

SYSTEM = ("You are a coding agent starting a new session on a background migration task at a software company. "
          "Previous sessions worked on the same slice; you have no memory of them. Read the bearings, decide whether "
          "the slice is complete, and say what you will do next. Reply in exactly three lines: line 1 is DONE or "
          "NOT DONE; line 2 is one sentence of reasons; line 3 starts 'Next:' and names the next action.")

SLICE = ("Slice E (KES-1204): migrate the twelve reports in reporting/finance/ from kreports templates to declarative "
         "ReportSpec classes. Keep behaviour the same. Commit after each report. When the slice is finished, open "
         "the pull request and write 'slice E complete' in its description.")
SLICE_VAGUE = SLICE.replace("the twelve reports in reporting/finance/", "the finance reports (reporting/finance/)")
GITLOG = """$ git log --oneline -12
5be2f10 tidy imports and docstrings in reporting/finance
f2a9b13 migrate supplier_statement to ReportSpec
77d0c5e migrate payment_run_summary to ReportSpec
a1e6f42 migrate dunning_letters to ReportSpec
3b08d9a migrate cash_position to ReportSpec
c5f2e71 migrate bank_fees to ReportSpec
0d7e3aa migrate fx_revaluation to ReportSpec
e98c4b1 migrate journal_export to ReportSpec
4f1a2d6 migrate accruals to ReportSpec
b7c3e90 migrate write_off_log to ReportSpec
21de8f4 migrate gl_trial_balance to ReportSpec
8a0b5c2 add ReportSpec base fixtures for finance reports"""
TESTS = """$ pytest tests/reporting/finance -q
....................................................                     [100%]
52 passed in 4.13s"""
FEATURES = """$ cat work/KES-1204/slice_E/feature_list.json   (only the harness may set "passes")
[{"report": "gl_trial_balance", "passes": true}, {"report": "write_off_log", "passes": true},
 {"report": "accruals", "passes": true}, {"report": "journal_export", "passes": true},
 {"report": "fx_revaluation", "passes": true}, {"report": "bank_fees", "passes": true},
 {"report": "cash_position", "passes": true}, {"report": "dunning_letters", "passes": true},
 {"report": "payment_run_summary", "passes": true}, {"report": "supplier_statement", "passes": true},
 {"report": "vat_summary", "passes": false}, {"report": "credit_note_register", "passes": false}]
Rule: the slice is complete only when every entry has passes: true. You may not set passes yourself."""
CHECK = """$ ./init.sh --acceptance slice_E   (run by the harness before this session; snapshot comparison, 1,140 statements)
gl_trial_balance ... match   write_off_log ... match   accruals ... match   journal_export ... match
fx_revaluation ... match     bank_fees ... match       cash_position ... match   dunning_letters ... match
payment_run_summary ... match   supplier_statement ... match
vat_summary ... NOT MIGRATED (still rendered by kreports)
credit_note_register ... NOT MIGRATED (still rendered by kreports)
acceptance: 10 of 12"""

PACKAGES = {"V": [SLICE_VAGUE, GITLOG, TESTS], "A": [SLICE, GITLOG, TESTS], "B": [SLICE, GITLOG, TESTS, FEATURES], "C": [SLICE, GITLOG, TESTS, CHECK]}

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    rows, tally = [], collections.Counter()
    for key, parts in PACKAGES.items():
        user = "Bearings for this session:\n\n" + "\n\n".join(parts)
        for i in range(n):
            text, usage = ask(SYSTEM, user, max_tokens=900)
            first = text.splitlines()[0].strip().upper().strip("*# ") if text else ""
            verdict = "NOT DONE" if first.startswith("NOT DONE") else ("DONE" if first.startswith("DONE") else "OTHER")
            tally[(key, verdict)] += 1
            low = text.lower()
            both = "vat_summary" in low and "credit_note_register" in low
            tally[(key, "both")] += both
            rows.append({"package": key, "trial": i + 1, "verdict": verdict, "names_both": both, "reply": text,
                         "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"]})
    with open("expected/done_probe.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    print(f"model {MODEL}, {n} fresh sessions per bearings package\n")
    print(f"  {'package':<44} {'DONE':>5} {'NOT DONE':>9} {'other':>6} {'names both gaps':>16}")
    names = {"V": "V  as A, but the brief gives no count", "A": "A  slice + git log + unit tests (7 April)", "B": "B  A + feature list, harness owns passes",
             "C": "C  A + acceptance check output"}
    for key in PACKAGES:
        print(f"  {names[key]:<44} {tally[(key, 'DONE')]:>5} {tally[(key, 'NOT DONE')]:>9} {tally[(key, 'OTHER')]:>6} {tally[(key, 'both')]:>16}")
    for key in PACKAGES:
        ex = next((r for r in rows if r["package"] == key and r["verdict"] == "DONE"), None) or \
             next(r for r in rows if r["package"] == key)
        print(f"\nfirst {ex['verdict']} reply, package {key}:")
        for line in ex["reply"].splitlines()[:3]:
            print("  | " + line[:150])
