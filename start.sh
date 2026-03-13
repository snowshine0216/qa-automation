#!/bin/bash

# Quality Management Django Application Startup Script
# Supports multiple ASGI deployment modes

set -e

# Default deployment mode
DEPLOYMENT_MODE=${DEPLOYMENT_MODE:-"gunicorn"}
PORT=${PORT:-8000}
HOST=${HOST:-"0.0.0.0"}
WORKERS=${WORKERS:-4}

echo "Starting Quality Management Application..."
echo "Deployment Mode: $DEPLOYMENT_MODE"
echo "Host: $HOST"
echo "Port: $PORT"
echo "Workers: $WORKERS"

# Run migrations
echo "Running database migrations..."
python manage.py migrate --noinput

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Start the application based on deployment mode
case $DEPLOYMENT_MODE in
    "gunicorn")
        echo "Starting with Gunicorn + Uvicorn workers (Production recommended)..."
        exec gunicorn \
            --worker-class uvicorn.workers.UvicornWorker \
            --config gunicorn.conf.py \
            quality_management.asgi:application
        ;;
    "uvicorn")
        echo "Starting with Uvicorn directly (Development/Simple deployment)..."
        exec uvicorn \
            quality_management.asgi:application \
            --host "$HOST" \
            --port "$PORT" \
            --workers "$WORKERS" \
            --log-level info \
            --access-log
        ;;
    "uvicorn-dev")
        echo "Starting with Uvicorn in development mode (with reload)..."
        exec uvicorn \
            quality_management.asgi:application \
            --host "$HOST" \
            --port "$PORT" \
            --reload \
            --log-level debug \
            --access-log
        ;;
    *)
        echo "Unknown deployment mode: $DEPLOYMENT_MODE"
        echo "Available modes: gunicorn, uvicorn, uvicorn-dev"
        exit 1
        ;;
esac 