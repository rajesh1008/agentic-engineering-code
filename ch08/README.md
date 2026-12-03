# Chapter 8: Tools, MCP and the Agent-Computer Interface

Standard library only, Python 3.10+. Every number these scripts print is produced by the scripts themselves. The
ledger data, the gateway catalogue and the questions are synthetic and fictional (Kestrel Ledger is the book's
illustrative company), and seeded, so you get the book's numbers exactly.

    python3 session.py          # Listing 8.2: a support session and an operator session against toolserver.py
    python3 errors_bench.py     # Listing 8.3: 40 faulty calls, the error written four ways
    python3 selection_bench.py  # Listing 8.4: 80 questions, four catalogues, which tool gets picked

Files
- toolserver.py      Listing 8.1. An MCP-style server: JSON-RPC 2.0 over stdio, shaped after the 2026-07-28 revision
                     (server/discover, tools/list, tools/call, protocol version in _meta, isError results). Not a
                     conformant implementation; use an official SDK for real servers.
- client.py          launches the server as a subprocess and speaks line-delimited JSON-RPC to it.
- ledger_data.py     45 invoices and 320 statement lines for five customers, December 2026.
- catalogue.py       the January 2027 gateway: nine servers, 203 tools, each with the shipped (vague) name and
                     description and a sharp rewrite; the 11-tool support profile; the list of dangerous writes.
- audit_*.jsonl      written by the server on each run: one line per tool call.
- expected/          the outputs printed in the book.

The repairing agent in errors_bench.py and the picker in selection_bench.py are deterministic stand-ins, not models.
The picker scores word overlap with tool names and descriptions; a real model reads far better, so treat its
accuracy figures as a way to see the effect of names, descriptions and catalogue size, not as estimates of how
often a given model chooses well. To test a real model, give it each catalogue as tool definitions and the questions
as prompts, and score the first tool call against the gold labels in selection_bench.py.

### Chapter 8 policy gateway
Offline post-authentication policy fixture: see `ch08/policy_gateway/README.md` (relative to repository root). Run `python -m unittest -v` in the lab directory.

### Chapter 8 revision-specific wire fixtures
`ch08/wire_lab/` — run `python -m unittest -v` in the lab directory. Real subprocess stdio, offline HTTP header checks and logical-clock client progress/cancellation tests. Narrow teaching fixture, not full MCP conformance.

### Chapter 8 browser action contract laboratory
`ch08/browser_lab/` — requires Playwright and Chromium. Run `python -m unittest -v` and `python browser_lab.py`. Actual headless Chromium, in-memory synthetic page and ledger binding; no real HTTP, OCR, model or desktop automation.
