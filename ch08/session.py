#!/usr/bin/env python3
"""Listing 8.2: one support session against the ledger server, read scope only, then the operator's session with the
rematch scope. Prints each request and a trimmed response."""
import json
from client import Client

def show(label, r, width=150):
    if "error" in r:
        body = f"JSON-RPC error {r['error']['code']}: {r['error']['message']}" + (f" {json.dumps(r['error']['data'])}" if "data" in r['error'] else "")
    else:
        res = r["result"]
        if "tools" in res: body = "tools: " + ", ".join(t["name"] for t in res["tools"])
        elif "content" in res and res["isError"]:
            print(f"{label:<44} isError=true"); [print("    " + l) for l in res["content"][0]["text"].splitlines()]; return
        elif "content" in res:
            body = "ok  " + res["content"][0]["text"]
        else: body = json.dumps(res)
    if len(body) > width: body = body[:width - 3] + "..."
    print(f"{label:<44} {body}")

c = Client("--scopes", "ledger:read", audit="audit_support.jsonl")
print("== support agent (scope ledger:read) ==")
show("server/discover", c.request("server/discover", meta=None))
show("tools/list", c.request("tools/list"))
show("tools/list, old protocol version", c.request("tools/list", meta={"io.modelcontextprotocol/protocolVersion": "2025-06-18"}))
r = c.call("ledger_unmatched_explain", invoice_id="INV-20417")["result"]["structuredContent"]
print(f"{'ledger_unmatched_explain INV-20417':<44} ok  total {r['total_pence']}p; nearest lines: "
      + ", ".join(f"{x['line_id']} {x['difference_pence']:+d}p" for x in r["candidates"]))
show("ledger_invoice_get inv20417", c.call("ledger_invoice_get", invoice_id="inv20417"))
show("statement search, two mistakes", c.call("ledger_statement_lines_search", customer_id="C0412", date_from="21/12/2026",
                                               date_to="2026-12-31", limit=500))
r = c.call("ledger_statement_lines_search", customer_id="C0412", date_from="2026-12-01", date_to="2026-12-31", status="unmatched")
s = r["result"]["structuredContent"]
print(f"{'statement search, fixed':<44} ok  {s['count']} of {s['total']} lines, next_cursor={s['next_cursor']!r}, has_more={s['has_more']}")
show("ledger_rematch_apply (not granted)", c.call("ledger_rematch_apply", preview_id="PV-1d0c0000", idempotency_key="KES-611-c0412-a"))
show("malformed line", c.raw("{\"jsonrpc\": \"2.0\", \"id\": 99, \"method\": "))
c.close()

print("\n== operator session (scopes ledger:read, ledger:rematch) ==")
o = Client("--scopes", "ledger:read,ledger:rematch", audit="audit_operator.jsonl")
show("tools/list", o.request("tools/list"))
show("ledger_rematch_preview C0412", o.call("ledger_rematch_preview", customer_id="C0412"))
show("ledger_rematch_apply, no key", o.call("ledger_rematch_apply", preview_id="PV-1d0c0000"))
show("ledger_rematch_apply, key K1", o.call("ledger_rematch_apply", preview_id="PV-1d0c0000", idempotency_key="KES-611-c0412-a"))
show("same call again (a retry after a timeout)", o.call("ledger_rematch_apply", preview_id="PV-1d0c0000", idempotency_key="KES-611-c0412-a"))
o.close()
for f in ("audit_support.jsonl", "audit_operator.jsonl"):
    rows = [json.loads(l) for l in open(f)]
    print(f"\n{f}: {len(rows)} tool calls, {sum(r['isError'] for r in rows)} returned isError; last: {json.dumps(rows[-1], sort_keys=True)}")
