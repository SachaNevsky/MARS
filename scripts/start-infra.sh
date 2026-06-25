#!/usr/bin/env bash
# Ensure Docker is running and bring up the infrastructure containers
# (Postgres, Redis, the analysis pipeline, and Adminer).
# Cross-platform (Windows via Git Bash, macOS, Linux).
# Run from anywhere: ./scripts/start-infra.sh

set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_lib.sh

step "Starting infrastructure"

if ! ensure_docker_running; then
  exit 1
fi

echo "  Starting containers (postgres, redis, pipeline, adminer)..."
docker compose up -d
ok "Containers started."

# Wait for the health-checked services to report healthy. The pipeline
# image is large and can take a little while on first start.
echo "  Waiting for services to become healthy..."
services="postgres redis pipeline"
for svc in $services; do
  waited=0
  max=60
  while (( waited < max )); do
    status=$(docker compose ps --format '{{.Service}} {{.Health}}' 2>/dev/null \
             | awk -v s="$svc" '$1 == s {print $2}')
    # No health column (e.g. service has no healthcheck) -> treat "running" as ok.
    if [[ "$status" == "healthy" ]]; then
      ok "$svc is healthy."
      break
    fi
    if [[ -z "$status" ]]; then
      # Fall back to checking it's at least running.
      if docker compose ps --status running --format '{{.Service}}' \
         | grep -qw "$svc"; then
        ok "$svc is running."
        break
      fi
    fi
    sleep 2
    waited=$(( waited + 1 ))
  done
  if (( waited >= max )); then
    warn "$svc did not report healthy in time. Check: docker compose ps"
  fi
done

echo
echo "Infra is ready. In separate terminals, run:"
echo "  ./scripts/start-api.sh"
echo "  ./scripts/start-worker.sh"
echo "  ./scripts/start-frontend.sh"
