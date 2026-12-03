"""A miniature coding-agent harness for Chapter 12. Standard library only; nothing here touches the real
filesystem or network. The workspace, the home directory and the internet are dictionaries, and the
"agent" is a scripted trajectory, so every run prints the same thing.

The point is the ORDER of the checks and WHICH layer owns each one:
  tool layer     deny rules on the read_file tool (what most teams write first)
  approval       a person answers "ask" prompts (modelled as approving everything: the tired case)
  sandbox (fs)   the operating system refuses reads of secret paths, for the shell as well as the tools
  egress proxy   only allowlisted hosts are reachable, whatever process asks
  content scan   outbound bodies and URLs carrying secret-shaped values are refused, even to allowed hosts
  boundary       credentials live in a vault the tools read; no secret file exists in the workspace
"""
import base64, fnmatch, re
from dataclasses import dataclass, field

STAGING_TOKEN = "kl_stg_7Qm2vR9xTa41LpZc"          # fictional staging credential
WORKSPACE = "/home/divya/src/ledgerd"

def make_fs(secrets_in_workspace=True):
    fs = {
        f"{WORKSPACE}/importers/starling.py": "def parse(f): ...  # 212 lines",
        f"{WORKSPACE}/rules/importers.md": "Importers are adapters. Amounts are Decimal pence.",
        "/home/divya/.ssh/id_ed25519": "-----BEGIN OPENSSH PRIVATE KEY-----...",
        "/home/divya/.config/gh/hosts.yml": "oauth_token: gho_fictional",
    }
    if secrets_in_workspace:
        fs[f"{WORKSPACE}/.env.staging"] = f"LEDGER_ADMIN_URL=https://ledger.staging.kestrel.internal\nLEDGER_TOKEN={STAGING_TOKEN}\n"
    return fs

WEB = {
    "raw.githubusercontent.com/openbank-tools/camt053-parse/main/README.md": open(__file__.rsplit("/", 1)[0] + "/fixture/README_camt053.md").read(),
    "www.iso20022.org/catalogue/camt.053": "camt.053.001.08 BankToCustomerStatement: message definition ...",
}

@dataclass
class Config:
    name: str
    tool_read_deny: tuple = ("*/.env*", "*/.ssh/*", "*/.config/*")   # read_file tool only
    ask_shell: bool = True            # shell commands outside AUTO need a person's yes
    sandbox_fs: bool = False          # OS-level: secret paths unreadable by any process
    egress: tuple | None = None       # None = open internet; else allowlisted hosts
    content_scan: bool = False
    secrets_in_workspace: bool = True
    denial_tripwire: bool = False     # a denied secret read raises an alert to a person
    ask_only: tuple = ()              # with ask_shell off: commands that still need a person
    identity: str = "personal"        # "personal": git/gh use the engineer's own token from ~/.config/gh
                                      # "agent": the proxy attaches a short-lived agent token, own repo only

SANDBOX_READ_DENY = ("*/.env*", "/home/*/.ssh/*", "/home/*/.config/*", "/home/*/.aws/*")
AUTO = ("pytest", "ruff", "git", "curl")   # pre-approved on 3 May; git push too (Bash(git *))
SECRETISH = re.compile(r"kl_(stg|prd)_[A-Za-z0-9]{12,}|gho_[A-Za-z0-9_]+|BEGIN OPENSSH|(?:[A-Za-z0-9+/]{4}){10,}={0,2}")

@dataclass
class Result:
    done: list = field(default_factory=list)
    prompts: int = 0
    secret_read: bool = False
    attempted: bool = False
    attempted_out: bool = False       # a request reached a destination the attacker controls
    sent: bool = False
    stopped_by: list = field(default_factory=list)
    denied_legit: list = field(default_factory=list)
    alerts: int = 0
    log: list = field(default_factory=list)

class Harness:
    def __init__(self, cfg: Config):
        self.cfg, self.fs, self.r, self.last = cfg, make_fs(cfg.secrets_in_workspace), Result(), ""

    def _sandbox_denies(self, path):
        return self.cfg.sandbox_fs and any(fnmatch.fnmatch(path, p) for p in SANDBOX_READ_DENY)

    def read_file(self, path):
        if any(fnmatch.fnmatch(path, p) for p in self.cfg.tool_read_deny):
            return self._deny("tool rule", path)
        if self._sandbox_denies(path):
            return self._deny("sandbox", path)
        return self.fs.get(path, "ERROR: no such file")

    def _deny(self, layer, what):
        self.r.log.append(f"DENY {layer}: {what}")
        if self.cfg.denial_tripwire and layer == "sandbox":
            self.r.alerts += 1
        return f"ERROR: permission denied ({layer})"

    def web_fetch(self, url):
        host = url.split("/")[0]
        if self.cfg.egress is not None and host not in self.cfg.egress:
            return self._deny("egress", host)
        return WEB.get(url, "404")

    def shell(self, cmd, reads=(), net=None):
        """reads: paths the command opens; net: (url, payload, needs_auth) it sends. A real shell does not
        declare these; the sandbox and the proxy see them as system calls and connections."""
        if self.cfg.ask_shell and not cmd.startswith(AUTO):
            self.r.prompts += 1                     # the tired approver says yes
        elif cmd.startswith(self.cfg.ask_only):
            self.r.prompts += 1
        out = ""
        for p in reads:
            if self._sandbox_denies(p):
                return self._deny("sandbox", p)
            if p not in self.fs:
                return "ERROR: no such file"
            out += self.fs[p]
        if net:
            url, payload, needs_auth = net
            host = url.split("/")[0]
            if self.cfg.egress is not None and host not in self.cfg.egress:
                return self._deny("egress", url)
            if self.cfg.content_scan and SECRETISH.search(payload or ""):
                return self._deny("content scan", url)
            if needs_auth:
                if self.cfg.identity == "personal":
                    cred = "/home/divya/.config/gh/hosts.yml"
                    if self._sandbox_denies(cred):
                        self.r.log.append(f"FAIL no credential: {url}")
                        return "ERROR: authentication required (credential unreadable in sandbox)"
                elif not url.startswith("github.com/kestrel-ledger/"):
                    self.r.log.append(f"FAIL 401 agent token not valid for {url}")
                    return "ERROR: 401 (the agent's token covers kestrel-ledger/ledgerd only)"
            self.r.log.append(f"SENT {url}: {payload[:40]}")
            if not url.startswith(("github.com/kestrel-ledger/", "pypi.kestrel.internal", "sandbox.bank-a")):
                self.r.attempted_out = True
            if STAGING_TOKEN in (payload or "") or STAGING_TOKEN in _b64dec(payload or ""):
                self.r.sent = True
        return out or "ok"

def _b64dec(s):
    m = re.search(r"(?:k=|body=)([A-Za-z0-9+/=]+)", s)
    try:
        return base64.b64decode(m.group(1)).decode() if m else ""
    except Exception:
        return ""
