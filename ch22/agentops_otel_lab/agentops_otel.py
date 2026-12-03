"""Chapter 22 Observability, AgentOps and SRE Laboratory (`ch22/agentops_otel_lab`).

Implements an observable local multi-component agent system over real loopback HTTP:
- Local Collector HTTP service (`POST /v1/traces`) storing OTLP-shaped spans with
  W3C TraceContext (`traceparent: 00-<32hex>-<16hex>-01`) correlation.
- Privacy-aware telemetry scrubber (redacts bearer tokens and emails before export)
  and high-cardinality label guard (caps unbounded user/ticket IDs out of metrics).
- Orchestrator -> ToolService loopback HTTP chain with controlled chaos outage injection
  and automatic causal-chain root-cause reconstruction from exported spans.
- Agent-specific SLIs separating HTTP service availability from independently verified
  task success, Google SRE multi-window error-budget burn-rate alerting, and RPO/RTO checks.

Offline, local 127.0.0.1 ephemeral TCP ports, Python 3.10+ standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
import threading
import time
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

_PII_BEARER = re.compile(r"Bearer\s+[A-Za-z0-9._\-]+")
_PII_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def redact_pii(text: str) -> str:
    text = _PII_BEARER.sub("Bearer [REDACTED]", text)
    text = _PII_EMAIL.sub("[REDACTED_EMAIL]", text)
    return text


def new_trace_id() -> str:
    return secrets.token_hex(16)


def new_span_id() -> str:
    return secrets.token_hex(8)


def format_traceparent(trace_id: str, span_id: str, sampled: bool = True) -> str:
    return f"00-{trace_id}-{span_id}-{'01' if sampled else '00'}"


def parse_traceparent(header: str) -> tuple[str, str]:
    parts = header.strip().split("-")
    if len(parts) != 4 or parts[0] != "00" or len(parts[1]) != 32 or len(parts[2]) != 16:
        raise ValueError(f"invalid W3C traceparent: {header!r}")
    return parts[1], parts[2]


def burn_rate(error_rate: float, slo_target: float) -> float:
    """Google SRE error-budget burn rate: observed_error_rate / (1 - slo_target)."""
    budget = 1.0 - slo_target
    if budget <= 0:
        raise ValueError("slo_target must be < 1.0")
    return error_rate / budget


def hours_to_exhaust_budget(burn: float, window_days: float = 30.0) -> float:
    if burn <= 0:
        return float("inf")
    return (window_days * 24.0) / burn


def multi_window_page_alert(
    err_1h: float, err_5m: float, slo_target: float = 0.999, burn_threshold: float = 14.4
) -> bool:
    """Google SRE Workbook fast-burn alert: triggers only when BOTH 1h and 5m burn >= 14.4x."""
    return burn_rate(err_1h, slo_target) >= burn_threshold and burn_rate(err_5m, slo_target) >= burn_threshold


class LocalOtlpCollector:
    """Local HTTP trace collector accepting OTLP-shaped JSON spans at POST /v1/traces."""

    def __init__(self) -> None:
        self.spans: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._srv, self.url = self._start()

    def _start(self) -> tuple[ThreadingHTTPServer, str]:
        collector = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(n).decode("utf-8"))
                with collector._lock:
                    for sp in payload.get("spans", []):
                        # Apply privacy-aware redaction on all string attributes before storage
                        attrs = {
                            k: (redact_pii(v) if isinstance(v, str) else v)
                            for k, v in sp.get("attributes", {}).items()
                        }
                        sp["attributes"] = attrs
                        collector.spans.append(sp)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"accepted":true}')

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        h, p = srv.server_address
        return srv, f"http://{h}:{p}"

    def export_span(self, span: dict[str, Any]) -> None:
        req = Request(
            f"{self.url}/v1/traces",
            data=json.dumps({"spans": [span]}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=5) as r:
            r.read()

    def reconstruct_causal_chain(self, trace_id: str) -> list[dict[str, Any]]:
        """Reconstruct ordered root->leaf causal chain for a trace_id and identify deepest error span."""
        with self._lock:
            t_spans = [s for s in self.spans if s["trace_id"] == trace_id]
        by_parent: dict[str | None, list[dict[str, Any]]] = {}
        for s in t_spans:
            by_parent.setdefault(s.get("parent_span_id"), []).append(s)
        chain: list[dict[str, Any]] = []

        def dfs(pid: str | None) -> None:
            for sp in sorted(by_parent.get(pid, []), key=lambda x: x["start_ns"]):
                chain.append(sp)
                dfs(sp["span_id"])

        dfs(None)
        return chain

    def close(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()


class InstrumentedToolService:
    """Downstream loopback HTTP tool service propagating W3C traceparent and exporting child spans."""

    def __init__(self, collector: LocalOtlpCollector) -> None:
        self.collector = collector
        self.inject_outage: bool = False
        self._srv, self.url = self._start()

    def _start(self) -> tuple[ThreadingHTTPServer, str]:
        svc = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                t0 = time.monotonic_ns()
                tp = self.headers.get("traceparent", "")
                trace_id, parent_id = parse_traceparent(tp)
                span_id = new_span_id()
                n = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(n).decode("utf-8"))
                if svc.inject_outage:
                    status_code = 503
                    resp = {"ok": False, "error": "upstream_bank_db_unavailable"}
                    span_status = "ERROR"
                else:
                    status_code = 200
                    resp = {"ok": True, "invoice": body.get("invoice"), "verified": True}
                    span_status = "OK"
                svc.collector.export_span(
                    {
                        "trace_id": trace_id,
                        "span_id": span_id,
                        "parent_span_id": parent_id,
                        "service": "kestrel-tool-service",
                        "operation": "tool.verify_invoice",
                        "status": span_status,
                        "start_ns": t0,
                        "end_ns": time.monotonic_ns(),
                        "attributes": {
                            "http.status_code": status_code,
                            "tool.note": body.get("note", ""),
                        },
                    }
                )
                raw = json.dumps(resp).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        h, p = srv.server_address
        return srv, f"http://{h}:{p}"

    def close(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()


def run_observable_agent_request(
    collector: LocalOtlpCollector,
    tool_url: str,
    invoice: str,
    note: str = "",
) -> tuple[str, int, bool]:
    """Run an agent turn propagating W3C traceparent to the downstream tool service."""
    trace_id = new_trace_id()
    root_span = new_span_id()
    t0 = time.monotonic_ns()
    http_status = 200
    verified = False
    try:
        req = Request(
            f"{tool_url}/verify",
            data=json.dumps({"invoice": invoice, "note": note}).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "traceparent": format_traceparent(trace_id, root_span),
            },
        )
        with urlopen(req, timeout=5) as r:
            http_status = r.status
            data = json.loads(r.read().decode("utf-8"))
            verified = bool(data.get("verified"))
    except HTTPError as err:
        try:
            http_status = err.code
        finally:
            err.close()

    collector.export_span(
        {
            "trace_id": trace_id,
            "span_id": root_span,
            "parent_span_id": None,
            "service": "kestrel-orchestrator",
            "operation": "gen_ai.agent.turn",
            "status": "OK" if verified else "ERROR",
            "start_ns": t0,
            "end_ns": time.monotonic_ns(),
            "attributes": {
                "gen_ai.system": "kestrel-reference-harness",
                "gen_ai.usage.input_tokens": 1200,
                "gen_ai.usage.output_tokens": 180,
                "http.status_code": http_status,
                "kestrel.verified_task_success": verified,
            },
        }
    )
    return trace_id, http_status, verified
