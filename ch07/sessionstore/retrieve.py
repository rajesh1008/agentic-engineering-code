"""Four ways to answer a question from long-term memory, on the same store.

  similarity           BM25 over the append-only log of every assertion ever written; answer with the top hit
  similarity+recency   the same, plus a recency weight 2^(-age/half_life) on record time
  bitemporal           resolve the question to a subject, then ask the store what held at the asked date
  bitemporal+abstain   the same, but abstain when the subject match is weak or nothing held at that date

BM25 is the Robertson/Sparck Jones ranking function with the usual k1 = 1.2, b = 0.75. Tokens are lower-case
words; context cost is estimated as ceil(characters / 4), a common rule of thumb, not a tokenizer.
"""
import math
import re
from datetime import date

STOP = set("a an the of to on for in is are was were do does did what which who how when at by with from and or "
           "it its be as that this our we us".split())


def toks(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def cost_tokens(text):
    return math.ceil(len(text) / 4)


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.docs = [toks(d) for d in docs]
        self.k1, self.b = k1, b
        self.N = len(docs)
        self.avg = sum(map(len, self.docs)) / max(1, self.N)
        self.df = {}
        for d in self.docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1

    def idf(self, t):
        n = self.df.get(t, 0)
        return math.log(1 + (self.N - n + 0.5) / (n + 0.5))

    def score(self, query, i):
        d = self.docs[i]
        s = 0.0
        for t in set(toks(query)):
            f = d.count(t)
            if f:
                s += self.idf(t) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg))
        return s

    def rank(self, query):
        return sorted(((self.score(query, i), i) for i in range(self.N)), key=lambda x: (-x[0], x[1]))


def days(a, b):
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def render(row, desc):
    return f"{desc[row['subject']]}: {row['value']} (from {row['valid_from']})"


def answer_similarity(corpus, desc, q, today, k=3, half_life=None):
    """corpus: list of dicts with subject, value, valid_from, recorded_at (one per assertion, never edited)."""
    rows = corpus
    docs = [render(r, desc) for r in rows]
    bm = BM25(docs)
    ranked = bm.rank(q["text"])
    if half_life is not None:
        top = max(s for s, _ in ranked) or 1.0
        ranked = sorted(((s / top + 2.0 ** (-days(today, rows[i]["recorded_at"]) / half_life), i) for s, i in ranked),
                        key=lambda x: (-x[0], x[1]))
    hits = [i for _, i in ranked[:k]]
    return rows[hits[0]]["value"], sum(cost_tokens(docs[i]) for i in hits)


def resolve_subject(store, tenant, desc, text):
    subs = store.subjects(tenant)
    bm = BM25([desc[s] for s in subs])
    ranked = bm.rank(text)
    (s1, i1), (s2, _) = ranked[0], ranked[1]
    return subs[i1], s1, s1 - s2


def answer_bitemporal(store, tenant, desc, q, today, tau=None):
    subj, s1, margin = resolve_subject(store, tenant, desc, q["text"])
    if tau is not None and s1 < tau:
        return None, 0
    when = q.get("as_of", today)
    hit = store.as_of(tenant, subj, when)
    if hit is None:
        return None, 0
    line = f"{desc[subj]}: {hit['value']} (valid {hit['valid_from']} to {hit['valid_to']}; {hit['who']}; event {hit['prov']})"
    return hit["value"], cost_tokens(line)


def evaluate(strategy, store, tenant, desc, questions, today, corpus=None, **kw):
    """Returns dict(correct, wrong, abstained, tokens, per_question)."""
    out = {"correct": 0, "wrong": 0, "abstained": 0, "tokens": 0, "rows": []}
    for q in questions:
        if strategy == "similarity":
            a, t = answer_similarity(corpus, desc, q, today)
        elif strategy == "similarity+recency":
            a, t = answer_similarity(corpus, desc, q, today, half_life=kw.get("half_life", 30))
        elif strategy == "bitemporal":
            a, t = answer_bitemporal(store, tenant, desc, q, today)
        elif strategy == "bitemporal+abstain":
            a, t = answer_bitemporal(store, tenant, desc, q, today, tau=kw["tau"])
        else:
            raise ValueError(strategy)
        if a is None:
            verdict = "correct" if q["answer"] is None else "abstained"
            if q["answer"] is not None:
                out["abstained"] += 1
            else:
                out["correct"] += 1
        elif a == q["answer"]:
            verdict = "correct"
            out["correct"] += 1
        else:
            verdict = "wrong"
            out["wrong"] += 1
        out["tokens"] += t
        out["rows"].append((q["id"], q["kind"], verdict, a))
    return out
