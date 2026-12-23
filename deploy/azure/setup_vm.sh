#!/usr/bin/env bash
set -euo pipefail

echo "=== [1/3] Installing Docker Engine + Compose plugin on Ubuntu ==="
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

echo "=== [2/3] Ensuring swap file (2GB safety buffer on 4GB VM) ==="
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "=== [3/3] Ready! ==="
echo "Next:"
echo "  1) Create deploy/azure/.env with ACRA_DOMAIN and OPENROUTER_API_KEY"
echo "  2) Run: sudo docker compose -f deploy/azure/docker-compose.yml up -d --build"
echo "  3) Watch logs: sudo docker logs -f acra-app"
