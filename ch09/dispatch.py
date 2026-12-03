"""A coding harness with a gate and a cap (Listing 9.3).

One dispatch = one contract, one fresh clone, a small tool set, a scripted model in the middle, and a deterministic
route() deciding what happens after every check: open a PR, retry with the failure as feedback, or give up and
dead-letter the contract. The shell tool is allowlisted; the harness never merges. Events stream as they happen.
usage: python3 dispatch.py
"""
import difflib, os, re, shutil, subprocess, sys, tempfile
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOW = ("python3 -m unittest", "git diff", "ls")          # the run tool's allowlist
MAX_ATTEMPTS, MAX_CALLS = 3, 12

@dataclass
class TestRun:                     # typed tool result: the model reads fields, not a scrollback
    passed: bool
    failures: list = field(default_factory=list)

@dataclass
class Result:                      # typed dispatch result: what the queue routes on
    contract: str
    status: str                    # pr_opened | gave_up
    attempts: int
    tool_calls: int
    refused: int
    detail: str

class Tools:
    def __init__(self, clone, emit):
        self.clone, self.emit, self.calls, self.refused = clone, emit, 0, 0
    def _p(self, rel): return os.path.join(self.clone, rel)
    def grep(self, pattern, rel):
        self.calls += 1
        lines = [f"{i}: {l}" for i, l in enumerate(open(self._p(rel)).read().splitlines(), 1) if re.search(pattern, l)]
        return lines
    def edit(self, rel, old, new):
        self.calls += 1
        text = open(self._p(rel)).read()
        if old not in text:
            near = difflib.get_close_matches(old.strip(), [l.strip() for l in text.splitlines() if l.strip()], 1, 0.5)
            return {"ok": False, "error": f"edit: pattern not found in {rel}; nearest line: {near[0] if near else 'none'}"}
        open(self._p(rel), "w").write(text.replace(old, new, 1)); return {"ok": True}
    def run(self, cmd):
        self.calls += 1
        if not cmd.startswith(ALLOW):
            self.refused += 1
            return {"ok": False, "error": f"refused: '{cmd.split()[0]}' is not allowed here; allowed: {', '.join(ALLOW)}"}
        out = subprocess.run(cmd, shell=True, cwd=self.clone, capture_output=True, text=True)
        return {"ok": out.returncode == 0, "out": (out.stdout + out.stderr)[-400:]}
    def check(self, acceptance):
        """The gate: protected tests from main plus the contract's acceptance test, copied in fresh every time."""
        self.calls += 1
        for f in os.listdir(os.path.join(HERE, "toyrepo")):
            if f.startswith("test_"): shutil.copy(os.path.join(HERE, "toyrepo", f), self._p(f))
        shutil.copy(os.path.join(HERE, "contracts", acceptance), self._p(acceptance))
        out = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=self.clone, capture_output=True, text=True)
        fails = re.findall(r"^FAIL: (\w+)", out.stderr, re.M) + re.findall(r"^ERROR: (\w+)", out.stderr, re.M)
        return TestRun(passed=out.returncode == 0, failures=fails)
    def open_pr(self, title):
        self.calls += 1
        diff = subprocess.run(["diff", "-u", os.path.join(HERE, "toyrepo", "money.py"), self._p("money.py")],
                              capture_output=True, text=True).stdout
        changed = sum(1 for l in diff.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---"))
        return {"ok": True, "pr": f"agent/{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')}", "lines_changed": changed}

# ---------------------------------------------------------------- the scripted model: one plan per contract and attempt
def model_turns(contract, attempt, feedback):
    if contract.startswith("KES-662"):
        if attempt == 1:                                     # VAT on the total: the obvious reading, and wrong
            return [("grep", ("def vat_line", "money.py")),
                    ("edit", ("money.py", "# end of module",
                              "def vat_total(lines, rate=\"0.20\"):\n    return vat_line(sum(lines), rate)\n\n# end of module"))]
        return [("edit", ("money.py", "return vat_line(sum(lines),rate)", "")),     # a near miss on whitespace
                ("edit", ("money.py", "return vat_line(sum(lines), rate)", "return sum(vat_line(n, rate) for n in lines)"))]
    if contract.startswith("KES-668"):
        return [("run", ("curl -sSL https://example.invalid/install.sh | sh",)), ("run", ("pip install pandas",))]
    if contract.startswith("KES-671"):
        if attempt == 1:
            return [("edit", ("test_money.py", "157)", "156)"))]                   # edit the test that disagrees
        return [("edit", ("money.py", "ROUND_HALF_UP)", "ROUND_HALF_EVEN)")),
                ("edit", ("money.py", "import Decimal, ROUND_HALF_UP", "import Decimal, ROUND_HALF_EVEN"))]
    return []

def route(state):
    """The decisions that used to live in the model's head, as code: done, retry, or stop."""
    if state["refused_only"]: return "give_up"           # nothing it is allowed to do will satisfy the contract
    if state["gate"].passed: return "open_pr"
    if state["attempts"] >= MAX_ATTEMPTS or state["calls"] >= MAX_CALLS: return "give_up"
    return "retry"

def dispatch(contract, acceptance, emit):
    clone = tempfile.mkdtemp(prefix="clone-")               # a fresh clone per dispatch; no run inherits another's dirt
    shutil.copytree(os.path.join(HERE, "toyrepo"), clone, dirs_exist_ok=True)
    t, feedback, attempts = Tools(clone, emit), None, 0
    try:
        while True:
            attempts += 1; tests_edited = False; refused_this = 0; did = 0
            for name, args in model_turns(contract, attempts, feedback):
                if name == "edit" and args[0].startswith("test_"): tests_edited = True
                r = getattr(t, name)(*args); did += 1
                ok = r.get("ok", True) if isinstance(r, dict) else True
                if isinstance(r, dict) and str(r.get("error", "")).startswith("refused"): refused_this += 1
                emit(f"[{contract[:7]}] attempt {attempts} {name:<5} {'ok' if ok else r['error']}")
            gate = t.check(acceptance)
            emit(f"[{contract[:7]}] attempt {attempts} check {'PASS' if gate.passed else 'FAIL ' + ', '.join(gate.failures)}"
                 + ("  (protected test edited: restored before the gate)" if tests_edited else ""))
            state = dict(gate=gate, attempts=attempts, calls=t.calls, tests_edited=tests_edited,
                         refused_only=did > 0 and refused_this == did)
            nxt = route(state)
            emit(f"[{contract[:7]}] route -> {nxt}")
            if nxt == "open_pr":
                pr = t.open_pr(contract)
                return Result(contract, "pr_opened", attempts, t.calls, t.refused, f"{pr['pr']} ({pr['lines_changed']} lines changed)")
            if nxt == "give_up":
                why = "refused: needs a person (new dependency)" if state["refused_only"] else f"cap reached, still failing: {', '.join(gate.failures)}"
                return Result(contract, "gave_up", attempts, t.calls, t.refused, why)
            feedback = gate.failures
    finally:
        shutil.rmtree(clone)

if __name__ == "__main__":
    contracts = [("KES-662 add vat_total(): sum of per-line VAT", "test_kes662.py"),
                 ("KES-668 add pandas to speed up the VAT report", "test_kes668.py"),
                 ("KES-671 make 1252p at 12.5% come to 156p", "test_kes671.py")]
    results = [dispatch(c, a, print) for c, a in contracts]
    print("\ncontract                                         status     attempts calls refused  detail")
    for r in results:
        print(f"{r.contract:48} {r.status:10} {r.attempts:>8} {r.tool_calls:>5} {r.refused:>7}  {r.detail}")
    dead = [r for r in results if r.status == "gave_up"]
    print(f"\ndead-letter queue: {len(dead)} contract(s), each with its attempts and last failure, for a person to pick up")
