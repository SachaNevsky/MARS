#!/usr/bin/env bash
# Ensure Docker is running and bring up the Postgres container.
# Cross-platform (Windows via Git Bash, macOS, Linux).
# Run from anywhere: ./scripts/start-infra.sh

set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_lib.sh

step "Starting infrastructure"

if ! ensure_docker_running; then
  exit 1
fi

echo "  Starting Postgres container..."
docker compose up -d
ok "Postgres container is up."

echo
echo "Infra is ready. Run ./scripts/start-api.sh in another terminal."
