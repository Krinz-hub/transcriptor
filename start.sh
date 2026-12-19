#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Virtual environment not found. Running setup.sh first..."
  ./setup.sh
fi

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"

echo "Starting Capbox at http://${HOST}:${PORT}"
exec .venv/bin/uvicorn src.server:app --host "$HOST" --port "$PORT"
