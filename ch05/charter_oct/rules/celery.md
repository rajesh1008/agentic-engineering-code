---
paths: ["ledgerd/tasks/**", "ledgerd/settings/celery_beat.py"]
---
# Celery task conventions
- Tasks are idempotent. Store an idempotency key on the row the task changes and check it first.
- Posting tasks use acks_late=True and max_retries=5 with exponential backoff starting at 30 seconds.
- Never call result.get() inside a task; chain tasks or use a chord.
- Long tasks report progress with tasks.progress.update(task_id, done, total) every 500 rows.
- Task names are dotted paths under ledgerd.tasks; do not rename a task that is already scheduled.
- Beat schedules live in settings/celery_beat.py. Changes need an SRE review (Rahul).
