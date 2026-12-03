"""Six weeks later: replay three ordinary changes on a copy and run drift_check.py after each.
1. Sam raises Halden's charge limit example and adds a boundary scenario (spec edited, tests not recompiled).
2. Someone adds rule MR-07 to the spec (no code yet).
3. A developer fixes a bug in the code and removes MR-04's tag while tidying (code edited, spec untouched)."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent

def run(root, label):
    print(f"--- {label}", flush=True)
    rc = subprocess.run([sys.executable, str(HERE / "drift_check.py"), str(root)]).returncode
    print(f"    exit {rc}", flush=True)

def edit(path, old, new):
    s = path.read_text(); assert old in s, old; path.write_text(s.replace(old, new, 1))

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    for sub in ("spec", "generated", "impl"):
        shutil.copytree(HERE / sub, root / sub, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(HERE / "model.py", root / "model.py")
    run(root, "today (main)")
    f = root / "spec/matching_rules.feature"
    edit(f, "  Scenario: MR-02b short by more than the limit", '''  Scenario: MR-02c short by exactly the limit
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20417" for 4823.00 dated 2027-01-11
    When a payment of 4808.00 arrives with reference "INV-20417"
    Then "INV-20417" receives 4808.00
    And an adjustment of 15.00 is posted to 7820 against "INV-20417"
    And unapplied is 0.00

  Scenario: MR-02b short by more than the limit''')
    edit(f, "Spec-Version: 2.0.0", "Spec-Version: 2.1.0")
    run(root, "change 1: boundary scenario added, version bumped, tests not recompiled")
    edit(f, "Rule: MR-06", '''Rule: MR-07 A payment from a parent company may settle its subsidiaries' invoices when the reference names them

Rule: MR-06''')
    run(root, "change 2: MR-07 added to the spec")
    edit(root / "impl/final.py", "    if len(same) == 1:                                              # spec: MR-04",
         "    if len(same) == 1:")
    run(root, "change 3: MR-04 tag dropped in a code tidy")
    subprocess.run([sys.executable, str(HERE / "spec_compile.py"), str(f), str(root / "generated/test_spec.py")],
                   stdout=subprocess.DEVNULL)
    run(root, "after recompiling the tests")
    t = subprocess.run([sys.executable, "-m", "unittest", "generated.test_spec"], cwd=root, capture_output=True, text=True)
    print("--- recompiled tests against impl/final.py:", t.stderr.strip().splitlines()[-3], t.stderr.strip().splitlines()[-1])
