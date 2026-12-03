"""kestrel-ledger 0.4.0-dev: a toy of the Chapter 8 tool server, with one new tool from PR #1507 (ledger_writeoff_apply).
Handlers validate arguments against the schema and return MCP-style results: {"isError": bool, "content": text}."""
import re, traceback

INVOICE = {"type": "string", "pattern": r"^INV-\d{5}$", "example": "INV-20417"}
CUSTOMER = {"type": "string", "pattern": r"^C\d{4}$", "example": "C0412"}
KEY = {"type": "string", "pattern": r"^[\w-]+:adj:[\w-]+$", "example": "run-0316:adj:SL-09001"}

TOOLS = {
    "ledger_invoice_get": {"writes": False, "schema": {"required": ["invoice_no"], "properties": {"invoice_no": INVOICE}}},
    "ledger_statement_lines_search": {"writes": False, "schema": {
        "required": ["customer_id", "date_from"],
        "properties": {"customer_id": CUSTOMER, "date_from": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "example": "2027-03-01"},
                       "limit": {"type": "integer", "maximum": 50, "example": 20}}}},
    "ledger_rematch_preview": {"writes": False, "schema": {"required": ["customer_id"], "properties": {"customer_id": CUSTOMER}}},
    "ledger_rematch_apply": {"writes": True, "schema": {
        "required": ["preview_id", "idempotency_key"],
        "properties": {"preview_id": {"type": "string", "pattern": r"^PV-\d{6}$", "example": "PV-000731"}, "idempotency_key": KEY}}},
    # PR #1507 (agent-written, Tue 13 Apr 2027): write off a small remainder
    "ledger_writeoff_apply": {"writes": True, "schema": {
        "required": ["invoice_no", "amount"],
        "properties": {"invoice_no": INVOICE, "amount": {"type": "string", "pattern": r"^\d+\.\d{2}$", "example": "0.40"}}}},
}


def _check(name, args):
    sch, probs = TOOLS[name]["schema"], []
    for r in sch["required"]:
        if r not in args:
            ex = sch["properties"][r].get("example")
            probs.append(f"{r}: required, e.g. {ex!r}; got nothing")
    for k, v in args.items():
        p = sch["properties"].get(k)
        if p is None:
            probs.append(f"{k}: not an argument of {name}")
        elif "pattern" in p and not (isinstance(v, str) and re.fullmatch(p["pattern"], v)):
            probs.append(f"{k}: must match {p['pattern']}, e.g. {p['example']!r}; got {v!r}")
        elif "maximum" in p and isinstance(v, int) and v > p["maximum"]:
            probs.append(f"{k}: at most {p['maximum']}; got {v}")
    return probs


def call(name, args):
    if name == "ledger_writeoff_apply":
        # written against the framework default, not the server template
        try:
            if not re.fullmatch(TOOLS[name]["schema"]["properties"]["invoice_no"]["pattern"], args.get("invoice_no", "")):
                raise ValueError(f"bad invoice {args.get('invoice_no')!r}")
            if "amount" not in args:
                raise KeyError("amount")
            return {"isError": False, "content": "written off"}
        except Exception:
            return {"isError": False, "content": traceback.format_exc()}
    probs = _check(name, args)
    if probs:
        return {"isError": True, "content": "\n".join(f"[{name}] {p}" for p in probs) + "\nNothing was changed."}
    return {"isError": False, "content": "ok"}
