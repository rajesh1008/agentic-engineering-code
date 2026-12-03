"""A minimal OpenTelemetry-shaped tracer for an agent loop (stdlib only).

Spans carry W3C-sized IDs (32-hex trace, 16-hex span), a parent, a kind, start and end
times in nanoseconds, attributes, events and a status, which is the shape an OTLP exporter
would send. Attribute names follow the OpenTelemetry GenAI semantic conventions where
they exist (gen_ai.*, still marked Development) and a namespaced prefix (kestrel.*) where
they do not. A virtual clock lets the simulation advance time without sleeping.
"""
import contextlib
import contextvars
import hashlib
import json

_current = contextvars.ContextVar("current_span", default=None)


def trace_id_for(dispute_id: str) -> str:
    """One trace ID per dispute: derived from the dispute record, so every session,
    agent, tool call and A2A task for D-nnnn lands in the same trace."""
    return hashlib.sha256(f"kestrel-dispute:{dispute_id}".encode()).hexdigest()[:32]


class VirtualClock:
    def __init__(self, start_ns: int = 0):
        self.now_ns = start_ns

    def set(self, ns: int):
        self.now_ns = ns

    def advance_ms(self, ms: float):
        self.now_ns += int(ms * 1_000_000)


class Span:
    def __init__(self, tracer, name, kind, trace_id, parent, attributes):
        self.tracer, self.name, self.kind = tracer, name, kind
        self.trace_id = trace_id
        self.parent_span_id = parent.span_id if parent else None
        self.span_id = tracer.new_span_id()
        self.start_ns = tracer.clock.now_ns
        self.end_ns = None
        self.attributes = dict(attributes or {})
        self.events = []
        self.status = "UNSET"

    def set_attribute(self, key, value):
        self.attributes[key] = value

    def add_event(self, name, attributes=None):
        self.events.append({"name": name, "time_ns": self.tracer.clock.now_ns,
                            "attributes": dict(attributes or {})})

    def set_status(self, code, description=""):
        self.status = code if not description else f"{code}: {description}"

    def to_dict(self):
        return {"trace_id": self.trace_id, "span_id": self.span_id,
                "parent_span_id": self.parent_span_id, "name": self.name, "kind": self.kind,
                "start_ns": self.start_ns, "end_ns": self.end_ns,
                "attributes": self.attributes, "events": self.events, "status": self.status}


class Tracer:
    def __init__(self, service_name, clock, exporter, seed=0):
        self.service_name, self.clock, self.exporter = service_name, clock, exporter
        self._n = 0
        self._seed = seed

    def new_span_id(self) -> str:
        self._n += 1
        return hashlib.sha256(f"{self.service_name}:{self._seed}:{self._n}".encode()).hexdigest()[:16]

    @contextlib.contextmanager
    def span(self, name, kind="INTERNAL", attributes=None, trace_id=None):
        parent = _current.get()
        tid = trace_id or (parent.trace_id if parent else None)
        if tid is None:
            raise ValueError("a root span needs a trace_id (one per dispute)")
        s = Span(self, name, kind, tid, parent, attributes)
        s.attributes.setdefault("service.name", self.service_name)
        token = _current.set(s)
        try:
            yield s
        except Exception as exc:  # recorded, then re-raised: telemetry never swallows errors
            s.set_attribute("error.type", type(exc).__name__)
            s.set_status("ERROR", str(exc))
            raise
        finally:
            s.end_ns = self.clock.now_ns
            _current.reset(token)
            self.exporter.export(s.to_dict())


class JsonlExporter:
    """Append-only, one span per line: the cheapest durable form of a trace."""
    def __init__(self, path):
        self.f = open(path, "w")

    def export(self, span: dict):
        self.f.write(json.dumps(span, sort_keys=True) + "\n")

    def close(self):
        self.f.close()


class ListExporter:
    def __init__(self):
        self.spans = []

    def export(self, span: dict):
        self.spans.append(span)
