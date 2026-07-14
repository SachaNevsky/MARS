#!/usr/bin/env bash
# Start the Vite dev server with auto-reload.
# Run from the MARS root: ./scripts/start-frontend.sh

set -euo pipefail

cd "$(dirname "$0")/.."
cd frontend
npm run dev -- --host
