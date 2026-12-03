"""Teaching model: scoped retrieval, temporal filtering, and evidence-based abstention.

In-memory only. Principal and scope grants must be supplied by a trusted harness.
Not an authentication, persistent storage, or production authorisation implementation.
"""
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class Principal:
    tenant: str
    subject: str
    teams: frozenset[str]

@dataclass(frozen=True)
class Claim:
    tenant: str
    scope: str                  # "private:<subject>" or "team:<team>"
    key: str
    value: str
    valid_from: int             # logical UTC day in this teaching fixture
    valid_to: Optional[int]     # exclusive; None denotes open interval
    recorded_at: int
    source: str
    approved: bool
    revoked: bool = False

@dataclass(frozen=True)
class Result:
    status: str
    value: Optional[str] = None
    evidence: tuple[str, ...] = ()

def allowed(p: Principal, c: Claim) -> bool:
    if c.tenant != p.tenant:
        return False
    kind, sep, name = c.scope.partition(":")
    return bool(sep and name and (
        (kind == "private" and name == p.subject) or
        (kind == "team" and name in p.teams)))

def retrieve(principal: Principal, claims: list[Claim], key: str,
             valid_at: int, known_at: int, trusted_sources: frozenset[str]) -> Result:
    # Enforce access BEFORE candidate selection, and never expose rejected rows.
    eligible = [c for c in claims if allowed(principal, c)
                and c.key == key and c.recorded_at <= known_at
                and c.valid_from <= valid_at
                and (c.valid_to is None or valid_at < c.valid_to)
                and c.approved and not c.revoked and c.source in trusted_sources]
    if not eligible:
        return Result("ABSTAIN")
    values = {c.value for c in eligible}
    if len(values) != 1:
        return Result("CONFLICT")
    return Result("ANSWER", next(iter(values)),
                  tuple(sorted({c.source for c in eligible})))

def fixtures():
    p = Principal("Kestrel", "sam", frozenset({"payments"}))
    claims = [
        Claim("Kestrel", "team:payments", "settlement", "7820", 0, 31, 0, "ADR-1", True),
        Claim("Kestrel", "team:payments", "settlement", "7821", 31, None, 20, "ADR-2", True),
        Claim("Other", "team:payments", "settlement", "9999", 0, None, 0, "ADR-1", True),
        Claim("Kestrel", "private:meera", "settlement", "7777", 0, None, 0, "ADR-1", True),
        Claim("Kestrel", "team:payments", "settlement", "6666", 0, None, 0, "agent-note", False),
    ]
    return p, claims, frozenset({"ADR-1", "ADR-2"})

if __name__ == "__main__":
    p, claims, trust = fixtures()
    for day, cutoff in [(30, 30), (31, 30), (31, 19)]:
        print(f"valid={day} known={cutoff}: {retrieve(p, claims, 'settlement', day, cutoff, trust)}")
