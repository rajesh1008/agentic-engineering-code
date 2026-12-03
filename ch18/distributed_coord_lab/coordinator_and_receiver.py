"""Chapter 18 Distributed Orchestration Laboratory: Real Loopback HTTP + SQLite Services.

Two distinct networked HTTP services backed by separate SQLite databases:
1. CoordinatorServer: issues leases with strictly monotonic fencing tokens, enforces
   distributed budget reservations and admission-control backpressure (HTTP 429).
2. ReceiverServer: authoritative external store enforcing fencing-token monotonicity
   (Kleppmann 2016), optimistic concurrency versions, idempotency keys with immutable
   payload digests, and independent readback queries.

Offline, local 127.0.0.1 ephemeral TCP ports, Python 3.10+ standard library only.
"""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def canonical(val: Any) -> str:
    return json.dumps(val, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(val: Any) -> str:
    return sha256(canonical(val).encode()).hexdigest()


def quorum_valid(n: int, r: int, w: int) -> bool:
    """Strict quorum intersection: R + W > N (read sees latest write) and W > N/2 (no split-brain writes)."""
    return n >= 1 and 1 <= r <= n and 1 <= w <= n and (r + w > n) and (2 * w > n)


def raft_fault_tolerance(n: int) -> int:
    """Maximum crash failures tolerated by a majority-quorum consensus group of size N."""
    return (n - 1) // 2


@contextmanager
def db_tx(path: Path):
    conn = sqlite3.connect(path, isolation_level=None, timeout=5)
    try:
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


class CoordinatorStore:
    def __init__(self, path: Path, budget_units: int = 10, max_active_leases: int = 3) -> None:
        self.path = Path(path)
        self.max_active_leases = max_active_leases
        with db_tx(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v INTEGER)")
            db.execute("INSERT OR IGNORE INTO meta VALUES('fencing_seq', 0)")
            db.execute("INSERT OR IGNORE INTO meta VALUES('budget_remaining', ?)", (budget_units,))
            db.execute(
                "CREATE TABLE IF NOT EXISTS leases("
                "resource_id TEXT PRIMARY KEY, owner TEXT, token INTEGER, expires_at REAL)"
            )

    def acquire(self, resource_id: str, owner: str, ttl_s: float, cost_units: int, now_s: float) -> tuple[int, dict]:
        with db_tx(self.path) as db:
            # Prune expired leases for admission count
            active = int(
                db.execute("SELECT COUNT(*) FROM leases WHERE expires_at > ?", (now_s,)).fetchone()[0]
            )
            row = db.execute("SELECT owner, token, expires_at FROM leases WHERE resource_id=?", (resource_id,)).fetchone()
            if row and float(row[2]) > now_s and row[0] != owner:
                return 409, {"error": "lease_held", "holder": row[0], "token": int(row[1])}
            if not row and active >= self.max_active_leases:
                return 429, {"error": "admission_backpressure", "active_leases": active, "cap": self.max_active_leases}
            budget_rem = int(db.execute("SELECT v FROM meta WHERE k='budget_remaining'").fetchone()[0])
            if cost_units > budget_rem:
                return 429, {"error": "distributed_budget_exhausted", "remaining": budget_rem, "requested": cost_units}
            token = int(db.execute("SELECT v FROM meta WHERE k='fencing_seq'").fetchone()[0]) + 1
            db.execute("UPDATE meta SET v=? WHERE k='fencing_seq'", (token,))
            db.execute("UPDATE meta SET v=? WHERE k='budget_remaining'", (budget_rem - cost_units,))
            db.execute(
                "INSERT INTO leases VALUES(?,?,?,?) "
                "ON CONFLICT(resource_id) DO UPDATE SET owner=excluded.owner, token=excluded.token, expires_at=excluded.expires_at",
                (resource_id, owner, token, now_s + ttl_s),
            )
            return 200, {
                "resource_id": resource_id,
                "owner": owner,
                "fencing_token": token,
                "expires_at": now_s + ttl_s,
                "budget_remaining": budget_rem - cost_units,
            }


class ReceiverStore:
    """Authoritative external receiver enforcing fencing tokens, OCC version and idempotency."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.inject_drop_response_after_commit: bool = False
        with db_tx(self.path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS resources("
                "resource_id TEXT PRIMARY KEY, highest_token INTEGER, version INTEGER, value TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS effects("
                "idem_key TEXT PRIMARY KEY, resource_id TEXT, payload_hash TEXT, token INTEGER, version INTEGER, value TEXT)"
            )

    def apply_effect(
        self, resource_id: str, idem_key: str, fencing_token: int, expected_version: int, value: str
    ) -> tuple[int, dict]:
        p_hash = digest({"resource_id": resource_id, "value": value})
        with db_tx(self.path) as db:
            # 1. Idempotency check first
            ex = db.execute(
                "SELECT payload_hash, token, version, value FROM effects WHERE idem_key=?", (idem_key,)
            ).fetchone()
            if ex is not None:
                if ex[0] != p_hash:
                    return 409, {"error": "idempotency_payload_conflict", "idem_key": idem_key}
                return 200, {
                    "ok": True,
                    "deduplicated": True,
                    "fencing_token": int(ex[1]),
                    "version": int(ex[2]),
                    "value": ex[3],
                }
            # 2. Fencing token monotonicity + optimistic concurrency check
            res = db.execute(
                "SELECT highest_token, version, value FROM resources WHERE resource_id=?", (resource_id,)
            ).fetchone()
            cur_tok = int(res[0]) if res else 0
            cur_ver = int(res[1]) if res else 0
            if fencing_token < cur_tok:
                return 409, {
                    "error": "stale_fencing_token",
                    "received_token": fencing_token,
                    "highest_token": cur_tok,
                }
            if expected_version != cur_ver:
                return 409, {
                    "error": "optimistic_concurrency_conflict",
                    "expected_version": expected_version,
                    "current_version": cur_ver,
                }
            new_ver = cur_ver + 1
            db.execute(
                "INSERT INTO resources VALUES(?,?,?,?) "
                "ON CONFLICT(resource_id) DO UPDATE SET highest_token=excluded.highest_token, version=excluded.version, value=excluded.value",
                (resource_id, fencing_token, new_ver, value),
            )
            db.execute(
                "INSERT INTO effects VALUES(?,?,?,?,?,?)",
                (idem_key, resource_id, p_hash, fencing_token, new_ver, value),
            )
        return 200, {"ok": True, "deduplicated": False, "fencing_token": fencing_token, "version": new_ver, "value": value}

    def read_resource(self, resource_id: str) -> dict | None:
        with db_tx(self.path) as db:
            row = db.execute(
                "SELECT highest_token, version, value FROM resources WHERE resource_id=?", (resource_id,)
            ).fetchone()
        if not row:
            return None
        return {"resource_id": resource_id, "highest_token": int(row[0]), "version": int(row[1]), "value": row[2]}

    def effect_count(self) -> int:
        with db_tx(self.path) as db:
            return int(db.execute("SELECT COUNT(*) FROM effects").fetchone()[0])


def start_coordinator_server(store: CoordinatorStore) -> tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/lease/acquire":
                code, resp = store.acquire(
                    body["resource_id"],
                    body["owner"],
                    float(body["ttl_s"]),
                    int(body.get("cost_units", 1)),
                    float(body.get("now_s", time.monotonic())),
                )
            else:
                code, resp = 404, {"error": "not_found"}
            raw = canonical(resp).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    host, port = srv.server_address
    return srv, f"http://{host}:{port}"


def start_receiver_server(store: ReceiverStore) -> tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path.startswith("/effects/"):
                rid = self.path[len("/effects/") :]
                data = store.read_resource(rid)
                code, resp = (200, data) if data is not None else (404, {"error": "missing"})
            else:
                code, resp = 404, {"error": "not_found"}
            raw = canonical(resp).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/effects":
                code, resp = store.apply_effect(
                    body["resource_id"],
                    body["idem_key"],
                    int(body["fencing_token"]),
                    int(body["expected_version"]),
                    str(body["value"]),
                )
                if store.inject_drop_response_after_commit and code == 200:
                    # Simulate network partition dropping reply AFTER authoritative commit!
                    store.inject_drop_response_after_commit = False
                    self.send_response(504)
                    self.end_headers()
                    return
            else:
                code, resp = 404, {"error": "not_found"}
            raw = canonical(resp).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    host, port = srv.server_address
    return srv, f"http://{host}:{port}"


def http_json(method: str, url: str, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    data = canonical(payload).encode("utf-8") if payload is not None else None
    req = Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except HTTPError as err:
        try:
            raw = err.read().decode("utf-8")
            return err.code, (json.loads(raw) if raw else {})
        finally:
            err.close()
