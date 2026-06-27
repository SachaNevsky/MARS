#!/usr/bin/env bash
# Start the Celery worker (processes analysis jobs).
# Run from anywhere: ./scripts/start-worker.sh   (Ctrl+C to stop)

set -euo pipefail
cd "$(dirname "$0")/.."

# --pool=solo is required on Windows (prefork pool misbehaves there) and is
# fine everywhere given our serial, one-job-at-a-time design.
uv run --env-file .env --package worker \
  celery -A worker.celery_app worker --loglevel=info --pool=solo
