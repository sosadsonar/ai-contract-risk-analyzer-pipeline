# =============================================================================
# ACRA — AI Contract Risk Analyzer (Multi-Era 2018–2026)
# Single-container Dockerfile optimized for Hugging Face Spaces (Docker SDK,
# Free 2 vCPU / 16 GB RAM, port 7860, non-root UID 1000).
# =============================================================================

# --- Stage 1: Build React + Vite Frontend ---
FROM node:20-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY backend/ /build/backend/
RUN npm run build

# --- Stage 2: Python Runtime + FastAPI + ONNX Embedding + 7,576-Provision Corpus ---
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/user \
    PATH="/home/user/.local/bin:$PATH"

# Install DejaVu Unicode fonts (for Vietnamese PDF export via PyMuPDF) + curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user UID 1000 required by Hugging Face Spaces
RUN useradd -m -u 1000 user
WORKDIR /app

# Install Python backend + ONNX retrieval dependencies
RUN pip install --upgrade pip && pip install \
    "fastapi>=0.110.0" \
    "uvicorn[standard]>=0.29.0" \
    "pydantic>=2.6.0" \
    "pydantic-settings>=2.2.0" \
    "python-multipart>=0.0.9" \
    "requests>=2.31.0" \
    "pymupdf>=1.24.0" \
    "python-docx>=1.1.0" \
    "lxml>=5.0.0" \
    "rank-bm25>=0.2.2" \
    "tzdata>=2024.1" \
    "pyyaml>=6.0.1" \
    "python-dotenv>=1.0.1" \
    "numpy>=1.26.4" \
    "onnxruntime>=1.19.0" \
    "tokenizers>=0.20.0,<0.23.0" \
    "psutil>=6.0.0"

# Copy backend code, legal corpus (53 docs / 7,576 provisions / SQLite vectors), and built UI
COPY --chown=user:user backend/ /app/backend/
COPY --chown=user:user data/legal_corpus_2018_2026/manifest.yaml /app/data/legal_corpus_2018_2026/manifest.yaml
COPY --chown=user:user data/legal_corpus_2018_2026/provisions.jsonl /app/data/legal_corpus_2018_2026/provisions.jsonl
COPY --chown=user:user data/legal_corpus_2018_2026/edges.jsonl /app/data/legal_corpus_2018_2026/edges.jsonl
COPY --chown=user:user data/legal_corpus_2018_2026/label_map.yaml /app/data/legal_corpus_2018_2026/label_map.yaml
COPY --chown=user:user data/legal_corpus_2018_2026/legal.sqlite3 /app/data/legal_corpus_2018_2026/legal.sqlite3
COPY --chown=user:user --from=frontend-builder /build/frontend/dist /app/frontend/dist
COPY --chown=user:user deploy/hf_space/start_hf.py /app/start_hf.py

# Ensure runtime model cache directory is writable by UID 1000
RUN mkdir -p /app/runtime && chown -R user:user /app/runtime

USER user

# Runtime defaults for Hugging Face Spaces (OPENROUTER_API_KEY or GEMINI_API_KEY set in Space Secrets)
ENV PYTHONPATH=/app/backend:/app \
    APP_ENV=dev \
    DEV_LLM_PROVIDER=gemini \
    DEV_EVIDENCE_FOLLOWUP=true \
    GEMINI_MODEL_ID=google/gemini-3-flash-preview \
    LEGAL_CORPUS_DIR=/app/data/legal_corpus_2018_2026 \
    EMBEDDING_CACHE_PATH=/app/data/legal_corpus_2018_2026/legal.sqlite3 \
    EMBEDDING_MODEL_DIR=/app/runtime/ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568 \
    EMBEDDING_DEVICE=cpu \
    DATA_GRAPH_ENABLED=true \
    CLAUSE_GRAPH_ENABLED=true \
    GRAPH_MIN_BASELINE_BACKUPS=2 \
    TEMPORAL_CONTRACT_DATE_ENABLED=true \
    VENN_SCOPE_FILTER_ENABLED=true \
    PDF_EXPORT_ENABLED=true \
    UPLOAD_REPLAY_ENABLED=true \
    SERVE_FRONTEND_DIST=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    OPS_DB_PATH=:memory: \
    LLM_TIMEOUT_SECONDS=90 \
    LLM_AUTO_RETRY=1 \
    LLM_PARALLELISM=2 \
    CLAUSE_BATCH_SIZE=25 \
    RISK_BATCH_SIZE=10 \
    RATE_LIMIT_UPLOADS=120 \
    TEMPERATURE=0 \
    PORT=7860

EXPOSE 7860

CMD ["python", "/app/start_hf.py"]
