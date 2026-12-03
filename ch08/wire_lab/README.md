# Chapter 8 — revision-specific MCP wire fixtures

## Learning objectives
Separate a 2025-11-25 handshake-based stdio exchange from a 2026-07-28 per-request metadata exchange; test bounded parsing, response correlation, header/body consistency, result validation and cancellation races.

## Prerequisites and execution
Python 3.10+ standard library; no network, model keys or external services. From this directory:

```sh
python -m unittest -v
```

Tests launch the read-only `wire.py` subprocess and feed newline-delimited UTF-8 JSON-RPC to stdin. Expected: 37 tests pass; stdout from the subprocess contains only JSON messages. `BindingTests` exercises HTTP request validation as an in-process decision function, not an HTTP listener. `TrackerTests` advances an injected logical clock and exercises cancellation and deadline state without sleeping. No real business data or actions are involved.

## Architecture and contracts
`Fixture` implements two narrow, separate protocol-era subsets for one synthetic ledger total. `validated_total` pins the expected request ID and a deliberately strict integer-only result shape. `http_decision` compares standard mirrored headers to the body and applies a fixed demonstration origin policy. `Tracker` models progress and retirement of request IDs, with an idle deadline bounded by a hard deadline.

## Failure and troubleshooting
A missing metadata field, unsupported version or wrong mirrored header is not a successful call. An invalid tool name and an invalid argument have distinct response shapes. Do not interpret a malformed result, stale request ID or `isError` result as verified data. If a subprocess times out, inspect stderr separately; do not loosen the framing checks to accept log lines. If a test reports a cancellation, do not infer a remote business operation was rolled back.

## Exercises
1. Remove the client capabilities metadata from a modern request. Predict and observe `-32602`.
2. Change a header while retaining the body. Predict `400/-32020` and explain why a gateway cannot rely on the header alone.
3. Deliver progress at logical times 4, 8, 12 and 16 with an idle timeout of 5 and hard timeout of 20. At 20 the operation still expires.
4. Change the returned pence value to a boolean, decimal string or float. The consumer rejects all three.
5. Add an independent captured transcript from an authorised external SDK in a future integration environment; test both client and server directions against the pinned revision schema.

## Production limitations
This fixture is not an MCP SDK, protocol certification, OAuth verifier or security boundary. It does not implement full JSON Schema, arbitrary tool names, custom header annotations/sentinel decoding, subscriptions, multi-round-trip input, resources, prompts, real HTTP/SSE sockets or server-side asynchronous cancellation. Cancellation tests are transcript-level client-state tests only. It uses no production identity, credentials, or external side effects. The strict closed result schema and retired-ID policy are local harness decisions. Implement full validation with a vetted dialect-aware JSON Schema engine and pinned protocol definitions; prohibit uncontrolled reference fetching; enforce request and response limits, absolute deadlines, authentication and authorisation, isolated execution, durable effect receipts and a separate conformance suite before production.

## Reading
- https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
- https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning
- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio
- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
- https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/cancellation
- https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/progress
- https://modelcontextprotocol.io/specification/2026-07-28/server/tools
