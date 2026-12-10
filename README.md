# Transcriptor

Audio/video transcription and kinetic subtitle export server built with FastAPI.

## Requirements

- Python 3.12+
- `ffmpeg` (for audio/video processing, e.g. `brew install ffmpeg` on macOS)

## Quick Start

1. **Setup** (creates `.venv`, installs dependencies, and initializes `data/` directories):
   ```bash
   ./setup.sh
   ```

2. **Start the server**:
   ```bash
   ./start.sh
   ```
   The server runs at `http://0.0.0.0:8000` by default. You can override `HOST` and `PORT`:
   ```bash
   PORT=8080 ./start.sh
   ```

## Docker

```bash
docker build -t transcriptor .
docker run -p 8000:8000 transcriptor
```
