FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    CAPBOX_HOSTED=1 CAPBOX_DATA=/var/lib/capbox HF_HOME=/var/cache/capbox HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -u 10001 --create-home capbox \
    && install -d -o capbox -g capbox /var/lib/capbox /var/cache/capbox
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY static/ ./static/
COPY data/custom_fonts/ ./data/custom_fonts/
USER capbox
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]
CMD ["uvicorn", "src.server:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
