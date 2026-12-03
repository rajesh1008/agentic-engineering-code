# Chapter 17 Durable Execution & SIGKILL Reconciliation Laboratory (`ch17/durable_workflow_lab`)

## Learning objectives

- Implement an event-sourced deterministic workflow replay engine with `NonDeterminismError` enforcement and Temporal-style `patched()` workflow versioning.
- Integrate Chapter 9's SQLite `Harness` and `Ledger` (`ch09/kernel_lab/kernel.py`) into a multi-process durable workflow.
- Demonstrate real OS `SIGKILL` process termination strictly between an external ledger commit and local workflow acknowledgement, recovering via independent receiver-side reconciliation with exactly 1 committed ledger row.
- Contrast idempotent reconcilable receivers with non-idempotent receivers lacking reconciliation APIs, proving why durable persistence alone does not yield end-to-end exactly-once business effects.

## Prerequisites & Execution

- Python 3.10+ standard library only (`os`, `signal`, `sqlite3`, `subprocess`, `tempfile`, `unittest`).
- Run from `agentic-engineering-code/ch17/durable_workflow_lab/`:

```bash
python3 -m unittest -v test_durable_workflow
```

## Production limitations

- Uses local SQLite files and a local child process (`os.kill(..., signal.SIGKILL)`) to model Temporal's event-sourced replay semantics without requiring a running Temporal server; real multi-host production deployments should run a managed or self-hosted Temporal/Restate cluster with replicated storage and TLS-authenticated workers.

## Relevant book-section references

- Chapter 17, *Event-sourced durable workflows, versioning and crash-window reconciliation* (`EPUB/text/ch023.xhtml`).
- Chapter 9, *Anatomy of a Harness* (`ch09/kernel_lab/kernel.py`).
