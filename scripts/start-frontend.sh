#!/usr/bin/env bash
# Start the Vite dev server with auto-reload.
# Run from the MARS root: ./scripts/start-frontend.sh
# Ctrl+C to stop. Re-run as needed.

set -euo pipefail

cd "$(dirname "$0")/.."   # always run from repo root regardless of cwd
cd frontend
npm run dev
