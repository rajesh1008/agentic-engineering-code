"""A small, dependency-free mutation tester for the Chapter 4 gate lab.

Generates first-order mutants of a module with Python's ast module, runs a gate
against each, and reports which mutants the gate kills. Mutation operators follow
the classic families (relational, arithmetic, logical, unary, constant, statement deletion)
described in Jia and Harman's survey; this is a teaching tool, not a replacement for
mutmut, cosmic-ray or PIT.
"""
import ast
import copy
import signal
import types
from dataclasses import dataclass

CMP_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt,
            ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
            ast.In: ast.NotIn, ast.NotIn: ast.In}
BIN_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult}
BOOL_SWAP = {ast.And: ast.Or, ast.Or: ast.And}


@dataclass(frozen=True)
class Mutant:
    index: int
    operator: str
    line: int
    description: str


def _sites(tree):
    """Yield (node, operator, description) for every mutation site, in a stable order."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for j, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    yield node, ("cmp", j), f"{type(op).__name__} -> {CMP_SWAP[type(op)].__name__}"
        elif isinstance(node, ast.BinOp) and type(node.op) in BIN_SWAP:
            yield node, ("bin",), f"{type(node.op).__name__} -> {BIN_SWAP[type(node.op)].__name__}"
        elif isinstance(node, ast.BoolOp) and type(node.op) in BOOL_SWAP:
            yield node, ("bool",), f"{type(node.op).__name__} -> {BOOL_SWAP[type(node.op)].__name__}"
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            yield node, ("int",), f"constant {node.value} -> {node.value + 1}"
        elif isinstance(node, ast.If):
            yield node, ("negate",), "negate if-condition"
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.Not)):
            yield node, ("unary",), f"drop unary {type(node.op).__name__}"
        elif isinstance(node, (ast.Raise, ast.Continue)):
            yield node, ("delete",), f"delete {type(node).__name__.lower()} statement"


def _apply(node, kind):
    if kind[0] == "cmp":
        node.ops[kind[1]] = CMP_SWAP[type(node.ops[kind[1]])]()
    elif kind[0] == "bin":
        node.op = BIN_SWAP[type(node.op)]()
    elif kind[0] == "bool":
        node.op = BOOL_SWAP[type(node.op)]()
    elif kind[0] == "int":
        node.value = node.value + 1
    elif kind[0] == "negate":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)


class _Deleter(ast.NodeTransformer):
    def __init__(self, target):
        self.target = target

    def generic_visit(self, node):
        super().generic_visit(node)
        return node

    def visit(self, node):
        if node is self.target:
            return ast.copy_location(ast.Pass(), node)
        return super().visit(node)


class _Replacer(ast.NodeTransformer):
    def __init__(self, target, replacement):
        self.target, self.replacement = target, replacement

    def visit(self, node):
        if node is self.target:
            return self.replacement
        return super().visit(node)


def mutants(source):
    """Yield (Mutant, mutated source) for every first-order mutant of source."""
    base = ast.parse(source)
    count = sum(1 for _ in _sites(base))
    for i in range(count):
        tree = copy.deepcopy(base)
        node, kind, desc = list(_sites(tree))[i]
        line = getattr(node, "lineno", 0)
        if kind[0] == "delete":
            tree = _Deleter(node).visit(tree)
        elif kind[0] == "unary":
            tree = _Replacer(node, node.operand).visit(tree)
        else:
            _apply(node, kind)
        ast.fix_missing_locations(tree)
        yield Mutant(i, kind[0], line, desc), ast.unparse(tree)


def load(source, name="mutant"):
    mod = types.ModuleType(name)
    exec(compile(source, f"<{name}>", "exec"), mod.__dict__)
    return mod


class _Timeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise _Timeout()


def run(source, gate, run_gate, timeout_s=2):
    """Return a list of (Mutant, killed: bool, reason). A crash or timeout counts as killed."""
    results = []
    use_alarm = hasattr(signal, "SIGALRM")
    for mutant, src in mutants(source):
        if use_alarm:
            old = signal.signal(signal.SIGALRM, _alarm)
            signal.alarm(timeout_s)
        try:
            mod = load(src)
            passed, failing = run_gate(mod, gate)
            results.append((mutant, not passed, failing or "survived"))
        except _Timeout:
            results.append((mutant, True, "timeout"))
        except Exception as exc:  # does not even import
            results.append((mutant, True, f"load error: {type(exc).__name__}"))
        finally:
            if use_alarm:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old)
    return results
