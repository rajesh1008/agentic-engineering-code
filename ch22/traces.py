"""Load spans (JSONL) into trees; helpers shared by the analyser, waste finder and monitors."""
import csv
import json
from collections import defaultdict
from datetime import datetime

from desk_sim import from_ns

CH14_KEEP = {"gen_ai.agent.name", "gen_ai.conversation.id", "kestrel.dispute.id",
             "kestrel.customer.id", "kestrel.session", "service.name"}


def load(path="work_traces/spans.jsonl", level="full"):
    spans = [json.loads(line) for line in open(path)]
    if level == "ch14":
        # what Kestrel's traces held from October 2027: names, IDs, times, agent, fact events
        for s in spans:
            s["attributes"] = {k: v for k, v in s["attributes"].items() if k in CH14_KEEP}
            s["events"] = [e for e in s["events"] if e["name"].startswith("kestrel.fact")
                           or e["name"].startswith("kestrel.checker")]
    return spans


class Forest:
    def __init__(self, spans):
        self.by_id = {s["span_id"]: s for s in spans}
        self.children = defaultdict(list)
        for s in spans:
            if s["parent_span_id"]:
                self.children[s["parent_span_id"]].append(s)
        self.roots = [s for s in spans if not s["parent_span_id"]]
        self.agent_of = {}
        for r in self.roots:
            self._walk(r, None)

    def _walk(self, s, agent):
        if s["name"].startswith("invoke_agent"):
            agent = s["attributes"].get("gen_ai.agent.name", s["name"].split(" ", 1)[1])
        self.agent_of[s["span_id"]] = agent or "workflow"
        for c in self.children[s["span_id"]]:
            self._walk(c, agent)

    def descendants(self, s):
        for c in self.children[s["span_id"]]:
            yield c
            yield from self.descendants(c)

    def exclusive_s(self, s):
        own = s["end_ns"] - s["start_ns"]
        return (own - sum(c["end_ns"] - c["start_ns"] for c in self.children[s["span_id"]])) / 1e9


def dur_s(s):
    return (s["end_ns"] - s["start_ns"]) / 1e9


def start(s) -> datetime:
    return from_ns(s["start_ns"])


def disputes(path="work_traces/disputes.csv"):
    out = []
    for r in csv.DictReader(open(path)):
        r["opened"] = datetime.fromisoformat(r["opened"])
        r["explained"] = datetime.fromisoformat(r["explained"])
        out.append(r)
    return out


PERIODS = [("baseline 18-22 Jun", datetime(2029, 6, 18), datetime(2029, 6, 23)),
           ("incident 2-13 Jul", datetime(2029, 7, 2), datetime(2029, 7, 14))]


def in_period(t, p):
    return p[1] <= t < p[2]


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]
