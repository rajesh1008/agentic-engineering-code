"""Listing 7.2: a handoff is a contract with the next session. Check it before the session is allowed to end.

usage: python3 check_handoff.py <handoff.md> <repo>
"""
import json, re, subprocess, sys

SECTIONS = ["Goal", "Done", "In progress", "Decisions", "Next", "Verify", "Least sure about"]
VAGUE = r"\b(nearly|mostly|most tests|a few|should be|basically|almost|good progress)\b"

def check(path, repo):
    text, fails = open(path).read(), []
    heads = re.findall(r"^## (.+)$", text, re.M)
    missing = [s for s in SECTIONS if not any(h.startswith(s) for h in heads)]
    if missing: fails.append(f"missing sections: {', '.join(missing)}")
    body = lambda s: next((b for h, b in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S)
                           if h.startswith(s)), "")
    for ln in body("Done").splitlines():
        sha = re.search(r"\b([0-9a-f]{7,40})\b", ln)
        if ln.startswith("- ") and not sha:
            fails.append(f"done item without a commit: {ln[2:40]}")
        elif sha and subprocess.run(["git", "-C", repo, "cat-file", "-e", sha.group(1) + "^{commit}"],
                                    capture_output=True).returncode:
            fails.append(f"commit not in repo: {sha.group(1)}")
    for ln in body("Decisions").splitlines():
        if ln.startswith("- ") and not re.search(r"\(([A-Z][a-z]+ [A-Z][a-z]+), \d{1,2} \w+ 20\d\d\)", ln):
            fails.append(f"decision without who and when: {ln[2:40]}")
    if body("Verify") and "`" not in body("Verify"):
        fails.append("verify section has no runnable command")
    try:
        known = {f["id"] for f in json.load(open(f"{repo}/feature_list.json"))}
        for fid in set(re.findall(r"\bF\d\d\b", text)) - known: fails.append(f"unknown feature id: {fid}")
    except FileNotFoundError:
        fails.append("repo has no feature_list.json")
    for m in sorted(set(re.findall(VAGUE, text, re.I))): fails.append(f"claim without evidence: '{m}'")
    return fails

if __name__ == "__main__":
    for p in sys.argv[1:-1]:
        f = check(p, sys.argv[-1])
        print(f"{p}: {'PASS' if not f else 'FAIL (%d)' % len(f)}")
        for x in f: print("   -", x)
