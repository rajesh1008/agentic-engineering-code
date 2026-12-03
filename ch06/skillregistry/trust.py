"""Trusted publishers, their keys, signature thresholds and key revocation.

The shape follows The Update Framework's ideas (Samuel et al., 2010): trust is delegated to
named roles, each with a set of keys and a threshold, keys expire, and keys can be revoked
without re-trusting everything else."""
from dataclasses import dataclass, field
from fnmatch import fnmatch
import ed25519
from manifest import canonical, key_id

TIERS = ("first-party", "partner", "community")


@dataclass
class Key:
    public: bytes
    owner: str
    not_after: str          # ISO date; a key is unusable after it
    revoked: bool = False

    @property
    def keyid(self):
        return key_id(self.public)


@dataclass
class Publisher:
    pid: str
    tier: str
    threshold: int
    namespaces: list        # glob patterns over skill names this publisher may publish
    keyids: list = field(default_factory=list)


class TrustStore:
    def __init__(self):
        self.keys, self.publishers = {}, {}

    def add_publisher(self, pid, tier, threshold, namespaces):
        assert tier in TIERS
        self.publishers[pid] = Publisher(pid, tier, threshold, list(namespaces))

    def add_key(self, pid, public, not_after):
        k = Key(public, pid, not_after)
        self.keys[k.keyid] = k
        self.publishers[pid].keyids.append(k.keyid)
        return k.keyid

    def revoke(self, keyid):
        self.keys[keyid].revoked = True

    def in_scope(self, pid, name):
        return any(fnmatch(name, pat) for pat in self.publishers[pid].namespaces)

    def check_signatures(self, envelope, today):
        """Count valid signatures from DISTINCT, unrevoked, unexpired keys owned by the publisher.
        Returns (ok, reasons)."""
        m = envelope["manifest"]
        pid = m["publisher"]
        if pid not in self.publishers:
            return False, ["UNKNOWN_PUBLISHER"]
        pub = self.publishers[pid]
        msg = canonical(m)
        good, reasons = set(), []
        if not envelope.get("signatures"):
            return False, ["UNSIGNED"]
        for s in envelope["signatures"]:
            k = self.keys.get(s["keyid"])
            if k is None or k.owner != pid:
                reasons.append("FOREIGN_KEY")
                continue
            if not ed25519.verify(k.public, msg, bytes.fromhex(s["sig"])):
                reasons.append("BAD_SIGNATURE")
                continue
            if k.revoked:
                reasons.append("KEY_REVOKED")
                continue
            if today > k.not_after:
                reasons.append("KEY_EXPIRED")
                continue
            good.add(k.keyid)
        if len(good) < pub.threshold:
            reasons.append(f"THRESHOLD({len(good)}/{pub.threshold})")
            return False, sorted(set(reasons))
        return True, sorted(set(reasons))
