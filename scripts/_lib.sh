#!/usr/bin/env bash
# Shared helpers sourced by the other scripts. Not run directly.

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

# Detect OS: "windows", "macos", "linux", or "unknown".
detect_os() {
  case "$(uname -s)" in
    Linux*)               echo "linux" ;;
    Darwin*)              echo "macos" ;;
    CYGWIN*|MINGW*|MSYS*) echo "windows" ;;
    *)                    echo "unknown" ;;
  esac
}

docker_running() {
  docker info >/dev/null 2>&1
}

# Wait for the Docker daemon, showing an animated "..." that refreshes
# on one line. $1 = max seconds to wait (default 120).
_wait_for_docker() {
  local max="${1:-120}"
  local waited=0
  local dots_count=1
  while (( waited < max )); do
    if docker_running; then
      printf "\r  Docker is ready.            \n"
      return 0
    fi
    # Build a string of 1-3 dots, padded to clear the previous frame.
    local dots
    dots=$(printf '%*s' "$dots_count" '' | tr ' ' '.')
    printf "\r  Waiting for Docker %-3s" "$dots"
    dots_count=$(( (dots_count % 3) + 1 ))
    sleep 0.5
    waited=$(( waited + 1 ))   # ~0.5s per loop; max is loop-count, see note
  done
  printf "\r                              \r"  # clear the line
  return 1
}

# Ensure the Docker daemon is running; start it for the current OS.
# Returns 0 if Docker ends up running, 1 otherwise.
ensure_docker_running() {
  if docker_running; then
    ok "Docker daemon is running."
    return 0
  fi

  local os
  os=$(detect_os)
  warn "Docker is not running. Starting it ($os)..."

  case "$os" in
    linux)
      if command -v systemctl >/dev/null 2>&1; then
        # Do NOT redirect output: sudo needs to show its password prompt.
        echo "  (sudo may prompt for your password to start the Docker service)"
        if ! sudo systemctl start docker; then
          fail "Failed to start Docker. Start it manually: sudo systemctl start docker"
          return 1
        fi
      else
        fail "No systemctl found. Start Docker manually, then re-run."
        return 1
      fi
      ;;
    macos)
      open -a Docker >/dev/null 2>&1 || {
        fail "Could not launch Docker Desktop. Start it manually, then re-run."
        return 1
      }
      ;;
    windows)
      local docker_exe="${PROGRAMFILES:-/c/Program Files}/Docker/Docker/Docker Desktop.exe"
      if [[ -f "$docker_exe" ]]; then
        cmd //c start "" "$docker_exe" >/dev/null 2>&1 || true
      else
        fail "Could not find Docker Desktop. Start it manually, then re-run."
        return 1
      fi
      ;;
    *)
      fail "Unknown OS. Start Docker manually, then re-run."
      return 1
      ;;
  esac

  # Wait for the daemon. Linux (systemctl) is near-instant; Desktop is slow.
  local timeout=120
  [[ "$os" == "linux" ]] && timeout=30
  if _wait_for_docker "$timeout"; then
    return 0
  fi
  fail "Docker did not become ready in time."
  return 1
}

# Detect the Linux distro family for package-manager hints.
# Reads /etc/os-release (the standard location). Uses ID and ID_LIKE so
# derivatives (Mint, Manjaro, Pop!_OS, etc.) map to their base family.
detect_linux_distro() {
  if [[ -r /etc/os-release ]]; then
    . /etc/os-release
    case "${ID:-} ${ID_LIKE:-}" in
      *fedora*|*rhel*|*centos*) echo "fedora" ;;
      *debian*|*ubuntu*)        echo "debian" ;;
      *arch*)                   echo "arch" ;;
      *suse*)                   echo "suse" ;;
      *)                        echo "unknown" ;;
    esac
  else
    echo "unknown"
  fi
}

# Print OS-appropriate install guidance for a missing tool, indented to
# line up under the [x] failure message.
# Usage: install_hint <docker|node|npm|uv>
install_hint() {
  local tool="$1"
  local os
  os=$(detect_os)

  # Docker is always a link to the official per-distro/per-OS guide — its
  # install is multi-step and changes over time, so a link never goes stale.
  if [[ "$tool" == "docker" ]]; then
    case "$os" in
      linux)
        case "$(detect_linux_distro)" in
          fedora) echo "      Install guide: https://docs.docker.com/engine/install/fedora/" ;;
          debian) echo "      Install guide: https://docs.docker.com/engine/install/ubuntu/" ;;
          arch)   echo "      Install guide: https://wiki.archlinux.org/title/Docker" ;;
          suse)   echo "      Install guide: https://docs.docker.com/engine/install/sles/" ;;
          *)      echo "      Install guide: https://docs.docker.com/engine/install/" ;;
        esac
        ;;
      macos|windows)
        echo "      Download Docker Desktop: https://www.docker.com/products/docker-desktop/" ;;
      *)
        echo "      Install guide: https://docs.docker.com/get-docker/" ;;
    esac
    return
  fi

  # node / npm — embed the simple package-manager command plus a fallback link.
  if [[ "$tool" == "node" || "$tool" == "npm" ]]; then
    case "$os" in
      linux)
        case "$(detect_linux_distro)" in
          fedora) echo "      sudo dnf install nodejs npm" ;;
          debian) echo "      sudo apt install nodejs npm" ;;
          arch)   echo "      sudo pacman -S nodejs npm" ;;
          suse)   echo "      sudo zypper install nodejs npm" ;;
          *)      echo "      Install Node.js (includes npm) — see link below." ;;
        esac
        echo "      Or download: https://nodejs.org/"
        ;;
      macos)
        echo "      brew install node"
        echo "      Or download: https://nodejs.org/"
        ;;
      windows)
        echo "      Download: https://nodejs.org/"
        ;;
      *)
        echo "      Download Node.js (includes npm): https://nodejs.org/" ;;
    esac
    return
  fi

  # uv — use astral's official installer (reliable across distros), plus link.
  if [[ "$tool" == "uv" ]]; then
    case "$os" in
      windows)
        echo "      See: https://docs.astral.sh/uv/getting-started/installation/"
        ;;
      *)
        echo "      curl -LsSf https://astral.sh/uv/install.sh | sh"
        echo "      Or see: https://docs.astral.sh/uv/getting-started/installation/"
        ;;
    esac
    return
  fi
}
