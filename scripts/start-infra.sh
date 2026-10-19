#!/usr/bin/env bash
# Ensure Docker is running and bring up the infrastructure containers
# (Postgres, Redis, the analysis pipeline, and Adminer).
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

echo "  Waiting for services to become healthy..."
services="postgres redis pipeline"
for svc in $services; do
  waited=0
  max=60
  while (( waited < max )); do
    status=$(docker compose ps --format '{{.Service}} {{.Health}}' 2>/dev/null \
             | awk -v s="$svc" '$1 == s {print $2}')
    if [[ "$status" == "healthy" ]]; then
      ok "$svc is healthy."
      break
    fi
    if [[ -z "$status" ]]; then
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
    exit 1
  fi
done

echo
echo "Infra is ready. In separate terminals, run:"
echo "  ./scripts/start-api.sh"
echo "  ./scripts/start-worker.sh"
echo "  ./scripts/start-frontend.sh"
