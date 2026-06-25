from celery import Celery

from worker.config import BROKER_URL, QUEUE_NAME, RESULT_BACKEND

app = Celery(
    "contentindexer",
    broker=BROKER_URL,
    backend=RESULT_BACKEND or None,
    include=["worker.tasks"],
)

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_default_queue=QUEUE_NAME,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
)
