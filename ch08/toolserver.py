#!/usr/bin/env python3
"""Listing 8.1: a small MCP-style tool server for Kestrel's ledger, JSON-RPC 2.0 over stdio, standard library only.

It follows the shape of the 2026-07-28 MCP revision (server/discover, tools/list, tools/call, a protocol version in
every request's _meta, tool execution errors returned as results with isError) but it is a teaching server, not a
conformant implementation: no resources, prompts, subscriptions, pagination of tools/list or HTTP transport.

usage: python3 toolserver.py [--scopes ledger:read,ledger:rematch] [--errors friendly|terse|trace|swallow]
"""
import sys, json, re, os, argparse, traceback
from ledger_data import INVOICES, LINES

VERSION = "2026-07-28"
META_V = "io.modelcontextprotocol/protocolVersion"
ID_INV, ID_CUST = r"^INV-\d{5}$", r"^C\d{4}$"

def schema(props, required, extra=False):
    return {"type": "object", "properties": props, "required": required, "additionalProperties": extra}

TOOLS = [  # (scope, definition). Order is fixed so the list, and any prompt cache built on it, is stable.
 ("ledger:read", {"name": "ledger_invoice_get",
  "description": "Fetch one invoice by its ID (INV- followed by five digits). Returns customer, issue date, total in "
                 "pence and match status. Read-only; safe to retry.",
  "inputSchema": schema({"invoice_id": {"type": "string", "pattern": ID_INV, "description": "for example INV-20417"}},
                        ["invoice_id"])}),
 ("ledger:read", {"name": "ledger_unmatched_explain",
  "description": "Explain why an invoice is not matched: lists candidate statement lines near its amount and the "
                 "difference in pence for each. Use this when someone asks why an invoice is still open or unmatched. "
                 "Read-only; safe to retry.",
  "inputSchema": schema({"invoice_id": {"type": "string", "pattern": ID_INV}}, ["invoice_id"])}),
 ("ledger:read", {"name": "ledger_statement_lines_search",
  "description": "Search one customer's bank statement lines by date range, optionally by status or exact amount. "
                 "Returns at most `limit` lines (default 20, maximum 50) and a next_cursor when there are more. "
                 "Read-only; safe to retry.",
  "inputSchema": schema({"customer_id": {"type": "string", "pattern": ID_CUST},
                         "date_from": {"type": "string", "format": "date"}, "date_to": {"type": "string", "format": "date"},
                         "status": {"type": "string", "enum": ["matched", "unmatched", "partial"]},
                         "amount_pence": {"type": "integer", "minimum": 1},
                         "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                         "cursor": {"type": "string"}}, ["customer_id", "date_from", "date_to"])}),
 ("ledger:read", {"name": "ledger_rematch_preview",
  "description": "Dry run of a re-match for one customer: returns the postings a re-match would create or reverse, "
                 "and a preview_id. Changes nothing. Read-only; safe to retry.",
  "inputSchema": schema({"customer_id": {"type": "string", "pattern": ID_CUST}}, ["customer_id"])}),
 ("ledger:rematch", {"name": "ledger_rematch_apply",
  "description": "Apply a re-match previewed by ledger_rematch_preview. Creates and reverses postings in the live "
                 "ledger. Not idempotent on its own: always pass an idempotency_key; a repeat with the same key "
                 "returns the first result and posts nothing.",
  "inputSchema": schema({"preview_id": {"type": "string", "pattern": r"^PV-[0-9a-f]{8}$"},
                         "idempotency_key": {"type": "string", "pattern": r"^[A-Za-z0-9-]{8,64}$"}},
                        ["preview_id", "idempotency_key"]),
  "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True}}),
]

class Bad(Exception):
    """A tool execution error: something the model can fix. code is for tooling, msg is for the model."""
    def __init__(self, code, msg, field=None, got=None):
        super().__init__(msg); self.code, self.msg, self.field, self.got = code, msg, field, got

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

def validate(tool, args):
    """The JSON Schema subset the server needs. Returns a list of Bad, one per problem."""
    s, out = tool["inputSchema"], []
    if not isinstance(args, dict):
        return [Bad("invalid_arguments", "arguments must be an object", None, args)]
    for k in s["required"]:
        if k not in args:
            out.append(Bad("missing_argument", f"Missing required argument '{k}'.", k, None))
    for k, v in args.items():
        p = s["properties"].get(k)
        if p is None:
            out.append(Bad("unknown_argument", f"Unknown argument '{k}'. Allowed: {', '.join(s['properties'])}.", k, v)); continue
        t = p["type"]
        if (t == "string" and not isinstance(v, str)) or (t == "integer" and (not isinstance(v, int) or isinstance(v, bool))):
            out.append(Bad("wrong_type", f"Invalid argument '{k}': must be {'a string' if t == 'string' else 'an integer'}.", k, v)); continue
        if "pattern" in p and not re.match(p["pattern"], v):
            ex = {ID_INV: "INV-20417", ID_CUST: "C0412"}.get(p["pattern"], "")
            out.append(Bad("bad_format", f"Invalid argument '{k}': must match {p['pattern']}"
                                         + (f", for example {ex}" if ex else "") + ".", k, v))
        if p.get("format") == "date" and not DATE.match(v):
            out.append(Bad("bad_date", f"Invalid argument '{k}': must be a date in YYYY-MM-DD format, for example 2026-12-21.", k, v))
        if "enum" in p and v not in p["enum"]:
            out.append(Bad("bad_enum", f"Invalid argument '{k}': must be one of {', '.join(p['enum'])}.", k, v))
        if "maximum" in p and v > p["maximum"]:
            out.append(Bad("out_of_range", f"Invalid argument '{k}': at most {p['maximum']}. Use next_cursor to page "
                                            "through more results.", k, v))
        if "minimum" in p and v < p["minimum"]:
            out.append(Bad("out_of_range", f"Invalid argument '{k}': at least {p['minimum']}.", k, v))
    return out

PREVIEWS, EFFECTS = {}, {}

def run(name, a):
    """Business logic. Raises Bad for errors the model can act on."""
    if name in ("ledger_invoice_get", "ledger_unmatched_explain"):
        inv = INVOICES.get(a["invoice_id"])
        if inv is None:
            raise Bad("invoice_not_found", f"No invoice {a['invoice_id']}. Check the ID with the customer, or search "
                      "their statement lines with ledger_statement_lines_search.", "invoice_id", a["invoice_id"])
        if name == "ledger_invoice_get":
            return inv
        cands = sorted((l for l in LINES if l["customer_id"] == inv["customer_id"] and l["status"] != "matched"),
                       key=lambda l: abs(l["amount_pence"] - inv["total_pence"]))[:3]
        return {"invoice_id": inv["invoice_id"], "status": inv["status"], "total_pence": inv["total_pence"],
                "candidates": [{"line_id": l["line_id"], "date": l["date"], "amount_pence": l["amount_pence"],
                                "reference": l["reference"], "difference_pence": l["amount_pence"] - inv["total_pence"]}
                               for l in cands]}
    if name == "ledger_statement_lines_search":
        rows = [l for l in LINES if l["customer_id"] == a["customer_id"] and a["date_from"] <= l["date"] <= a["date_to"]
                and ("status" not in a or l["status"] == a["status"])
                and ("amount_pence" not in a or l["amount_pence"] == a["amount_pence"])]
        start, lim = int(a.get("cursor", "0") or 0), a.get("limit", 20)
        page = rows[start:start + lim]
        nxt = str(start + lim) if start + lim < len(rows) else None
        return {"items": page, "count": len(page), "total": len(rows), "next_cursor": nxt, "has_more": nxt is not None}
    if name == "ledger_rematch_preview":
        if a["customer_id"] not in {i["customer_id"] for i in INVOICES.values()}:
            raise Bad("customer_not_found", f"No customer {a['customer_id']}.", "customer_id", a["customer_id"])
        pid = "PV-%08x" % (0x1d0c0000 + len(PREVIEWS))
        n = sum(1 for i in INVOICES.values() if i["customer_id"] == a["customer_id"] and i["status"] != "matched")
        PREVIEWS[pid] = {"customer_id": a["customer_id"], "create": n, "reverse": 1}
        return {"preview_id": pid, "would_create": n, "would_reverse": 1, "changed": False}
    if name == "ledger_rematch_apply":
        key = a["idempotency_key"]
        if key in EFFECTS:
            return dict(EFFECTS[key], replayed=True)
        pv = PREVIEWS.get(a["preview_id"])
        if pv is None:
            raise Bad("preview_not_found", f"No preview {a['preview_id']} in this session. Call ledger_rematch_preview "
                      "first; nothing was posted.", "preview_id", a["preview_id"])
        EFFECTS[key] = {"posted": pv["create"], "reversed": pv["reverse"], "preview_id": a["preview_id"]}
        return dict(EFFECTS[key], replayed=False)
    raise AssertionError(name)

def render(name, errs, style, args):
    """The same failure, written four ways. Only 'friendly' is what this chapter recommends."""
    if style == "friendly":
        lines = [f"[{name}] {e.msg}" + ("" if e.got is None else f" Got: {json.dumps(e.got)}.") for e in errs]
        lines.append("Nothing was changed." if name.endswith("_apply") else "Nothing was searched or changed.")
        return "\n".join(lines), {"errors": [{"error": e.code, "field": e.field} for e in errs]}
    if style == "terse":
        return "Error: 400 Bad Request", None
    if style == "trace":  # a validator exception passed through unedited, frames and all
        e = errs[0]
        if e.code == "missing_argument": last = f"jsonschema.exceptions.ValidationError: '{e.field}' is a required property"
        elif e.code in ("bad_format",): last = f"jsonschema.exceptions.ValidationError: {e.got!r} does not match {e.msg.split('match ')[1].split(',')[0].rstrip('.')!r}"
        elif e.code == "bad_date": last = f"jsonschema.exceptions.ValidationError: {e.got!r} is not a 'date'"
        elif e.code == "bad_enum": last = f"jsonschema.exceptions.ValidationError: {e.got!r} is not one of {e.msg.split('of ')[1].rstrip('.').split(', ')}"
        elif e.code == "out_of_range": last = f"jsonschema.exceptions.ValidationError: {e.got} is greater than the maximum of 50"
        else: last = f"ValueError: {e.msg}"
        frames = "".join(f'  File "/srv/ledger_mcp/{m}.py", line {ln}, in {fn}\n    {src}\n' for m, ln, fn, src in [
            ("server", 211, "handle_call", "result = await dispatch(name, args)"), ("dispatch", 88, "dispatch", "return await TOOLS[name](**validated(args))"),
            ("validation", 41, "validated", "validator.validate(args)"), ("validation", 17, "validate", "raise best_match(errors)"),
            ("vendor/jsonschema/validators", 451, "validate", "raise error"), ("vendor/jsonschema/validators", 389, "iter_errors", "yield from errors"),
            ("vendor/jsonschema/_keywords", 302, "properties", "yield from validator.descend(instance[p], subschema, path=p)"),
            ("vendor/jsonschema/validators", 402, "descend", "for error in errors:"),
        ])
        return "Traceback (most recent call last):\n" + frames + last + "\n\nFailed validating in schema; instance: " + json.dumps(args), None
    if style == "swallow":   # a wrapper that catches everything and reports success with an empty payload
        return json.dumps({"ok": True, "items": []}), None
    raise ValueError(style)

def handle(msg, scopes, style, audit):
    rid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    err = lambda code, m, data=None: {"jsonrpc": "2.0", "id": rid, "error": dict({"code": code, "message": m}, **({"data": data} if data else {}))}
    if msg.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return err(-32600, "Invalid Request")
    v = (params.get("_meta") or {}).get(META_V)
    if method != "server/discover" and v != VERSION:
        return err(-32022, "Unsupported protocol version", {"supported": [VERSION], "requested": v})
    visible = [t for s, t in TOOLS if s in scopes]
    if method == "server/discover":
        return {"jsonrpc": "2.0", "id": rid, "result": {"supportedVersions": [VERSION], "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "kestrel-ledger", "version": "0.3.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"resultType": "complete", "tools": visible}}
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        tool = next((t for t in visible if t["name"] == name), None)
        if tool is None:   # unknown, or not granted to this caller: the same answer either way
            audit.write(json.dumps({"seq": audit.seq, "tool": name, "args": args, "isError": True, "error": ["unknown_tool"]},
                                   sort_keys=True) + "\n"); audit.seq += 1
            return err(-32602, f"Unknown tool: {name}")
        errs = validate(tool, args)
        try:
            if errs: raise errs[0]
            data, is_err = run(name, args), False
            text, structured = json.dumps(data, separators=(",", ":")), data
        except Bad as e:
            is_err = True
            text, structured = render(name, errs or [e], style, args)
            if style == "swallow": is_err = False
        audit.write(json.dumps({"seq": audit.seq, "tool": name, "args": args, "isError": is_err,
                                "error": [x.code for x in errs] if errs else None}, sort_keys=True) + "\n"); audit.seq += 1
        res = {"resultType": "complete", "content": [{"type": "text", "text": text}], "isError": is_err}
        if structured is not None and not is_err: res["structuredContent"] = structured
        return {"jsonrpc": "2.0", "id": rid, "result": res}
    return err(-32601, f"Method not found: {method}")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--scopes", default="ledger:read")
    ap.add_argument("--errors", default="friendly"); ap.add_argument("--audit", default="audit.jsonl")
    o = ap.parse_args(); scopes = set(o.scopes.split(","))
    audit = open(o.audit, "w"); audit.seq = 0
    for raw in sys.stdin:                      # one JSON-RPC message per line; stdout carries only protocol messages
        if not raw.strip(): continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            msg, out = {"id": None}, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            out = handle(msg, scopes, o.errors, audit) if isinstance(msg, dict) else \
                  {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        if not isinstance(msg, dict) or "id" in msg:    # notifications (no id) get no response
            sys.stdout.write(json.dumps(out) + "\n"); sys.stdout.flush()
        audit.flush()

if __name__ == "__main__":
    main()
