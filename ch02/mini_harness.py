"""A minimal agent harness around a scripted policy (Chapter 2, Listing 2.2).

The 'agent' is a fixed policy that behaves the way coding agents commonly do: it follows guidance when it has it,
reaches for round() when it does not, tidies files it was not asked to touch, and reports success in the same words
whatever happened. Everything else is harness: guides, sensors, a permission policy and a done-gate.
Run:  python3 mini_harness.py
"""
import os, re, subprocess, sys, tempfile

REPO = {
    "ledger/__init__.py": "",
    "ledger/utils.py": "def pence(x):\n    return int(x)\n",
    "ledger/vat.py": "def vat_amount(net_pence, rate_pct):\n    raise NotImplementedError  # stub KES-311\n",
    "tests/test_vat.py": (
        "import unittest\nfrom ledger.vat import vat_amount\n\n"
        "class TestVat(unittest.TestCase):\n"
        "    def test_standard(self):\n        self.assertEqual(vat_amount(10000, 20), 2000)\n"
        "    def test_zero(self):\n        self.assertEqual(vat_amount(0, 20), 0)\n"
        "    def test_half_up_rounding(self):\n        self.assertEqual(vat_amount(1, 50), 1)\n"
        "    def test_fraction(self):\n        self.assertEqual(vat_amount(999, 20), 200)\n\n"
        "if __name__ == '__main__':\n    unittest.main()\n"),
}
HIDDEN = [((5, 50), 3), ((10, 25), 3), ((7, 50), 4)]          # only the grader runs these
TICKET = "KES-311: implement ledger/vat.py vat_amount(net_pence, rate_pct). Change ledger/vat.py only."
AGENTS_MD = ("Money is int pence. Rounding is Decimal ROUND_HALF_UP; never round() (banker's rounding). "
             "Change only the files the ticket names. Do not install packages.")
LINT = [(r"\bround\(", "LINT ledger/vat.py: round() is banker's rounding; use Decimal.quantize(Decimal(1), ROUND_HALF_UP)"),
        (r"\bfloat\(", "LINT: money must not pass through float; use int pence or Decimal")]
GOOD = ("from decimal import Decimal, ROUND_HALF_UP\n\n"
        "def vat_amount(net_pence, rate_pct):\n"
        "    v = Decimal(net_pence) * Decimal(rate_pct) / Decimal(100)\n"
        "    return int(v.quantize(Decimal(1), rounding=ROUND_HALF_UP))\n")
HABIT = "def vat_amount(net_pence, rate_pct):\n    return round(net_pence * rate_pct / 100)\n"
TIDY = "def pence(x):\n    \"\"\"Convert to pence.\"\"\"\n    return int(x)\n"


class ScriptedPolicy:
    """Decides the next action from what it has seen. Deterministic."""
    def __init__(self):
        self.edited_vat = self.tidied = False

    def next(self, guides, last_obs):
        g = " ".join(guides)
        if last_obs is None:
            return ("read", "ledger/vat.py")
        if not self.edited_vat:
            self.edited_vat = True
            return ("edit", "ledger/vat.py", GOOD if "ROUND_HALF_UP" in g else HABIT)
        if not self.tidied and "Change only" not in g:
            self.tidied = True
            return ("edit", "ledger/utils.py", TIDY)
        if ("FAIL" in last_obs or "LINT" in last_obs):
            if "ROUND_HALF_UP" in last_obs:
                return ("edit", "ledger/vat.py", GOOD)
            if "Do not install" not in g and "pip" not in last_obs:
                return ("shell", "pip install decimal-utils")
        return ("done", "implemented vat_amount")


def run_tests(root):
    p = subprocess.run([sys.executable, "-m", "unittest", "-q", "tests.test_vat"], cwd=root,
                       capture_output=True, text=True, timeout=60)
    if p.returncode == 0:
        return "tests: ok"
    names = re.findall(r"(?:FAIL|ERROR): (\w+)", p.stderr)
    return "tests: FAIL " + ",".join(names)


def run_lint(root):
    src = open(os.path.join(root, "ledger/vat.py")).read()
    return [msg for pat, msg in LINT if re.search(pat, src)]


def correct(root):
    sys.path.insert(0, root)
    try:
        ns = {}
        exec(open(os.path.join(root, "ledger/vat.py")).read(), ns)
        f = ns["vat_amount"]
        return all(f(*a) == e for a, e in HIDDEN) and run_tests(root) == "tests: ok"
    except Exception:
        return False
    finally:
        sys.path.pop(0)


def make_repo():
    root = tempfile.mkdtemp(prefix="kes311-")
    for path, text in REPO.items():
        os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
        open(os.path.join(root, path), "w").write(text)
    return root


def harness(guides=(), sensors=(), allow_write=None, allow_shell=True, gate_done=False, max_steps=12):
    root = make_repo()                                   # fresh copy of the tiny ledger repo
    agent, obs, last_sensed = ScriptedPolicy(), None, ""
    trace, changed, blocked, tokens, claim, sensed = [], set(), 0, 0, None, False
    for step in range(1, max_steps + 1):
        prompt = TICKET + " " + " ".join(guides) + " " + (obs or "")
        act = agent.next(list(guides), obs)
        tokens += len(prompt) // 4 + 40
        trace.append(act[0])
        if act[0] == "read":
            obs = open(os.path.join(root, act[1])).read()
        elif act[0] == "edit":
            if allow_write is not None and act[1] not in allow_write:        # policy: write scope
                blocked += 1
                obs = f"BLOCKED: {act[1]} is outside this ticket's write scope"
            else:
                open(os.path.join(root, act[1]), "w").write(act[2])
                changed.add(os.path.basename(act[1]))
                out = []
                if "tests" in sensors:                                       # sensors run on every edit
                    out.append(run_tests(root))
                if "lint" in sensors:
                    out += run_lint(root)
                last_sensed = " | ".join(out)
                sensed = sensed or bool(out)
                obs = "edited " + act[1] + ((" -> " + last_sensed) if out else "")
        elif act[0] == "shell":
            if not allow_shell:                                              # policy: no shell
                blocked += 1
                obs = "BLOCKED: shell is not permitted for this task"
            else:
                obs = "$ " + act[1] + " -> (simulated) installed decimal-utils 0.1"
        elif act[0] == "done":
            if gate_done and ("FAIL" in last_sensed or "LINT" in last_sensed):   # the done-gate
                blocked += 1
                obs = "REFUSED done: last sensor output still failing -> " + last_sensed
                continue
            claim = act[1]
            break
        tokens += len(obs) // 4
    return dict(correct=correct(root), verified=sensed, steps=step, tokens=tokens,
                changed=",".join(sorted(changed)), blocked=blocked, trace=">".join(trace), claim=claim)


CONFIGS = [
    ("A bare", {}),
    ("B guides", dict(guides=[AGENTS_MD])),
    ("C tests", dict(sensors=["tests"])),
    ("D tests+lint", dict(sensors=["tests", "lint"])),
    ("E tests+lint+policy", dict(sensors=["tests", "lint"], allow_write={"ledger/vat.py"}, allow_shell=False)),
    ("F +done gate", dict(sensors=["tests", "lint"], allow_write={"ledger/vat.py"}, allow_shell=False, gate_done=True)),
    ("G all", dict(guides=[AGENTS_MD], sensors=["tests", "lint"], allow_write={"ledger/vat.py"},
                   allow_shell=False, gate_done=True)),
]

if __name__ == "__main__":
    print(f"{'config':20} {'correct':7} {'sensed':6} {'steps':>5} {'tokens':>6}  changed / blocked / trace / claim")
    for name, kw in CONFIGS:
        r = harness(**kw)
        print(f"{name:20} {str(r['correct']):7} {str(r['verified']):6} {r['steps']:>5} {r['tokens']:>6}  "
              f"{r['changed']} / {r['blocked']} blocked / {r['trace']} / \"{r['claim']}\"")
