"""A minimal stdio client: launches toolserver.py as a subprocess and speaks line-delimited JSON-RPC 2.0 to it."""
import json, subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientInfo": {"name": "kes-support-agent", "version": "0.1"}}

class Client:
    def __init__(self, *server_args, audit="audit.jsonl"):
        self.p = subprocess.Popen([sys.executable, f"{HERE}/toolserver.py", "--audit", audit, *server_args],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=HERE)
        self.n = 0

    def raw(self, line):
        self.p.stdin.write(line + "\n"); self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def request(self, method, params=None, meta=META):
        self.n += 1
        params = dict(params or {})
        if meta is not None: params["_meta"] = meta
        return self.raw(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}))

    def call(self, name, **arguments):
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def close(self):           # stdio has no shutdown message: close stdin, wait, then terminate if needed
        self.p.stdin.close()
        try: self.p.wait(timeout=5)
        except subprocess.TimeoutExpired: self.p.terminate()
