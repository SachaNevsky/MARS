#!/usr/bin/env bash
#
# MARS project setup. Run once on a fresh clone, from anywhere:
#   ./scripts/setup.sh
#
# Cross-platform: macOS, Linux, and Windows (via Git Bash).
# Checks prerequisites, creates .env, installs dependencies, starts the
# database container, applies migrations, and creates the test database.

set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/_lib.sh

# ============================================================
# 1. Check prerequisites
# ============================================================
step "Checking prerequisites"
missing=0
check_cmd() {
  if command -v "$1" >/dev/null 2>&1; then
    ok "$2 found"
  else
    fail "$2 not found. $3"
    missing=1
  fi
}
check_cmd docker "Docker" "Install: https://docs.docker.com/get-docker/"
check_cmd node "Node.js" "Install Node 20.19+ or 22.12+: https://nodejs.org/"
check_cmd npm "npm" "Comes with Node.js: https://nodejs.org/"
check_cmd uv "uv" "Install uv: https://docs.astral.sh/uv/getting-started/installation/"

if [[ "$missing" -eq 1 ]]; then
  echo; fail "Missing prerequisites above. Install them, then re-run."
  exit 1
fi

# ============================================================
# 2. Ensure Docker is running (starts it if possible)
# ============================================================
step "Ensuring Docker is running"
if ! ensure_docker_running; then
  exit 1
fi

# ============================================================
# 3. Create .env if absent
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
# 4. Install Python dependencies
# ============================================================
step "Installing Python dependencies (uv sync)"
uv sync
ok "Python workspace dependencies installed."

# ============================================================
# 5. Install frontend dependencies
# ============================================================
step "Installing frontend dependencies (npm install)"
( cd frontend && npm install )
ok "Frontend dependencies installed."

# ============================================================
# 6. Start infrastructure containers
# ============================================================
step "Starting infrastructure (docker compose up -d)"
docker compose up -d
ok "Infrastructure containers created/started."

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
# 7. Apply migrations
# ============================================================
step "Applying database migrations (alembic upgrade head)"
( cd packages/api && uv run --env-file ../../.env alembic upgrade head )
ok "Schema is up to date."

# ============================================================
# 8. Create the test database
# ============================================================
step "Creating test database (mars_test)"
if docker compose exec -T postgres psql -U "$db_user" -lqt | cut -d '|' -f 1 | grep -qw mars_test; then
  warn "mars_test already exists -- leaving it."
else
  docker compose exec -T postgres psql -U "$db_user" -c "CREATE DATABASE mars_test;"
  ok "Created mars_test."
fi

# ============================================================
# 9. Seed a development test user
# ============================================================
step "Creating development test user"
# Dev convenience only. Set MARS_DEV_SEED=0 to skip. NEVER rely on this
# in staging/production — it creates a well-known credential.
if [[ "${MARS_DEV_SEED:-1}" == "1" ]]; then
  uv run --env-file .env python packages/api/scripts/create_user.py \
    --name "Test User" --email test@test.com --password testtest \
    --role clinician --if-not-exists
  ok "Test user ready (test@test.com / testtest)."
else
  warn "MARS_DEV_SEED=0 — skipping test user creation."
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
echo "  2. Start the stack (separate terminals):"
echo "       ./scripts/start-api.sh"
echo "       ./scripts/start-worker.sh"
echo "       ./scripts/start-frontend.sh"
echo "     (Postgres is already running from this setup.)"
echo
echo "  3. Open the app:  http://localhost:5173"
echo
