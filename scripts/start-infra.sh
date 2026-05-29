#!/usr/bin/env bash
# Start Docker Desktop (if needed) and bring up the Postgres container.
# Run once per session, from the MARS root: ./scripts/start-infra.sh

set -euo pipefail

# 1) Check if Docker is responding. If not, launch Docker Desktop and wait.
echo "Checking Docker..."

if docker info --format '{{.ServerVersion}}' >/dev/null 2>&1; then
    echo "Docker is already running."
else
    echo "Docker is not running. Launching Docker Desktop..."

    # Standard install path on Windows. PROGRAMFILES is set by Windows even in Git Bash.
    DOCKER_EXE="$PROGRAMFILES/Docker/Docker/Docker Desktop.exe"

    if [[ ! -f "$DOCKER_EXE" ]]; then
        echo "ERROR: Could not find Docker Desktop at: $DOCKER_EXE" >&2
        exit 1
    fi

    # Launch detached so this script doesn't hang.
    # `start` is a Windows builtin available via cmd.
    cmd //c start "" "$DOCKER_EXE"

    echo "Waiting for Docker daemon to be ready (this can take ~30s)..."
    timeout=120
    elapsed=0
    while (( elapsed < timeout )); do
        sleep 2
        elapsed=$(( elapsed + 2 ))
        if docker info --format '{{.ServerVersion}}' >/dev/null 2>&1; then
            echo "Docker is ready."
            break
        fi
        echo "  ...still waiting (${elapsed}s)"
    done

    if ! docker info --format '{{.ServerVersion}}' >/dev/null 2>&1; then
        echo "ERROR: Docker did not become ready within ${timeout}s." >&2
        exit 1
    fi
fi

# 2) Bring up the Postgres container (idempotent — does nothing if already up).
echo "Starting Postgres container..."
docker compose up -d

echo
echo "Infra is ready. Run ./scripts/start-api.sh in another terminal."
