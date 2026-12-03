"""Progressive disclosure, measured. Loads skills/ (SKILL.md with name + description front matter, optional
references/), routes twelve Kestrel tasks, and counts the tokens each strategy puts in the window. Stdlib only.

Usage: python3 skill_loader.py [--fix-descriptions]

The router is a stand-in for the model's judgement: it scores word overlap between the task and each skill's name and
description, and loads the best skill if the score reaches 2. Real models are better readers than this, but they
choose from the same evidence, the description, which is the point the script makes.
"""
import os, re, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("a an and the of to in on for with from or by is are be it its this that when one new into not any use "
           "using ledgerd kestrel code".split())
FIXED = {  # the same skills, described in the words a requester uses
    "kestrel-helpers": "Reproduce a customer's disputed balance: rebuild the ledger for one account and date range and "
                       "diff it against the customer's statement or books.",
    "change-money-path": "Change how ledgerd computes, rounds, posts or reverses money: VAT, credit notes, invoice "
                         "totals, rounding, fees. Enforces Decimal pence, single rounding, idempotent posting and a "
                         "reconciliation regression run.",
    "session-handoff": "Wrap up and hand off a long session that is repeating itself or past 40-60 percent of the "
                       "context window: write HANDOFF.md (goal, done, next step, constraints, open questions).",
}
TASKS = [  # (task, the skill a careful engineer would pick, or None)
    ("Add a parser for the new Lloyds CSV statement format version 2026-11", "add-statement-importer"),
    ("Support CAMT.053 XML statements from Wise", "add-statement-importer"),
    ("Investigate why statement line 88213 was re-paired to a different invoice", "investigate-rematch"),
    ("Matching engine failed to pair a split payment from ICICI", "investigate-rematch"),
    ("Add a nullable column to the Adjustment model with a data migration", "write-migration"),
    ("Change VAT rounding on credit notes to round per line instead of per invoice", "change-money-path"),
    ("Remove the url() deprecation from the matching app before the Django 4.2 upgrade", "django-upgrade-step"),
    ("Session is at 58 percent and repeating itself; wrap up and hand off", "session-handoff"),
    ("Customer 4471 disputes their balance for October; reproduce it", "kestrel-helpers"),
    ("Customer says Kestrel balance differs from their own books by 212.40", "kestrel-helpers"),
    ("Rename a misspelt variable in the API serializers", None),
    ("Fix the typo in the README run command", None),
]

def tokens(s):
    return max(1, len(s) // 4)

def stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) > len(suf) + 3:
            return w[: -len(suf)]
    return w

def words(s):
    return {stem(w) for w in re.findall(r"[a-z0-9.]+", s.lower().replace("-", " ")) if w not in STOP and len(w) > 2}

def load(fix):
    skills = {}
    for p in sorted(glob.glob(f"{HERE}/skills/*/SKILL.md")):
        text = open(p).read()
        meta = dict(re.findall(r"^(name|description): (.*)$", text.split("---")[1], re.M))
        if fix and meta["name"] in FIXED:
            text = text.replace(meta["description"], FIXED[meta["name"]]); meta["description"] = FIXED[meta["name"]]
        refs = {os.path.basename(r): open(r).read() for r in glob.glob(os.path.join(os.path.dirname(p), "references/*"))}
        head = f"- {meta['name']}: {meta['description']}"
        skills[meta["name"]] = dict(meta=head, body=text, refs=refs)
    return skills

def route(task, skills):
    tw = words(task)
    scored = sorted(((len(tw & words(s["meta"])), n) for n, s in skills.items()), reverse=True)
    return scored[0][1] if scored[0][0] >= 2 else None

def refs_needed(task, name, skill):
    need = []
    for r in skill["refs"]:
        if r == "camt053.md" and "camt" not in task.lower():
            continue
        need.append(r)
    return need

def main(argv):
    fix = "--fix-descriptions" in argv
    skills = load(fix)
    inline = sum(tokens(s["body"]) + sum(tokens(r) for r in s["refs"].values()) for s in skills.values())
    meta = sum(tokens(s["meta"]) for s in skills.values())
    print(f"{len(skills)} skills. Inlined into AGENTS.md: {inline:,} tokens on every turn. "
          f"Metadata only: {meta:,} tokens.")
    print(f"{'task':<58}{'loaded':<24}{'right?':<8}{'tokens':>7}")
    tot = right = 0
    for task, want in TASKS:
        got = route(task, skills)
        t = meta
        if got:
            t += tokens(skills[got]["body"]) + sum(tokens(skills[got]["refs"][r]) for r in refs_needed(task, got, skills[got]))
        ok = got == want; right += ok; tot += t
        print(f"{task[:56]:<58}{(got or '-'):<24}{'yes' if ok else 'NO':<8}{t:>7,}")
    print(f"Mean per task: {tot / len(TASKS):,.0f} tokens with progressive disclosure vs {inline:,} inlined "
          f"({1 - tot / len(TASKS) / inline:.0%} less). Routed correctly: {right} of {len(TASKS)}.")
    per = meta / len(skills)
    print(f"At 50 skills the metadata tier would cost about {per * 50:,.0f} tokens; inlining them about "
          f"{inline / len(skills) * 50:,.0f}.")

if __name__ == "__main__":
    main(sys.argv[1:])
