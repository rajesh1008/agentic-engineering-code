"""Check an agent's report about code: every claim needs a file:line citation whose line contains the quoted text.
usage: python3 cite_check.py report.md [...]"""
import re, sys, os

CITE = re.compile(r'\[([\w./-]+):(\d+) "((?:[^"\\]|\\.)*)"\]')

def check(path, root="."):
    claims, out = 0, {"verified": 0, "wrong line": 0, "uncited": 0, "labelled hypothesis": 0}
    problems = []
    with open(path) as fh:
        report = fh.readlines()
    for n, text in enumerate(report, 1):
        if not text.startswith("- "):
            continue
        claims += 1
        if text.startswith("- (hypothesis)"):
            out["labelled hypothesis"] += 1; continue
        cites = CITE.findall(text)
        if not cites:
            out["uncited"] += 1; problems.append(f"  line {n}: UNCITED  {text[2:80].strip()}...")
            continue
        for f, ln, quote in cites:
            quote = quote.replace('\\"', '"')
            src = []
            if os.path.exists(os.path.join(root, f)):
                with open(os.path.join(root, f)) as fh:
                    src = fh.read().splitlines()
            ln = int(ln)
            if 1 <= ln <= len(src) and quote in src[ln - 1]:
                out["verified"] += 1
            else:
                near = [k + 1 for k, s in enumerate(src) if quote in s]
                out["wrong line"] += 1
                problems.append(f"  line {n}: WRONG LINE {f}:{ln} does not contain \"{quote}\""
                                + (f"; found at line {', '.join(map(str, near[:3]))}" if near else "; text not found in file"))
    print(f"{path}: {claims} claims  " + "  ".join(f"{k} {v}" for k, v in out.items()))
    for p in problems:
        print(p)
    return out

if __name__ == "__main__":
    for p in sys.argv[1:] or ["reports/overview_jan.md", "reports/recon_mar.md"]:
        check(p)
