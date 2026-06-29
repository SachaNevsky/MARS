#!/usr/bin/env bash
# Start the Celery worker (processes analysis jobs).
# Run from anywhere: ./scripts/start-worker.sh

set -euo pipefail
cd "$(dirname "$0")/.."

# --pool=solo is required on Windows
uv run --env-file .env --package worker \
  celery -A worker.celery_app worker --loglevel=info --pool=solo
