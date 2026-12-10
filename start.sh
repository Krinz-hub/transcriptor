#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Virtual environment not found. Running setup.sh first..."
  ./setup.sh
fi

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"

echo "Starting transcriptor at http://${HOST}:${PORT}"
exec .venv/bin/uvicorn src.server:app --host "$HOST" --port "$PORT" --reload
