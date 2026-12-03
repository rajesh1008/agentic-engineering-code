"""Semantic Versioning 2.0.0 parsing, precedence and the range syntax the registry accepts.
Ranges: '*', exact '1.2.3', '^1.2.3', '~1.2.3', and comparator lists such as '>=2.4.0,<3.0.0'."""
import re
from functools import total_ordering

_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[0-9A-Za-z.-]+)?$")


@total_ordering
class Version:
    __slots__ = ("major", "minor", "patch", "pre", "text")

    def __init__(self, text):
        m = _RE.match(text.strip())
        if not m:
            raise ValueError(f"not a semantic version: {text!r}")
        self.major, self.minor, self.patch = (int(m.group(i)) for i in (1, 2, 3))
        self.pre = tuple(m.group(4).split(".")) if m.group(4) else ()
        self.text = text.strip()

    def _key(self):
        # SemVer 11: a pre-release sorts below its release; numeric ids below alphanumeric ones.
        pre = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in self.pre)
        return (self.major, self.minor, self.patch, 0 if self.pre else 1, pre)

    def __eq__(self, o):
        return self._key() == o._key()

    def __lt__(self, o):
        return self._key() < o._key()

    def __hash__(self):
        return hash(self._key())

    def __repr__(self):
        return self.text


def _bounds(rng):
    """Return a list of (op, Version) comparators that must all hold."""
    rng = rng.strip()
    if rng in ("*", ""):
        return []
    if rng.startswith("^"):
        v = Version(rng[1:])
        if v.major > 0:
            hi = f"{v.major + 1}.0.0"
        elif v.minor > 0:
            hi = f"0.{v.minor + 1}.0"
        else:
            hi = f"0.0.{v.patch + 1}"
        return [(">=", v), ("<", Version(hi))]
    if rng.startswith("~"):
        v = Version(rng[1:])
        return [(">=", v), ("<", Version(f"{v.major}.{v.minor + 1}.0"))]
    out = []
    for part in rng.split(","):
        m = re.match(r"^(>=|<=|>|<|=)?\s*(.+)$", part.strip())
        out.append((m.group(1) or "=", Version(m.group(2))))
    return out


def satisfies(version, rng):
    v = version if isinstance(version, Version) else Version(version)
    for op, b in _bounds(rng):
        ok = {">=": v >= b, "<=": v <= b, ">": v > b, "<": v < b, "=": v == b}[op]
        if not ok:
            return False
    # SemVer convention (as in npm): a pre-release only satisfies a range that names that same core version.
    if v.pre and not any(b.pre and (b.major, b.minor, b.patch) == (v.major, v.minor, v.patch) for _, b in _bounds(rng)):
        return False
    return True


def valid_range(rng):
    try:
        _bounds(rng)
        return True
    except (ValueError, AttributeError):
        return False
