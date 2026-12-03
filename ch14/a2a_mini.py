"""Listing 14.3: a minimal A2A-style exchange over real HTTP on localhost, stdlib only.
NOT a conformant A2A implementation: it follows the shape of A2A v1.0 (agent card at /.well-known/agent-card.json,
JSON-RPC 2.0 binding, SendMessage/GetTask/CancelTask, Task/Message/Part/Artifact, task states, contextId, the A2A-Version
header) so the moving parts can be read in 200 lines. The card 'signature' is an HMAC stand-in for the detached JWS the
spec defines. Use the official a2a-sdk for anything real. usage: python3 a2a_mini.py"""
import hashlib, hmac, itertools, json, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIGNING_KEY = b"kestrel-demo-key"                     # stand-in; a real card is signed with JWS and a published key
TOKENS = {"tok-varsha": {"tenant": "C0877", "scopes": {"disputes:read", "disputes:open"}},
          "tok-halden": {"tenant": "C0412", "scopes": {"disputes:read"}}}
TERMINAL = {"TASK_STATE_COMPLETED", "TASK_STATE_CANCELED", "TASK_STATE_FAILED", "TASK_STATE_REJECTED"}
CLOCK = iter(f"2027-11-08T10:{m:02d}:00Z" for m in range(60))

CARD = {
    "name": "Kestrel dispute desk", "version": "1.0.0",
    "description": "Explains why a customer's ledger balance with Kestrel differs from theirs, and opens disputes.",
    "supportedInterfaces": [{"url": "http://127.0.0.1:{port}/a2a", "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}],
    "capabilities": {"streaming": False, "pushNotifications": False},
    "securitySchemes": {"oauth": {"oauth2SecurityScheme": {"flows": {"clientCredentials": {
        "tokenUrl": "https://auth.example/token", "scopes": {"disputes:read": "read", "disputes:open": "open"}}}}}},
    "defaultInputModes": ["text/plain", "application/json"], "defaultOutputModes": ["application/json"],
    "skills": [
        {"id": "explain_balance", "name": "Explain a balance difference",
         "description": "Given an invoice number, explains which payments, charges and tax deductions produced the balance "
                        "Kestrel shows. Read-only. Needs the customer's remittance advice if a payment is unmatched.",
         "tags": ["disputes", "read-only"], "examples": ["Why is INV-88213 still showing 1,250.00 open?"]},
        {"id": "open_dispute", "name": "Open a dispute",
         "description": "Records a dispute for a human operator. Does not change the ledger.",
         "tags": ["disputes"], "examples": ["Open a dispute on INV-88213: we paid in full on 2 Oct."]}],
}


def sign(card):
    body = json.dumps(card, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(SIGNING_KEY, body, hashlib.sha256).hexdigest()


class Store:                                            # a real server persists this (Postgres), keyed by tenant
    def __init__(self): self.tasks, self.n = {}, 0


STORE = Store()


def status(task, state, text=None):
    task["status"] = {"state": state, "timestamp": next(CLOCK)}
    if text:
        task["status"]["message"] = {"role": "ROLE_AGENT", "parts": [{"text": text}]}


def executor(task, msg):
    """Scripted dispute agent. Decides from the message parts; a model would sit here."""
    texts = " ".join(p.get("text", "") for p in msg["parts"]).lower()
    data = next((p["data"] for p in msg["parts"] if "data" in p), None)
    if any(w in texts for w in ("credit note", "write off", "post ")):
        return status(task, "TASK_STATE_REJECTED", "This agent cannot change the ledger. Ask for open_dispute instead.")
    if data is None:
        return status(task, "TASK_STATE_INPUT_REQUIRED",
                      "Payment of 1,237.50 on 2 Oct is unmatched. Send the remittance advice as a data part.")
    status(task, "TASK_STATE_WORKING")
    task["artifacts"] = [{"artifactId": "a1", "name": "explanation", "parts": [{"data": {
        "invoice": "INV-88213", "rule": "MR-02", "difference": "12.50",
        "explanation": "Paid 1,237.50 against 1,250.00; 12.50 is the bank charge, within limit, posted to 7820.",
        "evidence": ["bank line BL-55120", "remittance " + data.get("remittance_id", "?")]}}]}]
    status(task, "TASK_STATE_COMPLETED")


def rpc_error(rid, code, msg): return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}


def handle(req, principal):
    rid, m, p = req.get("id"), req.get("method"), req.get("params", {})
    if m == "SendMessage":
        msg = p["message"]
        if msg.get("taskId"):
            t = STORE.tasks.get(msg["taskId"])
            if not t or t["_tenant"] != principal["tenant"]:
                return rpc_error(rid, -32001, "task not found")
            if t["status"]["state"] in TERMINAL:
                return rpc_error(rid, -32002, f"task is {t['status']['state']}; terminal tasks accept no messages")
        else:
            if "disputes:read" not in principal["scopes"]:
                return rpc_error(rid, -32003, "insufficient scope")
            STORE.n += 1
            t = {"id": f"task-{STORE.n}", "contextId": msg.get("contextId") or f"ctx-{STORE.n}",
                 "history": [], "artifacts": [], "_tenant": principal["tenant"]}
            STORE.tasks[t["id"]] = t
            status(t, "TASK_STATE_SUBMITTED")
        t["history"].append(msg)
        executor(t, msg)
        return {"jsonrpc": "2.0", "id": rid, "result": {"task": public(t)}}
    if m == "GetTask":
        t = STORE.tasks.get(p.get("id"))
        if not t or t["_tenant"] != principal["tenant"]:
            return rpc_error(rid, -32001, "task not found")     # same answer as 'does not exist': no leak
        return {"jsonrpc": "2.0", "id": rid, "result": public(t)}
    return rpc_error(rid, -32601, f"method not found: {m}")


def public(t): return {k: v for k, v in t.items() if not k.startswith("_")}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/.well-known/agent-card.json":            # public: discovery needs no token
            card = json.loads(json.dumps(CARD).replace("{port}", str(self.server.server_port)))
            return self.send(200, dict(card, signatures=[{"hmac": sign(card)}]))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        auth = self.headers.get("Authorization", "")
        principal = TOKENS.get(auth.removeprefix("Bearer "))
        if not principal:
            return self.send(401, {"error": "missing or unknown bearer token"})
        if self.headers.get("A2A-Version") != "1.0":
            return self.send(400, {"error": "unsupported A2A-Version"})
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send(200, handle(req, principal))


# ---------------- client side: the customer's AP agent ----------------
def http(url, body=None, token=None, version="1.0"):
    h = {"Content-Type": "application/json"}
    if token: h["Authorization"] = "Bearer " + token
    if version: h["A2A-Version"] = version
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers=h)
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())


MSG_IDS = itertools.count(1)


def msg(text=None, data=None, **ids):
    parts = ([{"text": text}] if text else []) + ([{"data": data}] if data else [])
    return dict({"role": "ROLE_USER", "messageId": f"m-{next(MSG_IDS)}", "parts": parts}, **ids)


def call(url, method, params, token, rid):
    return http(url, {"jsonrpc": "2.0", "id": rid, "method": method, "params": params}, token)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    _, card = http(base + "/.well-known/agent-card.json", version=None)
    sig = card.pop("signatures")[0]["hmac"]
    print("1 card:", card["name"], "| skills:", [s["id"] for s in card["skills"]], "| signature ok:", sig == sign(card))
    url = card["supportedInterfaces"][0]["url"]
    pick = next(s for s in card["skills"] if "read-only" in s["tags"] and "balance" in s["description"])
    print("2 client picked skill:", pick["id"], "(from description and tags; skills carry no input schema)")
    code, r = http(url, {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": "x"}}, token=None)
    print("3 no token:", code, r["error"])
    code, r = http(url, {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": "x"}}, "tok-varsha", version="0.3")
    print("4 wrong version header:", code, r["error"])
    _, r = call(url, "SendMessage", {"message": msg("Why is INV-88213 still showing 1,250.00 open?")}, "tok-varsha", 2)
    t = r["result"]["task"]
    print("5 send:", t["id"], t["contextId"], t["status"]["state"], "|", t["status"]["message"]["parts"][0]["text"])
    _, r = call(url, "GetTask", {"id": t["id"]}, "tok-halden", 3)
    print("6 other tenant reads it:", r["error"])
    _, r = call(url, "SendMessage", {"message": msg(data={"remittance_id": "RA-2027-1102"}, taskId=t["id"],
                                                    contextId=t["contextId"])}, "tok-varsha", 4)
    t = r["result"]["task"]
    print("7 follow-up in same context:", t["status"]["state"], "| artifact:", t["artifacts"][0]["parts"][0]["data"]["explanation"])
    _, r = call(url, "SendMessage", {"message": msg("one more thing", taskId=t["id"])}, "tok-varsha", 5)
    print("8 message to a completed task:", r["error"])
    _, r = call(url, "SendMessage", {"message": msg("Please post a credit note for 12.50", contextId=t["contextId"])},
                "tok-varsha", 6)
    t2 = r["result"]["task"]
    print("9 write request:", t2["id"], t2["contextId"], t2["status"]["state"], "|", t2["status"]["message"]["parts"][0]["text"])
    _, r = call(url, "ListTasks", {}, "tok-varsha", 7)
    print("10 method this sketch does not implement:", r["error"])
    srv.shutdown()
