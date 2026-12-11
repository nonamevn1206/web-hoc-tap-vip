#!/usr/bin/env bash
set -euo pipefail

# One-command 24/7 installer for Oracle Cloud Always Free (Ubuntu ARM/AMD) or any Ubuntu VPS.
# Usage: CLOUDFLARE_TUNNEL_TOKEN=... JWT_SECRET=... bash install_ubuntu_24_7.sh

if ! command -v docker >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y docker.io docker-compose-plugin
  sudo systemctl enable --now docker
fi

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="$ROOT_DIR/deploy/always_on_24_7/.env.24_7"

if [ ! -f "$ENV_FILE" ]; then
  if [ -z "${CLOUDFLARE_TUNNEL_TOKEN:-}" ] || [ -z "${JWT_SECRET:-}" ]; then
    echo "Please export CLOUDFLARE_TUNNEL_TOKEN and JWT_SECRET first (no passwords/secrets hardcoded)."
    exit 1
  fi
  cat > "$ENV_FILE" <<EOF
JWT_SECRET=${JWT_SECRET}
CLOUDFLARE_TUNNEL_TOKEN=${CLOUDFLARE_TUNNEL_TOKEN}
TURSO_DATABASE_URL=${TURSO_DATABASE_URL:-}
TURSO_AUTH_TOKEN=${TURSO_AUTH_TOKEN:-}
EOF
  chmod 600 "$ENV_FILE"
fi

docker compose --env-file "$ENV_FILE" -f "$ROOT_DIR/deploy/always_on_24_7/docker-compose.24_7.yml" up -d --build
echo "Zopalish 24/7 Docker + Cloudflare Tunnel started. Check status: docker ps"
