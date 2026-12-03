"""Chapter 17 Event-Sourced Durable Workflow Engine integrated with Chapter 9's SQLite kernel.

Demonstrates:
- Deterministic event-sourced workflow replay with strict NonDeterminismError detection.
- Workflow versioning via patched(change_id) markers so in-flight v1 histories replay safely
  while new workflows take v2 paths.
- Durable timers, workflow expiry, human approval signals, read-only queries, cancellation,
  transactional outbox + receiver inbox deduplication, and compensation records.
- Direct integration with ch09/kernel_lab/kernel.py (Intent, Harness, Ledger, FlatPort)
  for real multi-process SIGKILL crash-after-external-effect recovery via independent
  receiver-side reconciliation.
- Explicit contrast with a non-idempotent, non-reconcilable receiver (proving why durable
  workflow persistence alone does not create end-to-end exactly-once business effects).

Offline, deterministic, Python 3.10+ standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import json
import sqlite3
import sys
from typing import Any, Callable

_CH09_KERNEL_DIR = Path(__file__).resolve().parents[2] / "ch09" / "kernel_lab"
if str(_CH09_KERNEL_DIR) not in sys.path:
    sys.path.insert(0, str(_CH09_KERNEL_DIR))

from kernel import FlatPort, Harness, Intent, Ledger, canonical, digest, transaction  # type: ignore  # noqa: E402


class NonDeterminismError(RuntimeError):
    """Raised when replaying workflow code emits a command sequence incompatible with recorded history."""


class WorkflowSuspended(Exception):
    """Internal control-flow signal: workflow cleanly yielded waiting for a durable timer or signal."""

    def __init__(self, waiting_for: str) -> None:
        super().__init__(waiting_for)
        self.waiting_for = waiting_for


class DurableWorkflowStore:
    """SQLite append-only workflow event history, transactional outbox and inbox store."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        with transaction(self.path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS history("
                "wf_id TEXT, seq INTEGER, kind TEXT, payload TEXT, "
                "PRIMARY KEY(wf_id, seq))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS signals("
                "wf_id TEXT, seq INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, payload TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS outbox("
                "msg_id TEXT PRIMARY KEY, wf_id TEXT, topic TEXT, payload TEXT, delivered INTEGER)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS inbox("
                "msg_id TEXT PRIMARY KEY, receiver TEXT, payload_hash TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS workflows("
                "wf_id TEXT PRIMARY KEY, status TEXT, reason TEXT, expires_at_s INTEGER)"
            )

    def init_workflow(self, wf_id: str, expires_at_s: int = 86_400) -> None:
        with transaction(self.path) as db:
            row = db.execute("SELECT status FROM workflows WHERE wf_id=?", (wf_id,)).fetchone()
            if not row:
                db.execute("INSERT INTO workflows VALUES(?,?,?,?)", (wf_id, "RUNNING", "", expires_at_s))
                self._append(db, wf_id, "WorkflowStarted", {"expires_at_s": expires_at_s})

    def _append(self, db: sqlite3.Connection, wf_id: str, kind: str, payload: dict[str, Any]) -> int:
        row = db.execute("SELECT COALESCE(MAX(seq), 0) FROM history WHERE wf_id=?", (wf_id,)).fetchone()
        nxt = int(row[0]) + 1
        db.execute("INSERT INTO history VALUES(?,?,?,?)", (wf_id, nxt, kind, canonical(payload)))
        return nxt

    def append_event(self, wf_id: str, kind: str, payload: dict[str, Any]) -> int:
        with transaction(self.path) as db:
            return self._append(db, wf_id, kind, payload)

    def append_event_and_outbox(
        self, wf_id: str, kind: str, payload: dict[str, Any], msg_id: str, topic: str
    ) -> None:
        """Transactional outbox: event history and outbound notification commit in ONE SQLite transaction."""
        with transaction(self.path) as db:
            self._append(db, wf_id, kind, payload)
            db.execute(
                "INSERT OR IGNORE INTO outbox VALUES(?,?,?,?,0)",
                (msg_id, wf_id, topic, canonical(payload)),
            )

    def history(self, wf_id: str) -> list[tuple[int, str, dict[str, Any]]]:
        with transaction(self.path) as db:
            rows = db.execute(
                "SELECT seq, kind, payload FROM history WHERE wf_id=? ORDER BY seq", (wf_id,)
            ).fetchall()
        return [(int(seq), kind, json.loads(p)) for seq, kind, p in rows]

    def send_signal(self, wf_id: str, name: str, payload: dict[str, Any]) -> None:
        with transaction(self.path) as db:
            db.execute("INSERT INTO signals(wf_id, name, payload) VALUES(?,?,?)", (wf_id, name, canonical(payload)))

    def get_signal(self, wf_id: str, name: str) -> dict[str, Any] | None:
        with transaction(self.path) as db:
            row = db.execute(
                "SELECT payload FROM signals WHERE wf_id=? AND name=? ORDER BY seq LIMIT 1",
                (wf_id, name),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def set_status(self, wf_id: str, status: str, reason: str) -> None:
        with transaction(self.path) as db:
            db.execute("UPDATE workflows SET status=?, reason=? WHERE wf_id=?", (status, reason, wf_id))

    def query_status(self, wf_id: str) -> tuple[str, str, int]:
        with transaction(self.path) as db:
            row = db.execute("SELECT status, reason, expires_at_s FROM workflows WHERE wf_id=?", (wf_id,)).fetchone()
        if not row:
            return ("MISSING", "", 0)
        return (row[0], row[1], int(row[2]))

    def relay_outbox_to_inbox(self, receiver: str) -> tuple[int, int]:
        """Deliver undelivered outbox messages to receiver inbox with idempotent deduplication."""
        delivered_new = 0
        dedup_hits = 0
        with transaction(self.path) as db:
            rows = db.execute("SELECT msg_id, payload FROM outbox WHERE delivered=0").fetchall()
            for msg_id, payload in rows:
                h = digest(payload)
                ex = db.execute("SELECT payload_hash FROM inbox WHERE msg_id=?", (msg_id,)).fetchone()
                if ex is None:
                    db.execute("INSERT INTO inbox VALUES(?,?,?)", (msg_id, receiver, h))
                    delivered_new += 1
                else:
                    if ex[0] != h:
                        raise RuntimeError(f"inbox payload conflict for {msg_id}")
                    dedup_hits += 1
                db.execute("UPDATE outbox SET delivered=1 WHERE msg_id=?", (msg_id,))
        return delivered_new, dedup_hits

    def inbox_count(self) -> int:
        with transaction(self.path) as db:
            return int(db.execute("SELECT COUNT(*) FROM inbox").fetchone()[0])


class WorkflowContext:
    """Deterministic replay cursor over a workflow's recorded event history."""

    def __init__(self, store: DurableWorkflowStore, wf_id: str, now_s: int) -> None:
        self.store = store
        self.wf_id = wf_id
        self.now_s = now_s
        self._events = store.history(wf_id)
        # Skip WorkflowStarted (seq 1)
        self._cursor = 1 if self._events and self._events[0][1] == "WorkflowStarted" else 0

    def _is_replaying(self) -> bool:
        return self._cursor < len(self._events)

    def _next_recorded(self) -> tuple[int, str, dict[str, Any]]:
        ev = self._events[self._cursor]
        self._cursor += 1
        return ev

    def patched(self, patch_id: str) -> bool:
        """Temporal-style patching: new runs record MarkerRecorded(patch_id) and take v2;
        replaying legacy histories without that marker take v1 without NonDeterminismError."""
        if self._is_replaying():
            _, kind, payload = self._events[self._cursor]
            if kind == "MarkerRecorded" and payload.get("patch_id") == patch_id:
                self._cursor += 1
                return True
            return False
        self.store.append_event(self.wf_id, "MarkerRecorded", {"patch_id": patch_id})
        return True

    def workflow_time_s(self) -> int:
        """Deterministic workflow clock: returns recorded logical time during replay."""
        if self._is_replaying():
            _, kind, payload = self._next_recorded()
            if kind != "ClockRead":
                raise NonDeterminismError(f"expected ClockRead during replay, saw {kind}")
            return int(payload["now_s"])
        self.store.append_event(self.wf_id, "ClockRead", {"now_s": self.now_s})
        return self.now_s

    def wait_timer(self, timer_id: str, fire_at_s: int) -> None:
        if self._is_replaying():
            _, kind, payload = self._next_recorded()
            if kind != "TimerScheduled" or payload.get("timer_id") != timer_id:
                raise NonDeterminismError(f"expected TimerScheduled({timer_id}), saw {kind}({payload})")
            if self._is_replaying() and self._events[self._cursor][1] == "TimerFired":
                _, _, fpay = self._next_recorded()
                if fpay.get("timer_id") != timer_id:
                    raise NonDeterminismError(f"mismatched TimerFired: {fpay}")
                return
            if self.now_s >= fire_at_s:
                self.store.append_event(self.wf_id, "TimerFired", {"timer_id": timer_id, "fired_at_s": self.now_s})
                return
            raise WorkflowSuspended(f"timer:{timer_id}@{fire_at_s}")
        self.store.append_event(self.wf_id, "TimerScheduled", {"timer_id": timer_id, "fire_at_s": fire_at_s})
        if self.now_s >= fire_at_s:
            self.store.append_event(self.wf_id, "TimerFired", {"timer_id": timer_id, "fired_at_s": self.now_s})
            return
        raise WorkflowSuspended(f"timer:{timer_id}@{fire_at_s}")

    def wait_signal(self, signal_name: str) -> dict[str, Any]:
        if self._is_replaying():
            _, kind, payload = self._next_recorded()
            if kind != "SignalConsumed" or payload.get("name") != signal_name:
                raise NonDeterminismError(f"expected SignalConsumed({signal_name}), saw {kind}({payload})")
            return payload["data"]
        sig = self.store.get_signal(self.wf_id, signal_name)
        if sig is None:
            raise WorkflowSuspended(f"signal:{signal_name}")
        self.store.append_event(self.wf_id, "SignalConsumed", {"name": signal_name, "data": sig})
        return sig

    def run_activity(
        self,
        activity_id: str,
        fn: Callable[[], dict[str, Any]],
        reconcile_fn: Callable[[], dict[str, Any] | None] | None = None,
    ) -> dict[str, Any]:
        """Execute or replay a side-effecting activity.

        If a previous process was SIGKILLed after ActivityScheduled (and potentially after
        committing externally) before ActivityCompleted was persisted, invoke reconcile_fn
        against authoritative receiver-side evidence instead of blindly re-running fn().
        """
        if self._is_replaying():
            _, kind, payload = self._next_recorded()
            if kind != "ActivityScheduled" or payload.get("activity_id") != activity_id:
                raise NonDeterminismError(f"expected ActivityScheduled({activity_id}), saw {kind}({payload})")
            if self._is_replaying() and self._events[self._cursor][1] in ("ActivityCompleted", "ActivityReconciled"):
                _, _, rpay = self._next_recorded()
                if rpay.get("activity_id") != activity_id:
                    raise NonDeterminismError(f"mismatched ActivityCompleted: {rpay}")
                return rpay["result"]
            # Crash recovery path: activity was scheduled, process died before recording completion!
            if reconcile_fn is not None:
                rec = reconcile_fn()
                if rec is not None:
                    self.store.append_event(
                        self.wf_id, "ActivityReconciled", {"activity_id": activity_id, "result": rec}
                    )
                    return rec
            raise RuntimeError(f"uncertain_activity:{activity_id}")

        self.store.append_event(self.wf_id, "ActivityScheduled", {"activity_id": activity_id})
        result = fn()
        self.store.append_event(self.wf_id, "ActivityCompleted", {"activity_id": activity_id, "result": result})
        return result


def run_kestrel_durable_adjustment(
    store: DurableWorkflowStore,
    wf_id: str,
    intent: Intent,
    harness: Harness,
    ledger: Ledger,
    now_s: int,
    use_v2_code: bool = False,
    unreconcilable_receiver: bool = False,
    on_before_ack: Callable[[], None] | None = None,
    expires_at_s: int = 86_400,
) -> tuple[str, str]:
    """Run or resume a durable adjustment workflow integrated with Chapter 9's SQLite Harness & Ledger."""
    store.init_workflow(wf_id, expires_at_s=expires_at_s)
    status, reason, exp_s = store.query_status(wf_id)
    if status in ("COMPLETED", "CANCELLED", "EXPIRED", "COMPENSATED", "HELD_UNKNOWN"):
        return status, reason

    # Check cancellation signal or expiry before resuming
    if store.get_signal(wf_id, "cancel") is not None:
        store.append_event(wf_id, "WorkflowCancelled", {"at_s": now_s})
        store.set_status(wf_id, "CANCELLED", "cancelled_by_signal")
        return "CANCELLED", "cancelled_by_signal"
    if now_s > exp_s:
        store.append_event(wf_id, "WorkflowExpired", {"at_s": now_s, "expires_at_s": exp_s})
        store.set_status(wf_id, "EXPIRED", "workflow_ttl_exceeded")
        return "EXPIRED", "workflow_ttl_exceeded"

    ctx = WorkflowContext(store, wf_id, now_s=now_s)
    try:
        # Step 1: Deterministic workflow clock & optional v2 compliance check guarded by patched()
        started_at = ctx.workflow_time_s()
        if use_v2_code and ctx.patched("v2_compliance_check"):
            ctx.run_activity("compliance_check", lambda: {"compliant": True, "at": started_at})

        # Step 2: Wait for durable cooldown timer (e.g. 60s)
        ctx.wait_timer("cooldown_60s", started_at + 60)

        # Step 3: Wait for human approval signal
        approval_sig = ctx.wait_signal("human_approval")
        if not approval_sig.get("approved"):
            # Record explicit compensation / rejection event in history
            store.append_event(wf_id, "CompensationRecorded", {"reason": "human_rejected"})
            store.set_status(wf_id, "COMPENSATED", "human_rejected")
            return "COMPENSATED", "human_rejected"

        # Step 4: Execute durable external business effect via Chapter 9 SQLite Harness + Ledger
        def do_commit() -> dict[str, Any]:
            st = harness.plan(intent, FlatPort())
            if st not in ("PROPOSED", "VERIFIED"):
                raise RuntimeError(f"plan failed: {st}")
            if st == "PROPOSED":
                res_st = harness.dispatch(intent, intent.approval)
            else:
                res_st = "VERIFIED"
            if on_before_ack is not None:
                on_before_ack()
            return {"kernel_state": res_st, "key": intent.key}

        def do_reconcile() -> dict[str, Any] | None:
            if unreconcilable_receiver:
                # Non-idempotent receiver with no readback API: cannot establish whether commit occurred!
                return None
            rec_state = harness.reconcile(intent)
            if rec_state == "VERIFIED":
                return {"kernel_state": "VERIFIED", "key": intent.key, "reconciled": True}
            return None

        act_res = ctx.run_activity("commit_ledger_adjustment", do_commit, reconcile_fn=do_reconcile)

        # Step 5: Transactional outbox notification + completion
        store.append_event_and_outbox(
            wf_id,
            "WorkflowCompleted",
            {"result": act_res},
            msg_id=f"outbox:{wf_id}:completed",
            topic="kestrel.adjustments.completed",
        )
        store.set_status(wf_id, "COMPLETED", "verified_and_outbox_enqueued")
        return "COMPLETED", "verified_and_outbox_enqueued"

    except WorkflowSuspended as susp:
        store.set_status(wf_id, "SUSPENDED", susp.waiting_for)
        return "SUSPENDED", susp.waiting_for
    except RuntimeError as exc:
        if str(exc).startswith("uncertain_activity:"):
            store.append_event(wf_id, "WorkflowHeldUnknown", {"error": str(exc)})
            store.set_status(wf_id, "HELD_UNKNOWN", str(exc))
            return "HELD_UNKNOWN", str(exc)
        raise
