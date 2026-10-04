#!/usr/bin/env bash
#
# MARS project setup. Run once on a fresh clone, from anywhere:
#   ./scripts/setup.sh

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
    fail "$2 not found. Install it with:"
    install_hint "$1"
    missing=1
  fi
}
check_cmd docker "Docker"
check_cmd node "Node.js"
check_cmd npm "npm"
check_cmd uv "uv"

if [[ "$missing" -eq 1 ]]; then
  echo; fail "Missing prerequisites above. Install them, then re-run."
  exit 1
fi

# ============================================================
# 1.5 Verify Git LFS + the pipeline checkpoint
# ============================================================
step "Checking Git LFS (pipeline model checkpoint)"
CHECKPOINT="pipeline/functions/pose_3d_req/checkpoint/27_243_45.2.bin"

if ! git lfs version >/dev/null 2>&1; then
  fail "Git LFS is not installed. The pipeline model checkpoint needs it."
  install_hint git-lfs
  exit 1
fi

# A pointer file is tiny (~130 bytes); the real checkpoint is ~170MB.
# If the file is small, LFS content wasn't pulled.
if [[ -f "$CHECKPOINT" ]]; then
  size=$(wc -c < "$CHECKPOINT")
  if [[ "$size" -lt 100000 ]]; then
    warn "Checkpoint looks like an LFS pointer, not the real file. Pulling..."
    git lfs install
    git lfs pull
    size=$(wc -c < "$CHECKPOINT")
    if [[ "$size" -lt 100000 ]]; then
      fail "git lfs pull did not fetch the checkpoint. Run it manually."
      exit 1
    fi
    ok "Checkpoint pulled ($((size / 1024 / 1024)) MB)."
  else
    ok "Checkpoint present ($((size / 1024 / 1024)) MB)."
  fi
else
  warn "Checkpoint not found at $CHECKPOINT. Ensure the pipeline files exist."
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
step "Starting infrastructure (docker compose up -d --build)"
docker compose up -d --build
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
if [[ "${MARS_DEV_SEED:-1}" == "1" ]]; then
  uv run --env-file .env python packages/api/scripts/create_user.py \
    --name "Test User" --email test@test.com --password testtest \
    --role clinician --if-not-exists
  ok "Test user ready (test@test.com / testtest)."
else
  warn "MARS_DEV_SEED=0 - skipping test user creation."
fi

# ============================================================
# 10. Seed a demo patient with progress data
# ============================================================
step "Creating demo patient"
if [[ "${MARS_DEV_SEED:-1}" == "1" ]]; then
  uv run --env-file .env python packages/api/scripts/demo_data.py
  ok "Demo patient ready (John Doe)."
else
  warn "MARS_DEV_SEED=0 - skipping demo patient creation."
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
