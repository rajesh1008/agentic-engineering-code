"""Child process helper that commits an external Chapter 9 Ledger row and immediately dies via SIGKILL
before the durable workflow engine can record ActivityCompleted in its SQLite history.
"""
from __future__ import annotations

import os
from pathlib import Path
import signal
import sys

from durable_engine import DurableWorkflowStore, Harness, Intent, Ledger, run_kestrel_durable_adjustment


def main() -> None:
    base = Path(sys.argv[1])
    wf_id = sys.argv[2]
    store = DurableWorkflowStore(base / "workflow.db")
    ledger = Ledger(base / "ledger.db")
    harness = Harness(base / "harness.db", ledger)
    intent = Intent("Kestrel", wf_id, "INV-701", 2500, 4, 1)

    def sigkill_after_external_commit() -> None:
        # At this exact instant, the Chapter 9 Ledger SQLite transaction has committed to disk,
        # while workflow.db has only ActivityScheduled (NO ActivityCompleted).
        os.kill(os.getpid(), signal.SIGKILL)

    run_kestrel_durable_adjustment(
        store=store,
        wf_id=wf_id,
        intent=intent,
        harness=harness,
        ledger=ledger,
        now_s=120,
        on_before_ack=sigkill_after_external_commit,
    )


if __name__ == "__main__":
    main()
