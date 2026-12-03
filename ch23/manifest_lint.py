"""Listing 23.1: a pre-deployment lint for agent workloads on Kubernetes (Chapter 23).

Reads the manifests in a directory (a YAML subset: maps, lists of maps or scalars, inline [a, b], '---' documents)
and applies the checklist Kestrel adopted after 13 November 2029. Sources for each rule are in the chapter:
Kubernetes CronJob/Job/Pod docs (concurrencyPolicy defaults to Allow; backoffLimit defaults to 6; grace defaults to
30 s), Biswas Ch9's pre-deployment checklist (secrets, cheap probes, scaling signal, graceful shutdown, egress), and
Kestrel's own incident. Usage: python3 manifest_lint.py manifests/before manifests/after"""
import os
import sys


def scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip('"') for x in v[1:-1].split(",") if x.strip()]
    if v.lstrip("-").isdigit():
        return int(v)
    return v.strip('"')


def parse(text):
    """Indentation-based reader for the subset Kestrel's manifests use."""
    docs = []
    for chunk in text.split("\n---"):
        lines = [l.rstrip() for l in chunk.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        if lines:
            docs.append(_block(lines, 0, len(lines), len(lines[0]) - len(lines[0].lstrip()))[0])
    return docs


def _block(lines, i, end, indent):
    if lines[i].strip().startswith("- "):
        out = []
        while i < end and len(lines[i]) - len(lines[i].lstrip()) == indent and lines[i].strip().startswith("- "):
            body = lines[i].strip()[2:]
            if ":" in body and not body.startswith("["):
                fake = " " * (indent + 2) + body
                j = i + 1
                while j < end and len(lines[j]) - len(lines[j].lstrip()) > indent:
                    j += 1
                item, _ = _block([fake] + lines[i + 1:j], 0, j - i, indent + 2)
                out.append(item); i = j
            else:
                out.append(scalar(body)); i += 1
        return out, i
    out = {}
    while i < end and len(lines[i]) - len(lines[i].lstrip()) == indent:
        key, _, val = lines[i].strip().partition(":")
        if val.strip():
            out[key] = scalar(val); i += 1
        else:
            child = len(lines[i + 1]) - len(lines[i + 1].lstrip()) if i + 1 < end else indent
            out[key], i = _block(lines, i + 1, end, child) if child > indent else ({}, i + 1)
    return out, i


def g(d, path, default=None):
    for p in path.split("."):
        if isinstance(d, list):
            d = d[int(p)] if p.isdigit() and int(p) < len(d) else None
        elif isinstance(d, dict):
            d = d.get(p)
        if d is None:
            return default
    return d


def lint(docs):
    found = []
    by_kind = {}
    for d in docs:
        by_kind.setdefault(d.get("kind"), []).append(d)
    egress_apps = {g(n, "spec.podSelector.matchLabels.app") for n in by_kind.get("NetworkPolicy", [])}
    for d in docs:
        kind, name, ann = d.get("kind"), g(d, "metadata.name"), g(d, "metadata.annotations", {})
        add = lambda rule, msg: found.append((kind, name, rule, msg))
        if kind == "CronJob":
            s = d["spec"]
            if s.get("concurrencyPolicy", "Allow") == "Allow":
                add("C1", "concurrencyPolicy is Allow (the default): runs may overlap; use Forbid, or a service with a lease")
            if "startingDeadlineSeconds" not in s:
                add("C2", "no startingDeadlineSeconds: after >100 missed schedules the controller stops starting jobs")
            if "timeZone" not in s:
                add("C3", "no timeZone: the schedule is read in the controller's zone, not the crontab's")
            if "kestrel.io/idempotent" not in ann:
                add("C4", "no idempotency statement: a CronJob may create two Jobs for one schedule (docs)")
            if g(s, "jobTemplate.spec.backoffLimit") is None:
                add("C5", "backoffLimit unset (default 6): Kubernetes becomes another retry layer around the loop")
            if g(s, "jobTemplate.spec.activeDeadlineSeconds") is None:
                add("C6", "no activeDeadlineSeconds: a stuck run holds its slot (and, with Forbid, blocks the next)")
        if kind == "Deployment":
            spec = g(d, "spec.template.spec", {})
            c = g(spec, "containers.0", {})
            app = g(d, "spec.template.metadata.labels.app")
            rp = g(c, "readinessProbe.httpGet.path")
            if not rp:
                add("D1", "no readiness probe")
            elif not rp.startswith("/healthz"):
                add("D1", f"readiness probe {rp} exercises the model: it fails when the vendor is slow and costs tokens")
            if not g(c, "livenessProbe"):
                add("D2", "no liveness probe: a hung loop is never restarted")
            turn = int(ann.get("kestrel.io/max-turn-seconds", 0) or 0)
            grace = spec.get("terminationGracePeriodSeconds", 30)
            if not turn:
                add("D3", "no kestrel.io/max-turn-seconds: cannot check the grace period against a turn")
            elif grace < turn + 10:
                add("D3", f"grace {grace} s < longest turn {turn} s + 10: rollouts cut model calls mid-turn")
            if not g(c, "lifecycle.preStop"):
                add("D4", "no preStop drain: sessions are killed, not checkpointed, on rollout")
            for e in c.get("env", []) or []:
                if any(t in e.get("name", "") for t in ("KEY", "TOKEN", "SECRET")) and "value" in e:
                    add("D5", f"{e['name']} is a literal value: use secretKeyRef")
            if app not in egress_apps:
                add("D6", "no egress NetworkPolicy for this app")
        if kind == "HorizontalPodAutoscaler":
            mt = g(d, "spec.metrics.0.type"); mn = g(d, "spec.metrics.0.pods.metric.name") or g(d, "spec.metrics.0.external.metric.name") or ""
            if mt == "Resource":
                add("H1", "scales on CPU: agent pods wait on the model, CPU stays low")
            if "inflight" in mn and "kestrel.io/admission-limit" not in ann:
                add("H2", f"scales on {mn} with no admission limit: when the model slows, in-flight rises and the "
                          "autoscaler adds load to a dependency that is already failing")
    return found


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        docs = []
        for f in sorted(os.listdir(folder)):
            if f.endswith(".yaml"):
                docs += parse(open(os.path.join(folder, f)).read())
        found = lint(docs)
        print(f"{folder}: {len(docs)} objects, {len(found)} findings")
        for kind, name, rule, msg in found:
            print(f"  {rule} {kind}/{name}: {msg}")
