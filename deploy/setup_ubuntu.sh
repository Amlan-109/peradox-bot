#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/peradox"
SERVICE_NAME="peradox.service"

echo "==> Installing Python & venv packages..."
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip

echo "==> Creating virtual environment in ${APP_DIR}/.venv..."
python3 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/pip" install --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt"

if [ ! -f "${APP_DIR}/.env" ]; then
  cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
  echo "WARNING: Created ${APP_DIR}/.env from .env.example. Edit it with your BOT_TOKEN and ADMIN_IDS before starting!"
fi

mkdir -p "${APP_DIR}/data/reports"

echo "==> Installing systemd service (${SERVICE_NAME})..."
sudo cp "${APP_DIR}/deploy/peradox.service" "/etc/systemd/system/${SERVICE_NAME}"
sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"
sudo systemctl restart "${SERVICE_NAME}"

echo "==> Done! Check status and logs with:"
echo "    sudo systemctl status ${SERVICE_NAME}"
echo "    sudo journalctl -u ${SERVICE_NAME} -f"
