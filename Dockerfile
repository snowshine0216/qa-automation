# ============================================
# Stage 1: Frontend Builder
# ============================================
FROM node:18-slim AS frontend-builder

# Set work directory
WORKDIR /app

# Copy package files
COPY package.json package-lock.json* ./

# Install Node dependencies (including devDependencies needed for build)
RUN npm ci || npm install

# Copy source files needed for build
COPY static ./static
COPY webpack.config.js ./


# Build frontend assets with webpack
RUN npm run build


# ============================================
# Stage 2: Python Builder (dependencies)
# ============================================
# Using Python 3.13 slim (matches development environment)
FROM python:3.13-slim AS python-builder

# Install uv for fast dependency management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Install build dependencies required for compiling Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libc6-dev \
    libpq-dev \
    libxml2-dev \
    libxslt-dev \
    unixodbc-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy dependency files first (leverage Docker layer caching)
COPY pyproject.toml uv.lock ./

# Install dependencies using uv sync
# --locked: Ensure exact dependency reproduction (use exact versions from uv.lock)
# --no-dev: Exclude development dependencies (pytest, pytest-asyncio)
# --no-install-project: Skip installing the project itself (only install dependencies)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project


# ============================================
# Stage 3: Python Runtime (final image)
# ============================================
FROM python:3.13-slim AS runtime

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=quality_management.settings
ENV ACCEPT_EULA=Y
# Add virtual environment to PATH
ENV PATH="/app/.venv/bin:$PATH"

# Set work directory
WORKDIR /app

# Install runtime system dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Runtime dependencies (keep these minimal)
    postgresql-client \
    curl \
    gnupg \
    apt-transport-https \
    libpq5 \
    libxml2 \
    libxslt1.1 \
    unixodbc \
    # Install Microsoft ODBC Driver
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64,arm64,armhf signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/11/prod bullseye main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends msodbcsql17 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder stage
COPY --from=python-builder /app/.venv /app/.venv

# Copy project files
COPY . .

# Copy built frontend assets from frontend-builder stage
COPY --from=frontend-builder /app/static/dist ./static/dist

# Setup: verify build, create directories, set permissions (combined into single RUN)
RUN ls -la static/dist/ || echo "Warning: dist directory not found after copy" \
    && mkdir -p /app/logs /app/static /app/media /app/data /app/uploads /app/backups /app/reports /app/downloads \
    && chmod -R 755 /app/logs /app/static /app/media /app/backups /app/reports /app/downloads \
    && chmod +x start.sh health_check.py

# Expose port
EXPOSE 8000

# Run ASGI application using startup script
CMD ["./start.sh"]