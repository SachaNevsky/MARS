#!/usr/bin/env bash
# Start the FastAPI dev server with auto-reload.
# Run from the MARS root: ./scripts/start-api.sh
# Ctrl+C to stop. Re-run as needed.

set -euo pipefail

uv run --env-file .env uvicorn app.main:app --reload --port 8000 --app-dir packages/api
