"""Listing 16.2: refuse to start a loop whose spec leaves a required field blank.
Fields follow Johnson's loop spec and queue spec (Harness Engineering, Ch 35). A tiny YAML-subset reader
(nested 'key: value' maps by indentation, '#' comments) keeps this stdlib-only. Run: python3 check_spec.py"""
import sys

REQUIRED = {
    "loop": ["trigger", "stop_condition.kind", "stop_condition.detail", "progress_check",
             "bounds.max_iterations", "bounds.budget_ceiling", "bounds.wall_clock",
             "fan_out.concurrency_cap", "fan_out.isolation",
             "per_iteration.dispatch_to", "per_iteration.gate", "per_iteration.verify",
             "idempotency", "kill_switch.on_spend_over", "kill_switch.on_file_outside_allowlist", "human_sample"],
    "queue": ["work_source.kind", "consumers.concurrency_cap", "consumers.isolation", "consumers.idempotent",
              "delivery.semantics", "delivery.dedup_key",
              "dead_letter.max_attempts", "dead_letter.on_exhausted", "dead_letter.who_reads_the_dlq",
              "durability.checkpoint", "durability.resume", "backpressure.max_open_prs"],
}
STOP_KINDS = {"exhausted-list", "dry-counter", "fixed-set"}

def parse(text):
    root, stack = {}, [(-1, {})]
    stack[0] = (-1, root)
    for raw in text.splitlines():
        line = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip(): continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        while stack[-1][0] >= indent: stack.pop()
        parent = stack[-1][1]
        if value.strip():
            parent[key] = value.strip().strip('"')
        else:
            parent[key] = {}; stack.append((indent, parent[key]))
    return root

def get(d, dotted):
    for part in dotted.split("."):
        if not isinstance(d, dict) or part not in d: return None
        d = d[part]
    return d if d not in ("", {}, "<>", "TODO") else None

def check(spec):
    problems = []
    for section, fields in REQUIRED.items():
        for f in fields:
            if get(spec.get(section, {}), f) is None: problems.append(f"{section}.{f} missing")
    kind = get(spec.get("loop", {}), "stop_condition.kind")
    if kind and kind not in STOP_KINDS: problems.append(f"loop.stop_condition.kind '{kind}' is not one of {sorted(STOP_KINDS)}")
    detail = (get(spec.get("loop", {}), "stop_condition.detail") or "").lower()
    if "until" in detail and "pass" in detail: problems.append("loop.stop_condition.detail reads like 'until it passes': say what happens to the item that never passes")
    return problems

if __name__ == "__main__":
    for path in sys.argv[1:] or ["specs/deps_v0.yaml", "specs/deps_v1.yaml"]:
        problems = check(parse(open(path).read()))
        print(f"{path}: {'REFUSED' if problems else 'OK'} ({len(problems)} problem{'s' if len(problems) != 1 else ''})")
        for p in problems: print(f"  - {p}")
