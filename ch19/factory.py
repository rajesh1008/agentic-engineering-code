"""Shared pieces for the Chapter 19 labs: a YAML-subset reader, the oversight ladder, approval chains,
and the gate checks the lights-on policy runs before a merge. Standard library only.

Everything here is a teaching stand-in for Kestrel's `kflow` factory (fictional). Field names follow
Johnson, Harness Engineering, Ch 57 (lights-out readiness policy) and Ch 58 (autonomy ladder, approvals)."""

LEVELS = ["L0", "L1", "L2", "L3", "L4"]          # manual, assisted, supervised, autonomous, dark
LEVEL_NAMES = {"L0": "manual", "L1": "assisted", "L2": "supervised", "L3": "autonomous", "L4": "dark"}
ROLE_RANK = {"developer": 1, "platform": 2, "admin": 3}


# ---------------------------------------------------------------- a tiny YAML subset
def _scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip('"') for x in v[1:-1].split(",") if x.strip()]
    if v.isdigit():
        return int(v)
    return v.strip('"')


class _Pending(dict):
    """Becomes a list if only '- ' items arrive, otherwise a dict."""
    def append(self, item):
        self.setdefault("__items__", []).append(item)


def _resolve(node):
    if isinstance(node, dict):
        if set(node.keys()) == {"__items__"}:
            return node["__items__"]
        if not node:
            return {}
        return {k: _resolve(v) for k, v in node.items()}
    return node


def parse_yaml(text):
    """Nested maps by indentation, '- item' lists of scalars, inline [a, b] lists, '#' comments."""
    root = {}
    stack = [(-1, root)]
    for raw in text.splitlines():
        if raw.lstrip().startswith("#"):
            continue
        line = raw.split(" #")[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if s.startswith("- "):
            parent.append(_scalar(s[2:]))
            continue
        key, _, value = s.partition(":")
        if value.strip():
            parent[key] = _scalar(value)
        else:
            parent[key] = _Pending()
            stack.append((indent, parent[key]))
    return _resolve(root)


def get(d, dotted):
    for part in dotted.split("."):
        if not isinstance(d, dict) or part not in d:
            return None
        d = d[part]
    if d in ("", {}, [], None) or (isinstance(d, str) and d.startswith("<")):
        return None
    return d


# ---------------------------------------------------------------- the oversight ladder (Johnson Ch 58)
def approval_required(level, step, gated_steps, brake_on=False):
    """The whole oversight decision as one pure function."""
    if brake_on:
        return True                              # the brake drops every process to L0
    if level in ("L0", "L1"):
        return True
    if level == "L2":
        return step in gated_steps
    return False                                 # L3 notifies out of band, L4 does not wait


def chain_satisfied(chain, signatures, min_role):
    """chain: ordered list of required roles. signatures: list of (principal, role).
    Each slot needs a DISTINCT principal holding at least the slot's role, and no signer below the floor."""
    if len(signatures) < len(chain):
        return False, f"{len(signatures)} of {len(chain)} slots signed"
    used = set()
    for slot, (who, role) in zip(chain, signatures):
        if who in used:
            return False, f"{who} signed twice (double-hatting)"
        if ROLE_RANK[role] < ROLE_RANK[slot]:
            return False, f"{who} ({role}) cannot fill a {slot} slot"
        used.add(who)
    if max(ROLE_RANK[r] for _, r in signatures) < ROLE_RANK[min_role]:
        return False, f"no signer at or above the floor ({min_role})"
    return True, "chain complete"


def gate_wait(answered_after_h, sla_h):
    """A gate nobody answers escalates; silence past the SLA reads as denial, never consent."""
    if answered_after_h is None or answered_after_h > sla_h:
        return "denied (timeout; escalated)"
    return "answered"


# ---------------------------------------------------------------- the lights-on merge gates
SHARED = ("importers/dates.py", "importers/base.py", "importers/registry.py", "requirements/")


def gates_for(item, runner_profiles, policy):
    """Return a list of (gate, verdict, reason). A verdict of 'refuse' stops a dark merge."""
    out = []
    prof = runner_profiles.get(item["runner"], {})
    if prof.get("sandbox") != policy["sandbox_profile"]:
        out.append(("sandbox-attestation", "refuse",
                    f"runner {item['runner']} has no sandbox attestation; session refused to start"))
        return out                               # fail closed: nothing else runs
    if item.get("hung_call_s") is not None:
        t = policy["external_call_timeout_s"]
        out.append(("external-call-timeout", "refuse",
                    f"call to {item['hung_target']} cut at {t} s x{policy['max_attempts']} -> dead letter"))
        return out
    if item.get("interrupt"):
        out.append(("interrupt", "block", f"task blocked on interrupt: {item['interrupt']}"))
        return out
    shared = [f for f in item["files"] if f.startswith(SHARED)]
    if shared:
        out.append(("shared-surface", "refuse", "touches " + ", ".join(shared) + " -> morning verdict"))
    if item.get("new_dependency"):
        out.append(("dependency-change", "refuse", f"adds {item['new_dependency']} -> 2 approvals (Ch12/Ch16)"))
    rec = item.get("reconciliation")
    if rec is not None:
        bad = rec["diffs"]
        out.append(("reconciliation-attestation", "refuse" if bad else "pass",
                    f"{rec['statements']} statements re-imported, {bad} differ"))
    out.append(("ci", "pass" if item["ci_green"] else "refuse", "unit + contract tests"))
    return out
