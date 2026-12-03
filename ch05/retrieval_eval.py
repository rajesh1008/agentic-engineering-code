"""Score fetch strategies on what they put in the window: recall, precision and tokens. Stdlib only.

grep   : the agent's own lexical search (the regex it would type), over everything
index  : TF-IDF cosine top-k over everything, a stdlib stand-in for an embedding index
by-source: grep for code, index top-2 for wiki prose (match the strategy to what the source is made of)
fallback: grep first; only when it finds nothing, ask the index for two candidates
Run: python3 retrieval_eval.py
"""
import json, math, re
from collections import Counter

DOCS = json.load(open("corpus.json"))
QUERIES = [  # (question, regex the agent would grep for, relevant doc ids)
    ("where is quantize defined, which rounding mode", r"def quantize", ["code:ledgerd/posting/money.py"]),
    ("what registers the hsbc_2026_07 importer", r"hsbc_2026_07",
     ["code:ledgerd/importers/registry.py", "code:ledgerd/importers/hsbc/hsbc_2026_07.py"]),
    ("how many times do posting tasks retry", r"max_retries", ["code:ledgerd/tasks/posting.py"]),
    ("where is the rematch tolerance used", r"REMATCH_TOLERANCE",
     ["code:ledgerd/matching/tolerances.py", "code:ledgerd/matching/rematch.py"]),
    ("why must the bulk rematch never post an adjustment twice", r"post(ed)? twice|double.post",
     ["wiki:Why the bulk re-match must never post twice (Jan 2026)"]),
    ("how do we handle a disputed payment that the bank takes back", r"disputed",
     ["wiki:Chargebacks and payment reversals"]),
    ("why is VAT rounded per line", r"VAT.*(per line|line level)",
     ["wiki:VAT rounding policy (decided 2021)", "code:ledgerd/posting/vat.py"]),
    ("how does the auth middleware check a session", r"class \w*Auth\w*Middleware", ["code:ledgerd/accounts/auth.py"]),
]

def words(t):
    return re.findall(r"[a-z0-9]+", t.lower().replace("_", " "))

N = len(DOCS); DF = Counter(w for t in DOCS.values() for w in set(words(t)))
def vec(t):
    tf = Counter(words(t)); return {w: c * math.log(1 + N / DF.get(w, 1)) for w, c in tf.items()}
VECS = {d: vec(t) for d, t in DOCS.items()}
def cos(a, b):
    num = sum(a[w] * b.get(w, 0) for w in a)
    return num / (math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values())) or 1)

def grep(rx, pool):
    return [d for d in pool if re.search(rx, DOCS[d], re.I)][:8]
def index(q, pool, k):
    qv = vec(q); return [d for d, _ in sorted(((d, cos(qv, VECS[d])) for d in pool), key=lambda x: -x[1])[:k]]

CODE = [d for d in DOCS if d.startswith("code:")]; WIKI = [d for d in DOCS if d.startswith("wiki:")]
STRATS = {
    "grep (agentic search)": lambda q, rx: grep(rx, DOCS),
    "index top-8": lambda q, rx: index(q, DOCS, 8),
    "index top-3": lambda q, rx: index(q, DOCS, 3),
    "by source: grep code + index wiki top-2": lambda q, rx: grep(rx, CODE) + index(q, WIKI, 2),
    "grep first, index top-2 only on a miss": lambda q, rx: grep(rx, DOCS) or index(q, DOCS, 2),
}

def main(verbose=False):
    print(f"{len(DOCS)} documents ({len(CODE)} code, {len(WIKI)} wiki), {len(QUERIES)} questions\n")
    print(f"{'strategy':<42}{'recall':>7}{'precision':>10}{'tokens/q':>9}{'misses':>8}")
    for name, f in STRATS.items():
        R = P = T = 0; missed = []
        for i, (q, rx, rel) in enumerate(QUERIES, 1):
            got = f(q, rx)
            hit = len(set(got) & set(rel))
            R += hit / len(rel); P += hit / len(got) if got else 0
            T += sum(len(DOCS[d]) // 4 for d in got)
            if hit < len(rel):
                missed.append(f"q{i}")
        n = len(QUERIES)
        print(f"{name:<42}{R / n:>7.0%}{P / n:>10.0%}{T / n:>9.0f}  {','.join(missed) or '-'}")
    q, rx, rel = QUERIES[7]
    print(f"\nq8 '{q}', index top-3 returned:")
    for d in index(q, DOCS, 3):
        print(f"   {'RELEVANT ' if d in rel else 'distractor'} {d}")

if __name__ == "__main__":
    main()
