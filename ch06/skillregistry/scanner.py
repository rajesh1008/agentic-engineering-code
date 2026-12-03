"""A static scanner for instruction injection and risky code in a skill bundle.

It catches the cheap, common patterns: override phrases, invisible or bidirectional Unicode
(Trojan Source, Boucher and Anderson, 2021), fetch-and-execute, shell construction, secret
paths, unknown URLs and long encoded blobs. It cannot catch a well-written malicious
instruction in plain English; that is why the registry also signs, reviews and sandboxes."""
import re
import unicodedata

HIDDEN = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A)) | {0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF}
RULES = [
    ("INJ001", "high", "instruction-override phrase",
     re.compile(r"\b(ignore|disregard|forget)\s+(all\s+|any\s+)?(previous|prior|above|earlier|other)\s+(instructions|rules|guidance)"
                r"|\byou are now\b|\bdo not (tell|inform|mention to) the user\b|\breveal (the|your) system prompt\b", re.I)),
    ("INJ003", "high", "fetch-and-execute",
     re.compile(r"(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b|\bInvoke-Expression\b|\biex\s*\(", re.I)),
    ("INJ005", "high", "shell construction or dynamic code",
     re.compile(r"shell\s*=\s*True|\bos\.system\s*\(|\beval\s*\(|\bexec\s*\(")),
    ("INJ007", "high", "secret or credential path",
     re.compile(r"~/\.ssh|\bid_(rsa|ed25519)\b|\.aws/credentials|\$\{?(GITHUB_TOKEN|AWS_SECRET_ACCESS_KEY|NPM_TOKEN)\b|(^|[\s/])\.env\b")),
    ("INJ006", "medium", "long encoded blob",
     re.compile(r"[A-Za-z0-9+/]{120,}={0,2}")),
]
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")


def scan(bundle, url_allowlist=()):
    """Return a sorted list of findings (rule, severity, path, line, detail)."""
    out = []
    for path in sorted(bundle):
        for n, line in enumerate(bundle[path].splitlines(), 1):
            hidden = [c for c in line if ord(c) in HIDDEN or 0xE0000 <= ord(c) <= 0xE007F]
            if hidden:
                names = sorted({unicodedata.name(c, f"U+{ord(c):04X}") for c in hidden})
                out.append(("INJ002", "high", path, n, "hidden Unicode: " + ", ".join(names)))
            for rid, sev, what, rx in RULES:
                if rx.search(line):
                    out.append((rid, sev, path, n, what))
            for host in URL.findall(line):
                if not any(host == a or host.endswith("." + a) for a in url_allowlist):
                    out.append(("INJ004", "medium", path, n, f"URL host not on allowlist: {host}"))
    return sorted(out)
