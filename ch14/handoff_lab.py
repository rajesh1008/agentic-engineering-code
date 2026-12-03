"""Listing 14.1: the same dispute desk with four coordination designs, on 300 synthetic disputes.
  chain      - fixed graph; each agent hands the next a prose summary of what it found (lossy)
  transcript - fixed graph; every agent sees the whole shared transcript (nothing lost; context grows; drift)
  dynamic    - principal routes each turn by the conversation (can branch); handoffs still prose summaries
  state      - principal routes each turn; specialists write typed facts with owners to one dispute record and read slices
Scripted agents: a prose summary drops each fact with p=0.12 and the receiver then ASSUMES a value (an implicit decision);
reading a long transcript misreads each fact with a probability that grows with its length; a fixed graph cannot follow a
customer's mid-thread second question. usage: python3 handoff_lab.py"""
import json
from disputes import make_disputes, u

DROP = 0.12              # chance a prose summary leaves out a given fact
ASSUME_RIGHT = 0.40      # chance an assumed value happens to be right
TOK = {"turn": 2500, "summary": 400, "transcript_per_turn": 1800, "slice": 300}


def run(d, design):
    turns = 4 + (2 if d["branch"] else 0)
    wrong, tokens, notes = False, 0, []
    if d["branch"] and design in ("chain", "transcript"):
        notes.append("branch-lost"); wrong = True          # no edge back: second question unanswered
    for f in d["decisive"]:
        owner = d["facts"][f][0]
        if design in ("chain", "dynamic"):
            hops = 2 if owner == "statement_reader" else 1     # statement -> ledger -> explainer
            for h in range(hops):
                if u("drop", d["id"], f, h) < DROP:
                    if u("assume", d["id"], f) >= ASSUME_RIGHT:
                        wrong = True; notes.append(f"assumed:{f}")
                    break
        elif design == "transcript":
            p = 0.02 * turns                                   # long shared context: misread grows with length
            if u("misread", d["id"], f) < p:
                wrong = True; notes.append(f"misread:{f}")
        elif design == "state":
            if u("stale", d["id"], f) < 0.01:                  # a fact written, then superseded and not re-read
                wrong = True; notes.append(f"stale:{f}")
    for t in range(turns):
        tokens += TOK["turn"]
        if design in ("chain", "dynamic"): tokens += TOK["summary"]
        if design == "transcript": tokens += TOK["transcript_per_turn"] * t
        if design == "state": tokens += TOK["slice"]
    return {"wrong": wrong, "tokens": tokens, "notes": notes}


def cascade(per_step, steps=10):
    return per_step ** steps


if __name__ == "__main__":
    ds = make_disputes(300)
    print(f"{len(ds)} disputes, {sum(d['branch'] for d in ds)} with a mid-thread second question")
    print(f"{'design':11} {'correct':>8} {'assumed':>8} {'misread':>8} {'branch lost':>11} {'ktok/dispute':>12}")
    rows = {}
    for design in ("chain", "transcript", "dynamic", "state"):
        rs = [run(d, design) for d in ds]
        c = lambda tag: sum(any(n.startswith(tag) for n in r["notes"]) for r in rs)
        rows[design] = {"correct": round(100 * sum(not r["wrong"] for r in rs) / len(rs), 1), "assumed": c("assumed"),
                        "misread": c("misread"), "branch_lost": c("branch-lost"),
                        "ktok": round(sum(r["tokens"] for r in rs) / len(rs) / 1000, 1)}
        r = rows[design]
        print(f"{design:11} {r['correct']:>7}% {r['assumed']:>8} {r['misread']:>8} {r['branch_lost']:>11} {r['ktok']:>12}")
    print("\nerror cascade over a 10-step handoff chain (each step right with probability p):")
    for p in (0.99, 0.95, 0.90, 0.886):
        print(f"  p={p:<5}  all ten right: {100 * cascade(p):.1f}%")
    json.dump(rows, open("handoff_out.json", "w"), indent=1)
