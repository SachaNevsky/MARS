#!/usr/bin/env bash
#
# MARS project setup. Run once on a fresh clone, from the repo root:
#   ./scripts/setup.sh
#
# Works on macOS, Linux, and Windows (via Git Bash).
# Checks prerequisites, creates .env, installs dependencies, starts the
# database, applies migrations, and creates the test database.

set -euo pipefail

# Always run from the repo root (one level up from this script).
cd "$(dirname "$0")/.."

# --- Colours for readable output (fall back to plain if unsupported) ---
if [[ -t 1 ]]; then
  BOLD=$(printf '\033[1m'); GREEN=$(printf '\033[32m')
  YELLOW=$(printf '\033[33m'); RED=$(printf '\033[31m'); RESET=$(printf '\033[0m')
else
  BOLD=""; GREEN=""; YELLOW=""; RED=""; RESET=""
fi

step() { echo; echo "${BOLD}==> $1${RESET}"; }
ok()   { echo "${GREEN}  [ok] $1${RESET}"; }
warn() { echo "${YELLOW}  [!] $1${RESET}"; }
fail() { echo "${RED}  [x] $1${RESET}"; }

# ============================================================
# 1. Check prerequisites
# ============================================================
step "Checking prerequisites"

missing=0

check_cmd() {
  # $1 = command, $2 = human name, $3 = install hint
  if command -v "$1" >/dev/null 2>&1; then
    ok "$2 found"
  else
    fail "$2 not found. $3"
    missing=1
  fi
}

check_cmd docker "Docker" "Install Docker Desktop: https://www.docker.com/products/docker-desktop/"
check_cmd node "Node.js" "Install Node.js 20.19+ or 22.12+: https://nodejs.org/"
check_cmd npm "npm" "Comes with Node.js: https://nodejs.org/"
check_cmd uv "uv" "Install uv: https://docs.astral.sh/uv/getting-started/installation/"

if [[ "$missing" -eq 1 ]]; then
  echo
  fail "Missing prerequisites above. Install them, then re-run this script."
  exit 1
fi

if docker info >/dev/null 2>&1; then
  ok "Docker daemon is running"
else
  fail "Docker is installed but not running. Start Docker Desktop and re-run."
  exit 1
fi

# ============================================================
# 2. Create .env if absent
# ============================================================
step "Setting up environment file (.env)"

if [[ -f .env ]]; then
  warn ".env already exists -- leaving it untouched."
else
  if [[ ! -f .env.example ]]; then
    fail ".env.example not found; cannot create .env."
    exit 1
  fi
  cp .env.example .env
  secret=$(uv run --no-project python -c "import secrets; print(secrets.token_urlsafe(32))")
  uv run --no-project python scripts/_set_jwt_secret.py "$secret"
  ok "Created .env with a freshly generated JWT_SECRET."
  warn "Review .env and change POSTGRES_PASSWORD / DATABASE_URL if needed."
fi

# ============================================================
# 3. Install Python dependencies (uv workspace)
# ============================================================
step "Installing Python dependencies (uv sync)"
uv sync
ok "Python workspace dependencies installed."

# ============================================================
# 4. Install frontend dependencies
# ============================================================
step "Installing frontend dependencies (npm install)"
( cd frontend && npm install )
ok "Frontend dependencies installed."

# ============================================================
# 5. Start Postgres
# ============================================================
step "Starting Postgres (docker compose up -d)"
docker compose up -d

echo "  Waiting for Postgres to be ready..."
db_user=$(grep -E '^POSTGRES_USER=' .env | cut -d= -f2-)
db_user=${db_user:-mars}
for i in $(seq 1 30); do
  if docker compose exec -T postgres pg_isready -U "$db_user" >/dev/null 2>&1; then
    ok "Postgres is accepting connections."
    break
  fi
  sleep 2
  if [[ "$i" -eq 30 ]]; then
    fail "Postgres did not become ready in time."
    exit 1
  fi
done

# ============================================================
# 6. Apply database migrations
# ============================================================
step "Applying database migrations (alembic upgrade head)"
( cd packages/api && uv run --env-file ../../.env alembic upgrade head )
ok "Schema is up to date."

# ============================================================
# 7. Create the test database
# ============================================================
step "Creating test database (mars_test)"
if docker compose exec -T postgres psql -U "$db_user" -lqt | cut -d '|' -f 1 | grep -qw mars_test; then
  warn "mars_test already exists -- leaving it."
else
  docker compose exec -T postgres psql -U "$db_user" -c "CREATE DATABASE mars_test;"
  ok "Created mars_test."
fi

# ============================================================
# Done
# ============================================================
step "Setup complete"
echo
echo "Next steps:"
echo
echo "  1. Create your first user:"
echo "       uv run --env-file .env python packages/api/scripts/create_user.py"
echo
echo "  2. Start the stack (in separate terminals):"
echo "       ./scripts/start-api.sh        # FastAPI backend"
echo "       ./scripts/start-frontend.sh   # React frontend"
echo "     (Postgres is already running from this setup.)"
echo
echo "  3. Open the app:  http://localhost:5173"
echo
