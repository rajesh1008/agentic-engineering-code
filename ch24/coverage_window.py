"""Which branches of the legacy engine does a sample of the archive exercise? Runtime evidence depends on when you look."""
import corpus, harness

WINDOWS = [("Jan-Feb 2030 (Divya's January test)", "2030-01-01", "2030-02-28"),
           ("Oct 2029 - Feb 2030 (five months)", "2029-10-01", "2030-02-28"),
           ("Mar 2027 - Feb 2030 (whole archive)", "0", "9")]

if __name__ == "__main__":
    cases = corpus.build()
    marks = harness.branch_lines()
    print("branch (legacy/matching_engine_2016.py:line)".ljust(46) + "".join(f"{w[0][:20]:>22s}" for w in WINDOWS))
    results = [harness.branches_hit([c for c in cases if lo <= c["statement"]["date"] <= hi]) for _, lo, hi in WINDOWS]
    sizes = [len([c for c in cases if lo <= c["statement"]["date"] <= hi]) for _, lo, hi in WINDOWS]
    for ln, b in sorted(marks.items()):
        print(f"  {b:14s} line {ln:<4d}".ljust(46) + "".join(f"{r[b]:>22d}" for r in results))
    print("  statements in window".ljust(46) + "".join(f"{n:>22d}" for n in sizes))
    print("note: a count is statements in which the branch's line ran, not decisions it made")
