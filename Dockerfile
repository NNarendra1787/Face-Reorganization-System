# Multi-stage build for optimized image
FROM python:3.10-slim AS builder

WORKDIR /app

# Install system dependencies required for building Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    python3-dev \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements  - use main requirements with adjustments
COPY requirements.txt .

# Install Python dependencies - using PyMySQL instead of mysql-connector for compatibility
RUN pip install --upgrade pip setuptools wheel && \
    pip install --no-cache-dir --prefer-binary protobuf==3.20.3 && \
    pip install --no-cache-dir --prefer-binary \
    Flask==3.1.2 \
    flask-cors==6.0.2 \
    gunicorn==23.0.0 \
    numpy==1.26.4 \
    opencv-python==4.8.1.78 \
    mediapipe==0.10.9 \
    onnxruntime==1.23.2 \
    matplotlib==3.10.8 \
    pillow==12.1.0 \
    PyMySQL==1.1.0 \
    cryptography \
    python-dotenv==1.0.0 \
    absl-py \
    attrs \
    blinker \
    cffi \
    click \
    colorama \
    coloredlogs \
    contourpy \
    cycler \
    flatbuffers \
    fonttools \
    humanfriendly \
    itsdangerous \
    Jinja2 \
    kiwisolver \
    MarkupSafe \
    packaging \
    pycparser \
    pyparsing \
    python-dateutil \
    six \
    sounddevice \
    Werkzeug

# Final stage
FROM python:3.10-slim

WORKDIR /app

# Install runtime dependencies including OpenGL for OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.10/site-packages /usr/local/lib/python3.10/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY . .

# Create directory for database
RUN mkdir -p /app/database

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:5000/ || exit 1

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
