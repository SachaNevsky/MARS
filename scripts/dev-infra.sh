#!/usr/bin/env bash
# Start the infrastructure for the VS Code tasks and keep running.
# Stops the containers (docker compose down) when this task is stopped.

set -euo pipefail
cd "$(dirname "$0")/.."

./scripts/start-infra.sh

quit_docker_desktop() {
  if docker desktop stop >/dev/null 2>&1; then
    return
  fi
  case "$(uname -s)" in
    Darwin) osascript -e 'quit app "Docker"' >/dev/null 2>&1 || true ;;
    MINGW* | MSYS* | CYGWIN*) taskkill //IM "Docker Desktop.exe" >/dev/null 2>&1 || true ;;
    Linux) systemctl --user stop docker-desktop >/dev/null 2>&1 || true ;;
  esac
}

stop_infra() {
  trap - EXIT INT TERM HUP
  echo "Stopping containers..."
  docker compose down || true
  echo "Quitting Docker Desktop..."
  quit_docker_desktop
}

trap stop_infra EXIT INT TERM HUP

echo "MARS infra running. Stop all tasks to shut it down."
while true; do
  sleep 3600 &
  wait $!
done