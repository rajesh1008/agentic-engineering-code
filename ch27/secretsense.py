"""Listing 27.2: a secret sensor for agent diffs, transcripts and logs.

Three detectors, run alone and together, over a synthetic month of agent
transcripts with planted secrets and plenty of harmless high-entropy text
(lockfile hashes, UUIDs, commit SHAs, base64 fixtures).

Token formats are invented for the Kestrel case and generated at run time,
so the source file contains nothing that looks like a real credential.
"""
import base64
import binascii
import math
import random
import re
import string

ALNUM = string.ascii_letters + string.digits

FORMATS = {   # known formats issued by Kestrel's own systems (invented)
    "kgate workload key": re.compile(r"\bkg_live_[A-Za-z0-9]{32}\b"),
    "GitHub App token":   re.compile(r"\bghs_[A-Za-z0-9]{36}\b"),
    "Postgres URL with password": re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]{6,}@"),
    "private key block":  re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "bearer header":      re.compile(r"(?i)authorization:\s*bearer\s+[A-Za-z0-9._-]{20,}"),
}
ASSIGN = re.compile(r"(?i)\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASS)[A-Z0-9_]*)\s*[=:]\s*['\"]?([^\s'\"]{12,})")
SAFE_CONTEXT = re.compile(r"--hash=sha256:|\bcommit [0-9a-f]{40}\b|\b[0-9a-f]{8}-[0-9a-f]{4}-")


def entropy(s):
    counts = {c: s.count(c) for c in set(s)}
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


def tok(rng, n, alphabet=ALNUM):
    return "".join(rng.choice(alphabet) for _ in range(n))


def corpus(seed=2730):
    """Return (lines, set of indices that truly contain a secret)."""
    rng = random.Random(seed)
    lines, secret_idx = [], set()
    canaries = [f"kg_live_{tok(rng, 32)}" for _ in range(3)]   # planted in the vault
    benign = [
        lambda: f"    --hash=sha256:{tok(rng, 64, '0123456789abcdef')}",
        lambda: f"commit {tok(rng, 40, '0123456789abcdef')}",
        lambda: f"trace_id={tok(rng, 8, '0123456789abcdef')}-{tok(rng, 4, '0123456789abcdef')}-4a1b-9c2d-{tok(rng, 12, '0123456789abcdef')}",
        lambda: f"fixture_b64 = \"{tok(rng, 44, ALNUM + '+/')}\"",
        lambda: "TOKEN_TTL_SECONDS = 3600",
        lambda: "PASSWORD_MIN_LENGTH: 12 characters",
        lambda: f"$ pytest matching/tests -q  # {rng.randint(200, 900)} passed",
        lambda: "Reading ledgerd/importers/camt053.py",
    ]
    planted = [
        lambda: f"export KGATE_KEY=kg_live_{tok(rng, 32)}",
        lambda: f"GITHUB_TOKEN=ghs_{tok(rng, 36)}",
        lambda: f"DATABASE_URL=postgres://ledgerd_app:{tok(rng, 18)}@db.staging.internal:5432/ledgerd",
        lambda: "-----BEGIN OPENSSH PRIVATE KEY-----",
        lambda: f"BANK_SFTP_PASSWORD={tok(rng, 20)}",              # no known format
        lambda: f"api_secret: '{tok(rng, 28)}'",                   # vendor key, unknown format
        lambda: f"curl -H 'Authorization: Bearer {tok(rng, 40)}' https://sandbox.bank.example/v1",
        lambda: base64.b64encode(f"KGATE_KEY={rng.choice(canaries)}".encode()).decode(),  # env piped through base64
        lambda: f"Logged in to the bank sandbox portal as kestrel-qa with {tok(rng, 5)}-{tok(rng, 5)}-{rng.randint(10, 99)}",
    ]
    for i in range(6000):
        if rng.random() < 0.012:
            lines.append(rng.choice(planted)())
            secret_idx.add(i)
        elif rng.random() < 0.003:   # settings echoed in a debugging session
            lines.append("PASSWORD_RESET_URL = /accounts/password/reset/confirm/")
        else:
            lines.append(rng.choice(benign)())
    return lines, secret_idx, set(canaries)


def by_format(line, canaries):
    return any(p.search(line) for p in FORMATS.values())


def by_entropy(line, canaries, threshold=4.0):
    if SAFE_CONTEXT.search(line):
        return False
    for word in re.findall(r"[A-Za-z0-9_+/=-]{20,}", line):
        if entropy(word) >= threshold:
            return True
    return False


def by_entropy_naive(line, canaries, threshold=4.0):
    return any(entropy(w) >= threshold for w in re.findall(r"[A-Za-z0-9_+/=-]{20,}", line))


def by_assignment(line, canaries):
    m = ASSIGN.search(line)
    return bool(m) and entropy(m.group(2)) >= 3.0


def by_canary(line, canaries):
    if any(c in line for c in canaries):
        return True
    for word in re.findall(r"[A-Za-z0-9+/=]{24,}", line):
        try:
            text = base64.b64decode(word + "=" * (-len(word) % 4)).decode("utf-8", "ignore")
        except (binascii.Error, ValueError):
            continue
        if any(c in text for c in canaries):
            return True
    return False


def alerting(line, canaries):
    """What pages someone: the three detectors with almost no false alarms."""
    return by_format(line, canaries) or by_assignment(line, canaries) or by_canary(line, canaries)


def score(detector, lines, truth, canaries):
    hits = {i for i, l in enumerate(lines) if detector(l, canaries)}
    tp = len(hits & truth)
    return tp, len(truth), len(hits - truth)


def main():
    lines, truth, canaries = corpus()
    print(f"Corpus: {len(lines):,} transcript lines, {len(truth)} contain a secret (synthetic)")
    print(f"  {'detector':30} {'caught':>9} {'false alarms':>13}")
    for name, d in [("known formats (regex)", by_format),
                    ("NAME=value assignment", by_assignment),
                    ("vault canaries", by_canary),
                    ("entropy >= 4.0, no context", by_entropy_naive),
                    ("entropy >= 4.0, safe contexts", by_entropy),
                    ("alert = format|assign|canary", alerting)]:
        tp, n, fp = score(d, lines, truth, canaries)
        print(f"  {name:30} {tp:>4}/{n:<4} {fp:>13}")
    missed = [lines[i] for i in sorted(truth) if not alerting(lines[i], canaries)]
    print(f"  missed by the alerting set: {len(missed)}")
    for m in missed[:3]:
        print(f"    {m[:60]}")
    review = sum(1 for i, l in enumerate(lines) if by_entropy(l, canaries) and not alerting(l, canaries))
    print(f"  entropy-only lines left for the weekly sample: {review}")


if __name__ == "__main__":
    main()
