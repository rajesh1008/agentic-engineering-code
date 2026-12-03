"""A formal charter cascade (Lab 6B). Standard library only.

Johnson's three rules, made exact: more specific wins; locks travel; the resolved view is computed. Two additions:
ties at the same precedence are reported as AMBIGUOUS instead of being broken by file order, and numeric rules are
intervals, so a refinement (inner interval inside outer) can be told apart from a contradiction (empty intersection)
or a widening (inner interval escapes outer).
"""
from dataclasses import dataclass, field
import fnmatch

LAYERS = {"company": 0, "team": 1, "project": 2, "subtree": 3, "local": 4}   # outermost first


@dataclass(frozen=True)
class Rule:
    rid: str
    layer: str
    paths: str            # glob or comma-separated globs, e.g. "ledgerd/importers/**"
    topic: str
    value: object         # a string, or a (lo, hi) interval for numeric rules
    lock: bool = False
    copied_from: str = "" # provenance, e.g. "kestrel-charter@1.1"


def specificity(glob):
    """Literal path segments before the first wildcard: '**' -> 0, 'ledgerd/**' -> 1, 'ledgerd/posting/**' -> 2."""
    n = 0
    for seg in glob.split("/"):
        if any(ch in seg for ch in "*?["):
            break
        n += 1
    return n


def globs(rule):
    return [g.strip() for g in rule.paths.split(",")]


def matching(rule, path):
    return [g for g in globs(rule) if g == "**" or fnmatch.fnmatch(path, g)]


def applies(rule, path):
    return bool(matching(rule, path))


def key(rule, path):
    """Precedence of an unlocked rule for a path: the most specific matching glob first, then the inner layer.
    File order is deliberately absent."""
    return (max(specificity(g) for g in matching(rule, path)), LAYERS[rule.layer])


def is_interval(v):
    return isinstance(v, tuple) and len(v) == 2


def meet(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None


def resolve(rules, path, charter_versions=None):
    """Resolved view for one path: {topic: (winner, [notes])}. Deterministic in the set of rules (order-free)."""
    charter_versions = charter_versions or {}
    live = [r for r in rules if applies(r, path)]
    out = {}
    for topic in sorted({r.topic for r in live}):
        rs = sorted((r for r in live if r.topic == topic), key=lambda r: r.rid)
        notes = []
        locked = [r for r in rs if r.lock]
        if locked:
            outer = min(LAYERS[r.layer] for r in locked)                 # a lock travels inward: outermost lock wins
            top = [r for r in locked if LAYERS[r.layer] == outer]
            winner = top[0]
            if len({r.value for r in top}) > 1:
                notes.append(("AMBIGUOUS", f"locked rules {[r.rid for r in top]} disagree at the same layer"))
            for r in rs:
                if r is winner or r.value == winner.value:
                    continue
                if is_interval(r.value) and is_interval(winner.value) and meet(r.value, winner.value) == r.value:
                    notes.append(("REFINES", f"{r.rid} {r.value} lies inside locked {winner.rid} {winner.value}"))
                else:
                    notes.append(("LOCK HELD", f"{r.rid} tried to displace locked {winner.rid}; kept {winner.rid}"))
            # an interval lock is a floor/ceiling the inner rules must respect; the active rule is the tightest refinement
            if is_interval(winner.value):
                inside = [r for r in rs if is_interval(r.value) and meet(r.value, winner.value) == r.value]
                best = max(inside, key=lambda r: (key(r, path), r.rid))
                winner = best
        else:
            best = max(key(r, path) for r in rs)
            top = [r for r in rs if key(r, path) == best]
            winner = top[0]
            if len({r.value for r in top}) > 1:
                notes.append(("AMBIGUOUS", f"{[r.rid for r in top]} tie at precedence {best} with different values"))
                winner = None
            for r in rs:
                if winner is None or r is winner:
                    continue
                if is_interval(r.value) and is_interval(winner.value):
                    m = meet(r.value, winner.value)
                    if m is None:
                        notes.append(("CONTRADICTS", f"{winner.rid} {winner.value} and {r.rid} {r.value} cannot both hold"))
                    elif m == winner.value:
                        notes.append(("REFINES", f"{winner.rid} {winner.value} lies inside {r.rid} {r.value}"))
                    else:
                        notes.append(("WIDENS", f"{winner.rid} {winner.value} escapes {r.rid} {r.value}"))
                elif r.value != winner.value:
                    notes.append(("DISPLACES", f"{winner.rid} displaces {r.rid}"))
        if winner is not None and winner.copied_from:
            name, _, ver = winner.copied_from.partition("@")
            cur = charter_versions.get(name)
            if cur and _ver(ver) < _ver(cur):
                notes.append(("DRIFT", f"{winner.rid} is a copy of {winner.copied_from}; {name} is now {cur}"))
        out[topic] = (winner, notes)
    return out


def _ver(s):
    return tuple(int(x) for x in s.split("."))


def missing_declarations(required, declared):
    return [k for k in required if not declared.get(k)]
