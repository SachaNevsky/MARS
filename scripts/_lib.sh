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

_wait_for_docker() {
  local max="${1:-120}"
  local waited=0
  local dots_count=1
  while (( waited < max )); do
    if docker_running; then
      printf "\r  Docker is ready.            \n"
      return 0
    fi
    local dots
    dots=$(printf '%*s' "$dots_count" '' | tr ' ' '.')
    printf "\r  Waiting for Docker %-3s" "$dots"
    dots_count=$(( (dots_count % 3) + 1 ))
    sleep 0.5
    waited=$(( waited + 1 ))
  done
  printf "\r                              \r" 
  return 1
}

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

  local timeout=120
  [[ "$os" == "linux" ]] && timeout=30
  if _wait_for_docker "$timeout"; then
    return 0
  fi
  fail "Docker did not become ready in time."
  return 1
}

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

install_hint() {
  local tool="$1"
  local os
  os=$(detect_os)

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

  if [[ "$tool" == "node" || "$tool" == "npm" ]]; then
    case "$os" in
      linux)
        case "$(detect_linux_distro)" in
          fedora) echo "      sudo dnf install nodejs npm" ;;
          debian) echo "      sudo apt install nodejs npm" ;;
          arch)   echo "      sudo pacman -S nodejs npm" ;;
          suse)   echo "      sudo zypper install nodejs npm" ;;
          *)      echo "      Install Node.js (includes npm) - see link below." ;;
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

  if [[ "$tool" == "git-lfs" ]]; then
    case "$os" in
      linux)
        case "$(detect_linux_distro)" in
          fedora) echo "      sudo dnf install git-lfs" ;;
          debian) echo "      sudo apt install git-lfs" ;;
          arch)   echo "      sudo pacman -S git-lfs" ;;
          suse)   echo "      sudo zypper install git-lfs" ;;
          *)      echo "      Install Git LFS: https://git-lfs.com/" ;;
        esac
        echo "      Then: git lfs install"
        ;;
      *)
        echo "      Install Git LFS: https://git-lfs.com/  (then: git lfs install)" ;;
    esac
    return
  fi
}
