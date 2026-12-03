"""Automated test suite for Chapter 17 Durable Execution & SIGKILL Reconciliation Laboratory.

Run: python3 -m unittest -v test_durable_workflow
"""
from __future__ import annotations

from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from durable_engine import (
    DurableWorkflowStore,
    Harness,
    Intent,
    Ledger,
    NonDeterminismError,
    WorkflowContext,
    run_kestrel_durable_adjustment,
)


def make_env(tmp: str, wf_id: str = "WF-701"):
    p = Path(tmp)
    store = DurableWorkflowStore(p / "workflow.db")
    ledger = Ledger(p / "ledger.db")
    ledger.policy("Kestrel", 1, enabled=True)
    harness = Harness(p / "harness.db", ledger)
    intent = Intent("Kestrel", wf_id, "INV-701", 2500, 4, 1)
    return p, store, harness, ledger, intent


class TestDurableWorkflowLab(unittest.TestCase):
    def test_01_timer_signal_outbox_inbox_and_ch09_ledger_happy_path(self):
        with TemporaryDirectory() as tmp:
            _, store, harness, ledger, intent = make_env(tmp, "WF-HAPPY")
            st, reason = run_kestrel_durable_adjustment(store, "WF-HAPPY", intent, harness, ledger, now_s=0)
            self.assertEqual((st, reason), ("SUSPENDED", "timer:cooldown_60s@60"))

            # Advance past durable timer -> suspends waiting for human approval signal
            st, reason = run_kestrel_durable_adjustment(store, "WF-HAPPY", intent, harness, ledger, now_s=65)
            self.assertEqual((st, reason), ("SUSPENDED", "signal:human_approval"))

            # Deliver approval signal -> executes Chapter 9 Ledger commit + transactional outbox
            store.send_signal("WF-HAPPY", "human_approval", {"approved": True, "approver": "Meera"})
            st, reason = run_kestrel_durable_adjustment(store, "WF-HAPPY", intent, harness, ledger, now_s=70)
            self.assertEqual(st, "COMPLETED")
            self.assertEqual(ledger.count(), 1)
            self.assertEqual(harness.state(intent.key)[0], "VERIFIED")

            # Transactional outbox -> inbox delivery is idempotent
            new_d, dedup = store.relay_outbox_to_inbox("notification-svc")
            self.assertEqual((new_d, dedup), (1, 0))
            self.assertEqual(store.inbox_count(), 1)
            new_d2, _ = store.relay_outbox_to_inbox("notification-svc")
            self.assertEqual(new_d2, 0)
            self.assertEqual(store.inbox_count(), 1)

    def test_02_real_os_sigkill_after_external_commit_reconciles_with_exactly_one_row(self):
        with TemporaryDirectory() as tmp:
            base, store, harness, ledger, intent = make_env(tmp, "WF-SIGKILL")
            # Advance to ready-to-commit state (timer fired + approval signal delivered)
            run_kestrel_durable_adjustment(store, "WF-SIGKILL", intent, harness, ledger, now_s=0)
            run_kestrel_durable_adjustment(store, "WF-SIGKILL", intent, harness, ledger, now_s=65)
            store.send_signal("WF-SIGKILL", "human_approval", {"approved": True})

            # Spawn real child OS process that commits to Chapter 9 Ledger and immediately SIGKILLs itself!
            worker = Path(__file__).resolve().parent / "crash_worker.py"
            proc = subprocess.run([sys.executable, str(worker), str(base), "WF-SIGKILL"], capture_output=True)
            self.assertEqual(proc.returncode, -signal.SIGKILL)

            # Confirm external Ledger ALREADY has 1 committed row while workflow history lacks ActivityCompleted
            self.assertEqual(ledger.count(), 1)
            hist_kinds = [k for _, k, _ in store.history("WF-SIGKILL")]
            self.assertIn("ActivityScheduled", hist_kinds)
            self.assertNotIn("ActivityCompleted", hist_kinds)

            # Fresh worker process resumes, reconciles independently against Ledger, and completes with 1 row
            fresh_ledger = Ledger(base / "ledger.db")
            fresh_harness = Harness(base / "harness.db", fresh_ledger)
            st, _ = run_kestrel_durable_adjustment(store, "WF-SIGKILL", intent, fresh_harness, fresh_ledger, now_s=130)
            self.assertEqual(st, "COMPLETED")
            self.assertEqual(fresh_ledger.count(), 1)
            hist_after = [k for _, k, _ in store.history("WF-SIGKILL")]
            self.assertIn("ActivityReconciled", hist_after)

    def test_03_unreconcilable_receiver_holds_instead_of_claiming_exactly_once(self):
        with TemporaryDirectory() as tmp:
            base, store, harness, ledger, intent = make_env(tmp, "WF-UNREC")
            run_kestrel_durable_adjustment(store, "WF-UNREC", intent, harness, ledger, now_s=0)
            run_kestrel_durable_adjustment(store, "WF-UNREC", intent, harness, ledger, now_s=65)
            store.send_signal("WF-UNREC", "human_approval", {"approved": True})
            worker = Path(__file__).resolve().parent / "crash_worker.py"
            proc = subprocess.run([sys.executable, str(worker), str(base), "WF-UNREC"], capture_output=True)
            self.assertEqual(proc.returncode, -signal.SIGKILL)

            # If the external receiver exposes NO reconciliation readback API, workflow MUST hold rather than replay!
            st, reason = run_kestrel_durable_adjustment(
                store, "WF-UNREC", intent, harness, ledger, now_s=130, unreconcilable_receiver=True
            )
            self.assertEqual(st, "HELD_UNKNOWN")
            self.assertIn("uncertain_activity:commit_ledger_adjustment", reason)

    def test_04_workflow_versioning_patched_preserves_inflight_v1_and_upgrades_v2(self):
        with TemporaryDirectory() as tmp:
            _, store, harness, ledger, intent_v1 = make_env(tmp, "WF-V1")
            # Start WF-V1 on old v1 code (no compliance_check marker)
            st, _ = run_kestrel_durable_adjustment(store, "WF-V1", intent_v1, harness, ledger, now_s=0, use_v2_code=False)
            self.assertEqual(st, "SUSPENDED")

            # Deploy v2 code (with patched("v2_compliance_check")): in-flight WF-V1 replays safely WITHOUT NonDeterminismError!
            store.send_signal("WF-V1", "human_approval", {"approved": True})
            st1, _ = run_kestrel_durable_adjustment(store, "WF-V1", intent_v1, harness, ledger, now_s=70, use_v2_code=True)
            self.assertEqual(st1, "COMPLETED")
            v1_kinds = [k for _, k, _ in store.history("WF-V1")]
            self.assertNotIn("MarkerRecorded", v1_kinds)

            # Meanwhile a brand-new workflow WF-V2 takes the v2 path and records MarkerRecorded
            intent_v2 = Intent("Kestrel", "WF-V2", "INV-702", 1800, 4, 1)
            run_kestrel_durable_adjustment(store, "WF-V2", intent_v2, harness, ledger, now_s=0, use_v2_code=True)
            store.send_signal("WF-V2", "human_approval", {"approved": True})
            st2, _ = run_kestrel_durable_adjustment(store, "WF-V2", intent_v2, harness, ledger, now_s=70, use_v2_code=True)
            self.assertEqual(st2, "COMPLETED")
            v2_kinds = [k for _, k, _ in store.history("WF-V2")]
            self.assertIn("MarkerRecorded", v2_kinds)

    def test_05_unguarded_code_change_raises_non_determinism_error(self):
        with TemporaryDirectory() as tmp:
            _, store, harness, ledger, intent = make_env(tmp, "WF-NONDET")
            run_kestrel_durable_adjustment(store, "WF-NONDET", intent, harness, ledger, now_s=0)
            # Attempting to replay a different command at cursor 1 raises NonDeterminismError immediately!
            ctx = WorkflowContext(store, "WF-NONDET", now_s=10)
            ctx.workflow_time_s()  # matches seq 2 ClockRead
            with self.assertRaises(NonDeterminismError):
                ctx.wait_timer("wrong_timer_name", 999)

    def test_06_compensation_cancellation_and_expiry(self):
        with TemporaryDirectory() as tmp:
            _, store, harness, ledger, intent_rej = make_env(tmp, "WF-REJECT")
            run_kestrel_durable_adjustment(store, "WF-REJECT", intent_rej, harness, ledger, now_s=0)
            run_kestrel_durable_adjustment(store, "WF-REJECT", intent_rej, harness, ledger, now_s=65)
            store.send_signal("WF-REJECT", "human_approval", {"approved": False})
            st, _ = run_kestrel_durable_adjustment(store, "WF-REJECT", intent_rej, harness, ledger, now_s=70)
            self.assertEqual(st, "COMPENSATED")
            self.assertEqual(ledger.count(), 0)

            # Cancellation
            intent_can = Intent("Kestrel", "WF-CANCEL", "INV-703", 1000, 4, 1)
            run_kestrel_durable_adjustment(store, "WF-CANCEL", intent_can, harness, ledger, now_s=0)
            store.send_signal("WF-CANCEL", "cancel", {"by": "ops"})
            st_c, _ = run_kestrel_durable_adjustment(store, "WF-CANCEL", intent_can, harness, ledger, now_s=10)
            self.assertEqual(st_c, "CANCELLED")

            # Expiry
            intent_exp = Intent("Kestrel", "WF-EXP", "INV-704", 1000, 4, 1)
            run_kestrel_durable_adjustment(store, "WF-EXP", intent_exp, harness, ledger, now_s=0, expires_at_s=50)
            st_e, _ = run_kestrel_durable_adjustment(store, "WF-EXP", intent_exp, harness, ledger, now_s=100, expires_at_s=50)
            self.assertEqual(st_e, "EXPIRED")
            self.assertEqual(ledger.count(), 0)


if __name__ == "__main__":
    unittest.main()
