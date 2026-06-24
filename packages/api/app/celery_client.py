"""Thin Celery client for the API to enqueue jobs.

The API does NOT import the worker package — it publishes by task name to
the same Redis broker. Both sides read redis_url from shared.config, so the
broker is the single source of truth and there's no api->worker dependency.
"""

from celery import Celery

from shared.config import settings

celery_client = Celery("mars", broker=settings.redis_url)
celery_client.conf.task_serializer = "json"

ANALYSIS_TASK = "worker.run_analysis"
