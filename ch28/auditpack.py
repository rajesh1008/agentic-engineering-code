"""Listing 28.4: answering a third-party audit of twelve months of changes to the statement import path.

For each change the auditor asks: who is accountable (a person), which agent did the work, who reviewed it, what
evidence of review exists, and which policy it was checked against. This lab generates a synthetic year of changes
(13 Jan 2030 - 12 Jan 2031) through five channels, scores what Kestrel's records could answer as they stood on
Mon 13 Jan 2031, then what they could answer after three weeks of reconstruction (charter history, gateway ledger,
registry audit table). Synthetic data, seed 2028; Kestrel Ledger is an illustrative case. Standard library only.
"""
import random
from datetime import date, timedelta
from rulepack import policy_at

START, END = date(2030, 1, 13), date(2031, 1, 12)
LEDGER_FROM = date(2030, 8, 23)      # Rahul's usage ledger (Ch26) records session -> launcher -> ticket from here
FLAG_LOG_DAYS = 90                   # the flag service kept 90 days of history
PEOPLE = ["tom", "divya", "anjali", "rahul", "priyanka", "sam"]
CHANNELS = [  # (name, share)
    ("interactive PR", 0.52), ("factory dark merge", 0.17), ("deps loop PR", 0.07),
    ("person-only PR", 0.06), ("config outside PR", 0.18)]
FIELDS = ["accountable person", "agent identity", "reviewers", "evidence of review", "policy version"]


def changes(n=214, seed=2028):
    rng = random.Random(seed)
    out = []
    for k in range(n):
        r, acc = rng.random(), 0
        for ch, share in CHANNELS:
            acc += share
            if r < acc:
                break
        day = START + timedelta(days=rng.randrange((END - START).days + 1))
        c = {"id": f"IMP-{k + 1:03d}", "day": day, "channel": ch}
        if ch == "interactive PR":
            c["launcher"] = rng.choice(["divya", "divya", "tom", "anjali", "priyanka"])
            others = [p for p in ["tom", "anjali", "priyanka", "divya"] if p != c["launcher"]]
            weighted = others + (["tom", "tom"] if "tom" in others else [])     # Tom reviews most of the import path
            first = c["launcher"] if rng.random() < 0.22 else rng.choice(weighted)
            c["approvers"] = [first] + ([rng.choice([p for p in others if p != first])] if rng.random() < 0.35 else [])
            c["explain_back"] = rng.random() < 0.30
        elif ch == "factory dark merge":
            c["launcher"], c["approvers"], c["sampled"] = None, [], rng.random() < 0.10
        elif ch == "deps loop PR":
            c["launcher"], c["approvers"] = None, [rng.choice(["rahul", "anjali"])]
        elif ch == "person-only PR":
            c["launcher"] = rng.choice(PEOPLE[:4])
            c["approvers"] = [rng.choice([p for p in PEOPLE[:4] if p != c["launcher"]])]
        else:
            c["what"] = rng.choice(["format registry row", "format registry row", "format registry row",
                                    "feature flag", "bank endpoint"])
            c["by_agent"] = c["what"] == "format registry row" and rng.random() < 0.6
            c["launcher"] = "sam" if c["by_agent"] else rng.choice(["sam", "rahul", "priyanka"])
            c["approvers"] = []
        out.append(c)
    return out


def answer(c, reconstructed):
    """Return field -> 'exact' | 'inferred' | 'none' for one change."""
    ch, a = c["channel"], {}
    ledger = c["day"] >= LEDGER_FROM
    if ch == "interactive PR":
        a["accountable person"] = "exact" if (ledger and reconstructed) else "inferred" if reconstructed else "none"
        a["agent identity"] = "exact"                         # GitHub App per session since May 2027 (Ch12)
        a["reviewers"] = "exact"
        a["evidence of review"] = "exact" if c["explain_back"] else "inferred"   # approval with no recorded reasoning
    elif ch == "factory dark merge":
        a["accountable person"] = "exact" if reconstructed else "none"          # line owner named in factory policy
        a["agent identity"] = "exact"
        a["reviewers"] = "none"                                                  # by design: gates, no person
        a["evidence of review"] = "exact"                                        # provenance trail (Ch19): checks run
    elif ch == "deps loop PR":
        a["accountable person"] = "exact" if reconstructed else "none"          # loop owner from agent record (Ch27)
        a["agent identity"] = "exact"
        a["reviewers"] = "exact"
        a["evidence of review"] = "inferred"
    elif ch == "person-only PR":
        a["accountable person"] = a["reviewers"] = "exact"
        a["agent identity"] = "exact"                                            # 'none used' is an answer
        a["evidence of review"] = "inferred"
    else:
        recent = (END - c["day"]).days <= FLAG_LOG_DAYS
        if c["what"] == "format registry row":
            a["accountable person"] = "exact" if reconstructed else "inferred"   # registry audit table: service account
            a["agent identity"] = "exact" if reconstructed else "none"
        else:
            a["accountable person"] = "exact" if (c["what"] == "bank endpoint" or recent) else "none"
            a["agent identity"] = "exact" if (c["what"] == "bank endpoint" or recent) else "none"
        a["reviewers"] = a["evidence of review"] = "none"
    if ch == "factory dark merge":
        a["policy version"] = "exact"                                            # trail recorded the charter commit
    elif ch == "config outside PR":
        a["policy version"] = "none"
    else:
        a["policy version"] = "inferred" if reconstructed else "none"
    return a


def table(cs, reconstructed):
    rows = {f: {"exact": 0, "inferred": 0, "none": 0} for f in FIELDS}
    for c in cs:
        for f, v in answer(c, reconstructed).items():
            rows[f][v] += 1
    return rows


def findings(cs):
    f = {}
    f["launcher approved own agent's PR"] = sum(1 for c in cs if c["channel"] == "interactive PR"
                                                and c["launcher"] in c["approvers"])
    f["  of which the launcher was the only approver"] = sum(1 for c in cs if c["channel"] == "interactive PR"
                                                             and c["approvers"] == [c["launcher"]])
    f["config changes outside change control"] = sum(1 for c in cs if c["channel"] == "config outside PR")
    f["  of which made by an agent"] = sum(1 for c in cs if c.get("by_agent"))
    f["dark merges with no person in review"] = sum(1 for c in cs if c["channel"] == "factory dark merge")
    f["  of which sampled next morning"] = sum(1 for c in cs if c.get("sampled"))
    appr = [p for c in cs for p in c.get("approvers", [])]
    top = max(set(appr), key=appr.count)
    f[f"approvals by the most frequent approver ({top})"] = f"{appr.count(top)} of {len(appr)}"
    return f


def main():
    cs = changes()
    print(f"Changes to the statement import path, {START} to {END}: {len(cs)}")
    for ch, _ in CHANNELS:
        print(f"  {ch:<20} {sum(1 for c in cs if c['channel'] == ch):>4}")
    for label, rec in [("as the records stood on Mon 13 Jan 2031", False),
                       ("after reconstruction, Fri 7 Feb 2031", True)]:
        print()
        print(f"Can we answer the auditor's five questions? ({label})")
        print(f"  {'field':<20} {'exact':>6} {'inferred':>9} {'none':>6}")
        for f, v in table(cs, rec).items():
            print(f"  {f:<20} {v['exact']:>6} {v['inferred']:>9} {v['none']:>6}")
    print()
    print("Findings the sample raises")
    for k, v in findings(cs).items():
        print(f"  {k:<48} {v}")
    print()
    print("Charter release in force for three sample changes (inferred from charter history)")
    for c in [x for x in cs if x["channel"] == "interactive PR"][:3]:
        v, how = policy_at("ledgerd", c["day"])
        print(f"  {c['id']} merged {c['day']}: kestrel-charter {v}")


if __name__ == "__main__":
    main()
