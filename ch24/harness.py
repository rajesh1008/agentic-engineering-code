"""Run the legacy engine on archived cases, record characterisation cases, measure which branches ran."""
import importlib, sys, json, hashlib, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "legacy"))
import matching_engine_2016 as legacy

LEGACY_FILE = os.path.abspath(legacy.__file__).replace(".pyc", ".py")

def branch_lines():
    out = {}
    with open(LEGACY_FILE) as f:
        src = f.readlines()
    for n, text in enumerate(src, 1):
        if "# B:" in text:
            out[n] = text.split("# B:")[1].strip()
    return out

def run_legacy(case):
    legacy.HABITS.clear(); legacy.HABITS.update(case["habits"])
    return legacy.match_statement(case["statement"], case["invoices"], case["customers"])

def case_key(case):
    return hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()[:16]

def record(cases, path):
    """Golden master: one JSON line per statement with the input digest and the legacy decisions."""
    with open(path, "w") as f:
        for c in cases:
            f.write(json.dumps({"key": case_key(c), "statement": c["statement"]["id"], "decisions": run_legacy(c)}) + "\n")

def branches_hit(cases):
    """Line-trace the legacy module and return {branch: count of statements in which that branch's line ran}."""
    marks = branch_lines(); hits = {b: 0 for b in marks.values()}
    seen = set()
    def tracer(frame, event, arg):
        if frame.f_code.co_filename != LEGACY_FILE:
            return None
        if event == "line" and frame.f_lineno in marks:
            seen.add(marks[frame.f_lineno])
        return tracer
    for c in cases:
        seen.clear(); sys.settrace(tracer); run_legacy(c); sys.settrace(None)
        for b in seen:
            hits[b] += 1
    return hits
