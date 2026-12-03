"""An enterprise skill registry: admission, lifecycle, discovery, compatibility and resolution."""
from dataclasses import dataclass, field
import semver
from policy import evaluate, POLICY

STATE_FOR = {"ACCEPT": "approved", "HOLD": "candidate", "QUARANTINE": "quarantined"}
TRANSITIONS = {
    "candidate": {"approved", "revoked"},
    "quarantined": {"approved", "revoked"},
    "approved": {"deprecated", "revoked"},
    "deprecated": {"approved", "revoked"},
    "revoked": set(),
}
RESOLVABLE = ("approved", "deprecated")


@dataclass
class Entry:
    manifest: dict
    bundle: dict
    state: str
    history: list = field(default_factory=list)


class Registry:
    def __init__(self, trust, policy=POLICY, today="2026-12-10"):
        self.trust, self.policy, self.today = trust, policy, today
        self.skills, self.log = {}, []

    # ---- admission -------------------------------------------------------
    def latest(self, name, states=None):
        vs = [(semver.Version(v), e) for v, e in self.skills.get(name, {}).items() if states is None or e.state in states]
        return max(vs, key=lambda t: t[0])[1] if vs else None

    def publish(self, envelope, bundle):
        m = envelope["manifest"]
        prev = self.latest(m["name"])
        d = evaluate(envelope, bundle, self.trust, prev.manifest if prev else None, self.today, self.policy)
        if m["version"] in self.skills.get(m["name"], {}):
            d.status, d.reasons = "REJECT", d.reasons + ["VERSION_EXISTS(immutable)"]
        self.log.append(d)
        if d.status != "REJECT":
            self.skills.setdefault(m["name"], {})[m["version"]] = Entry(m, bundle, STATE_FOR[d.status],
                                                                       [(self.today, STATE_FOR[d.status], m["publisher"], "published")])
        return d

    # ---- lifecycle -------------------------------------------------------
    def transition(self, name, version, to, actor, reason):
        e = self.skills[name][version]
        if to not in TRANSITIONS[e.state]:
            raise ValueError(f"{name}@{version}: {e.state} -> {to} is not allowed")
        if to == "approved" and actor == e.manifest["publisher"]:
            raise ValueError("two-person rule: the publisher cannot approve its own release")
        e.history.append((self.today, to, actor, reason))
        e.state = to

    # ---- compatibility and discovery -------------------------------------
    @staticmethod
    def incompatibilities(m, host):
        why = []
        if not semver.satisfies(host["harness"], m["compat"].get("harness", "*")):
            why.append(f"harness {host['harness']} not in {m['compat']['harness']}")
        models = m["compat"].get("models", ["*"])
        if "*" not in models and host["model"] not in models:
            why.append(f"model {host['model']} not in {models}")
        miss = set(m["requires"]["permissions"]) - set(host["permissions"])
        if miss:
            why.append("host does not grant " + ",".join(sorted(miss)))
        missc = set(m["requires"]["capabilities"]) - set(host.get("capabilities", ()))
        if missc:
            why.append("host lacks " + ",".join(sorted(missc)))
        return why

    def discover(self, need, host):
        """Rank skills by coverage of the needed capabilities, keeping the newest COMPATIBLE
        resolvable version of each; report why the others were excluded."""
        need = set(need)
        hits, excluded = [], []
        for name in sorted(self.skills):
            best, last_why = None, None
            for v in sorted(self.skills[name], key=semver.Version, reverse=True):
                e = self.skills[name][v]
                if e.state not in RESOLVABLE or not (need & set(e.manifest["provides"])):
                    continue
                why = self.incompatibilities(e.manifest, host)
                if why:
                    last_why = last_why or (v, why)
                    continue
                best = e
                break
            if best:
                cov = len(need & set(best.manifest["provides"])) / len(need)
                hits.append((round(cov, 2), name, best.manifest["version"], best.state))
                if last_why:
                    excluded.append((name, *last_why))
            elif last_why:
                excluded.append((name, *last_why))
        hits.sort(key=lambda t: (-t[0], t[1]))
        return hits, excluded

    # ---- resolution ------------------------------------------------------
    def resolve(self, roots, host):
        """Backtracking resolution over (name, range) constraints. Prefers the highest approved
        version, then deprecated ones. Returns (lock, trace, explored); lock is None on conflict."""
        trace, explored = [], [0]

        def candidates(name):
            es = [(semver.Version(v), e) for v, e in self.skills.get(name, {}).items() if e.state in RESOLVABLE]
            es.sort(key=lambda t: (t[1].state == "approved", t[0]), reverse=True)
            return es

        def solve(assign, pending, cons):
            if not pending:
                return assign
            name, rest = pending[0], pending[1:]
            if name in assign:
                if all(semver.satisfies(assign[name].manifest["version"], r) for r in cons[name]):
                    return solve(assign, rest, cons)
                trace.append(f"conflict: {name}@{assign[name].manifest['version']} violates {' and '.join(cons[name])}")
                return None
            for ver, e in candidates(name):
                explored[0] += 1
                if not all(semver.satisfies(ver, r) for r in cons.get(name, ())):
                    continue
                why = self.incompatibilities(e.manifest, host)
                if why:
                    trace.append(f"skip {name}@{ver}: {why[0]}")
                    continue
                trace.append(f"try  {name}@{ver}")
                c2 = {k: list(v) for k, v in cons.items()}
                deps = e.manifest["dependencies"]
                for dn, dr in deps.items():
                    c2.setdefault(dn, []).append(dr)
                res = solve({**assign, name: e}, rest + list(deps), c2)
                if res is not None:
                    return res
                trace.append(f"back {name}@{ver}")
            trace.append(f"no remaining version of {name} works under {' and '.join(cons.get(name, ['*']))}")
            return None

        cons = {n: [r] for n, r in roots.items()}
        res = solve({}, list(roots), cons)
        if res is None:
            return None, trace, explored[0]
        lock = {n: {"version": e.manifest["version"], "digest": e.manifest["digest"], "state": e.state}
                for n, e in sorted(res.items())}
        return lock, trace, explored[0]

    def verify_lock(self, lock):
        """Re-check a lockfile at session start: present, same digest, not revoked."""
        problems = []
        for n, pin in lock.items():
            e = self.skills.get(n, {}).get(pin["version"])
            if e is None:
                problems.append(f"{n}@{pin['version']}: MISSING")
            elif e.manifest["digest"] != pin["digest"]:
                problems.append(f"{n}@{pin['version']}: DIGEST_CHANGED")
            elif e.state == "revoked":
                problems.append(f"{n}@{pin['version']}: REVOKED ({e.history[-1][3]})")
            elif e.state == "deprecated":
                problems.append(f"{n}@{pin['version']}: deprecated (warning)")
        return problems
