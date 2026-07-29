# =====================================================================
#             NeuroBrain Unified Multi-Stage Production Dockerfile
# =====================================================================
# This Dockerfile allows building individual targets (backend, worker, frontend)
# from the root of the mono-repository workspace.

# ---------------------------------------------------------------------
# Stage 1: Backend Base & Runtime
# ---------------------------------------------------------------------
FROM python:3.12-slim AS backend
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install system dependencies including ffmpeg and OpenCV graphics libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    build-essential \
    git \
    curl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python packages
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download NeuroBrain Saliency Engine ONNX model to ensure offline readiness and fast startup
RUN mkdir -p /app/models && \
    curl -L -o /app/models/u2netp.onnx https://huggingface.co/facefusion/models-3.5.0/resolve/main/u2netp.onnx

# Pre-download PaddleOCR models to Docker image cache
RUN python -c "from paddleocr import PaddleOCR; PaddleOCR(use_angle_cls=True, lang='en', show_log=False, use_gpu=False)"

# Create physical media storage directories
RUN mkdir -p /app/media/uploads /app/media/heatmaps

# Copy backend source code
COPY backend/ /app/

# Expose FastAPI backend port
EXPOSE 8000
ENV PYTHONPATH=/app

CMD ["python", "run.py"]

# ---------------------------------------------------------------------
# Stage 2: Celery Worker Runtime
# ---------------------------------------------------------------------
FROM backend AS worker
CMD ["celery", "-A", "app.tasks.celery_app", "worker", "--loglevel=info"]

# ---------------------------------------------------------------------
# Stage 3: Frontend Runtime
# ---------------------------------------------------------------------
FROM node:20-alpine AS frontend
WORKDIR /app

# Copy dependency mappings
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install

# Copy configuration files and source code
COPY frontend/ ./

EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

CMD ["npm", "run", "dev"]
