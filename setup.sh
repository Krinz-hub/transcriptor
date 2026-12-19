#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required but not installed." >&2
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Warning: ffmpeg not found. Install it (e.g. 'brew install ffmpeg') for audio/video processing." >&2
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment in .venv..."
  "${PYTHON:-$(command -v python3.12 || command -v python3)}" -m venv .venv
fi

echo "Installing Python dependencies..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

mkdir -p data/media_uploads data/projects data/exports data/custom_fonts

echo "Setup complete. Run ./start.sh to start the server."
