"""The identity context bundle and the policy point (Listing 12.4). Standard library only.

A bundle says who is asking: the principals (people or portals) the work is for, the agent doing it, the
task, the session, the scopes the TASK needs, when it expires, and the session's taint. The issuer signs it
with HMAC-SHA256; every policy point verifies the signature before it reads a single field. The scopes
in the bundle only ever NARROW: the policy point intersects them with what each principal and the agent's
profile allow (looked up in its own directory, never taken from the bundle). That intersection is the
most-restrictive-scope rule. Delegation mints a child bundle whose scopes must be a subset of the parent's."""
import hmac, hashlib, json, fnmatch, time
from dataclasses import dataclass, asdict, field, replace

ISSUER_KEY = b"fictional-issuer-key-rotated-monthly"      # held by the issuer and the policy points only
DIRECTORY = json.load(open(__file__.rsplit("/", 1)[0] + "/fixture/directory.json"))
NOW = 1_779_000_000                                         # a fixed clock so the run is repeatable

@dataclass(frozen=True)
class Bundle:
    principals: tuple            # who the work is for; more than one means "act for all of them at once"
    agent: str
    task: str
    session: str
    scopes: tuple                # what this task needs, never more than the issuer granted
    expires: int
    taint: str = "clean"         # becomes "external" once the session has read content nobody at Kestrel wrote
    parent: str = ""             # the session this one was delegated from
    sig: str = ""

def _body(b: Bundle) -> bytes:
    d = asdict(b); d.pop("sig")
    return json.dumps(d, sort_keys=True, separators=(",", ":")).encode()

def sign(b: Bundle) -> Bundle:
    return replace(b, sig=hmac.new(ISSUER_KEY, _body(b), hashlib.sha256).hexdigest())

def verify(b: Bundle) -> bool:
    good = hmac.new(ISSUER_KEY, _body(b), hashlib.sha256).hexdigest()
    return hmac.compare_digest(good, b.sig)

def covered(want: str, patterns) -> bool:
    return any(fnmatch.fnmatchcase(want, p) for p in patterns)

def effective(b: Bundle, want: str) -> list:
    """Every party that must allow `want`, and which of them does not."""
    parties = [(f"principal {p}", DIRECTORY["users"].get(p, [])) for p in b.principals]
    parties += [(f"agent {b.agent}", DIRECTORY["agents"].get(b.agent, [])), ("task scopes", b.scopes)]
    return [name for name, pats in parties if not covered(want, pats)]

def decide(b: Bundle, want: str) -> tuple:
    """Return (decision, reason). Fails closed: anything unexpected is a deny."""
    try:
        if not verify(b):
            return "deny", "signature does not match: bundle altered or not from the issuer"
        if b.expires <= NOW:
            return "deny", "bundle expired"
        missing = effective(b, want)
        if missing:
            return "deny", "not allowed by " + ", ".join(missing)
        risk = DIRECTORY["risk"].get(want.rsplit(":", 1)[0], "high")    # unknown verbs count as high
        if risk == "high":
            return "ask", "high-risk action: a person approves this call (breakpoint)"
        if risk == "medium" and b.taint == "external":
            return "ask", "session has read external content: a person approves writes (breakpoint)"
        return "allow", f"{risk} risk, in scope for every party"
    except Exception as e:                                   # a bug in the check is a refusal, not a pass
        return "deny", f"policy error ({type(e).__name__})"

def delegate(parent: Bundle, agent: str, scopes: tuple, ttl: int) -> Bundle:
    """Mint a child bundle for a sub-agent. It may only narrow: scopes and lifetime."""
    if not verify(parent):
        raise PermissionError("parent bundle not valid")
    wider = [s for s in scopes if not covered(s, parent.scopes)]
    if wider:
        raise PermissionError(f"child asks for more than parent holds: {wider}")
    return sign(Bundle(parent.principals, agent, parent.task, parent.session + "/1", tuple(scopes),
                       min(parent.expires, NOW + ttl), parent.taint, parent.session))

def taint(b: Bundle) -> Bundle:
    """The harness, not the model, re-issues the bundle when the session reads external content."""
    return sign(replace(b, taint="external", sig=""))
