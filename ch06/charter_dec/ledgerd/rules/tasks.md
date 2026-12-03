**IRON.** Celery tasks are safe to retry: derive the idempotency key from the business key, never from the task id.
<!-- topic=task-idempotency paths=ledgerd/tasks/** lock= -->
*Traces to: the January 2026 double-posting of 212 adjustments.*
