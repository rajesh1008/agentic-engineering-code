"""Listing 7.4: four ways to remember three months of agent sessions, asked the same 60 questions.

The history is synthetic and seeded: decisions, corrections and session chatter about Kestrel's codebase from
September to December 2026, written to an append-only log (history.jsonl). Some facts change later (superseded);
some questions ask about things nobody ever recorded. Strategies:
  summary  - a rolling compaction summary capped at 40 lines (what survives repeated summarising)
  similar  - top-k bag-of-words similarity over every logged line (a stand-in for embedding retrieval)
  grep     - regular-expression search over the append-only log, newest match wins
  notes    - a curated store: a write policy (decisions and corrections only, with a source), one current record
             per subject and field (supersession), read by field through the glossary, abstain if absent
"""
import json, math, random, re
from collections import Counter

rng = random.Random(603)
SUBJECTS = ["lloyds importer", "wise importer", "icici importer", "revolut importer", "matching tolerance",
            "vat rounding", "credit note import", "bank charge", "partial payment", "overpayment credit",
            "remittance group", "audit entry", "rematch command", "posting reversal", "migration check",
            "test command", "lint command", "celery retry", "statement parser", "currency check"]
FIELDS = ["rule", "owner", "command", "file", "threshold"]
SYNONYM = {"matching": "pairing", "importer": "parser", "rematch": "re-pair", "credit": "refund"}
DAYS = [f"2026-{m:02d}-{d:02d}" for m in (9, 10, 11, 12) for d in range(1, 29, 3)][:36]

def value(s, f, v): return f"{s.replace(' ', '_')}.{f}.v{v}"

facts, log = {}, []
for i, s in enumerate(SUBJECTS):
    for f in rng.sample(FIELDS, 3):                                   # 60 stored (subject, field) pairs
        d = rng.randrange(0, 24)
        facts[(s, f)] = [(DAYS[d], value(s, f, 1))]
        log.append({"day": DAYS[d], "kind": "decision", "subject": s, "field": f, "value": value(s, f, 1),
                    "source": rng.choice(["Tom", "Anjali", "Sam", "Priyanka", "Divya"])})
changed = rng.sample(sorted(facts), 15)
for k in changed:                                                    # 15 facts superseded later
    d = rng.randrange(DAYS.index(facts[k][0][0]) + 2, 36)
    facts[k].append((DAYS[d], value(k[0], k[1], 2)))
    log.append({"day": DAYS[d], "kind": "correction", "subject": k[0], "field": k[1], "value": value(*k, 2),
                "source": "Tom"})
for _ in range(540):                                                 # chatter: true at the time, useless later
    s = rng.choice(SUBJECTS)
    log.append({"day": rng.choice(DAYS), "kind": "observation", "subject": s, "field": rng.choice(FIELDS),
                "value": f"ran tests near {s}, {rng.randrange(1, 300)} passed", "source": "agent"})
log.sort(key=lambda r: r["day"])
with open("history.jsonl", "w") as fh:
    for r in log: fh.write(json.dumps(r) + "\n")

def line(r): return f"{r['day']} {r['kind']} {r['subject']} {r['field']}: {r['value']} ({r['source']})"
def toks(s): return max(1, len(s) // 4)

stored = [k for k in facts if k not in changed]
never = [(s, f) for s in SUBJECTS for f in FIELDS if (s, f) not in facts]
Q = [(k, "stored") for k in rng.sample(stored, 30)] + [(k, "changed") for k in changed] + \
    [(k, "never") for k in rng.sample(never, 15)]
def phrase(k):                                                       # one question in four uses a synonym
    s = k[0]
    if rng.random() < 0.25:
        for a, b in SYNONYM.items(): s = s.replace(a, b)
    return f"what is the current {k[1]} for the {s}?"
QUESTIONS = [(phrase(k), k, t) for k, t in Q]

# 1. rolling summary: every compaction keeps the 40 most recent decision-like lines, nothing older
summary = [line(r) for r in log if r["kind"] != "observation"][-40:]
def ask_summary(q, k):
    hits = [l for l in summary if f" {k[0]} {k[1]}:" in l]
    return (hits[-1].split(": ")[1].split(" (")[0] if hits else None), toks("\n".join(summary))

# 2. similarity over every line
def bag(s): return Counter(w for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 2)
IDX = [(bag(line(r)), r) for r in log]
def cos(a, b):
    n = sum(a[w] * b[w] for w in a); return n / (math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values())) or 1)
def ask_similar(q, k):
    top = sorted(IDX, key=lambda x: cos(bag(q), x[0]), reverse=True)[:3]
    return top[0][1]["value"], sum(toks(line(r)) for _, r in top)

# 3. grep over the append-only log: the agent greps the words of the question, newest match wins
def ask_grep(q, k):
    s, f = re.search(r"current (\w+) for the (.+)\?", q).group(2, 1)
    pat = re.compile(rf"\b{re.escape(s)} {f}:")
    hits = [r for r in log if pat.search(line(r))][-20:]            # newest 20 matches, chatter included
    keep = [r for r in hits if r["kind"] != "observation"]          # the model reads them and ignores chatter
    return (keep[-1]["value"] if keep else None), sum(toks(line(r)) for r in hits) or 8

# 4. curated notes: write policy + supersession + glossary; 2% of records were filed under the wrong field
NOTES = {}
for r in log:
    if r["kind"] in ("decision", "correction") and r["source"]:
        key = (r["subject"], r["field"])
        if rng.random() < 0.02: key = (r["subject"], rng.choice([f for f in FIELDS if f != r["field"]]))
        NOTES[key] = r                                               # newer statement supersedes older
GLOSSARY = {b: a for a, b in SYNONYM.items()}
def ask_notes(q, k):
    s, f = re.search(r"current (\w+) for the (.+)\?", q).group(2, 1)
    for b, a in GLOSSARY.items(): s = s.replace(b, a)
    r = NOTES.get((s, f)); return (r["value"] if r else None), (toks(line(r)) if r else 0) + 12

print(f"{len(log)} logged lines ({sum(r['kind'] != 'observation' for r in log)} decisions/corrections); "
      f"60 questions: 30 stored, 15 changed later, 15 never recorded\n")
RES = {}
print(f"{'strategy':<9}{'correct':>8}{'stale':>7}{'invented':>10}{'abstained':>11}{'  (on never)':<13}{'tokens/q':>9}")
for name, fn in (("summary", ask_summary), ("similar", ask_similar), ("grep", ask_grep), ("notes", ask_notes)):
    c = st = inv = ab = abn = tk = 0
    for q, k, t in QUESTIONS:
        ans, n = fn(q, k); tk += n
        if t == "never":
            if ans is None: ab += 1; abn += 1
            else: inv += 1
        elif ans is None: ab += 1
        elif ans == facts[k][-1][1]: c += 1
        elif any(ans == v for _, v in facts[k]): st += 1
        else: inv += 1
    RES[name] = {"correct": c, "stale": st, "invented": inv, "abstained": ab, "tokens": round(tk / 60)}
    print(f"{name:<9}{c:>8}{st:>7}{inv:>10}{ab:>11}{f'  ({abn}/15)':<13}{tk / 60:>9.0f}")
json.dump(RES, open("memory_out.json", "w"), indent=1)
