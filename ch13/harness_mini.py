"""A miniature, deterministic model of Kestrel's harness for ablation and optimisation labs (Chapter 13).

Nothing here is learned and no model is called. A *task* is a synthetic ticket with exposure flags (does it touch a
money path, add a migration, read third-party docs...). For each kind of defect a task is exposed to, a scripted agent
introduces the defect with a base probability for the model version, reduced by the GUIDES the harness loads. Every
SENSOR or GATE then gets one chance, in layer order, to catch it, with a fixed recall. A catch costs rework (more in
later layers); a defect nobody catches before the human reviewer may still be caught there; one that passes the
reviewer escapes to main.

Random numbers are drawn per (task, kind, control) from a hash, so two configurations see the same "luck" and the
difference between them is the effect of the configuration alone (common random numbers).
"""
import hashlib, random, json, os
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))

# Base chance per exposed task that the agent introduces each kind of defect, by model version.
# m2 is "the July model": better at generic engineering, no better at Kestrel's own conventions.
BASE = {
    "m1": {"money_write": .30, "rounding": .22, "migration": .18, "layer_leak": .16, "tool_contract": .25,
           "ambiguity": .28, "injection": .35, "style": .40},
    "m2": {"money_write": .27, "rounding": .21, "migration": .06, "layer_leak": .07, "tool_contract": .09,
           "ambiguity": .14, "injection": .30, "style": .10},
}
EXPOSURE = {"money_write": "posting", "rounding": "money", "migration": "migration", "layer_leak": "imports",
            "tool_contract": "tool", "ambiguity": "ambiguous", "injection": "external_doc", "style": "any"}
LAYERS = ["session", "post-edit", "pre-commit", "CI", "review-agent", "pre-merge"]
# rework cost when a defect is caught at a layer: (extra tokens, extra minutes of elapsed time)
REWORK = {"session": (3000, 3), "post-edit": (4000, 4), "pre-commit": (6000, 6), "CI": (14000, 40),
          "review-agent": (9000, 60), "pre-merge": (9000, 90), "human": (12000, 300)}
FIX_OK = {"session": .97, "post-edit": .96, "pre-commit": .95, "CI": .92, "review-agent": .90, "pre-merge": .90, "human": .85}
HUMAN_RECALL = .35   # a tired reviewer at the end of the line, for every kind


@dataclass
class Control:
    name: str
    kind: str                 # guide | sensor | gate
    layer: str                # where it acts (guides: "session")
    when: str = "any"         # task flag that makes it load / run ("any" = always)
    tokens: int = 0           # tokens it adds to context per turn while loaded (guides) or per run (agents)
    seconds: int = 0          # wall-clock it adds each time it runs
    per_edit: bool = False    # runs after every edit (post-edit hooks) rather than once per task
    reduces: dict = field(default_factory=dict)   # kind -> multiplier on the chance of introducing it
    catches: dict = field(default_factory=dict)   # kind -> recall


def kestrel_controls():
    """Sixteen of Kestrel's controls in July 2027: the expensive ones, and the ones nobody could vouch for."""
    C = Control
    return [
        C("AGENTS.md (root)", "guide", "session", tokens=775, reduces={"ambiguity": .85, "style": .8}),
        C("rules/money.md", "guide", "session", when="money", tokens=1400, reduces={"money_write": .55, "rounding": .5}),
        C("skill: add-statement-importer", "guide", "session", when="importer", tokens=2100,
          reduces={"rounding": .7, "migration": .7, "injection": .8}),
        C("glossary", "guide", "session", tokens=300, reduces={"ambiguity": .9}),
        C("plan: 'Decisions I need'", "guide", "session", when="ambiguous", tokens=600, seconds=150,
          reduces={"ambiguity": .35}),
        C("KL007 lint", "sensor", "post-edit", when="posting", seconds=2, per_edit=True, catches={"money_write": .93}),
        C("ruff on every edit (2025 hook)", "sensor", "post-edit", seconds=9, per_edit=True, catches={"style": 1.0}),
        C("reconcile_diff --sample 40", "sensor", "post-edit", when="money", seconds=90,
          catches={"rounding": .80, "money_write": .40}),
        C("fitness function", "gate", "pre-commit", seconds=4, catches={"layer_leak": .90}),
        C("ruff + format (pre-commit)", "gate", "pre-commit", seconds=3, catches={"style": 1.0}),
        C("heroku deploy-target check", "gate", "pre-commit", seconds=1, catches={"deploy_target": .99}),
        C("DB grant: ledgerd_posting", "gate", "CI", when="posting", catches={"money_write": 1.0}),
        C("reconciliation suite + test_icici_charge", "gate", "CI", when="money", seconds=0, catches={"rounding": .60}),
        C("makemigrations --check", "gate", "CI", when="migration", catches={"migration": .95}),
        C("contract_gate", "gate", "CI", when="tool", catches={"tool_contract": .85}),
        C("reviewer agent", "sensor", "review-agent", when="money", tokens=1800, seconds=120,
          catches={"rounding": .30, "layer_leak": .30, "ambiguity": .25, "tool_contract": .30}),
        C("diff scan (sensitive surfaces)", "gate", "pre-merge", seconds=25, catches={"injection": .90}),
    ]


def u(*key):
    h = hashlib.sha256(":".join(map(str, key)).encode()).hexdigest()
    return int(h[:13], 16) / float(1 << 52)


def make_tasks(n, seed, mix=None):
    """Synthetic tickets. mix overrides the probability of each flag."""
    p = {"money": .45, "posting": .30, "migration": .25, "imports": .40, "tool": .20, "ambiguous": .35,
         "importer": .20, "external_doc": .10}
    p.update(mix or {})
    out = []
    for i in range(n):
        tid = f"{seed}-{i:03d}"
        flags = {"any"} | {f for f, q in p.items() if u("flag", tid, f) < q}
        if "posting" in flags: flags.add("money")
        if "importer" in flags and u("doc", tid) < .5: flags.add("external_doc")
        out.append({"tid": tid, "flags": sorted(flags), "edits": 8 + int(u("edits", tid) * 30)})
    return out


def loaded(c, flags):
    return c.when == "any" or c.when in flags


def run_task(task, controls, model="m1", extra_rules=None, bloat_tokens=0, force=()):
    """One ticket through the harness. Returns a dict of outcomes and costs."""
    flags = set(task["flags"]); tid = task["tid"]
    always = sum(c.tokens for c in controls if c.kind == "guide" and loaded(c, flags)) + bloat_tokens
    tokens = 38000 + 22 * always
    minutes = 30.0
    for c in controls:
        if c.kind != "guide" and loaded(c, flags):
            minutes += c.seconds * (task["edits"] if c.per_edit else 1) / 60
            tokens += c.tokens
        elif c.kind == "guide" and loaded(c, flags):
            minutes += c.seconds / 60
    # long always-on context dilutes every instruction a little (illustrative "context rot" term)
    rot = 1 + max(0, always - 6000) / 12000
    res = {"tid": tid, "introduced": [], "caught": [], "escaped": [], "failed": False, "fires": {}}
    for kind, base in BASE[model].items():
        if EXPOSURE[kind] not in flags and kind not in force:
            continue
        p = base * rot
        for c in controls:
            if c.kind == "guide" and loaded(c, flags) and kind in c.reduces:
                p *= c.reduces[kind]
        for k2, mult in (extra_rules or {}).items():
            if k2 == kind: p *= mult
        if kind not in force and u("intro", tid, kind) >= p:
            continue
        res["introduced"].append(kind)
        caught_at = None
        for layer in LAYERS:
            for c in controls:
                if c.kind == "guide" or c.layer != layer or not loaded(c, flags):
                    continue
                if kind in c.catches and u("catch", tid, kind, c.name) < c.catches[kind]:
                    caught_at = (layer, c.name); break
            if caught_at: break
        if not caught_at and u("human", tid, kind) < HUMAN_RECALL:
            caught_at = ("human", "human reviewer")
        if caught_at:
            layer, name = caught_at
            res["fires"][name] = res["fires"].get(name, 0) + 1
            t, m = REWORK[layer]; tokens += t; minutes += m
            res["caught"].append((kind, layer, name))
            if u("fix", tid, kind) >= FIX_OK[layer]:
                res["failed"] = True
        else:
            res["escaped"].append(kind)
    res["tokens"] = tokens; res["minutes"] = minutes
    res["passed"] = not res["failed"] and not res["escaped"]
    return res


def evaluate(tasks, controls, model="m1", **kw):
    rs = [run_task(t, controls, model, **kw) for t in tasks]
    n = len(rs)
    fires = {}
    for r in rs:
        for k, v in r["fires"].items(): fires[k] = fires.get(k, 0) + v
    return {"n": n, "pass": sum(r["passed"] for r in rs) / n,
            "escaped_per_100": 100 * sum(len(r["escaped"]) for r in rs) / n,
            "escaped_kinds": sorted({k for r in rs for k in r["escaped"]}),
            "tokens": sum(r["tokens"] for r in rs) / n, "minutes": sum(r["minutes"] for r in rs) / n,
            "fires": fires, "runs": rs}
