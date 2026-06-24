#!/usr/bin/env bash
# Start the FastAPI dev server with auto-reload. Cross-platform.
# Run from anywhere: ./scripts/start-api.sh   (Ctrl+C to stop)

set -euo pipefail
cd "$(dirname "$0")/.."

uv run --env-file .env uvicorn app.main:app --reload --port 8000 --app-dir packages/api
