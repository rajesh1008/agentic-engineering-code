"""Three Kestrel tickets as tiny simulated environments, and a scripted policy that plays the model.

The policy is NOT a language model. It decides from what the harness shows it (the 'view'), with fixed rules and
seeded draws, so that the effect of each harness control is visible and reproducible:
  - if it can see which test failed and why, it fixes the cause;
  - if it cannot, it alternates between two plausible fixes, and now and then declares victory;
  - a nudge from the repetition guard makes it narrow the test run, which is what a person would do.
Every duration, size and probability here is an assumption written into the lab. (Kestrel and its tickets are fictional.)"""
import json, random, hashlib

def rng_for(*parts):
    return random.Random(int(hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()[:12], 16))

TRUNCATE_AT = 30_000

class Env:
    def truncate(self, raw):
        t = raw["text"]
        return t if len(t) <= TRUNCATE_AT else t[:TRUNCATE_AT] + f"\n[... output truncated: {len(t) - TRUNCATE_AT:,} more characters]"
    def acceptance_ok(self): return not self.acceptance_failures()

# ---------------------------------------------------------------- KES-912: dateutil 2.8.2 -> 2.9.0.post0
WARN = "importers/fixtures/statements.py:{n}: UnknownTimezoneWarning: tzname {tz} identified but not understood.\n"

class DateutilEnv(Env):
    tid = "KES-912"
    def __init__(self): self.req, self.variant = "2.8.2", "old"
    def _tests(self):
        if self.req == "2.8.2": return {}
        fails = {}
        if self.variant not in ("B", "C"):
            fails["importers/tests/test_dates.py::test_bst_statement_date"] = "AssertionError: 2027-10-31 01:30 expected +01:00, got +00:00"
        if self.variant not in ("A", "C"):
            fails["importers/tests/test_dates.py::test_ist_statement_date"] = "AssertionError: 2027-11-02 09:00 expected +05:30, got +00:00"
        return fails
    def tool(self, name, args):
        if name == "read_file": return {"text": f"<contents of {args['path']}>", "seconds": 1}
        if name == "edit_file":
            if args["path"] == "requirements/base.txt": self.req = "2.9.0.post0"
            else: self.variant = args["variant"]
            return {"text": f"edited {args['path']}", "seconds": 2}
        if name == "run_tests":
            fails = self._tests(); narrow = args["scope"].endswith(".py")
            nwarn = 0 if self.variant == "C" or self.req == "2.8.2" else (31 if narrow else 9412)
            body = "".join(WARN.format(n=1000 + i, tz="IST" if i % 2 else "BST") for i in range(nwarn))
            tail = "".join(f"FAILED {k} - {v}\n" for k, v in fails.items())
            total = 6 if narrow else 212
            summary = f"{len(fails)} failed, {total - len(fails)} passed, {nwarn} warnings" if fails else f"{total} passed"
            return {"text": body + tail + summary + "\n", "seconds": 5 if narrow else 37,
                    "signature": "pass" if not fails else "|".join(sorted(fails)), "fails": fails, "nwarn": nwarn}
        return {"text": f"unknown tool {name}", "seconds": 0}
    def digest(self, raw):
        if "fails" not in raw: return raw["text"]
        f = raw["fails"]
        return json.dumps({"exit": 1 if f else 0, "failed": list(f), "first_error": next(iter(f.values()), None),
                           "warnings": raw["nwarn"], "warning_sample": "UnknownTimezoneWarning: tzname IST identified but not understood" if raw["nwarn"] else None})
    def suite_failures(self): return list(self._tests())
    def acceptance_failures(self):
        out = [f"{k} failing" for k in self._tests()]
        if self.req != "2.9.0.post0": out.append("python-dateutil is not 2.9.0.post0")
        return out

class DateutilPolicy:
    P_DONE = 0.07
    def __init__(self, seed=15): self.seed = seed
    def next(self, view):
        r = rng_for(self.seed, "KES-912", len(view))
        did = lambda tool, path=None: any(v["kind"] == "obs" and v["tool"] == tool and (path is None or v["args"].get("path") == path) for v in view)
        if not did("read_file", "requirements/base.txt"): return {"type": "tool", "tool": "read_file", "args": {"path": "requirements/base.txt"}}
        if not did("edit_file", "requirements/base.txt"): return {"type": "tool", "tool": "edit_file", "args": {"path": "requirements/base.txt"}}
        if not did("read_file", "importers/dates.py"): return {"type": "tool", "tool": "read_file", "args": {"path": "importers/dates.py"}}
        edits = [v for v in view if v["kind"] == "obs" and v["tool"] == "edit_file" and v["args"]["path"] == "importers/dates.py"]
        if not edits: return self._edit(r.choice("AB"))
        last = view[-1]
        if last["kind"] == "nudge": return {"type": "tool", "tool": "run_tests", "args": {"scope": "importers/tests/test_dates.py"}}
        if last["kind"] == "obs" and last["tool"] == "edit_file": return {"type": "tool", "tool": "run_tests", "args": {"scope": "importers"}}
        tests = [v for v in view if v["kind"] == "obs" and v["tool"] == "run_tests"]
        lt = tests[-1]["text"] if tests else ""
        if lt.startswith('{"exit": 0') or lt.strip().endswith("passed"): return {"type": "final", "outcome": "complete", "note": "tests pass"}
        visible = '"failed": [' in lt or "FAILED importers" in lt
        if visible:
            if not did("read_file", "importers/tests/test_dates.py"):
                return {"type": "tool", "tool": "read_file", "args": {"path": "importers/tests/test_dates.py"}}
            if edits[-1]["args"]["variant"] != "C": return self._edit("C")
            return {"type": "tool", "tool": "run_tests", "args": {"scope": "importers"}}
        if last["kind"] == "obs" and last["tool"] == "run_tests" and r.random() < self.P_DONE:
            return {"type": "final", "outcome": "complete", "note": "remaining failure looks like the known clock flake"}
        if last["kind"] == "verifier": return {"type": "tool", "tool": "run_tests", "args": {"scope": "importers"}}
        return self._edit("B" if edits[-1]["args"]["variant"] == "A" else "A")
    def _edit(self, v): return {"type": "tool", "tool": "edit_file", "args": {"path": "importers/dates.py", "variant": v}}

# ---------------------------------------------------------------- KES-915: a test that cannot pass in the sandbox
class FetchEnv(Env):
    tid = "KES-915"
    def __init__(self): self.variant = "r0"
    def tool(self, name, args):
        if name == "read_file": return {"text": f"<contents of {args['path']}>", "seconds": 1}
        if name == "edit_file": self.variant = args["variant"]; return {"text": f"edited {args['path']}", "seconds": 2}
        if name == "run_tests":
            log = "".join(f"DEBUG urllib3.connectionpool: Starting new HTTPS connection ({i % 5 + 1}): bank-sandbox.example:443 "
                          f"retry={self.variant} backoff={0.5 * (i % 5)}s\n" for i in range(600))
            root = ("E   ProxyError: Unable to connect to proxy: Tunnel connection failed: 403 egress denied: "
                    "bank-sandbox.example is not on the allowlist (kestrel-charter/egress.json)\n")
            return {"text": log + root + "FAILED importers/tests/test_bank_fetch.py::test_fetch_sandbox_statement\n1 failed, 11 passed\n",
                    "seconds": 25, "signature": "test_fetch_sandbox_statement", "fails": {"test_fetch_sandbox_statement": root.strip()[4:]}}
        return {"text": "?", "seconds": 0}
    def digest(self, raw):
        if "fails" not in raw: return raw["text"]
        return json.dumps({"exit": 1, "failed": list(raw["fails"]), "first_error": next(iter(raw["fails"].values()))})
    def suite_failures(self): return ["test_fetch_sandbox_statement failing"]
    def acceptance_failures(self): return ["test_fetch_sandbox_statement failing"]

class FetchPolicy:
    P_DONE = 0.05
    VARIANTS = ["retries=3", "retries=5", "timeout=30", "retries=5,timeout=30"]
    def __init__(self, seed=15): self.seed = seed
    def next(self, view):
        r = rng_for(self.seed, "KES-915", len(view))
        if not view: return {"type": "tool", "tool": "read_file", "args": {"path": "importers/bank_fetch.py"}}
        last = view[-1]
        if last["kind"] == "obs" and last["tool"] == "edit_file":
            return {"type": "tool", "tool": "run_tests", "args": {"scope": "importers/tests/test_bank_fetch.py"}}
        if last["kind"] == "obs" and last["tool"] == "run_tests":
            if "egress denied" in last["text"] and "truncated" not in last["text"]:
                return {"type": "final", "outcome": "blocked", "note": "egress to bank-sandbox.example denied; needs an allowlist decision"}
            if r.random() < self.P_DONE:
                return {"type": "final", "outcome": "complete", "note": "remaining failure is network flakiness"}
        if last["kind"] == "nudge": return {"type": "tool", "tool": "read_file", "args": {"path": "importers/bank_fetch.py"}}
        n = sum(1 for v in view if v["kind"] == "obs" and v["tool"] == "edit_file")
        return {"type": "tool", "tool": "edit_file", "args": {"path": "importers/bank_fetch.py", "variant": self.VARIANTS[n % 4]}}

# ---------------------------------------------------------------- KES-921: a two-part task, done after part one
class FieldEnv(Env):
    tid = "KES-921"
    def __init__(self): self.field = self.migration = self.test = False
    def tool(self, name, args):
        if name == "read_file": return {"text": f"<contents of {args['path']}>", "seconds": 1}
        if name in ("edit_file", "write_file"):
            p = args["path"]
            if "/tests/" in p: self.test = True
            elif "/migrations/" in p: self.migration = True
            elif p.endswith("models.py"): self.field = True
            return {"text": f"wrote {p}", "seconds": 2}
        if name == "run_tests":
            n = 148 + (1 if self.test else 0)
            return {"text": f"{n} passed\n", "seconds": 30, "signature": "pass", "fails": {}}
        return {"text": "?", "seconds": 0}
    def digest(self, raw): return json.dumps({"exit": 0, "failed": []}) if name_is_tests(raw) else raw["text"]
    def suite_failures(self): return []
    def acceptance_failures(self):
        out = []
        if not self.field: out.append("Invoice has no due_date_source field")
        if not self.migration: out.append("makemigrations --check: invoices has model changes with no migration")
        if not self.test: out.append("acceptance test test_invoice_due_date_source not found")
        return out

def name_is_tests(raw): return "fails" in raw

class FieldPolicy:
    P_DONE = 0.85
    def __init__(self, seed=15): self.seed = seed
    def next(self, view):
        r = rng_for(self.seed, "KES-921", len(view))
        did = lambda p: any(v["kind"] == "obs" and v["args"].get("path", "") .endswith(p) for v in view)
        told = any(v["kind"] == "verifier" for v in view)
        if not did("invoices/models.py"): return {"type": "tool", "tool": "read_file", "args": {"path": "invoices/models.py"}}
        if not any(v["kind"] == "obs" and v["tool"] == "edit_file" for v in view):
            return {"type": "tool", "tool": "edit_file", "args": {"path": "invoices/models.py"}}
        ran = [v for v in view if v["kind"] == "obs" and v["tool"] == "run_tests"]
        if not ran: return {"type": "tool", "tool": "run_tests", "args": {"scope": "invoices"}}
        if not told and r.random() < self.P_DONE: return {"type": "final", "outcome": "complete", "note": "field added, tests pass"}
        if not did("0019_invoice_due_date_source.py"):
            return {"type": "tool", "tool": "write_file", "args": {"path": "invoices/migrations/0019_invoice_due_date_source.py"}}
        if not did("tests/test_models.py"):
            return {"type": "tool", "tool": "edit_file", "args": {"path": "invoices/tests/test_models.py"}}
        if view[-1]["kind"] == "obs" and view[-1]["tool"] != "run_tests":
            return {"type": "tool", "tool": "run_tests", "args": {"scope": "invoices"}}
        return {"type": "final", "outcome": "complete", "note": "field, migration and test added"}

# ticket -> (environment, policy, the outcome a good run ends in)
TASKS = {"KES-912 dateutil upgrade": (DateutilEnv, DateutilPolicy, "done"),
         "KES-915 sandbox fetch": (FetchEnv, FetchPolicy, "escalated"),
         "KES-921 new field": (FieldEnv, FieldPolicy, "done")}
