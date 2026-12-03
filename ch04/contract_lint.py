"""Lint a task or intent contract before an agent sees it. Standard library only.

Checks the seven sections (outcome, signal, scope in, scope out, acceptance
criteria, risk surface, open questions), falsifiability of each criterion,
claim tags, defaults for open questions, and length.
Run:  python3 contract_lint.py samples/*.md
"""
import re, sys

SECTIONS = ["outcome", "signal", "scope in", "scope out",
            "acceptance criteria", "risk surface", "open questions"]
VAGUE = re.compile(r"\b(correctly|properly|works?|fast(er)?|enough|appropriate(ly)?|better|"
                   r"clean|robust|as expected|improve[sd]?|good|nice|reasonable)\b", re.I)
CHECKABLE = re.compile(r"(\d|`|\.py\b|\.csv\b|test_\w+|exactly|under \d|no test|passes unchanged)", re.I)
POINTER = re.compile(r"([\w/.-]+\.\w+(:\d+(-\d+)?)?|[A-Z]+-\d+|\b[0-9a-f]{7,40}\b)")

def parse(text):
    secs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)", line)
        if m:
            cur = m.group(1).strip().lower(); secs[cur] = []
        elif cur is not None and line.strip():
            secs[cur].append(line.strip().lstrip("-* ").strip())
    return secs

def lint(text):
    secs, issues, score = parse(text), [], 100
    for s in SECTIONS:
        if s not in secs or not secs[s]:
            issues.append(f"missing section: {s}"); score -= 10
    for c in secs.get("acceptance criteria", []):
        if VAGUE.search(c) and not CHECKABLE.search(c):
            issues.append(f"unfalsifiable criterion: {c!r}"); score -= 8
        elif c.lower().strip(". ") in ("all tests pass", "tests pass"):
            issues.append(f"criterion can pass without solving the problem: {c!r}"); score -= 6
    for s in ("outcome", "signal", "risk surface"):
        for c in secs.get(s, []):
            tag = re.match(r"^(Fact|Assumption|Constraint):", c)
            if s == "signal" and not tag:
                issues.append(f"untagged claim in {s}: {c[:60]!r}"); score -= 4
            if tag and tag.group(1) == "Fact" and not POINTER.search(c[5:]):
                issues.append(f"Fact without a pointer (really an Assumption): {c[:60]!r}"); score -= 4
            if s == "risk surface" and not POINTER.search(c):
                issues.append(f"risk names no place to look: {c[:60]!r}"); score -= 4
    for q in secs.get("open questions", []):
        if "default" not in q.lower():
            issues.append(f"open question without a default: {q[:60]!r}"); score -= 4
    words = len(text.split())
    if words > 800:
        issues.append(f"{words} words: over the ~800-word ceiling for a feature spec"); score -= 5
    return max(score, 0), words, issues

if __name__ == "__main__":
    for path in sys.argv[1:]:
        score, words, issues = lint(open(path).read())
        print(f"{path}  score {score}/100  ({words} words, {len(issues)} issues)")
        for i in issues:
            print(f"   - {i}")
        print()
