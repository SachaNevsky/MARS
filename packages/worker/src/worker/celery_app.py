from celery import Celery

from shared.config import settings

celery_app = Celery("mars", broker=settings.redis_url)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,  # results/status live in Postgres, not Celery
    task_track_started=True,
    task_acks_late=True,  # re-deliver a job if the worker dies mid-task
    worker_prefetch_multiplier=1,  # one heavy job at a time
)

# Ensure the tasks module is imported so the task registers.
celery_app.autodiscover_tasks(["worker"])
