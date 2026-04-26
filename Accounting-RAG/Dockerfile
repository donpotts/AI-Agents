# syntax=docker/dockerfile:1.6
#
# Accounting-RAG runtime image.
#
# Build:    docker build -t accounting-rag .
# Run:      docker compose up -d
#
# Mounts (set in docker-compose.yml):
#   /app/index   — pre-built FAISS index (722 MB; rebuild via index_faiss.py)
#   /root/.cache/huggingface  — SentenceTransformer cache (avoid re-download)
#
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# faiss-cpu and sentence-transformers (PyTorch) need libgomp at runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first to maximize layer cache hits during edit cycles.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application source.
COPY src/  ./src/
COPY web/  ./web/
COPY eval/ ./eval/

EXPOSE 8000

# Healthcheck hits /health, which bypasses the auth middleware.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["python", "-m", "uvicorn", "server:app", \
     "--host", "0.0.0.0", "--port", "8000", "--app-dir", "src"]
