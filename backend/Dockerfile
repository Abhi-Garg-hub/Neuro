FROM python:3.12-slim

# Prevent interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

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

# Set up working directory
WORKDIR /app

# Copy requirements and install python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download NeuroBrain Saliency Engine ONNX model to ensure offline readiness and fast startup
RUN mkdir -p /app/models && \
    curl -L -o /app/models/u2netp.onnx https://huggingface.co/facefusion/models-3.5.0/resolve/main/u2netp.onnx

# Pre-download PaddleOCR models to Docker image cache
RUN python -c "from paddleocr import PaddleOCR; PaddleOCR(use_angle_cls=True, lang='en', show_log=False, use_gpu=False)"

# Create directories for media storage
RUN mkdir -p /app/media/uploads /app/media/heatmaps

# Copy application source code
COPY . .

# Expose port
EXPOSE 8000

# Set environment
ENV PYTHONPATH=/app
