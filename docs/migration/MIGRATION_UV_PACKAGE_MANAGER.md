# Migration to UV Package Manager

This document outlines the migration from `pip` to `uv` for Python package management in both local development and production Docker deployments.

## Overview

[uv](https://github.com/astral-sh/uv) is an extremely fast Python package installer and resolver, written in Rust. It provides:

- **10-100x faster** dependency installation compared to `pip`
- **Strict dependency resolution** with better conflict detection
- **Drop-in replacement** for `pip` commands
- **Built-in virtual environment** management
- **Project management** with `pyproject.toml` and lock files

## Installation

### macOS

```bash
# Using Homebrew (recommended)
brew install uv

# Or using the official installer
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Windows

```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Verify Installation

```bash
uv --version
```

---

## Dependency Management Approaches

uv supports two main approaches for managing dependencies:

| Approach | Files | Use Case |
|----------|-------|----------|
| **pip-compatible** | `requirements.txt` | Legacy projects, simple setup |
| **uv sync (Recommended)** | `pyproject.toml` + `uv.lock` | Modern projects, reproducible builds |

---

## Option 1: pip-compatible Mode (Legacy)

This approach uses traditional `requirements.txt` files:

```bash
# Install dependencies
uv pip install -r requirements.txt

# For development
uv pip install -r requirements.dev.txt
```

---

## Option 2: uv sync Mode (Recommended)

This is the **recommended approach** for modern Python projects. It uses `pyproject.toml` for dependency declaration and `uv.lock` for reproducible builds.

### Key Concepts

| Command | Purpose |
|---------|---------|
| `uv sync` | Install dependencies and update `uv.lock` if needed |
| `uv sync --locked` | Install dependencies exactly as specified in `uv.lock` (no updates) |
| `uv lock` | Generate/update `uv.lock` without installing |
| `uv add <package>` | Add a new dependency to `pyproject.toml` |
| `uv remove <package>` | Remove a dependency from `pyproject.toml` |

### Migration from requirements.txt to pyproject.toml

#### Step 1: Initialize pyproject.toml

```bash
# Initialize a new pyproject.toml (if not exists)
uv init

# Or create manually with your project metadata
```

#### Step 2: Create pyproject.toml

Create a `pyproject.toml` file in the project root:

```toml
[project]
name = "quality-management"
version = "1.0.0"
description = "Quality Management Dashboard"
readme = "README.md"
requires-python = ">=3.13"

# Main dependencies (based on requirements.dev.txt)
# These are installed in both development and production
dependencies = [
    "Django==5.1.7",
    "djangorestframework==3.15.0",
    "requests==2.31.0",
    "python-dateutil==2.8.2",
    "psycopg2-binary>=2.9.10",
    "django-redis==5.4.0",
    "redis==5.0.1",
    "PyJWT==2.8.0",
    "cryptography==42.0.5",
    "beautifulsoup4==4.12.3",
    "lxml==5.2.0",
    "aiohttp==3.9.3",
    "croniter==2.0.2",
    "numpy>=1.24.0",
    "pandas==2.2.2",
    "openpyxl==3.1.2",
    "graphviz==0.20.1",
    "python-dotenv==1.0.1",
    "pyral==1.6.0",
    "langchain==0.3.14",
    "langchain-anthropic==0.3.4",
    "langchain-chroma==0.2.0",
    "langchain-community",
    "langchain-core",
    "langchain-neo4j==0.2.0",
    "langchain-openai==0.3.0",
    "langchain-text-splitters==0.3.5",
    "langgraph==0.2.67",
    "langgraph-checkpoint==2.0.10",
    "langgraph-sdk==0.1.51",
    "langsmith==0.2.10",
    "pyodbc==5.2.0",
    "anyio==4.9.0",
    "click==8.1.8",
    "h11==0.14.0",
    "httpcore==1.0.8",
    "httpx==0.28.1",
    "sniffio==1.3.1",
    "uvicorn[standard]==0.34.2",
    "asgiref",
    "starlette==0.37.2",
    "gunicorn==23.0.0",
    "jinja2==3.1.6",
    "matplotlib==3.10.6",
    "asyncssh==2.21.0",
    "jira==3.10.5",
    "channels==4.2.2",
    "channels-redis==4.3.0",
    "paramiko==4.0.0",
    "atlassian-python-api==4.0.7",
    "PyGithub==2.8.1",
    "whitenoise==6.6.0",
    "celery==5.6.0",
    "flower==2.0.1",
    "minio==7.2.20",
    "tenacity>=9.1.2",
    "pydantic-settings>=2.9.1",
    "loguru>=0.7.3",
    "pybreaker>=1.4.1",
    "psutil",
]

# Development-only dependencies
# Install with: uv sync --extra dev
[project.optional-dependencies]
dev = [
    "pytest==8.3.5",
    "pytest-asyncio==0.26.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.uv]
# Specify Python version for the project
python = "3.13"
```

#### Step 3: Generate Lock File

```bash
# Generate uv.lock from pyproject.toml
uv lock

# This creates uv.lock with exact versions of all dependencies
```

#### Step 4: Install Dependencies

```bash
# For development (updates lock file if needed)
uv sync

# For production (strict, uses exact versions from lock file)
uv sync --locked
```

### File Structure After Migration

```
project/
├── pyproject.toml      # Dependency declarations
├── uv.lock             # Lock file (commit to git!)
├── requirements.txt    # Keep for backwards compatibility (optional)
└── requirements.dev.txt
```

> **Important**: Always commit `uv.lock` to version control for reproducible builds.

---

## Local Development Setup

### Using uv sync (Recommended)

```bash
# Clone repository
git clone https://github.com/yourusername/quality_management.git
cd quality_management

# Create virtual environment with Python 3.13
uv venv --python 3.13

# Activate virtual environment
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Sync dependencies (installs from uv.lock)
uv sync

# Or with dev dependencies
uv sync --extra dev
```

### Adding/Removing Dependencies

```bash
# Add a new dependency
uv add requests

# Add a dev dependency
uv add --dev pytest

# Remove a dependency
uv remove requests

# Update a specific package
uv lock --upgrade-package requests
uv sync
```

---

## Docker Production Deployment

### Multi-Stage Build with uv (Recommended)

Multi-stage builds provide:
- **Smaller image size**: Build dependencies are not included in the final image
- **Faster build speed**: Leverage Docker layer caching
- **Reproducible builds**: Use `--locked` to ensure exact dependency versions

```dockerfile
# ============================================
# Stage 1: Frontend Builder
# ============================================
FROM node:18-slim AS frontend-builder
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci || npm install
COPY static ./static
COPY webpack.config.js ./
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


EXPOSE 8000
CMD ["./start.sh"]
```

### Key Flags Explained

| Flag | Purpose |
|------|---------|
| `--locked` | Use exact versions from `uv.lock`. Fails if lock file is out of sync with `pyproject.toml`. |
| `--frozen` | Similar to `--locked`, but doesn't check if lock file is up to date. |
| `--no-dev` | Skip development dependencies (pytest, pytest-asyncio). |
| `--no-install-project` | Skip installing the project itself, only install dependencies. |
| `--extra <name>` | Include optional dependency groups. |

### Multi-Stage Build Benefits

| Benefit | Description |
|---------|-------------|
| **Smaller image size** | Build tools (gcc, libpq-dev, etc.) are not in the final image |
| **Faster builds** | Dependency layers can be cached independently; code changes don't rebuild dependencies |
| **More secure** | Final image only contains runtime-essential components |
| **Reproducible** | `--locked` ensures the same versions are used every build |

### Build Commands

```bash
# Build with BuildKit cache (recommended)
docker compose build web

# Or explicitly enable BuildKit
DOCKER_BUILDKIT=1 docker build -t qanalyst .
```

### uv sync vs uv pip install

| Feature | `uv pip install` | `uv sync --locked` |
|---------|------------------|---------------------|
| Lock file required | No | Yes (`uv.lock`) |
| Reproducible builds | No | **Yes** |
| Dependency declaration | `requirements.txt` | `pyproject.toml` |
| Version pinning | Manual | Automatic via lock |
| Recommended for | Legacy projects | **Modern projects** |

---

## Performance Comparison

| Scenario | pip | uv pip install | uv sync --locked |
|----------|-----|----------------|------------------|
| Fresh install (~60 packages) | ~45-90s | ~5-15s | ~3-10s |
| Cached rebuild | ~20-40s | ~2-5s | ~1-3s |
| Dependency resolution | ~10-30s | ~1-3s | **0s** (pre-resolved) |

---

## Migration Checklist

### Phase 1: Setup
- [x] Install uv on development machines
- [ ] Create `pyproject.toml` from `requirements.txt`
- [ ] Generate `uv.lock` file
- [ ] Commit `uv.lock` to version control

### Phase 2: Local Development
- [ ] Update README.md with `uv sync` commands
- [ ] Test local development workflow
- [ ] Notify team members of the change

### Phase 3: Docker Deployment
- [ ] Update Dockerfile to use `uv sync --locked`
- [ ] Test Docker build with BuildKit cache
- [ ] Update CI/CD pipelines (if applicable)
- [ ] Test production deployment

---

## Troubleshooting

### Common Issues

#### 1. "uv: command not found"

Ensure uv is installed and in your PATH:

```bash
# Add to ~/.zshrc or ~/.bashrc
export PATH="$HOME/.cargo/bin:$PATH"
```

#### 2. "Lock file is out of date"

When using `--locked`, this error means `pyproject.toml` has changed:

```bash
# Update the lock file
uv lock

# Then sync
uv sync --locked
```

#### 3. Permission Denied in Docker

Ensure `UV_SYSTEM_PYTHON=1` is set for container installations.

#### 4. Dependency Conflicts

```bash
# Show detailed resolution
uv lock --verbose

# Or check with pip compile
uv pip compile pyproject.toml
```

---

## Quick Reference: Commands

### Local Development

```bash
# Create venv and sync
uv venv --python 3.13
source .venv/bin/activate
uv sync

# Add/remove packages
uv add <package>
uv remove <package>

# Update all packages
uv lock --upgrade
uv sync
```

### Docker

```bash
# Build with cache
docker compose build web

# Force rebuild
docker compose build --no-cache web
```

---

## References

- [uv Documentation](https://docs.astral.sh/uv/)
- [uv Docker Guide](https://docs.astral.sh/uv/guides/docker/)
- [uv Project Management](https://docs.astral.sh/uv/concepts/projects/)
- [pyproject.toml Specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/)

